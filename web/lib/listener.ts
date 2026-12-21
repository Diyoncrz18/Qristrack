import { randomBytes } from "node:crypto";
import { nowMs, withDb } from "./db";
import { jsonBody, readBody } from "./body";
import { authDevice } from "./device-auth";
import { ApiError, apiErrorResponse } from "./errors";
import { json } from "./http";
import { cpSlice, pyInt, pyTruthy, type PyJson } from "./py";
import { clientIp } from "./client-ip";
import { hitRate } from "./rate-limit";
import { merchantConfig, refreshDeviceStates } from "./services/devices";
import { createInvoice, expireInvoices, invoiceJson, markInvoicePaid, MAX_AMOUNT, type InvoiceRow } from "./services/invoices";
import { processEvent } from "./services/payments";

// Port int(x or 0) di server/http_app.py:820-829 dan 857-864; dipakai bersama oleh check dan invoices.
function amountArg(v: PyJson | undefined): bigint {
  const x = v ?? null;
  if (typeof x === "boolean" || (typeof x === "number" && !Number.isInteger(x))) throw new ApiError(400, "amount_invalid");
  if (!pyTruthy(x)) return 0n;
  if (typeof x === "bigint") return x;
  if (typeof x === "number") return BigInt(x);
  const n = typeof x === "string" ? pyInt(x) : null;
  if (n === null) throw new ApiError(400, "amount_invalid");
  return n;
}

// Metadata HP dipotong per code point; surrogate tunggal diganti U+FFFD (services._clean_text).
const clean = (s: string, n: number): string => cpSlice(s.toWellFormed(), n);

// Port server/http_app.py:723-789. Setiap c.commit() Python = satu withDb.
async function pair(req: Request, raw: Uint8Array): Promise<Response> {
  if ((await hitRate("pair:" + clientIp(req.headers), 300)).count > 20) {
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
    if (path === "/v1/listener/events" && method === "POST") {
      const events = jsonBody(raw).events ?? null;
      const list = pyTruthy(events) ? events : [];
      if (!Array.isArray(list) || list.some((ev) => typeof ev !== "object" || ev === null || Array.isArray(ev))) {
        throw new ApiError(400, "events_invalid");
      }
      if (list.length > 50 || raw.length > 49_152) throw new ApiError(413, "batch_too_large");
      const results = [];
      for (const ev of list) results.push(await processEvent(device, ev as { [k: string]: PyJson }));
      return json(200, { results });
    }
    if (path === "/v1/listener/check" && method === "POST") {
      const amount = amountArg(jsonBody(raw).amount);
      if (amount < 0n || amount > BigInt(MAX_AMOUNT)) throw new ApiError(400, "amount_invalid");
      const since = nowMs() - 30 * 24 * 3600 * 1000;
      return await withDb(async (tx) => {
        const events = await tx`SELECT * FROM events WHERE merchant_id=${device.merchant_id} AND amount=${Number(amount)}
          AND received_at>=${since} ORDER BY received_at DESC LIMIT 20`;
        let payment = null;
        for (const e of events) {
          if (!e.invoice_id) continue;
          const [inv] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${e.invoice_id}`;
          if (inv) { payment = await invoiceJson(tx, inv); break; }
        }
        return json(200, {
          found: events.length > 0,
          events: events.map((e) => ({ id: e.id, pkg: e.pkg, amount: e.amount, outcome: e.outcome, postedAt: e.posted_at })),
          payment,
        });
      });
    }
    if (path === "/v1/listener/invoices" && method === "POST") {
      const data = jsonBody(raw);
      const payment = await createInvoice(device.merchant_id, amountArg(data.amount), data.description, data.qrisId);
      return json(201, { payment });
    }
    if (path === "/v1/listener/invoices") {
      await expireInvoices(device.merchant_id);
      return await withDb(async (tx) => {
        const rows = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE merchant_id=${device.merchant_id}
          ORDER BY created_at DESC LIMIT 50`;
        return json(200, { payments: await Promise.all(rows.map((r) => invoiceJson(tx, r))) });
      });
    }
    if (path.startsWith("/v1/listener/invoices/") && path.endsWith("/mark-paid") && method === "POST") {
      if (!(await markInvoicePaid(device.merchant_id, path.split("/")[4]))) throw new ApiError(404, "invoice_not_found");
      return json(200, { ok: true });
    }
    throw new ApiError(404, "not_found");
  } catch (e) {
    return apiErrorResponse(e);
  }
}
