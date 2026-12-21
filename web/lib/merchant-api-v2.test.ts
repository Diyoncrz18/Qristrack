import { describe, expect, it } from "vitest";
import { baseUrl } from "./merchant-api-v2";

describe("baseUrl", () => {
  it.each([
    ["https", "127.0.0.1:8800", "https://"],
    ["HTTPS", "127.0.0.1:8800", "http://"],
    [null, "toko.contoh", "https://"],
    // jalan pintas sengaja: Next.js sendiri mengisi x-forwarded-proto: http
    ["http", "toko.contoh", "https://"],
  ])("X-Forwarded-Proto %s, Host %s", (proto, host, scheme) => {
    const headers = new Headers({ Host: host });
    if (proto) headers.set("X-Forwarded-Proto", proto);
    expect(baseUrl(headers)).toBe(scheme + host);
  });
});
