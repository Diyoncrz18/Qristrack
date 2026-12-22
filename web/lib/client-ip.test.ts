import { describe, expect, it, vi } from "vitest";
import { canonicalIp, clientIp } from "./client-ip";
import vektor from "./vektor-python.json";

describe("canonicalIp", () => {
  it.each(vektor.ip.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ s, hasil }) => {
    expect(canonicalIp(s)).toBe(hasil);
  });
  it("alamat berzona ditolak", () => {
    expect(canonicalIp("fe80::1%eth0")).toBeNull();
  });
});

describe("clientIp", () => {
  const h = (v?: string) => new Headers(v === undefined ? {} : { "x-forwarded-for": v });

  it("XFF diabaikan tanpa proxy tepercaya", () => {
    expect(clientIp(h("203.0.113.10"), {})).toBe("unknown");
    expect(clientIp(h("203.0.113.10"), { TRUST_PROXY: "0", VERCEL: "" })).toBe("unknown");
  });

  it.each([{ TRUST_PROXY: "1" }, { VERCEL: "1" }])("XFF dipercaya dengan %o", (env) => {
    expect(clientIp(h("203.0.113.10, 10.0.0.1"), env)).toBe("203.0.113.10");
    expect(clientIp(h(" 2001:DB8::1 "), env)).toBe("2001:db8::1");
    expect(clientIp(h("bukan-ip"), env)).toBe("unknown");
    expect(clientIp(h(), env)).toBe("unknown");
  });

  it("nilai bawaan env memakai process.env", () => {
    vi.stubEnv("TRUST_PROXY", "1");
    expect(clientIp(h("203.0.113.10"))).toBe("203.0.113.10");
    vi.unstubAllEnvs();
  });
});
