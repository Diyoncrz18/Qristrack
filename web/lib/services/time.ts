// Sama dengan _iso di server/services.py:140-144: detik dipotong, UTC.
export function isoSeconds(ms: number | null): string | null {
  if (!ms) return null;
  return new Date(Math.floor(ms / 1000) * 1000).toISOString().slice(0, 19) + "Z";
}
