import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiErrorResponse } from "./errors";
import { authDevice, expectedSignature, isIntString } from "./device-auth";
import type { Tx } from "./db";

const k = new TextEncoder().encode("k".repeat(32));

describe("expectedSignature", () => {
  it("cocok dengan vektor Python", () => {
    expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"a":1}')).toBe(
      "614f86ec3c9d55a3936b8960f39aa874a0926e0f4a983f44a07dcc3d29808235",
    );
    expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"t":"Gorengan Léon"}')).toBe(
      "f986c142567f3a16282dbb12b9d10710b6410709832885b943b0da1fb1b7dea5",
    );
  });
});

describe("isIntString", () => {
  it("meniru int() Python", () => {
    for (const s of ["1", "+1", "-1", " 12 ", "1_000", "007"]) expect(isIntString(s), s).toBe(true);
    for (const s of ["", "1.5", "1__0", "_1", "1_", "abc", "1e3", "0x1"]) expect(isIntString(s), s).toBe(false);
  });
});

describe("ApiError", () => {
  it("message bawaan = code", () => {
    const e = new ApiError(401, "device_unknown");
    expect([e.status, e.code, e.message]).toEqual([401, "device_unknown", "device_unknown"]);
    expect(new ApiError(401, "x", "pesan").message).toBe("pesan");
  });
});

describe("apiErrorResponse", () => {
  it("ApiError jadi status dan body", async () => {
    const r = apiErrorResponse(new ApiError(403, "device_revoked"));
    expect(r.status).toBe(403);
    expect(await r.json()).toEqual({ code: "device_revoked", message: "device_revoked" });
  });
  it("galat lain jadi 500 internal dan dicatat", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const r = apiErrorResponse(new Error("boom"));
    expect(r.status).toBe(500);
    expect(await r.json()).toEqual({ code: "internal", message: "Terjadi kesalahan internal." });
    expect(spy).toHaveBeenCalled();
    spy.mockRestore();
  });
});

describe("authDevice", () => {
  const NOW_S = 1766102400;
  const enc = new TextEncoder();
  const body = enc.encode('{"a":1}');
  const dev = { id: "d1", merchant_id: "m1", secret: k, revoked: 0 };
  type Opts = { row?: unknown; insertErr?: unknown };
  const mk = (o: Opts = {}) => {
    const inserts: unknown[][] = [];
    const tx = (async (strings: TemplateStringsArray, ...vals: unknown[]) => {
      const sql = strings.join("?");
      if (sql.includes("FROM devices")) return "row" in o ? (o.row ? [o.row] : []) : [dev];
      if (sql.includes("INSERT INTO seen_signatures")) {
        inserts.push(vals);
        if (o.insertErr) throw o.insertErr;
        return [];
      }
      throw new Error("sql tak terduga: " + sql);
    }) as unknown as Tx;
    return { tx, inserts };
  };
  const hdr = (ts: string | number, sig: string, device: string | null = "d1") => {
    const h = new Headers({ "x-kq-timestamp": String(ts), "x-kq-signature": sig });
    if (device !== null) h.set("x-kq-device", device);
    return h;
  };
  const good = (ts: number, b = '{"a":1}') => expectedSignature(k, String(ts), "POST", "/p", b);
  const run = (tx: Tx, h: Headers, b: Uint8Array = body) => authDevice(tx, h, "POST", "/p", b);
  const fail = async (p: Promise<unknown>, status: number, code: string, message?: string) => {
    const e = await p.then(() => null, (x) => x);
    expect(e).toBeInstanceOf(ApiError);
    expect([e.status, e.code]).toEqual([status, code]);
    if (message) expect(e.message).toBe(message);
  };

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW_S * 1000 + 500); // pecahan detik dipotong seperti int(time.time())
  });
  afterEach(() => vi.useRealTimers());

  it("perangkat tak dikenal dan header device hilang: 401 device_unknown", async () => {
    await fail(run(mk({ row: null }).tx, hdr(NOW_S, "x")), 401, "device_unknown");
    await fail(run(mk({ row: null }).tx, hdr(NOW_S, "x", null)), 401, "device_unknown");
  });

  it("dicabut: 403, dicek sebelum tanda tangan dan timestamp", async () => {
    const { tx, inserts } = mk({ row: { ...dev, revoked: 1 } });
    await fail(run(tx, hdr("abc", "salah")), 403, "device_revoked");
    expect(inserts).toHaveLength(0);
  });

  it("timestamp hilang atau bukan bilangan bulat: 401", async () => {
    await fail(run(mk().tx, hdr("abc", "x")), 401, "signature_invalid");
    const h = new Headers({ "x-kq-device": "d1", "x-kq-signature": "x" });
    await fail(run(mk().tx, h), 401, "signature_invalid");
  });

  it("header tanda tangan hilang: 401 signature_invalid tanpa INSERT", async () => {
    const { tx, inserts } = mk();
    const h = new Headers({ "x-kq-device": "d1", "x-kq-timestamp": String(NOW_S) });
    await fail(run(tx, h), 401, "signature_invalid");
    expect(inserts).toHaveLength(0);
  });

  it("jendela 300 detik: 299 dan 300 lolos, 301 gagal (kedua arah)", async () => {
    for (const d of [299, 300, -299, -300]) {
      const ts = NOW_S - d;
      await expect(run(mk().tx, hdr(ts, good(ts)))).resolves.toBeTruthy();
    }
    for (const d of [301, -301]) {
      const ts = NOW_S - d;
      await fail(run(mk().tx, hdr(ts, good(ts))), 401, "signature_invalid", "timestamp di luar jendela 300 detik");
    }
  });

  it("body bukan UTF-8 valid: 401 signature_invalid", async () => {
    await fail(run(mk().tx, hdr(NOW_S, good(NOW_S)), new Uint8Array([0xff, 0xfe])), 401, "signature_invalid");
  });

  it("body ber-BOM dipertahankan: tanda tangan atas teks dengan BOM lolos", async () => {
    const bomBody = new Uint8Array([0xef, 0xbb, 0xbf, ...body]);
    await expect(run(mk().tx, hdr(NOW_S, good(NOW_S, "\uFEFF" + '{"a":1}')), bomBody)).resolves.toBeTruthy();
    await fail(run(mk().tx, hdr(NOW_S, good(NOW_S)), bomBody), 401, "signature_invalid");
  });

  it("urutan: jendela waktu dicek sebelum dekode UTF-8 (security.py:142-150)", async () => {
    const ts = NOW_S - 400;
    await fail(run(mk().tx, hdr(ts, "x"), new Uint8Array([0xff])), 401, "signature_invalid", "timestamp di luar jendela 300 detik");
  });

  it("tanda tangan salah, beda panjang, non-ASCII, kosong: 401 tanpa INSERT", async () => {
    for (const sig of [good(NOW_S).replace(/.$/, "0x").slice(0, 64), "abc", "é".repeat(64), ""]) {
      const { tx, inserts } = mk();
      await fail(run(tx, hdr(NOW_S, sig)), 401, "signature_invalid");
      expect(inserts).toHaveLength(0);
    }
  });

  it("23505 jadi 401 replay terdeteksi; galat lain dilempar apa adanya", async () => {
    await fail(run(mk({ insertErr: { code: "23505" } }).tx, hdr(NOW_S, good(NOW_S))), 401, "signature_invalid", "replay terdeteksi");
    const boom = new Error("koneksi putus");
    await expect(run(mk({ insertErr: boom }).tx, hdr(NOW_S, good(NOW_S)))).rejects.toBe(boom);
  });

  it("valid: mengembalikan baris dan tepat satu INSERT", async () => {
    const { tx, inserts } = mk();
    const sig = good(NOW_S);
    await expect(run(tx, hdr(NOW_S, sig))).resolves.toBe(dev);
    expect(inserts).toEqual([["d1", sig, NOW_S * 1000 + 500]]);
  });
});
