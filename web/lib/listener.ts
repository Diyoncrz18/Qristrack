import { randomBytes } from "node:crypto";
import { nowMs, withDb } from "./db";
import { jsonBody, readBody } from "./body";
import { authDevice } from "./device-auth";
import { ApiError, apiErrorResponse } from "./errors";
import { json } from "./http";
import { cpSlice } from "./py";
import { clientIp, hitRateLimit } from "./rate-limit";
import { merchantConfig, refreshDeviceStates } from "./services/devices";

// Metadata HP dipotong per code point; surrogate tunggal diganti U+FFFD (services._clean_text).
const clean = (s: string, n: number): string => cpSlice(s.toWellFormed(), n);

// Port server/http_app.py:723-789. Setiap c.commit() Python = satu withDb.
async function pair(req: Request, raw: Uint8Array): Promise<Response> {
  if (hitRateLimit(`pair:${clientIp(req.headers)}`, 20, 300)) {
    throw new ApiError(429, "rate_limited", "Terlalu banyak percobaan pairing.");
  }
  const data = jsonBody(raw);
  const code = data.code ?? "";
  if (typeof code !== "string" || !code.isWellFormed()) throw new ApiError(400, "pair_code_invalid");
  const name = typeof data.name === "string" && data.name ? clean(data.name, 100) : "Perangkat";
  const deviceHash = typeof data.deviceHash === "string" ? clean(data.deviceHash, 128) : null;
  const appVersion = typeof data.appVersion === "string" ? clean(data.appVersion, 32) : null;
  const deviceId = randomBytes(16).toString("hex");
  const secret = randomBytes(32);
  const merchantId = await withDb(async (tx) => {
    const [row] = await tx<{ code: string; merchant_id: string; used_by: string | null; expires_at: number }[]>`
      SELECT * FROM pair_codes WHERE code = ${code}`;
    if (!row || row.used_by || row.expires_at < nowMs()) throw new ApiError(400, "pair_code_invalid");
    // Klaim atomik: dua pairing bersamaan dengan kode sama tidak boleh sama-sama membuat perangkat.
    const claim = await tx`UPDATE pair_codes SET used_by = ${deviceId}
      WHERE code = ${row.code} AND used_by IS NULL AND expires_at >= ${nowMs()}`;
    if (claim.count !== 1) throw new ApiError(400, "pair_code_invalid");
    const now = nowMs();
    await tx`INSERT INTO devices (id, merchant_id, name, secret, device_hash, app_version, paired_at, last_seen_at)
      VALUES (${deviceId}, ${row.merchant_id}, ${name}, ${secret}, ${deviceHash}, ${appVersion}, ${now}, ${now})`;
    return row.merchant_id;
  });
  await withDb((tx) => refreshDeviceStates(tx, merchantId));
  const config = await withDb((tx) => merchantConfig(tx, merchantId));
  return json(200, { deviceId, deviceSecret: secret.toString("base64url"), config });
}

// Port server/http_app.py:757-783. Empat withDb, tidak pernah dua kunci baris HP
// tanpa urutan id: auth (commit seen_signatures), last_seen_at, refresh status, cabang rute.
export async function handleListener(req: Request, method: "GET" | "POST"): Promise<Response> {
  try {
    const raw = await readBody(req, method);
    const path = new URL(req.url).pathname;
    if (path === "/v1/listener/pair" && method === "POST") return await pair(req, raw);
    const device = await withDb((tx) => authDevice(tx, req.headers, method, path, raw));
    await withDb((tx) => tx`UPDATE devices SET last_seen_at = ${nowMs()} WHERE id = ${device.id}`);
    await withDb((tx) => refreshDeviceStates(tx, device.merchant_id));
    if (path === "/v1/listener/heartbeat" && method === "POST") {
      // Sama dengan raw.decode("utf-8", "replace")[:2000]: hitung code point.
      const text = Array.from(new TextDecoder("utf-8", { ignoreBOM: true }).decode(raw)).slice(0, 2000).join("");
      return await withDb(async (tx) => {
        await tx`UPDATE devices SET last_heartbeat = ${text} WHERE id = ${device.id}`;
        return json(200, { config: await merchantConfig(tx, device.merchant_id), sleeping: false });
      });
    }
    throw new ApiError(404, "not_found");
  } catch (e) {
    return apiErrorResponse(e);
  }
}
