import { isIP } from "node:net";

// str(ipaddress.ip_address(s)) Python; null bila ValueError. Alamat berzona ditolak (URL melempar).
export function canonicalIp(s: string): string | null {
  const family = isIP(s);
  if (family === 4) return s;
  if (family !== 6) return null;
  try {
    return new URL(`http://[${s}]`).hostname.slice(1, -1);
  } catch {
    return null;
  }
}

// Keputusan 3: X-Forwarded-For hanya dipercaya di Vercel (header ditimpa) atau bila TRUST_PROXY=1;
// selain itu semua klien berbagi bucket "unknown".
export function clientIp(headers: Headers, env: Record<string, string | undefined> = process.env): string {
  if (env.VERCEL !== "1" && env.TRUST_PROXY !== "1") return "unknown";
  const first = (headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  return canonicalIp(first) ?? "unknown";
}
