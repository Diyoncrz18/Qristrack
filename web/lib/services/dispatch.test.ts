import { expect, it, vi } from "vitest";
import { logError } from "./dispatch";

it.each([
  [new Error("gagal ke https://u:sandi@contoh.id/x?token=1 sekarang"), "Error: gagal ke <url> sekarang"],
  [Object.assign(new Error(""), { code: "ECONNREFUSED" }), "ECONNREFUSED: "],
])("logError: URL disamarkan dan galat tanpa pesan tetap terbaca", (galat, teks) => {
  const log = vi.spyOn(console, "error").mockImplementation(() => {});
  logError("uji", galat);
  expect(log.mock.calls).toEqual([[`PERINGATAN: uji galat ${teks}`]]);
  log.mockRestore();
});
