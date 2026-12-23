// Tanda tangan dan jadwal ulang webhook, port _signing_key, _deliver, dan _tick (server/webhooks.py).
import { createHmac } from "node:crypto";
import type { OutResult } from "./outbound";
import { pyB64Decode } from "./py";

export const RETRY_DELAYS_S = [60, 300, 1800, 7200, 18000, 36000, 86400, 172800];

export type Outcome = {
  status: "pending" | "delivered" | "failed";
  statusCode: number;
  attempts: number;
  error: string;
  nextRetryAt: number | null; // null: kolom tidak diubah
  deliveredAt: number | null;
};

export function signingKey(secret: string): Uint8Array {
  const kunci = secret.startsWith("whsec_") ? pyB64Decode(secret.slice("whsec_".length)) : null;
  return kunci ?? new TextEncoder().encode(secret);
}

function idAcara(payload: string, deliveryId: string): string {
  try {
    const id: unknown = JSON.parse(payload)?.id;
    return typeof id === "string" ? id : deliveryId;
  } catch {
    return deliveryId;
  }
}

const hmac = (key: string | Uint8Array, isi: string) => createHmac("sha256", key).update(isi);

export function webhookHeaders(deliveryId: string, payload: string, secrets: string[], ts: string): Record<string, string> {
  const id = idAcara(payload, deliveryId);
  return {
    "content-type": "application/json",
    "user-agent": "QRISTrack-Webhooks/1",
    "webhook-id": id,
    "webhook-timestamp": ts,
    "webhook-signature": secrets.map((s) => "v1," + hmac(signingKey(s), `${id}.${ts}.${payload}`).digest("base64")).join(" "),
    "x-kq-timestamp": ts,
    // Header lama memakai teks secret apa adanya, bukan hasil decode.
    "x-kq-signature": hmac(secrets[0], `${ts}.${payload}`).digest("hex"),
  };
}

export function outcome(attemptsBefore: number, r: OutResult, now: number): Outcome {
  const dasar = { statusCode: r.status, attempts: attemptsBefore + 1, error: r.error, nextRetryAt: null, deliveredAt: null };
  if (r.kind === "ok") return { ...dasar, status: "delivered", error: "", deliveredAt: now };
  if (dasar.attempts > RETRY_DELAYS_S.length) return { ...dasar, status: "failed" };
  return { ...dasar, status: "pending", nextRetryAt: now + RETRY_DELAYS_S[attemptsBefore] * 1000 };
}
