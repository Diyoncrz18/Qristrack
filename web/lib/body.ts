import { ApiError } from "./errors";
import { pyInt, pyTruthy, type PyJson } from "./py";

export const BODY_LIMIT = 65_536;

// Port server/http_app.py:405-414 (_body): hanya POST, sebelum routing.
export async function readBody(req: Request, method: string): Promise<Uint8Array> {
  if (method !== "POST") return new Uint8Array();
  const cl = req.headers.get("Content-Length") || "0";
  const parsed = pyInt(cl);
  if (parsed === null) throw new ApiError(400, "bad_content_length");
  const length = Number(parsed);
  if (length < 0) throw new ApiError(400, "bad_content_length");
  if (length > BODY_LIMIT) throw new ApiError(413, "body_too_large");
  return length ? new Uint8Array(await req.arrayBuffer()) : new Uint8Array();
}

// Port server/http_app.py:420-429 (_json_body). BOM dipertahankan agar gagal parse seperti Python.
// shortcut: NaN/Infinity (diterima json.loads Python) ditolak JSON.parse, tingkatkan bila klien mengirimnya.
export function jsonBody(raw: Uint8Array): { [k: string]: PyJson } {
  let parsed: unknown;
  try {
    const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(raw) || "{}";
    parsed = JSON.parse(text, (_k, v, ctx: { source?: string }) =>
      typeof v === "number" && ctx.source !== undefined && /^-?\d+$/.test(ctx.source) ? BigInt(ctx.source) : v,
    );
  } catch {
    throw new ApiError(400, "invalid_json");
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) throw new ApiError(400, "invalid_json");
  return parsed as { [k: string]: PyJson };
}

// Port int(x or 0) di server/http_app.py:820-829, 857-864, dan 904-912; dipakai listener dan API v1.
export function amountArg(v: PyJson | undefined): bigint {
  const x = v ?? null;
  if (typeof x === "boolean" || (typeof x === "number" && !Number.isInteger(x))) throw new ApiError(400, "amount_invalid");
  if (!pyTruthy(x)) return 0n;
  if (typeof x === "bigint") return x;
  if (typeof x === "number") return BigInt(x);
  const n = typeof x === "string" ? pyInt(x) : null;
  if (n === null) throw new ApiError(400, "amount_invalid");
  return n;
}
