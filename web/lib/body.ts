import { isIntString } from "./device-auth";
import { ApiError } from "./errors";

export const BODY_LIMIT = 65_536;

// Port server/http_app.py:405-414 (_body): hanya POST, sebelum routing.
export async function readBody(req: Request, method: string): Promise<Uint8Array> {
  if (method !== "POST") return new Uint8Array();
  const cl = req.headers.get("Content-Length") || "0";
  if (!isIntString(cl)) throw new ApiError(400, "bad_content_length");
  const length = Number(cl.trim().replaceAll("_", ""));
  if (length < 0) throw new ApiError(400, "bad_content_length");
  if (length > BODY_LIMIT) throw new ApiError(413, "body_too_large");
  return length ? new Uint8Array(await req.arrayBuffer()) : new Uint8Array();
}
