// Tugas terjadwal, pengganti webhooks.run_forever (server/webhooks.py): coba ulang webhook, HP offline, retensi.
import { createHash, timingSafeEqual } from "node:crypto";
import { ApiError, apiErrorResponse } from "./errors";
import { json } from "./http";
import { refreshAllDeviceStates } from "./services/devices";
import { BATCH, deliverDue, logError } from "./services/dispatch";
import { sweepRetention } from "./services/retention";

const sha256 = (s: string): Buffer => createHash("sha256").update(s).digest();

// CRON_SECRET yang lupa diisi menutup route, bukan membukanya untuk "Bearer undefined".
function authorized(req: Request): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false;
  return timingSafeEqual(sha256(req.headers.get("authorization") ?? ""), sha256(`Bearer ${secret}`));
}

async function deliverAll(): Promise<number> {
  // 25 + 15 detik kelompok terakhir + 15 detik after() untuk notifikasi HP offline: masih di bawah maxDuration 60.
  const batas = Date.now() + 25_000;
  let total = 0;
  let n: number;
  do {
    n = await deliverDue();
    total += n;
  } while (n === BATCH && Date.now() < batas);
  return total;
}

export async function handleCron(req: Request): Promise<Response> {
  if (!authorized(req)) return apiErrorResponse(new ApiError(401, "unauthorized", "Token cron tidak valid."));
  const sapu = new Date().getUTCMinutes() === 0 || new URL(req.url).searchParams.get("retensi") === "1";
  const hasil = await Promise.allSettled([deliverAll(), refreshAllDeviceStates(), sapu ? sweepRetention() : null]);
  const gagal = ["webhook", "hp_offline", "retensi"].filter((nama, i) => {
    const h = hasil[i];
    if (h.status === "rejected") logError(`cron ${nama}`, h.reason);
    return h.status === "rejected";
  });
  // 500 agar kegagalan terlihat di log Vercel.
  if (gagal.length) return json(500, { code: "cron_failed", message: gagal.join(", ") });
  const [webhook, , retensi] = hasil.map((h) => (h as PromiseFulfilledResult<unknown>).value);
  return json(200, { ok: true, webhook, retensi });
}
