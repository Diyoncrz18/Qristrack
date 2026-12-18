import { describe, expect, it } from "vitest";
import { isoSeconds } from "./time";

describe("isoSeconds", () => {
  it("memotong milidetik, bukan membulatkan", () => {
    expect(isoSeconds(1766102400999)).toBe("2025-12-19T00:00:00Z");
  });
  it("kosong atau 0 menjadi null", () => {
    expect(isoSeconds(0)).toBeNull();
    expect(isoSeconds(null)).toBeNull();
  });
});
