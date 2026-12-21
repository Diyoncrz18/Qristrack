import { isIP } from "node:net";

// shortcut: state di memori per instance, pindah ke tabel Postgres di fase 3.
export const rateHits = new Map<string, number[]>();
let lastSweep = 0;

// Port server/http_app.py:82-104, 724-732: buang kunci basi paling sering sekali per 60 detik.
function sweep(now: number): void {
  if (now - lastSweep < 60_000) return;
  lastSweep = now;
  for (const [key, hits] of rateHits) {
    if (hits.length === 0 || now - Math.max(...hits) >= 300_000) rateHits.delete(key);
  }
}

// Mencatat hit, true bila hit dalam jendela melebihi limit.
export function hitRateLimit(key: string, limit: number, windowS: number, now = Date.now()): boolean {
  sweep(now);
  const hits = (rateHits.get(key) ?? []).filter((t) => now - t < windowS * 1000);
  hits.push(now);
  rateHits.set(key, hits);
  return hits.length > limit;
}

// Keputusan 3: entri pertama X-Forwarded-For bila IP sah, selain itu "unknown".
export function clientIp(headers: Headers): string {
  const first = (headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  return isIP(first) ? first : "unknown";
}
