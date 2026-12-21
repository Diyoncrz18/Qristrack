import { describe, expect, it } from "vitest";
import { jsonBody, readBody, amountArg } from "./body";
import { ApiError } from "./errors";

const post = (cl: string, body?: string) =>
  new Request("http://x/", { method: "POST", body, headers: { "Content-Length": cl } });

describe("readBody", () => {
  it("terlalu besar: 413 body_too_large", async () => {
    await expect(readBody(post("70000"), "POST")).rejects.toMatchObject({ status: 413, code: "body_too_large" });
  });
  it.each(["abc", "-1"])("Content-Length %s: 400 bad_content_length", async (cl) => {
    const p = readBody(post(cl), "POST");
    await expect(p).rejects.toBeInstanceOf(ApiError);
    await expect(p).rejects.toMatchObject({ status: 400, code: "bad_content_length" });
  });
  it("GET: kosong tanpa membaca header", async () => {
    const r = new Request("http://x/", { headers: { "Content-Length": "abc" } });
    expect((await readBody(r, "GET")).length).toBe(0);
  });
  it("POST 2 byte", async () => {
    expect((await readBody(post("2", "{}"), "POST")).length).toBe(2);
  });
});

describe("jsonBody", () => {
  const enc = (s: string) => new TextEncoder().encode(s);
  it("kosong menjadi {}", () => {
    expect(jsonBody(new Uint8Array())).toEqual({});
  });
  it.each([["[1]"], ["null"], ["{"], ["\ufeff{}"]])("%s: 400 invalid_json", (t) => {
    expect(() => jsonBody(enc(t))).toThrowError(expect.objectContaining({ status: 400, code: "invalid_json" }));
  });
  it("byte 0xff: 400 invalid_json", () => {
    expect(() => jsonBody(new Uint8Array([0xff]))).toThrowError(expect.objectContaining({ status: 400, code: "invalid_json" }));
  });
  it("bulat bigint, pecahan number", () => {
    const b = jsonBody(enc('{"a":1,"b":1.0}'));
    expect(b.a).toBe(1n);
    expect(b.b).toBe(1);
  });
});

describe("readBody tanpa isi", () => {
  it("tanpa header Content-Length: kosong", async () => {
    const r = new Request("http://x/", { method: "POST" });
    expect((await readBody(r, "POST")).length).toBe(0);
  });
  it("Content-Length 0: kosong", async () => {
    expect((await readBody(post("0"), "POST")).length).toBe(0);
  });
});

describe("amountArg", () => {
  it("mengikuti int(x or 0) Python", () => {
    for (const v of [undefined, null, "", 0, 0n, []]) expect(amountArg(v)).toBe(0n);
    for (const v of [5n, 5, " 5 "]) expect(amountArg(v)).toBe(5n);
    for (const v of [true, false, 1.5, "1.5", [1], { a: 1n }]) expect(() => amountArg(v)).toThrow("amount_invalid");
  });
});
