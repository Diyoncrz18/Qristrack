import { beforeEach, describe, expect, it } from "vitest";
import { clientIp, hitRateLimit, rateHits } from "./rate-limit";

const T = 10_000_000;

describe("hitRateLimit", () => {
  beforeEach(() => rateHits.clear());

  it("20 hit lolos, ke-21 ditolak", () => {
    for (let i = 0; i < 20; i++) expect(hitRateLimit("k", 20, 300, T)).toBe(false);
    expect(hitRateLimit("k", 20, 300, T)).toBe(true);
  });

  it("daftar hit per kunci dibatasi limit + 1 tanpa mengubah keputusan", () => {
    for (let i = 0; i < 500; i++) expect(hitRateLimit("banjir", 20, 300, T)).toBe(i >= 20);
    expect(rateHits.get("banjir")!.length).toBeLessThanOrEqual(21);
  });

  it("hit setelah jendela lewat lolos lagi", () => {
    for (let i = 0; i < 21; i++) hitRateLimit("k", 20, 300, T);
    expect(hitRateLimit("k", 20, 300, T + 300_001)).toBe(false);
  });

  it("kunci basi disapu oleh hit kunci lain 60 detik kemudian", () => {
    hitRateLimit("lama", 20, 300, T + 1_000_000);
    hitRateLimit("baru", 20, 300, T + 1_000_000 + 301_000);
    expect(rateHits.has("lama")).toBe(false);
    expect(rateHits.has("baru")).toBe(true);
  });

  it("sapuan tidak jalan lebih sering dari 60 detik dan membuang daftar kosong", () => {
    const base = T + 5_000_000;
    hitRateLimit("a", 20, 300, base);
    rateHits.set("kosong", []);
    hitRateLimit("b", 20, 300, base + 1_000);
    expect(rateHits.has("kosong")).toBe(true);
    hitRateLimit("b", 20, 300, base + 61_000);
    expect(rateHits.has("kosong")).toBe(false);
  });

  it("nilai bawaan now memakai jam sekarang", () => {
    expect(hitRateLimit("jam", 1, 300)).toBe(false);
    expect(hitRateLimit("jam", 1, 300)).toBe(true);
  });
});

describe("clientIp", () => {
  const h = (v?: string) => new Headers(v === undefined ? {} : { "x-forwarded-for": v });
  it("entri pertama yang sah", () => expect(clientIp(h("203.0.113.10, 10.0.0.1"))).toBe("203.0.113.10"));
  it("IPv6 sah", () => expect(clientIp(h("::1"))).toBe("::1"));
  it("bukan IP", () => expect(clientIp(h("bukan-ip"))).toBe("unknown"));
  it("tanpa header", () => expect(clientIp(h())).toBe("unknown"));
});
