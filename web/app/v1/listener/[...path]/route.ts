import { nowMs, withDb } from "../../../../lib/db";
import { authDevice, isIntString } from "../../../../lib/device-auth";
import { ApiError, apiErrorResponse } from "../../../../lib/errors";
import { json, unsupported } from "../../../../lib/http";
import { merchantConfig, refreshDeviceStates } from "../../../../lib/services/devices";

export const dynamic = "force-dynamic";

const BODY_LIMIT = 65_536;

// Port server/http_app.py:383-391 (_body): hanya POST, sebelum routing.
async function readBody(req: Request, method: string): Promise<Uint8Array> {
  if (method !== "POST") return new Uint8Array();
  const cl = req.headers.get("Content-Length") || "0";
  if (!isIntString(cl)) throw new ApiError(400, "bad_content_length");
  const length = Number(cl.trim().replaceAll("_", ""));
  if (length < 0) throw new ApiError(400, "bad_content_length");
  if (length > BODY_LIMIT) throw new ApiError(413, "body_too_large");
  return length ? new Uint8Array(await req.arrayBuffer()) : new Uint8Array();
}

// Port server/http_app.py:757-783. Empat withDb, tidak pernah dua kunci baris HP
// tanpa urutan id: auth (commit seen_signatures), last_seen_at, refresh status, cabang rute.
async function handleListener(req: Request, method: "GET" | "POST"): Promise<Response> {
  try {
    const raw = await readBody(req, method);
    const path = new URL(req.url).pathname;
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

export const GET = (req: Request) => handleListener(req, "GET");
export const HEAD = GET;
export const POST = (req: Request) => handleListener(req, "POST");
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
