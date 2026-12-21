import { randomUUID } from "node:crypto";
import { authV2, type KeyInfo, type MerchantRow } from "./api-keys";
import { readBody } from "./body";
import { nowMs, withDb } from "./db";
import { apiErrorResponse } from "./errors";
import { json } from "./http";
import openapi from "./openapi.json";
import { hitRate } from "./rate-limit";
import { DEVICE_ONLINE_WINDOW_S, refreshDeviceStates } from "./services/devices";
import { expireInvoices } from "./services/invoices";
import { isoSeconds } from "./services/time";

export const RATE_LIMIT = 120;

// Salinan persis _PROBLEM_TITLES_EN di server/http_app.py.
export const EN_TITLES: Record<string, string> = {
  unauthorized: "Unauthorized",
  browser_not_allowed: "Browser requests are not allowed",
  forbidden_scope: "Insufficient scope",
  rate_limited: "Too many requests",
  invalid_json: "Invalid JSON body",
  validation_failed: "Validation failed",
  idempotency_key_reused: "Idempotency-Key reused",
  invoice_not_found: "Invoice not found",
  invoice_not_pending: "Invoice is not pending",
  test_mode_only: "Test mode only",
  detection_offline: "No listener device online",
  nmid_mismatch: "NMID mismatch",
  not_found: "Endpoint not found",
};

// Port server/http_app.py:938-951 (_problem).
export function problem(
  req: Request,
  status: number,
  code: string,
  title: string,
  detail = "",
  errors?: { field: string; message: string }[],
  extra?: Record<string, string>,
): Response {
  const url = new URL(req.url);
  const en = (req.headers.get("Accept-Language") ?? "").toLowerCase().startsWith("en");
  const body = {
    type: `https://qrislistener.local/problems/${code}`,
    title: en && Object.hasOwn(EN_TITLES, code) ? EN_TITLES[code] : title,
    status,
    detail,
    instance: url.pathname + url.search,
    code,
    ...(errors?.length ? { errors } : {}),
  };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/problem+json", "X-Request-Id": randomUUID().replaceAll("-", ""), ...extra },
  });
}

export type Ctx = {
  req: Request;
  url: URL;
  method: "GET" | "POST";
  raw: Uint8Array;
  merchant: MerchantRow;
  key: KeyInfo;
  livemode: boolean;
  rl: Record<string, string>;
};

function need(ctx: Ctx, scope: string): Response | null {
  if (ctx.key.scopes.has(scope)) return null;
  return problem(ctx.req, 403, "forbidden_scope", "Scope tidak cukup", `Endpoint ini memerlukan scope ${scope}.`);
}

// Tabel rute, port server/http_app.py:1080 dst.
async function route(ctx: Ctx): Promise<Response> {
  const { req, url, method, merchant, key, livemode, rl } = ctx;
  const path = url.pathname;

  if (path === "/api/v2/qris" && method === "GET") {
    const denied = need(ctx, "invoices:read");
    if (denied) return denied;
    let rows = [
      ...(await withDb(
        (tx) => tx`SELECT id, label, provider, nmid, usable FROM qris_accounts
          WHERE merchant_id=${merchant.id} ORDER BY created_at`,
      )),
    ];
    if (livemode) rows = rows.filter((r) => r.usable);
    if (key.qrisIds) rows = rows.filter((r) => key.qrisIds!.includes(r.id));
    const data = rows.map((r) => ({ id: r.id, label: r.label, provider: r.provider, nmid: r.nmid || "", usable: Boolean(r.usable) }));
    return json(200, { data }, rl);
  }

  if (path === "/api/v2/devices" && method === "GET") {
    const denied = need(ctx, "invoices:read");
    if (denied) return denied;
    await withDb((tx) => refreshDeviceStates(tx, merchant.id));
    const rows = await withDb(
      (tx) => tx`SELECT id, name, app_version, last_seen_at FROM devices
        WHERE merchant_id=${merchant.id} AND revoked=0 ORDER BY paired_at`,
    );
    const data = rows.map((r) => ({
      id: r.id,
      name: r.name,
      app_version: r.app_version,
      online: Boolean(r.last_seen_at) && r.last_seen_at >= nowMs() - DEVICE_ONLINE_WINDOW_S * 1000,
      last_seen_at: isoSeconds(r.last_seen_at),
    }));
    return json(200, { data }, rl);
  }

  return problem(req, 404, "not_found", "Endpoint tidak ditemukan");
}

// Port server/http_app.py:543-575 dan 1055-1080 (_merchant_api_v2).
export async function handleV2(req: Request, method: "GET" | "POST"): Promise<Response> {
  try {
    const raw = await readBody(req, method);
    const url = new URL(req.url);
    if (url.pathname === "/api/v2/openapi.json" && method === "GET") return json(200, openapi);
    if (req.headers.get("Origin")) {
      return problem(req, 403, "browser_not_allowed", "Permintaan browser tidak diizinkan", "API key hanya untuk server-ke-server.");
    }
    const auth = await authV2(req.headers);
    if (!auth) {
      return problem(req, 401, "unauthorized", "Tidak terautentikasi", "Sertakan header X-API-Key atau Authorization: Bearer.");
    }
    const { merchant, key } = auth;
    const now = nowMs();
    const { count, oldest } = await hitRate(key.rateId, 60, now);
    const rl = {
      "RateLimit-Limit": String(RATE_LIMIT),
      "RateLimit-Remaining": String(Math.max(0, RATE_LIMIT - count)),
      "RateLimit-Reset": String(Math.trunc((oldest + 60_000 - now) / 1000)),
      "X-Request-Id": randomUUID().replaceAll("-", ""),
    };
    if (count > RATE_LIMIT) {
      return problem(req, 429, "rate_limited", "Terlalu banyak request", "Batas 120 request/menit per API key.", undefined, {
        ...rl,
        "Retry-After": rl["RateLimit-Reset"],
      });
    }
    await expireInvoices(merchant.id);
    return await route({ req, url, method, raw, merchant, key, livemode: key.mode === "live", rl });
  } catch (e) {
    return apiErrorResponse(e);
  }
}
