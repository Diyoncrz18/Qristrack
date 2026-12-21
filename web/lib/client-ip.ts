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
