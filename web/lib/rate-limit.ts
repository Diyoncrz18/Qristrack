import { nowMs, withDb } from "./db";

let lastSweep = 0;

// Port server/http_app.py:82-104: sapu baris lama paling sering sekali per 60 detik per instans.
export function sweepDue(now: number): boolean {
  if (now - lastSweep < 60_000) return false;
  lastSweep = now;
  return true;
}

// Catat hit (juga yang ditolak) lalu hitung hit dalam jendela sampai `cap`, dalam satu transaksi sendiri.
// Pemanggil mengisi cap = batas + 1 supaya biaya hitung tidak tumbuh saat banjir.
// shortcut: tanpa kunci, request persis bersamaan di batas kuota bisa sama-sama lolos (Python juga), tambah advisory lock bila kuota harus ketat.
// shortcut: sapuan membuang hit berumur 300 detik ke atas, naikkan bila ada jendela yang lebih panjang.
export async function hitRate(key: string, windowS: number, cap: number, now = nowMs()): Promise<{ count: number; oldest: number }> {
  return withDb(async (tx) => {
    if (sweepDue(now)) await tx`DELETE FROM rate_hits WHERE hit_at <= ${now - 300_000}`;
    await tx`INSERT INTO rate_hits (key, hit_at) VALUES (${key}, ${now})`;
    const since = now - windowS * 1000;
    const [row] = await tx<{ count: number; oldest: number }[]>`
      SELECT
        (SELECT count(*) FROM (SELECT 1 FROM rate_hits WHERE key = ${key} AND hit_at > ${since} LIMIT ${cap}) s) AS count,
        (SELECT min(hit_at) FROM rate_hits WHERE key = ${key} AND hit_at > ${since}) AS oldest`;
    return { count: row.count, oldest: row.oldest };
  });
}
