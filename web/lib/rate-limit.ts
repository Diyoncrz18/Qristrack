import { isIP } from "node:net";

// shortcut: state di memori per instance, pindah ke tabel Postgres di fase 3.
export const rateHits = new Map<string, number[]>();
let lastSweep = 0;

// Port server/http_app.py:82-104, 724-732: buang kunci basi paling sering sekali per 60 detik.
function sweep(now: number): void {
  if (now - lastSweep < 60_000) return;
  lastSweep = now;
  for (const [key, hits] of rateHits) {
    if (hits.length === 0 || now - hits[hits.length - 1] >= 300_000) rateHits.delete(key);
  }
}

// Mencatat hit, true bila hit dalam jendela melebihi limit.
export function hitRateLimit(key: string, limit: number, windowS: number, now = Date.now()): boolean {
  sweep(now);
  const hits = (rateHits.get(key) ?? []).filter((t) => now - t < windowS * 1000);
  hits.push(now);
  // Cukup limit + 1 hit terbaru untuk keputusan; tanpa ini daftar tumbuh tanpa batas dalam jendela.
  if (hits.length > limit + 1) hits.splice(0, hits.length - limit - 1);
  rateHits.set(key, hits);
  return hits.length > limit;
}

// Keputusan 3: entri pertama X-Forwarded-For bila IP sah, selain itu "unknown".
// shortcut: XFF dipercaya apa adanya; aman di Vercel (header ditimpa), bisa dipalsukan di build standalone
// tanpa proxy, dan ejaan IPv6 tidak dinormalkan (Python memakai str(ip_address(...))); fase 3 menambah aturan proxy tepercaya dan batas gagal pairing yang tak bergantung IP.
export function clientIp(headers: Headers): string {
  const first = (headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  return isIP(first) ? first : "unknown";
}
