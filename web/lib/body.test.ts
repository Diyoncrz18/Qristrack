import { describe, expect, it } from "vitest";
import { readBody } from "./body";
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
