import { randomBytes } from "node:crypto";
import { nowMs, type Tx } from "../db";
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
  const endpoints = await tx`SELECT id, url, events FROM webhook_endpoints WHERE merchant_id=${merchantId}`;
  if (endpoints.length) {
    for (const ep of endpoints) {
      const wanted = ((ep.events as string | null) || "*").trim();
      if (wanted !== "*" && !wanted.split(",").map((e) => e.trim()).includes(type)) continue;
      await tx`INSERT INTO webhook_deliveries (id, merchant_id, invoice_id, event_type, url, payload,
          endpoint_id, next_retry_at, created_at)
        VALUES (${randomBytes(16).toString("hex")}, ${merchantId}, ${invoiceId}, ${type}, ${ep.url},
          ${payload}, ${ep.id}, ${now}, ${now})`;
    }
  } else {
    const [merchant] = await tx`SELECT webhook_url FROM merchants WHERE id=${merchantId}`;
    if (merchant && merchant.webhook_url) {
      await tx`INSERT INTO webhook_deliveries (id, merchant_id, invoice_id, event_type, url, payload,
          next_retry_at, created_at)
        VALUES (${randomBytes(16).toString("hex")}, ${merchantId}, ${invoiceId}, ${type},
          ${merchant.webhook_url}, ${payload}, ${now}, ${now})`;
    }
  }
  // shortcut: notifikasi dan percobaan pertama webhook belum dikirim; menyusul di fase 4 bersama pelindung SSRF
  return eventId;
}
