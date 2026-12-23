// Pengiriman webhook dan notifikasi, port _claim, _secrets_for, dan _tick (server/webhooks.py).
import { setTimeout as sleep } from "node:timers/promises";
import { nowMs, withDb } from "../db";
import { notificationPosts, notificationText, type Channels } from "../notify";
import { postOut } from "../outbound";
import { outcome, webhookHeaders } from "../webhook";

export const LEASE_MS = 120_000; // sama dengan CLAIM_MS di server/webhooks.py
export const BATCH = 20;

type Due = {
  id: string;
  url: string;
  payload: string;
  attempts: number;
  next_retry_at: number; // sewa milik pengirim ini
  secret: string | null; // null: endpoint tidak ada, pakai secret merchant
  secret_prev: string | null;
  secret_prev_expires: number | null;
  webhook_secret: string | null;
};

// URL dibuang dari pesan agar tidak membocorkan kata sandi atau token.
export function logError(label: string, e: unknown): void {
  const { name, message, code } = e as NodeJS.ErrnoException;
  // code lebih dulu: nama kelas PostgresError diperkecil saat build, dan galat sambungan bisa tanpa pesan.
  const pesan = `${code ?? name}: ${message}`.replace(/\w+:\/\/\S+/g, "<url>");
  console.error(`PERINGATAN: ${label} galat ${pesan.slice(0, 200)}`);
}

function secretsFor(r: Due): string[] {
  if (r.secret === null) return [r.webhook_secret ?? ""];
  return r.secret_prev && (r.secret_prev_expires ?? 0) > nowMs() ? [r.secret, r.secret_prev] : [r.secret];
}

async function deliver(r: Due): Promise<void> {
  const ts = String(Math.floor(nowMs() / 1000));
  const hasil = await postOut(r.url, r.payload, webhookHeaders(r.id, r.payload, secretsFor(r), ts), 15_000);
  const o = outcome(r.attempts, hasil, nowMs());
  // Sewa yang sudah berubah berarti baris ini bukan milik kita lagi, misalnya "Kirim ulang" ditekan.
  await withDb((tx) => tx`UPDATE webhook_deliveries SET status=${o.status}, status_code=${o.statusCode},
      attempts=${o.attempts}, error=${o.error}, next_retry_at=COALESCE(${o.nextRetryAt}, next_retry_at),
      delivered_at=COALESCE(${o.deliveredAt}, delivered_at)
    WHERE id=${r.id} AND status='pending' AND next_retry_at=${r.next_retry_at}`);
}

export async function deliverDue(ids?: string[]): Promise<number> {
  const rows = await withDb((tx) => {
    const now = nowMs(); // dibaca setelah koneksi didapat, agar sewa tidak terpotong antrean pool
    // MATERIALIZED: tanpa itu Postgres boleh menjalankan subkueri berulang dan melampaui LIMIT.
    return tx<Due[]>`WITH due AS MATERIALIZED (
        SELECT id, endpoint_id, merchant_id FROM webhook_deliveries
        WHERE status='pending' AND next_retry_at<=${now} ${ids ? tx`AND id = ANY(${ids})` : tx``}
        ORDER BY next_retry_at LIMIT ${BATCH} FOR UPDATE SKIP LOCKED)
      UPDATE webhook_deliveries w SET next_retry_at=${now + LEASE_MS}
      FROM due LEFT JOIN webhook_endpoints e ON e.id=due.endpoint_id LEFT JOIN merchants m ON m.id=due.merchant_id
      WHERE w.id=due.id
      RETURNING w.id, w.url, w.payload, w.attempts, w.next_retry_at,
        e.secret, e.secret_prev, e.secret_prev_expires, m.webhook_secret`;
  });
  await Promise.all(rows.map((r) => deliver(r).catch((e) => logError("kiriman webhook", e))));
  return rows.length;
}

export async function dispatchEvent(
  eventId: string,
  merchantId: string,
  type: string,
  data: object,
  deliveryIds: string[],
): Promise<void> {
  try {
    let kanal: Channels | undefined;
    // Diulang: Next.js menjalankan after() begitu klien putus, mungkin sebelum COMMIT.
    for (let cek = 0; !kanal && cek < 10; cek++) {
      if (cek) await sleep(500);
      [kanal] = await withDb((tx) => tx<Channels[]>`SELECT m.telegram_bot_token, m.telegram_chat_id,
          m.discord_webhook_url, m.slack_webhook_url
        FROM api_events e LEFT JOIN merchants m ON m.id=e.merchant_id
        WHERE e.id=${eventId} AND e.merchant_id=${merchantId}`);
    }
    if (!kanal) return; // transaksi event batal setelah after() dijadwalkan
    const teks = notificationText(type, data);
    const posts = teks ? notificationPosts(kanal, teks) : [];
    // Discord mewajibkan User-Agent yang sah; bawaan urllib ditolak 403.
    const headers = { "content-type": "application/json", "user-agent": "QRISTrack-Webhooks/1" };
    // allSettled: klaim yang gagal tidak boleh mengakhiri after() selagi notifikasi masih dikirim.
    const [webhook] = await Promise.allSettled([
      deliveryIds.length ? deliverDue(deliveryIds) : 0,
      ...posts.map((p) => postOut(p.url, p.body, headers, 10_000)),
    ]);
    if (webhook.status === "rejected") throw webhook.reason;
  } catch (e) {
    logError("pengiriman event", e);
  }
}
