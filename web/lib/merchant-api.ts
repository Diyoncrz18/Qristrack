import { authV1 } from "./api-keys";
import { amountArg, jsonBody, readBody } from "./body";
import { withDb } from "./db";
import { ApiError, apiErrorResponse } from "./errors";
import { json } from "./http";
import { hitRate } from "./rate-limit";
import { createInvoice, expireInvoices, invoiceJson, type InvoiceRow } from "./services/invoices";

// Port server/http_app.py:891-935 (_merchant_api).
export async function handleV1(req: Request, method: "GET" | "POST"): Promise<Response> {
  try {
    const raw = await readBody(req, method);
    const path = new URL(req.url).pathname;
    const merchant = await authV1(req.headers);
    if ((await hitRate("v1:" + merchant.id, 60, 121)).count > 120) {
      throw new ApiError(429, "rate_limited", "Terlalu banyak request. Batas 120 request/menit.");
    }
    if (path === "/api/v1/invoices" && method === "POST") {
      const data = jsonBody(raw);
      const payment = await withDb(async (tx) =>
        invoiceJson(tx, await createInvoice(tx, merchant.id, amountArg(data.amount), data.description, data.qrisId)));
      return json(201, { payment });
    }
    if (path === "/api/v1/invoices") {
      await expireInvoices(merchant.id);
      return await withDb(async (tx) => {
        const rows = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE merchant_id=${merchant.id}
          ORDER BY created_at DESC LIMIT 50`;
        return json(200, { payments: await Promise.all(rows.map((r) => invoiceJson(tx, r))) });
      });
    }
    if (path.startsWith("/api/v1/invoices/") && method === "GET") {
      await expireInvoices(merchant.id);
      return await withDb(async (tx) => {
        const [row] = await tx<InvoiceRow[]>`SELECT * FROM invoices WHERE id=${path.split("/")[4]}
          AND merchant_id=${merchant.id}`;
        if (!row) throw new ApiError(404, "invoice_not_found");
        return json(200, { payment: await invoiceJson(tx, row) });
      });
    }
    throw new ApiError(404, "not_found");
  } catch (e) {
    return apiErrorResponse(e);
  }
}
