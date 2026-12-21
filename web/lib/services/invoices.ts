import { randomBytes } from "node:crypto";
import { nowMs, withDb, type Tx } from "../db";
import { ApiError } from "../errors";
import { cpLen, type PyJson } from "../py";
import { buildStaticSample, makeDynamic } from "../qris";
import { anyDeviceOnline } from "./devices";
import { recordEvent } from "./events";
import { isoSeconds } from "./time";

export const MAX_AMOUNT = 999_999_999_999_999;
export const INVOICE_TTL_S = 900;
export const PAID_LATE_GRACE_S = 3600;
export const TEST_STATIC_PAYLOAD = buildStaticSample("QRIS TEST");

// Baris tabel invoices (SELECT *); kolom livemode dan reference_id bisa belum ada di DB lama.
export type InvoiceRow = {
  id: string;
  qris_id: string | null;
  amount: number;
  unique_code: number;
  payable: number;
  description: string | null;
  status: string;
  created_at: number;
  expires_at: number;
  paid_at: number | null;
  livemode?: number | boolean | null;
  reference_id?: string | null;
};

export type InvoiceJson = {
  id: string; amount: number; uniqueCode: number; payable: number;
  description: string | null; referenceId: string | null; livemode: boolean; status: string;
  createdAt: number; expiresAt: number; paidAt: number | null;
  qrString: string; qrisLabel: string;
};

function dynamicOrEmpty(payload: string, amount: number): string {
  try {
    return makeDynamic(payload, amount);
  } catch {
    return ""; // sama dengan except ValueError di Python
  }
}

// Port server/services.py:110-137.
export async function invoiceJson(tx: Tx, row: InvoiceRow): Promise<InvoiceJson> {
  let qrString = "";
  let qrisLabel = "";
  const livemode = row.livemode === undefined ? true : Boolean(row.livemode);
  if (!livemode) {
    qrisLabel = "QRIS TEST";
    qrString = dynamicOrEmpty(TEST_STATIC_PAYLOAD, row.payable);
  } else if (row.qris_id) {
    const [q] = await tx`SELECT label, static_payload FROM qris_accounts WHERE id=${row.qris_id}`;
    if (q) {
      qrisLabel = q.label as string;
      qrString = dynamicOrEmpty(q.static_payload as string, row.payable);
    }
  }
  return {
    id: row.id, amount: row.amount, uniqueCode: row.unique_code, payable: row.payable,
    description: row.description, referenceId: row.reference_id === undefined ? "" : row.reference_id,
    livemode, status: row.status, createdAt: row.created_at, expiresAt: row.expires_at,
    paidAt: row.paid_at, qrString, qrisLabel,
  };
}

export type InvoiceResource = {
  id: string; amount: number; unique_code: number; payable: number; fee: number; currency: string;
  description: string | null; reference_id: string | null; livemode: boolean; status: string;
  qr_string: string; qris_label: string; created_at: string | null; expires_at: string | null;
  paid_at: string | null; pay_url: string;
};

// Port server/services.py:147-166 (invoice_resource) ditambah pay_url dari _resource (server/http_app.py:1050-1053).
export async function invoiceResource(tx: Tx, row: InvoiceRow, baseUrl: string): Promise<InvoiceResource> {
  const b = await invoiceJson(tx, row);
  return {
    id: b.id, amount: b.amount, unique_code: b.uniqueCode, payable: b.payable, fee: 0, currency: "IDR",
    description: b.description, reference_id: b.referenceId, livemode: b.livemode, status: b.status,
    qr_string: b.qrString, qris_label: b.qrisLabel, created_at: isoSeconds(b.createdAt),
    expires_at: isoSeconds(b.expiresAt), paid_at: isoSeconds(b.paidAt), pay_url: `${baseUrl}/pay/${b.id}`,
  };
}

export type CreateOpts = {
  referenceId?: PyJson;
  expiresMinutes?: number | null;
  livemode?: boolean;
  requireDetection?: boolean;
  expectedNmid?: string | null;
  allowedQrisIds?: string[] | null;
};

type Qris = { id: string; nmid: string | null };

// Port server/services.py:298-409 (create_invoice), di dalam tx pemanggil (Keputusan 4).
// Tiap percobaan kode unik satu savepoint: 23505 membatalkan percobaan itu saja, termasuk update
// round robin percobaan pertama (sama dengan c.rollback() Python), lalu mencoba kode berikutnya.
// Semua kueri di dalam savepoint memakai sp: galat kueri tx induk menggagalkan seluruh transaksi.
export async function createInvoice(
  tx: Tx,
  merchantId: string,
  amount: bigint,
  description: PyJson | undefined,
  qrisId: PyJson | undefined,
  opts: CreateOpts = {},
): Promise<InvoiceRow> {
  const { livemode = true, requireDetection = false, expectedNmid = null, allowedQrisIds = null } = opts;
  if (amount <= 0n || amount > BigInt(MAX_AMOUNT)) throw new ApiError(400, "amount_invalid");
  const desc = description ?? "";
  if (typeof desc !== "string" || cpLen(desc) > 255 || !desc.isWellFormed()) throw new ApiError(400, "description_invalid");
  const ref = opts.referenceId ?? "";
  if (typeof ref !== "string" || cpLen(ref) > 255 || !ref.isWellFormed()) throw new ApiError(400, "reference_invalid");
  const qid = qrisId ?? null;
  if (qid !== null && (typeof qid !== "string" || !qid.isWellFormed())) throw new ApiError(400, "qris_not_found");
  let chosen: string | null = null;
  const pickQris = async (sp: Tx): Promise<void> => {
    let q: Qris | undefined;
    if (qid) {
      [q] = await sp<Qris[]>`SELECT id, nmid FROM qris_accounts WHERE id=${qid} AND merchant_id=${merchantId} AND usable=1`;
      if (!q || (allowedQrisIds?.length && !allowedQrisIds.includes(qid))) throw new ApiError(400, "qris_not_found");
    } else {
      const all = await sp<Qris[]>`SELECT id, nmid FROM qris_accounts WHERE merchant_id=${merchantId} AND usable=1
        ORDER BY created_at`;
      const rows = allowedQrisIds?.length ? all.filter((r) => allowedQrisIds.includes(r.id)) : all;
      q = rows[0];
      if (q && rows.length > 1) {
        const [m] = await sp`SELECT qris_strategy, last_qris_id FROM merchants WHERE id=${merchantId}`;
        if (m && m.qris_strategy === "round_robin") {
          q = rows[(rows.findIndex((r) => r.id === m.last_qris_id) + 1) % rows.length];
          await sp`UPDATE merchants SET last_qris_id=${q.id} WHERE id=${merchantId}`;
        }
      }
    }
    chosen = q ? q.id : null;
    if (expectedNmid && (!q || (q.nmid || "") !== expectedNmid)) throw new ApiError(400, "nmid_mismatch");
    if (requireDetection && !(await anyDeviceOnline(sp, merchantId))) throw new ApiError(400, "detection_offline");
  };
  const ttl = opts.expiresMinutes == null ? INVOICE_TTL_S : Math.max(60, Math.min(86400, opts.expiresMinutes * 60));
  const amt = Number(amount);
  const now = nowMs();
  for (let attempt = 0; attempt < 100; attempt++) {
    try {
      return await tx.savepoint(async (sp) => {
        if (attempt === 0 && livemode) await pickQris(sp); // mode uji: qris_id NULL
        const pending = new Set<number>(
          (await sp`SELECT payable FROM invoices WHERE merchant_id=${merchantId}
            AND (status='pending' OR (status='expired' AND expires_at>=${now - PAID_LATE_GRACE_S * 1000}))`)
            .map((r) => r.payable as number));
        let unique = 0;
        for (let u = 1; u < 1000; u++) if (u % 100 !== 0 && !pending.has(amt + u)) { unique = u; break; }
        if (!unique) throw new ApiError(400, "unique_code_exhausted");
        const [row] = await sp<InvoiceRow[]>`INSERT INTO invoices (id, merchant_id, qris_id, amount, unique_code, payable,
            description, reference_id, livemode, status, created_at, expires_at)
          VALUES (${randomBytes(16).toString("hex")}, ${merchantId}, ${chosen}, ${amt}, ${unique}, ${amt + unique},
            ${desc}, ${ref}, ${livemode ? 1 : 0}, 'pending', ${now}, ${now + ttl * 1000})
          RETURNING *`;
        return row;
      });
    } catch (e) {
      if ((e as { code?: string } | null)?.code !== "23505") throw e;
    }
  }
  throw new ApiError(400, "unique_code_exhausted");
}

// Port server/services.py:182-200.
export async function expireInvoices(merchantId: string): Promise<void> {
  const ids = await withDb(async (tx) =>
    (await tx`UPDATE invoices SET status='expired' WHERE merchant_id=${merchantId}
      AND status='pending' AND expires_at<${nowMs()} RETURNING id`).map((r) => r.id as string));
  for (const id of ids) {
    await withDb(async (tx) => {
      const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${id}`;
      const inv = await invoiceJson(tx, row);
      await recordEvent(tx, merchantId, "payment.expired", inv.livemode, { invoice: inv }, id);
    });
  }
}

// Port server/services.py:412-430 (event_id selalu NULL di jalur listener).
export async function markInvoicePaid(merchantId: string, invoiceId: string): Promise<boolean> {
  const done = await withDb(async (tx) =>
    (await tx`UPDATE invoices SET status='paid', paid_event_id=NULL, paid_at=${nowMs()}
      WHERE id=${invoiceId} AND merchant_id=${merchantId} AND status IN ('pending','expired') RETURNING id`).length > 0);
  if (!done) return false;
  await withDb(async (tx) => {
    const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId}`;
    const inv = await invoiceJson(tx, row);
    await recordEvent(tx, merchantId, "payment.paid", inv.livemode, { invoice: inv }, invoiceId);
  });
  return true;
}

// Port server/services.py:169-179.
export async function cancelInvoice(merchantId: string, invoiceId: string): Promise<boolean> {
  const done = await withDb(async (tx) =>
    (await tx`UPDATE invoices SET status='cancelled' WHERE id=${invoiceId} AND merchant_id=${merchantId}
      AND status='pending' RETURNING id`).length > 0);
  if (!done) return false;
  await withDb(async (tx) => {
    const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId}`;
    const inv = await invoiceJson(tx, row);
    await recordEvent(tx, merchantId, "payment.cancelled", inv.livemode, { invoice: inv }, invoiceId);
  });
  return true;
}

// Port server/services.py:203-224.
export async function simulateInvoice(
  merchantId: string,
  invoiceId: string,
): Promise<"ok" | "not_found" | "not_test" | "not_pending"> {
  const [row] = await withDb(
    (tx) => tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId} AND merchant_id=${merchantId}`,
  );
  if (!row) return "not_found";
  if (row.livemode === undefined || row.livemode) return "not_test";
  if (row.status !== "pending") return "not_pending";
  const done = await withDb(async (tx) =>
    (await tx`UPDATE invoices SET status='paid', paid_event_id='simulation', paid_at=${nowMs()}
      WHERE id=${invoiceId} AND status='pending' RETURNING id`).length > 0);
  if (!done) return "not_pending";
  await withDb(async (tx) => {
    const [fresh] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId}`;
    const inv = await invoiceJson(tx, fresh);
    await recordEvent(tx, merchantId, "payment.paid", false, { invoice: inv, paid_via: "simulation" }, invoiceId);
  });
  return "ok";
}
