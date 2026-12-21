import { randomBytes } from "node:crypto";
import { nowMs, withDb, type Tx } from "../db";
import { ApiError } from "../errors";
import { cpLen, type PyJson } from "../py";
import { buildStaticSample, makeDynamic } from "../qris";
import { recordEvent } from "./events";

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

type Qris = { id: string };

// Port server/services.py:298-409 untuk jalur listener (livemode, referensi kosong).
// Satu withDb per c.commit(); 23505 membatalkan transaksi (termasuk update round robin
// percobaan pertama, sama dengan c.rollback() Python) lalu mencoba lagi.
export async function createInvoice(
  merchantId: string,
  amount: bigint,
  description: PyJson | undefined,
  qrisId: PyJson | undefined,
): Promise<InvoiceJson> {
  if (amount <= 0n || amount > BigInt(MAX_AMOUNT)) throw new ApiError(400, "amount_invalid");
  const desc = description ?? "";
  if (typeof desc !== "string" || cpLen(desc) > 255 || !desc.isWellFormed()) throw new ApiError(400, "description_invalid");
  const qid = qrisId ?? null;
  if (qid !== null && (typeof qid !== "string" || !qid.isWellFormed())) throw new ApiError(400, "qris_not_found");
  const amt = Number(amount);
  const now = nowMs();
  let chosen: string | null = null;
  const insert = async (tx: Tx): Promise<string | null> => {
    const pending = new Set<number>(
      (await tx`SELECT payable FROM invoices WHERE merchant_id=${merchantId}
        AND (status='pending' OR (status='expired' AND expires_at>=${now - PAID_LATE_GRACE_S * 1000}))`)
        .map((r) => r.payable as number));
    let unique = 0;
    for (let u = 1; u < 1000; u++) if (u % 100 !== 0 && !pending.has(amt + u)) { unique = u; break; }
    if (!unique) throw new ApiError(400, "unique_code_exhausted");
    const id = randomBytes(16).toString("hex");
    await tx`INSERT INTO invoices (id, merchant_id, qris_id, amount, unique_code, payable, description,
        reference_id, livemode, status, created_at, expires_at)
      VALUES (${id}, ${merchantId}, ${chosen}, ${amt}, ${unique}, ${amt + unique}, ${desc}, '', 1,
        'pending', ${now}, ${now + INVOICE_TTL_S * 1000})`;
    return id;
  };
  let invoiceId: string | null = null;
  for (let attempt = 0; attempt < 100 && invoiceId === null; attempt++) {
    try {
      invoiceId = await withDb(async (tx) => {
        if (attempt === 0) {
          if (qid) {
            const [q] = await tx<Qris[]>`SELECT id FROM qris_accounts WHERE id=${qid} AND merchant_id=${merchantId} AND usable=1`;
            if (!q) throw new ApiError(400, "qris_not_found");
            chosen = qid;
          } else {
            const rows = await tx<Qris[]>`SELECT id FROM qris_accounts WHERE merchant_id=${merchantId} AND usable=1
              ORDER BY created_at`;
            let q = rows[0];
            if (q && rows.length > 1) {
              const [m] = await tx`SELECT qris_strategy, last_qris_id FROM merchants WHERE id=${merchantId}`;
              if (m && m.qris_strategy === "round_robin") {
                const idx = rows.findIndex((r) => r.id === m.last_qris_id);
                q = rows[(idx + 1) % rows.length];
                await tx`UPDATE merchants SET last_qris_id=${q.id} WHERE id=${merchantId}`;
              }
            }
            chosen = q ? q.id : null;
          }
        }
        return insert(tx);
      });
    } catch (e) {
      if ((e as { code?: string } | null)?.code !== "23505") throw e;
    }
  }
  if (invoiceId === null) throw new ApiError(400, "unique_code_exhausted");
  return withDb(async (tx) => {
    const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId}`;
    return invoiceJson(tx, row);
  });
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
