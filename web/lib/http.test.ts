import { describe, expect, it } from "vitest";
import { ALLOW, methodNotAllowed, options } from "./http";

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
