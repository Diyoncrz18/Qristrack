import { describe, expect, it } from "vitest";
import { sweepDue } from "./rate-limit";

// hitRate menyentuh Postgres; dijaga suite kontrak.
describe("sweepDue", () => {
  it("paling sering sekali per 60 detik", () => {
    const T = 10_000_000;
    expect(sweepDue(T)).toBe(true);
    expect(sweepDue(T + 59_999)).toBe(false);
    expect(sweepDue(T + 60_000)).toBe(true);
  });
});
