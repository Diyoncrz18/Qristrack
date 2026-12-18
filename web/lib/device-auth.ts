import { createHmac, timingSafeEqual } from "node:crypto";
import { ApiError } from "./errors";
import { nowMs, type Tx } from "./db";

const TIMESTAMP_WINDOW = 300; // detik

export type DeviceRow = {
  id: string;
  merchant_id: string;
  name: string | null;
  secret: Uint8Array;
  device_hash: string | null;
  app_version: string | null;
  paired_at: number;
  last_seen_at: number | null;
  last_heartbeat: string | null;
  revoked: number | null;
  online_state: number | null;
};

export function expectedSignature(secret: Uint8Array, ts: string, method: string, path: string, body: string): string {
  return createHmac("sha256", secret).update(`${ts}\n${method}\n${path}\n${body}`, "utf8").digest("hex");
}

// Meniru int(str) Python: spasi tepi dibuang, tanda opsional, digit dengan garis bawah antar-digit.
export const isIntString = (s: string): boolean => /^[+-]?\d+(_\d+)*$/.test(s.trim());

// Port server/security.py:131-166 (auth_device), urutan dan galat sama.
export async function authDevice(
  tx: Tx,
  headers: Headers,
  method: string,
  path: string,
  rawBody: Uint8Array,
): Promise<DeviceRow> {
  const deviceId = headers.get("X-KQ-Device") ?? "";
  const ts = headers.get("X-KQ-Timestamp") ?? "";
  const sig = headers.get("X-KQ-Signature") ?? "";
  const rows = await tx<DeviceRow[]>`SELECT * FROM devices WHERE id = ${deviceId}`;
  const device = rows[0];
  if (!device) throw new ApiError(401, "device_unknown");
  if (device.revoked) throw new ApiError(403, "device_revoked");
  if (!isIntString(ts)) throw new ApiError(401, "signature_invalid");
  const tsNum = Number(ts.trim().replaceAll("_", ""));
  if (Math.abs(Math.floor(nowMs() / 1000) - tsNum) > TIMESTAMP_WINDOW) {
    throw new ApiError(401, "signature_invalid", "timestamp di luar jendela 300 detik");
  }
  let bodyText: string;
  try {
    bodyText = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(rawBody);
  } catch {
    throw new ApiError(401, "signature_invalid");
  }
  const expected = Buffer.from(expectedSignature(device.secret, ts, method, path, bodyText));
  const got = Buffer.from(sig, "utf8");
  if (expected.length !== got.length || !timingSafeEqual(expected, got)) {
    throw new ApiError(401, "signature_invalid");
  }
  try {
    await tx`INSERT INTO seen_signatures (device_id, signature, seen_at) VALUES (${deviceId}, ${sig}, ${nowMs()})`;
  } catch (e) {
    if ((e as { code?: string }).code === "23505") throw new ApiError(401, "signature_invalid", "replay terdeteksi");
    throw e;
  }
  return device;
}
