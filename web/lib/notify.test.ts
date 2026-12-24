import { describe, expect, it } from "vitest";
import { notificationPosts, notificationText } from "./notify";

const lunas = (invoice: object) => notificationText("payment.paid", { invoice });

describe("notificationText", () => {
  it("lunas: referenceId, lalu description, lalu 8 karakter id", () => {
    expect(lunas({ payable: 1234567, referenceId: "R", description: "D", id: "inv_123456789" })).toBe("\u{1F4B0} Lunas Rp1.234.567 \u2014 R");
    expect(lunas({ payable: 1000, referenceId: "", description: "D" })).toBe("\u{1F4B0} Lunas Rp1.000 \u2014 D");
    expect(lunas({ payable: 0, id: "inv_123456789" })).toBe("\u{1F4B0} Lunas Rp0 \u2014 inv_1234");
    expect(notificationText("payment.paid", {})).toBe("\u{1F4B0} Lunas Rp0 \u2014 ");
  });
  it.each([
    ["device.offline", "\u26A0\uFE0F HP listener offline: "],
    ["device.online", "\u2705 HP listener online kembali: "],
  ])("%s dengan dan tanpa nama", (type, awal) => {
    expect(notificationText(type, { device: { name: "Kasir", id: "dev_123456789" } })).toBe(awal + "Kasir");
    expect(notificationText(type, { device: { name: null, id: "dev_123456789" } })).toBe(awal + "dev_1234");
    expect(notificationText(type, {})).toBe(awal);
  });
  it("jenis lain tidak dinotifikasikan", () => {
    expect(notificationText("payment.expired", { invoice: {} })).toBeNull();
  });
});

describe("notificationPosts", () => {
  const kosong = { telegram_bot_token: null, telegram_chat_id: null, discord_webhook_url: null, slack_webhook_url: null };

  it("urut Telegram, Discord, Slack dengan isi seperti Python", () => {
    const hasil = notificationPosts(
      { telegram_bot_token: "T", telegram_chat_id: "42", discord_webhook_url: "https://d.test/", slack_webhook_url: "https://s.test/" },
      "halo \u2014",
    );
    expect(hasil).toEqual([
      { url: "https://api.telegram.org/botT/sendMessage", body: '{"chat_id": "42", "text": "halo \\u2014"}' },
      { url: "https://d.test/", body: '{"content": "halo \\u2014"}' },
      { url: "https://s.test/", body: '{"text": "halo \\u2014"}' },
    ]);
  });
  it("Telegram butuh token dan chat id; semua kosong menjadi []", () => {
    expect(notificationPosts({ ...kosong, telegram_bot_token: "T" }, "x")).toEqual([]);
    expect(notificationPosts({ ...kosong, telegram_chat_id: "42" }, "x")).toEqual([]);
    expect(notificationPosts(kosong, "x")).toEqual([]);
  });
});
