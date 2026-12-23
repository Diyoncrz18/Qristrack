import { randomBytes } from "node:crypto";
import { after } from "next/server";
import { nowMs, withDb, type Tx } from "../db";
import { dispatchEvent } from "./dispatch";
import { isoSeconds } from "./time";

// Port server/services.py:576-620. Python menyimpan json.dumps (spasi setelah pemisah,
// ensure_ascii); di sini JSON.stringify. Hasil parse sama, urutan kunci sama.
export async function recordEvent(
  tx: Tx,
  merchantId: string,
  type: string,
  livemode: boolean,
  data: object,
  invoiceId: string | null = null,
): Promise<string> {
  const eventId = "evt_" + randomBytes(16).toString("hex");
  const now = nowMs();
  const payload = JSON.stringify({
    id: eventId, type, livemode, created_at: isoSeconds(now), data,
  });
  await tx`INSERT INTO api_events (id, merchant_id, type, livemode, data, created_at)
    VALUES (${eventId}, ${merchantId}, ${type}, ${livemode ? 1 : 0}, ${payload}, ${now})`;
  const deliveryIds: string[] = [];
  const endpoints = await tx`SELECT id, url, events FROM webhook_endpoints WHERE merchant_id=${merchantId}`;
  if (endpoints.length) {
    for (const ep of endpoints) {
      const wanted = ((ep.events as string | null) || "*").trim();
      if (wanted !== "*" && !wanted.split(",").map((e) => e.trim()).includes(type)) continue;
      const id = randomBytes(16).toString("hex");
      deliveryIds.push(id);
      await tx`INSERT INTO webhook_deliveries (id, merchant_id, invoice_id, event_type, url, payload,
          endpoint_id, next_retry_at, created_at)
        VALUES (${id}, ${merchantId}, ${invoiceId}, ${type}, ${ep.url},
          ${payload}, ${ep.id}, ${now}, ${now})`;
    }
  } else {
    const [merchant] = await tx`SELECT webhook_url FROM merchants WHERE id=${merchantId}`;
    if (merchant && merchant.webhook_url) {
      const id = randomBytes(16).toString("hex");
      deliveryIds.push(id);
      await tx`INSERT INTO webhook_deliveries (id, merchant_id, invoice_id, event_type, url, payload,
          next_retry_at, created_at)
        VALUES (${id}, ${merchantId}, ${invoiceId}, ${type},
          ${merchant.webhook_url}, ${payload}, ${now}, ${now})`;
    }
  }
  // Transaksi ini masih bisa batal, jadi dispatchEvent memeriksa dulu apakah event-nya tersimpan.
  after(() => dispatchEvent(eventId, merchantId, type, data, deliveryIds));
  return eventId;
}

export type ApiEventRow = { id: string; created_at: number; data: string };

// id tagihan dari amplop event; bukan objek atau bukan string berarti tanpa tagihan (Python: except menjadi None).
function invoiceIdOf(data: string): string | null {
  try {
    const inv = JSON.parse(data)?.data?.invoice;
    return typeof inv?.id === "string" ? inv.id : null;
  } catch {
    return null;
  }
}

// Port server/http_app.py:1284-1336 (fetch_events), satu transaksi per panggilan.
export function fetchApiEvents(
  merchantId: string,
  livemode: boolean,
  types: string[],
  after: ApiEventRow | null,
  afterId: string | null,
  limit: number,
  qrisIds: string[] | null,
): Promise<{ rows: ApiEventRow[]; next: string | null }> {
  return withDb(async (tx) => {
    // Key terbatas per-QRIS: ambil lebih banyak baris karena sebagian tersaring di bawah.
    const fetched = await tx<ApiEventRow[]>`SELECT id, created_at, data FROM api_events
      WHERE merchant_id=${merchantId} AND livemode=${livemode ? 1 : 0}
      ${types.length ? tx`AND type = ANY(${types})` : tx``}
      ${after ? tx`AND (created_at>${after.created_at} OR (created_at=${after.created_at} AND id>${after.id}))` : tx``}
      ORDER BY created_at ASC, id ASC LIMIT ${qrisIds ? Math.min(500, limit * 5) : limit}`;
    if (!qrisIds) return { rows: fetched, next: fetched.length ? fetched[fetched.length - 1].id : afterId };
    // Event tanpa tagihan (device.*, payment.unmatched) disembunyikan untuk key terbatas. Kursor berikut
    // adalah baris terakhir yang diperiksa, agar baris sesudah berhenti di limit tidak terlewati.
    const qrisOf = new Map<string, string | null>();
    const kept: ApiEventRow[] = [];
    let next = afterId;
    for (const r of fetched) {
      next = r.id;
      const invId = invoiceIdOf(r.data);
      if (!invId) continue;
      if (!qrisOf.has(invId)) {
        const [inv] = await tx`SELECT qris_id FROM invoices WHERE id=${invId} AND merchant_id=${merchantId}`;
        qrisOf.set(invId, inv ? inv.qris_id : null);
      }
      const qris = qrisOf.get(invId);
      if (qris && qrisIds.includes(qris)) {
        kept.push(r);
        if (kept.length >= limit) break;
      }
    }
    return { rows: kept, next };
  });
}
