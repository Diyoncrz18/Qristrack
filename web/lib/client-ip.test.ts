import { describe, expect, it } from "vitest";
import { canonicalIp } from "./client-ip";
import vektor from "./vektor-python.json";

describe("canonicalIp", () => {
  it.each(vektor.ip.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ s, hasil }) => {
    expect(canonicalIp(s)).toBe(hasil);
  });
  it("alamat berzona ditolak", () => {
    expect(canonicalIp("fe80::1%eth0")).toBeNull();
  });
});
