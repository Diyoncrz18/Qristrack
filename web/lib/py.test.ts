import { describe, expect, it } from "vitest";
import vektor from "./vektor-python.json";
import { jsonBody } from "./body";
import { cpLen, cpSlice, ndDigits, pyInt, pyStr, pyTruthy } from "./py";

describe("pyInt", () => {
  it.each(vektor.teks_int.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ s, hasil }) => {
    expect(pyInt(s)).toEqual(hasil === null ? null : BigInt(hasil));
  });
  it("meniru int() Python", () => {
    for (const s of ["1", "+1", "-1", " 12 ", "1_000", "007"]) expect(pyInt(s), s).not.toBeNull();
    for (const s of ["", "1.5", "1__0", "_1", "1_", "abc", "1e3", "0x1"]) expect(pyInt(s), s).toBeNull();
  });
});

describe("ndDigits", () => {
  it("digit Unicode", () => {
    expect(ndDigits("\uff11\uff12")).toBe(12n);
    expect(ndDigits("\u0663")).toBe(3n);
    expect(ndDigits("\u{1d7d9}")).toBe(1n);
    expect(ndDigits("1a")).toBeNull();
    expect(ndDigits("")).toBeNull();
  });
});

describe("nilai JSON gaya Python", () => {
  it.each(vektor.nilai_json.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ json, str, truthy }) => {
    const v = jsonBody(new TextEncoder().encode('{"v":' + json + "}")).v;
    expect(pyStr(v)).toBe(str);
    expect(pyTruthy(v)).toBe(truthy);
  });
});

describe("code point", () => {
  it("cpLen dan cpSlice", () => {
    expect(cpLen("a😀")).toBe(2);
    expect(cpSlice("😀😀", 1)).toBe("😀");
  });
});

describe("repr float dan string khusus", () => {
  it("NaN dan tak hingga", () => {
    expect(pyStr([Number.NaN, Infinity, -Infinity, 0.0, -0])).toBe("[nan, inf, -inf, 0.0, -0.0]");
  });
  it("karakter kontrol dan di luar BMP", () => {
    expect(pyStr(["a\rb"])).toBe("['a\\rb']");
    expect(pyStr(["\u{E0001}"])).toBe("['\\U000e0001']");
  });
});
