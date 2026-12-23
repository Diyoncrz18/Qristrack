import { lookup } from "node:dns";
import { Resolver } from "node:dns/promises";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import vektor from "./vektor-python.json";
import { ipBlocked, postOut, urlBlocked } from "./outbound";

const resolveTo = (...alamat: string[]) =>
  vi.fn((_host: string, _opts: unknown, cb: (e: Error | null, a: unknown) => void) =>
    cb(null, alamat.map((address) => ({ address, family: 4 }))),
  ) as unknown as typeof lookup;

const listen = (s: Server) =>
  new Promise<string>((ok) => s.listen(0, "127.0.0.1", () => ok(`http://127.0.0.1:${(s.address() as AddressInfo).port}`)));

describe("penjaga SSRF sama dengan Python", () => {
  it.each(vektor.ssrf)("$url lokal=$lokal", ({ url, lokal, hasil }) => {
    expect(urlBlocked(url, { ALLOW_LOCAL_WEBHOOKS: lokal ? "1" : "0" })).toBe(hasil);
  });
  it.each(vektor.ip_blokir)("$ip", ({ ip, blokir }) => {
    expect(ipBlocked(ip)).toBe(blokir);
    expect(urlBlocked(`https://${ip.includes(":") ? `[${ip}]` : ip}/`, {}) !== "").toBe(blokir);
  });
  it("URL tak terbaca dan teks bukan IP ditolak", () => {
    expect(urlBlocked("bukan url")).toBe("URL tidak valid");
    expect(ipBlocked("bukan-ip")).toBe(true);
    expect(ipBlocked("fe80::1%12")).toBe(true);
  });
});

describe("postOut ke server lokal", () => {
  const diterima: { method?: string; url?: string; length?: string; encoding?: string; body: string }[] = [];
  const server = createServer((req, res) => {
    const potongan: Buffer[] = [];
    req.on("data", (c) => potongan.push(c));
    req.on("end", () => {
      diterima.push({ method: req.method, url: req.url, length: req.headers["content-length"], encoding: req.headers["accept-encoding"], body: Buffer.concat(potongan).toString() });
      if (req.url === "/diam") return;
      if (req.url === "/putus") return void req.socket.destroy();
      if (req.url === "/101") return void req.socket.end("HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: x\r\n\r\n");
      res.writeHead(Number(req.url!.slice(1)), { location: "/tujuan" }).end();
    });
  });
  let dasar = "";
  beforeAll(async () => { dasar = await listen(server); });
  afterAll(() => { server.closeAllConnections(); server.close(); });
  beforeEach(() => { vi.stubEnv("ALLOW_LOCAL_WEBHOOKS", "1"); diterima.length = 0; });
  afterEach(() => vi.unstubAllEnvs());

  const kirim = (jalur: string, ms = 5000) => postOut(dasar + jalur, "{}", {}, ms);

  it("200: POST dengan body UTF-8 utuh dan content-length", async () => {
    const body = '{"nama":"é 😀"}';
    expect(await postOut(`${dasar}/200`, body, { "content-type": "application/json" }, 5000))
      .toEqual({ kind: "ok", status: 200, error: "" });
    expect(diterima).toEqual([{ method: "POST", url: "/200", length: String(Buffer.byteLength(body)), encoding: "identity", body }]);
  });
  it.each([500, 302])("%i menjadi rejected tanpa mengikuti redirect", async (status) => {
    expect(await kirim(`/${status}`)).toEqual({ kind: "rejected", status, error: `HTTP ${status}` });
    expect(diterima.map((d) => d.url)).toEqual([`/${status}`]);
  });
  it("server diam: timed out", async () => {
    const mulai = Date.now();
    expect(await kirim("/diam", 300)).toEqual({ kind: "network", status: 0, error: "TimeoutError: timed out" });
    expect(Date.now() - mulai).toBeLessThan(2000);
  });
  it.each(["/putus", "/101"])("%s: network tanpa menunggu batas waktu", async (jalur) => {
    const mulai = Date.now();
    const hasil = await kirim(jalur);
    expect(hasil).toMatchObject({ kind: "network", status: 0 });
    expect(hasil.error).not.toContain("timed out");
    expect(Date.now() - mulai).toBeLessThan(2000);
  });
  it("alamat pertama yang lambat tidak ditinggalkan setelah 250 ms", async () => {
    const resolve = resolveTo("198.18.0.7", "127.0.0.1");
    const url = `${dasar.replace("127.0.0.1", "localhost")}/200`;
    expect(await postOut(url, "{}", {}, 1000, resolve)).toEqual({ kind: "network", status: 0, error: "TimeoutError: timed out" });
    expect(diterima).toEqual([]);
  });
  it("header tidak sah: network, tidak melempar", async () => {
    expect(await postOut(`${dasar}/200`, "{}", { "x-a": "a\nb" }, 5000)).toMatchObject({ kind: "network", status: 0 });
    expect(diterima).toEqual([]);
  });
  it("galat gabungan berpesan kosong memakai kodenya", async () => {
    const hasil = await postOut("http://localhost:1/", "{}", {}, 5000);
    expect(hasil.kind).toBe("network");
    expect(hasil.error).toContain("ECONNREFUSED");
  });
  it("teks galat dipotong 200 code point", async () => {
    const hasil = await postOut(`${dasar}/200`, "{}", { [`x ${"a".repeat(300)}`]: "1" }, 5000);
    expect(hasil.kind).toBe("network");
    expect([...hasil.error]).toHaveLength(200);
  });
});

describe("postOut memeriksa alamat hasil DNS", () => {
  const kirim = (resolve: typeof lookup, ms = 5000) => postOut("https://contoh.id/", "{}", {}, ms, resolve);

  it("ditolak sebelum DNS", async () => {
    expect(await postOut("https://10.0.0.5/", "{}", {}, 5000)).toEqual({ kind: "blocked", status: 0, error: "alamat privat ditolak" });
  });
  it.each([[["10.0.0.5"]], [["8.8.8.8", "10.0.0.5"]]])("%j diblokir", async (alamat) => {
    expect(await kirim(resolveTo(...alamat))).toEqual({ kind: "blocked", status: 0, error: "alamat privat ditolak" });
  });
  it("galat DNS dan jawaban kosong", async () => {
    const gagal = ((_h: string, _o: unknown, cb: (e: Error) => void) => cb(new Error("ENOTFOUND"))) as unknown as typeof lookup;
    expect(await kirim(gagal)).toEqual({ kind: "blocked", status: 0, error: "DNS gagal" });
    expect(await kirim(resolveTo())).toEqual({ kind: "blocked", status: 0, error: "DNS gagal" });
  });
  it("alamat dikunci: resolve tepat sekali", async () => {
    const resolve = resolveTo("198.18.0.7");
    expect(await kirim(resolve, 300)).toMatchObject({ kind: "network", status: 0 });
    expect(resolve).toHaveBeenCalledTimes(1);
  });
});

describe("postOut: DNS bawaan lewat Resolver", () => {
  const spy4 = vi.spyOn(Resolver.prototype, "resolve4");
  const spy6 = vi.spyOn(Resolver.prototype, "resolve6");
  afterAll(() => vi.restoreAllMocks());
  const jawab = (spy: typeof spy4 | typeof spy6, ...alamat: string[]) =>
    spy.mockReset().mockImplementation((async () => {
      if (!alamat.length) throw new Error("ENODATA");
      return alamat;
    }) as never);
  const kirim = () => postOut("https://contoh.invalid/", "{}", {}, 300);
  const privat = { kind: "blocked", status: 0, error: "alamat privat ditolak" };

  it("alamat privat dari Resolver ditolak", async () => {
    jawab(spy4, "10.0.0.5");
    jawab(spy6);
    expect(await kirim()).toEqual(privat);
    expect(spy4).toHaveBeenCalledWith("contoh.invalid");
  });
  it("hanya AAAA yang gagal: tetap dihubungi", async () => {
    jawab(spy4, "198.18.0.7");
    jawab(spy6);
    expect(await kirim()).toMatchObject({ kind: "network" });
  });
  it("alamat privat hanya di AAAA: ditolak", async () => {
    jawab(spy4, "8.8.8.8");
    jawab(spy6, "fc00::1");
    expect(await kirim()).toEqual(privat);
  });
  it("keduanya gagal: DNS gagal", async () => {
    jawab(spy4);
    jawab(spy6);
    expect(await kirim()).toEqual({ kind: "blocked", status: 0, error: "DNS gagal" });
    expect(spy4).toHaveBeenCalledWith("contoh.invalid");
  });
});
