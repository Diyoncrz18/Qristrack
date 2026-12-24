import { describe, expect, it } from "vitest";
import vektor from "./vektor-python.json";
import type { OutResult } from "./outbound";
import { outcome, RETRY_DELAYS_S, signingKey, webhookHeaders } from "./webhook";

describe("signingKey", () => {
  it.each(vektor.kunci)("vektor Python $secret", ({ secret, hex }) => {
    expect(Buffer.from(signingKey(secret)).toString("hex")).toBe(hex);
  });
});

describe("webhookHeaders", () => {
  it.each(vektor.kiriman)("vektor Python $id", ({ id, payload, secrets, ts, header }) => {
    expect(webhookHeaders(id, payload, secrets, ts)).toEqual(header);
  });
});

describe("outcome", () => {
  const now = 1_766_102_400_000;
  const ok: OutResult = { kind: "ok", status: 200, error: "" };
  const gagal: OutResult = { kind: "rejected", status: 500, error: "HTTP 500" };

  it("2xx menjadi delivered", () => {
    expect(outcome(3, ok, now)).toEqual({ status: "delivered", statusCode: 200, attempts: 4, error: "", nextRetryAt: null, deliveredAt: now });
  });
  it("gagal dijadwalkan ulang menurut RETRY_DELAYS_S", () => {
    const dasar = { status: "pending", statusCode: 500, error: "HTTP 500", deliveredAt: null };
    expect(RETRY_DELAYS_S).toHaveLength(8);
    expect(outcome(0, gagal, now)).toEqual({ ...dasar, attempts: 1, nextRetryAt: now + 60_000 });
    expect(outcome(7, gagal, now)).toEqual({ ...dasar, attempts: 8, nextRetryAt: now + 172_800_000 });
  });
  it("percobaan ke-9 yang gagal menjadi failed", () => {
    expect(outcome(8, gagal, now)).toEqual({ status: "failed", statusCode: 500, attempts: 9, error: "HTTP 500", nextRetryAt: null, deliveredAt: null });
  });
});
