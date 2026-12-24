// Sapuan retensi, port _RULES, _env_days, dan sweep_retention (server/maintenance.py).
// contact_messages sengaja tidak ada: pesan pengunjung tidak dihapus otomatis.
import { nowMs, withDb } from "../db";
import { pyInt, pyStrip } from "../py";

const BATCH = 1000;
const MAX_BATCHES = 10; // paling banyak 10.000 baris per tabel per sapuan

// tabel, kolom waktu, env, bawaan hari
const RULES: [string, string, string, number][] = [
  ["seen_signatures", "seen_at", "RETENTION_SEEN_SIGNATURES_DAYS", 30],
  ["idempotency_keys", "created_at", "RETENTION_IDEMPOTENCY_KEYS_DAYS", 7],
  ["webhook_deliveries", "created_at", "RETENTION_WEBHOOK_DELIVERIES_DAYS", 90],
  ["events", "received_at", "RETENTION_EVENTS_DAYS", 180],
  ["api_events", "created_at", "RETENTION_API_EVENTS_DAYS", 180],
];

// Hari retensi dari env; null = matikan untuk tabel itu.
export function retentionDays(
  name: string,
  fallback: number,
  env: Record<string, string | undefined> = process.env,
): number | null {
  const days = pyInt(pyStrip(env[name] ?? ""));
  if (days === null) return fallback;
  return days > 0n ? Number(days) : null;
}

export async function sweepRetention(now = nowMs()): Promise<Record<string, number>> {
  const hasil: Record<string, number> = {};
  for (const [table, time, env, fallback] of RULES) {
    const days = retentionDays(env, fallback);
    if (days === null) continue;
    hasil[table] = 0;
    for (let i = 0; i < MAX_BATCHES; i++) {
      // Dikunci dulu agar syaratnya diperiksa pada isi terbaru: baris yang baru ditekan "Kirim ulang" (kembali pending) tidak ikut terhapus.
      const { count } = await withDb((tx) => tx`DELETE FROM ${tx(table)} WHERE ctid = ANY(ARRAY(
          SELECT ctid FROM ${tx(table)} WHERE ${tx(time)}<${now - days * 86_400_000}
            ${table === "webhook_deliveries" ? tx`AND status IN ('delivered','failed')` : tx``}
          LIMIT ${BATCH} FOR UPDATE SKIP LOCKED))`);
      hasil[table] += count;
      if (count < BATCH) break;
    }
  }
  return hasil;
}
