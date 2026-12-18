import { describe, expect, it, vi } from "vitest";
import { ApiError, apiErrorResponse } from "./errors";
import { expectedSignature, isIntString } from "./device-auth";

const k = new TextEncoder().encode("k".repeat(32));

describe("expectedSignature", () => {
  it("cocok dengan vektor Python", () => {
    expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"a":1}')).toBe(
      "614f86ec3c9d55a3936b8960f39aa874a0926e0f4a983f44a07dcc3d29808235",
    );
    expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"t":"Gorengan Léon"}')).toBe(
      "f986c142567f3a16282dbb12b9d10710b6410709832885b943b0da1fb1b7dea5",
    );
  });
});

describe("isIntString", () => {
  it("meniru int() Python", () => {
    for (const s of ["1", "+1", "-1", " 12 ", "1_000", "007"]) expect(isIntString(s), s).toBe(true);
    for (const s of ["", "1.5", "1__0", "_1", "1_", "abc", "1e3", "0x1"]) expect(isIntString(s), s).toBe(false);
  });
});

describe("ApiError", () => {
  it("message bawaan = code", () => {
    const e = new ApiError(401, "device_unknown");
    expect([e.status, e.code, e.message]).toEqual([401, "device_unknown", "device_unknown"]);
    expect(new ApiError(401, "x", "pesan").message).toBe("pesan");
  });
});

describe("apiErrorResponse", () => {
  it("ApiError jadi status dan body", async () => {
    const r = apiErrorResponse(new ApiError(403, "device_revoked"));
    expect(r.status).toBe(403);
    expect(await r.json()).toEqual({ code: "device_revoked", message: "device_revoked" });
  });
  it("galat lain jadi 500 internal dan dicatat", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const r = apiErrorResponse(new Error("boom"));
    expect(r.status).toBe(500);
    expect(await r.json()).toEqual({ code: "internal", message: "Terjadi kesalahan internal." });
    expect(spy).toHaveBeenCalled();
    spy.mockRestore();
  });
});
