import { describe, expect, it } from "vitest";
import { ALLOW, methodNotAllowed, options, qsFirst } from "./http";
import vektor from "./vektor-python.json";

describe("http", () => {
  it("methodNotAllowed: 405 JSON dengan Allow", async () => {
    const r = methodNotAllowed();
    expect(r.status).toBe(405);
    expect(r.headers.get("Allow")).toBe(ALLOW);
    expect((await r.json()).code).toBe("method_not_allowed");
  });
  it("options: 204 tanpa body", async () => {
    const r = options();
    expect(r.status).toBe(204);
    expect(r.headers.get("Allow")).toBe(ALLOW);
    expect(await r.text()).toBe("");
  });
});

describe("qsFirst", () => {
  it.each(vektor.qs.map((v, i) => ({ ...v, i })))("vektor parse_qs #$i", ({ q, hasil }) => {
    const url = new URL("http://x/?" + q);
    for (const [k, v] of Object.entries(hasil)) expect(qsFirst(url, k), k).toBe(v);
    // kunci yang dibuang parse_qs (nilai kosong) juga harus null
    for (const k of url.searchParams.keys()) if (!Object.hasOwn(hasil, k)) expect(qsFirst(url, k), k).toBeNull();
    expect(qsFirst(url, "tidakada")).toBeNull();
  });
});
