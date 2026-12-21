import type { Tx } from "../db";
import { buildStaticSample, makeDynamic } from "../qris";

export const MAX_AMOUNT = 999_999_999_999_999;
export const INVOICE_TTL_S = 900;
export const PAID_LATE_GRACE_S = 3600;
export const TEST_STATIC_PAYLOAD = buildStaticSample("QRIS TEST");

// Baris tabel invoices (SELECT *); kolom livemode dan reference_id bisa belum ada di DB lama.
export type InvoiceRow = {
  id: string;
  qris_id: string | null;
  amount: number;
  unique_code: number;
  payable: number;
  description: string | null;
  status: string;
  created_at: number;
  expires_at: number;
  paid_at: number | null;
  livemode?: number | boolean | null;
  reference_id?: string | null;
};

export type InvoiceJson = {
  id: string; amount: number; uniqueCode: number; payable: number;
  description: string | null; referenceId: string | null; livemode: boolean; status: string;
  createdAt: number; expiresAt: number; paidAt: number | null;
  qrString: string; qrisLabel: string;
};

function dynamicOrEmpty(payload: string, amount: number): string {
  try {
    return makeDynamic(payload, amount);
  } catch {
    return ""; // sama dengan except ValueError di Python
  }
}

// Port server/services.py:110-137.
export async function invoiceJson(tx: Tx, row: InvoiceRow): Promise<InvoiceJson> {
  let qrString = "";
  let qrisLabel = "";
  const livemode = row.livemode === undefined ? true : Boolean(row.livemode);
  if (!livemode) {
    qrisLabel = "QRIS TEST";
    qrString = dynamicOrEmpty(TEST_STATIC_PAYLOAD, row.payable);
  } else if (row.qris_id) {
    const [q] = await tx`SELECT label, static_payload FROM qris_accounts WHERE id=${row.qris_id}`;
    if (q) {
      qrisLabel = q.label as string;
      qrString = dynamicOrEmpty(q.static_payload as string, row.payable);
    }
  }
  return {
    id: row.id, amount: row.amount, uniqueCode: row.unique_code, payable: row.payable,
    description: row.description, referenceId: row.reference_id === undefined ? "" : row.reference_id,
    livemode, status: row.status, createdAt: row.created_at, expiresAt: row.expires_at,
    paidAt: row.paid_at, qrString, qrisLabel,
  };
}
