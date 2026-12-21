import { nowMs, withDb } from "../../../../lib/db";
import { readBody } from "../../../../lib/body";
import { authDevice } from "../../../../lib/device-auth";
import { ApiError, apiErrorResponse } from "../../../../lib/errors";
import { json, unsupported } from "../../../../lib/http";
import { merchantConfig, refreshDeviceStates } from "../../../../lib/services/devices";

export const dynamic = "force-dynamic";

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
