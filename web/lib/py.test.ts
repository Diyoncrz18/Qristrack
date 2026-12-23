import { describe, expect, it } from "vitest";
import vektor from "./vektor-python.json";
import { jsonBody } from "./body";
import { cpLen, cpSlice, ndDigits, pyB64Decode, pyB64UrlDecode, pyB64UrlEncode, pyDumps, pyInt, pyStr, pyStrip, pyTruthy } from "./py";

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

describe("base64 gaya Python", () => {
  it.each(vektor.b64.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ s, hex }) => {
    const hasil = pyB64UrlDecode(s);
    expect(hasil && Buffer.from(hasil).toString("hex")).toBe(hex);
  });
  it("encode memakai padding", () => {
    expect(pyB64UrlEncode(new TextEncoder().encode("1766102400000|inv_1"))).toBe(vektor.b64.at(-1)!.s);
    expect(pyB64UrlEncode(new Uint8Array([0xfb, 0xff, 0xbf]))).toBe("-_-_");
  });
});

describe("pyB64Decode", () => {
  it("membuang '-' dan '_', menolak non-ASCII dan padding kurang", () => {
    expect(pyB64Decode("dW-_5pdA==")).toEqual(new TextEncoder().encode("unit"));
    expect(pyB64Decode("+/+/")).toEqual(new Uint8Array([0xfb, 0xff, 0xbf]));
    expect(pyB64Decode("dW5pdA\u00e9==")).toBeNull();
    expect(pyB64Decode("dW5pdA")).toBeNull();
  });
});

describe("pyDumps", () => {
  it.each(vektor.dumps.map((v, i) => ({ ...v, i })))("vektor Python #$i", ({ json, hasil }) => {
    const v = jsonBody(new TextEncoder().encode('{"v":' + json + "}")).v;
    expect(pyDumps(v, true)).toBe(hasil);
  });
  it("tanpa sortKeys menjaga urutan masuk; number bulat diterima", () => {
    expect(pyDumps({ b: 1, a: -0 })).toBe('{"b": 1, "a": 0}');
    expect(pyDumps(1e21)).toBe("1000000000000000000000");
  });
  it("sortKeys mengurutkan per code point seperti Python", () => {
    expect(pyDumps({ "\u{1f600}": 1, "\uff01": 2, ab: 3, a: 4 }, true)).toBe(
      '{"a": 4, "ab": 3, "\\uff01": 2, "\\ud83d\\ude00": 1}',
    );
  });
  it("nilai lain melempar", () => {
    for (const v of [1.5, Number.NaN, undefined, () => 0, new Date(0), new Map()]) expect(() => pyDumps(v)).toThrow(TypeError);
  });
});

describe("pyStrip", () => {
  it("membuang spasi Python di kedua ujung", () => {
    expect(pyStrip("\x85\xa0 a b\u3000")).toBe("a b");
    expect(pyStrip("\x1c \t")).toBe("");
    expect(pyStrip("\ufeffa")).toBe("\ufeffa");
  });
});
