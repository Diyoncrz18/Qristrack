import { createHash, randomUUID } from "node:crypto";
import { authV2, type KeyInfo, type MerchantRow } from "./api-keys";
import { jsonBody, readBody } from "./body";
import { nowMs, withDb } from "./db";
import { ApiError, apiErrorResponse } from "./errors";
import { json } from "./http";
import openapi from "./openapi.json";
import { cpLen, cpSlice, type PyJson } from "./py";
import { hitRate } from "./rate-limit";
import { DEVICE_ONLINE_WINDOW_S, refreshDeviceStates } from "./services/devices";
import { createInvoice, expireInvoices, invoiceResource, MAX_AMOUNT } from "./services/invoices";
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

// Port server/http_app.py:972-977 (_base_url); X-Forwarded-Proto dibandingkan persis.
// shortcut: Next.js mengisi X-Forwarded-Proto "http" bila klien tidak mengirimnya, jadi "http" diperlakukan
// sama dengan tidak ada (tebakan dari Host seperti Python); proxy yang sengaja mengirim "http" untuk host
// publik mendapat https, tingkatkan bila ada deployment HTTP polos di belakang proxy.
export function baseUrl(headers: Headers): string {
  const host = headers.get("Host") ?? "";
  const local = host.startsWith("127.") || host.startsWith("localhost");
  return `${headers.get("X-Forwarded-Proto") === "https" || !local ? "https" : "http"}://${host}`;
}

const sendJson = (status: number, body: string, headers: Record<string, string>): Response =>
  new Response(body, { status, headers: { ...headers, "Content-Type": "application/json" } });

// Port server/http_app.py:1082-1185 (POST /api/v2/invoices).
async function postInvoice(ctx: Ctx): Promise<Response> {
  const { req, raw, merchant, key, livemode, rl } = ctx;
  const denied = need(ctx, "invoices:write");
  if (denied) return denied;
  if ((await hitRate(`${merchant.id}:create`, 60)).count > RATE_LIMIT) {
    return problem(req, 429, "rate_limited", "Terlalu banyak request", "Batas 120 pembuatan invoice/menit per akun.", undefined, {
      ...rl,
      "Retry-After": "60",
    });
  }
  let data: { [k: string]: PyJson };
  try {
    data = jsonBody(raw);
  } catch {
    return problem(req, 400, "invalid_json", "Body bukan JSON valid");
  }
  // Bilangan bulat JSON tiba sebagai bigint (int Python), pecahan sebagai number (float). Nilai bawaan
  // hanya untuk kunci yang tidak ada (data.get Python); null tetap null.
  const {
    amount, description: desc = "", reference_id: ref = "", expires_in_minutes: expMin = null,
    qris_id: qrisId = null, expected_nmid: nmid = null, require_detection: reqDet = null,
  } = data;
  const errors: { field: string; message: string }[] = [];
  if (typeof amount !== "bigint" || amount <= 0n || amount > BigInt(MAX_AMOUNT)) {
    errors.push({ field: "amount", message: `Wajib bilangan bulat positif (rupiah), maksimal ${MAX_AMOUNT}.` });
  }
  if (typeof desc !== "string" || cpLen(desc) > 255) errors.push({ field: "description", message: "Maksimal 255 karakter." });
  if (typeof ref !== "string" || cpLen(ref) > 255) errors.push({ field: "reference_id", message: "Maksimal 255 karakter." });
  if (expMin !== null && (typeof expMin !== "bigint" || expMin < 1n || expMin > 1440n)) {
    errors.push({ field: "expires_in_minutes", message: "Bilangan bulat 1\u20131440." });
  }
  if (qrisId !== null && typeof qrisId !== "string") errors.push({ field: "qris_id", message: "Harus berupa string." });
  if (nmid !== null && typeof nmid !== "string") errors.push({ field: "expected_nmid", message: "Harus berupa string." });
  if (reqDet !== null && typeof reqDet !== "boolean") {
    errors.push({ field: "require_detection", message: "Harus boolean (true/false)." });
  }
  if (errors.length) return problem(req, 422, "validation_failed", "Validasi gagal", "", errors);
  const idemKey = cpSlice(req.headers.get("Idempotency-Key") ?? "", 255);
  const reqHash = createHash("sha256").update(raw).digest("hex");
  try {
    // Keputusan 4: kunci advisory menggantikan _idem_lock Python; cek, buat, dan simpan respons dalam
    // satu transaksi tanpa withDb bersarang, agar request sekunci yang menunggu tidak menghabiskan pool.
    return await withDb(async (tx) => {
      if (idemKey) {
        await tx`SELECT pg_advisory_xact_lock(hashtextextended(${`idem:${merchant.id}:${idemKey}`}, 0))`;
        const [prev] = await tx`SELECT request_hash, response_status, response_body FROM idempotency_keys
          WHERE merchant_id=${merchant.id} AND key=${idemKey}`;
        if (prev) {
          if (prev.request_hash !== reqHash) {
            return problem(req, 422, "idempotency_key_reused", "Idempotency-Key dipakai ulang", "Kunci yang sama dipakai dengan body berbeda.");
          }
          return sendJson(prev.response_status, prev.response_body, { ...rl, "Idempotency-Replayed": "true" });
        }
      }
      const row = await createInvoice(tx, merchant.id, amount as bigint, desc, qrisId, {
        referenceId: ref,
        expiresMinutes: expMin === null ? null : Number(expMin),
        livemode,
        requireDetection: reqDet === true,
        expectedNmid: nmid as string | null,
        allowedQrisIds: key.qrisIds,
      });
      const body = JSON.stringify(await invoiceResource(tx, row, baseUrl(req.headers)));
      if (idemKey) {
        await tx`INSERT INTO idempotency_keys (merchant_id, key, request_hash, response_status, response_body, created_at)
          VALUES (${merchant.id}, ${idemKey}, ${reqHash}, 201, ${body}, ${nowMs()}) ON CONFLICT DO NOTHING`;
      }
      return sendJson(201, body, { ...rl, Location: `/api/v2/invoices/${row.id}` });
    });
  } catch (e) {
    if (!(e instanceof ApiError)) throw e;
    const status = e.code === "detection_offline" || e.code === "nmid_mismatch" ? 409 : 422;
    return problem(req, status, e.code, "Invoice tidak bisa dibuat");
  }
}

// Tabel rute, port server/http_app.py:1080 dst.
async function route(ctx: Ctx): Promise<Response> {
  const { req, url, method, merchant, key, livemode, rl } = ctx;
  const path = url.pathname;

  if (path === "/api/v2/invoices" && method === "POST") return postInvoice(ctx);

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
