import { randomUUID } from "node:crypto";
import { extractAmount } from "../amount-parser";
import { nowMs, withDb, type Tx } from "../db";
import type { DeviceRow } from "../device-auth";
import { cpSlice, pyStr, pyTruthy, type PyJson } from "../py";
import { merchantPackages } from "./devices";
import { recordEvent } from "./events";
import { invoiceJson, PAID_LATE_GRACE_S, type InvoiceRow } from "./invoices";

type EventResult = { id: string; outcome: string; amount: number | null };

const uuidHex = (): string => randomUUID().replaceAll("-", "");

// Port _str_or_none: null tetap NULL, selain itu str(), bersihkan surrogate, potong per code point.
const strOrNull = (v: PyJson | undefined, limit: number): string | null =>
  v === undefined || v === null ? null : cpSlice(pyStr(v).toWellFormed(), limit);

const stored = async (tx: Tx, eventId: string): Promise<{ outcome: string; amount: number | null } | undefined> =>
  (await tx<{ outcome: string; amount: number | null }[]>`SELECT outcome, amount FROM events WHERE id=${eventId}`)[0];

// Port server/services.py:549-573.
async function matchInvoice(tx: Tx, merchantId: string, amount: number, eventId: string): Promise<[string, string | null]> {
  const now = nowMs();
  const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE merchant_id=${merchantId} AND payable=${amount}
    AND livemode=1 AND (status='pending' OR (status='expired' AND expires_at>=${now - PAID_LATE_GRACE_S * 1000}))
    ORDER BY (status='expired'), created_at LIMIT 1`;
  if (!row) return ["unmatched", null];
  const late = row.expires_at < now;
  if (late && row.expires_at + PAID_LATE_GRACE_S * 1000 < now) return ["unmatched", null];
  // Penjaga status: dua notifikasi bersamaan tidak boleh sama-sama melunasi tagihan yang sama.
  const upd = await tx`UPDATE invoices SET status='paid', paid_event_id=${eventId}, paid_at=${now}
    WHERE id=${row.id} AND status IN ('pending','expired')`;
  if (upd.count !== 1) return ["unmatched", null];
  return [late ? "paid_late" : "paid", row.id];
}

// Port server/services.py:465-545. Satu withDb sampai INSERT (commit Python), lalu recordEvent terpisah.
export async function processEvent(device: DeviceRow, ev: { [k: string]: PyJson }): Promise<EventResult> {
  const merchantId = device.merchant_id;
  const clientId = pyStr(pyTruthy(ev.id ?? null) ? ev.id : uuidHex());
  const eventId = /^[A-Za-z0-9._-]{1,128}$/.test(clientId) ? `${merchantId}:${clientId}` : `${merchantId}:${uuidHex()}`;
  const fromStored = (r: { outcome: string; amount: number | null }): EventResult =>
    ({ id: clientId, outcome: r.outcome, amount: r.amount });

  type Done = { result: EventResult; invoiceId: string | null; pkg: string; fresh: boolean };
  let done: Done;
  try {
    done = await withDb(async (tx): Promise<Done> => {
      // Serialkan pencocokan per merchant; kunci lepas saat transaksi selesai.
      await tx`SELECT pg_advisory_xact_lock(hashtextextended(${merchantId}, 0))`;
      const existing = await stored(tx, eventId);
      if (existing) return { result: fromStored(existing), invoiceId: null, pkg: "", fresh: false };
      const pkg = pyStr(pyTruthy(ev.pkg ?? null) ? ev.pkg! : "").toWellFormed();
      const combined = ["title", "text", "bigText", "subText", "lines"]
        .map((k) => pyStr(pyTruthy(ev[k] ?? null) ? ev[k] : "")).join(" ");
      const [tpl] = await tx<{ pattern: string }[]>`SELECT pattern FROM parser_templates
        WHERE merchant_id=${merchantId} AND pkg=${pkg}`;
      const amount = extractAmount(combined, pkg, tpl ? [tpl.pattern] : []);
      let outcome = "ignored";
      let invoiceId: string | null = null;
      if ((await merchantPackages(tx, merchantId)).includes(pkg)) {
        if (amount === null) outcome = "invalid";
        else [outcome, invoiceId] = await matchInvoice(tx, merchantId, amount, eventId);
      }
      const p = ev.postedAt;
      // postedAt di luar rentang wajar atau bukan int disimpan NULL; event tetap diproses.
      const postedAt = typeof p === "bigint" && p >= 0n && p <= BigInt(nowMs() + 7 * 24 * 3600 * 1000) ? Number(p) : null;
      const now = nowMs();
      await tx`INSERT INTO events (id, device_id, merchant_id, pkg, title, text, big_text, sub_text, lines,
          group_summary, posted_at, received_at, amount, outcome, invoice_id)
        VALUES (${eventId}, ${device.id}, ${merchantId}, ${cpSlice(pkg, 128)}, ${strOrNull(ev.title, 2000)},
          ${strOrNull(ev.text, 2000)}, ${strOrNull(ev.bigText, 2000)}, ${strOrNull(ev.subText, 2000)},
          ${strOrNull(ev.lines, 2000)}, ${pyTruthy(ev.groupSummary ?? null) ? 1 : 0}, ${postedAt}, ${now},
          ${amount}, ${outcome}, ${invoiceId})`;
      return { result: { id: clientId, outcome, amount }, invoiceId, pkg, fresh: true };
    });
  } catch (e) {
    if ((e as { code?: string } | null)?.code !== "23505") throw e;
    // Pengiriman ganda: transaksi batal, baca hasil yang sudah tersimpan.
    const existing = await withDb((tx) => stored(tx, eventId));
    if (!existing) throw e;
    return fromStored(existing);
  }
  if (!done.fresh) return done.result;
  const { result, invoiceId, pkg } = done;
  if (invoiceId && (result.outcome === "paid" || result.outcome === "paid_late")) {
    await withDb(async (tx) => {
      const [inv] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${invoiceId}`;
      await recordEvent(tx, merchantId, "payment.paid", true, { invoice: await invoiceJson(tx, inv) }, invoiceId);
    });
  } else if (result.outcome === "unmatched") {
    await withDb((tx) => recordEvent(tx, merchantId, "payment.unmatched", true,
      { amount: result.amount, pkg, event_id: eventId }));
  }
  return result;
}
