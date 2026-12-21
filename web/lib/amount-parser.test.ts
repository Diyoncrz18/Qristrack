import { describe, expect, it } from "vitest";
import vektor from "./vektor-python.json";
import {
  GENERIC,
  NESTED_QUANT,
  OUTGOING,
  PROVIDER_PATTERNS,
  STRICT_PROVIDERS,
  extractAmount,
  patternRisky,
  toInt,
} from "./amount-parser";
import { pyRegex } from "./py-regex";

describe("pola bawaan", () => {
  it("sama persis dengan Python", () => {
    const p = vektor.pola_bawaan;
    expect(PROVIDER_PATTERNS).toEqual(p.provider);
    expect(GENERIC).toEqual(p.generik);
    expect(OUTGOING).toBe(p.keluar);
    expect(NESTED_QUANT).toBe(p.bersarang);
    expect([...STRICT_PROVIDERS].sort()).toEqual(p.ketat);
  });
});

describe("extractAmount", () => {
  it.each(vektor.ekstrak.map((e, i) => ({ ...e, i })))("vektor Python #$i $teks", ({ teks, pkg, pola, hasil }) => {
    expect(extractAmount(teks, pkg, pola ?? undefined)).toBe(hasil);
  });
  it("kunci prototipe bukan paket", () => {
    expect(extractAmount("Rp5.000", "constructor")).toBe(5000);
  });
});

describe("toInt dan patternRisky", () => {
  it("toInt", () => {
    expect(toInt(null)).toBeNull();
    expect(toInt(undefined)).toBeNull();
    expect(toInt("1.250.000")).toBe(1250000);
    expect(toInt(" 5,00 ")).toBe(5);
    expect(toInt("\u00b2")).toBeNull();
    expect(toInt("0")).toBeNull();
  });
  it("patternRisky", () => {
    expect(patternRisky(String.raw`(\d+)+$`)).toBe(true);
    expect(patternRisky("a".repeat(301))).toBe(true);
    expect(patternRisky(String.raw`Rp(\d+)`)).toBe(false);
  });
});

describe("pyRegex tidak didukung atau ditolak Python", () => {
  it.each([
    String.raw`[\W]`, String.raw`[\S]`, String.raw`\N{DIGIT ONE}`, "(?x) a", "a(?i)", "(?s)a", "(?>a)", "a*+",
    String.raw`[\w-a]`, "(?<n>a)", "(a", "[a", String.raw`\q`, String.raw`\x1`, String.raw`[\b\A]`,
  ])("null: %s", (p) => {
    expect(pyRegex(p, true)).toBeNull();
  });
});
