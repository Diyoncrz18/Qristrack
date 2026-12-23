// POST keluar dengan penjaga SSRF, port _url_blocked dan pengiriman _deliver (server/webhooks.py).
import { lookup, type LookupAddress, type LookupAllOptions } from "node:dns";
import { Resolver } from "node:dns/promises";
import http from "node:http";
import https from "node:https";
import { BlockList, isIP, type LookupFunction } from "node:net";
import { cpSlice } from "./py";

export type OutResult = { kind: "ok" | "rejected" | "blocked" | "network"; status: number; error: string };

function daftar(jaringan: string): BlockList {
  const list = new BlockList();
  for (const n of jaringan.split(" ")) {
    const [alamat, prefix] = n.split("/");
    list.addSubnet(alamat, Number(prefix), alamat.includes(":") ? "ipv6" : "ipv4");
  }
  return list;
}

// Jaringan privat modul ipaddress Python 3.12, CGNAT, dan multicast. Tanpa ::ffff:0:0/96:
// BlockList sudah mencocokkan alamat IPv4-mapped dengan aturan IPv4.
const TOLAK = daftar(
  "0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12 192.0.0.0/24 192.0.2.0/24 " +
    "192.168.0.0/16 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 224.0.0.0/4 240.0.0.0/4 " +
    "::1/128 ::/128 64:ff9b:1::/48 100::/64 2001::/23 2001:db8::/32 2002::/16 3fff::/20 fc00::/7 fe80::/10 ff00::/8",
);
// 198.18.0.0/15: rentang benchmark yang dipakai resolver fake-IP (lingkungan ber-proxy), bukan layanan internal.
const KECUALI = daftar(
  "192.0.0.9/32 192.0.0.10/32 198.18.0.0/15 " +
    "2001:1::1/128 2001:1::2/128 2001:3::/32 2001:4:112::/48 2001:20::/28 2001:30::/28",
);

const LOOPBACK = ["localhost", "127.0.0.1", "::1"];
const PRIVAT = "alamat privat ditolak";

export function ipBlocked(ip: string): boolean {
  const versi = isIP(ip);
  if (!versi) return true;
  const jenis = versi === 4 ? "ipv4" : "ipv6";
  return TOLAK.check(ip, jenis) && !KECUALI.check(ip, jenis);
}

const hostDari = (u: URL): string => u.hostname.replace(/^\[|\]$/g, "");

export function urlBlocked(url: string, env: Record<string, string | undefined> = process.env): string {
  const u = URL.parse(url);
  if (!u) return "URL tidak valid";
  if (u.protocol !== "http:" && u.protocol !== "https:") return "skema tidak didukung";
  const host = hostDari(u);
  const loopback = LOOPBACK.includes(host);
  if (loopback && env.ALLOW_LOCAL_WEBHOOKS !== "1") return "alamat loopback ditolak";
  if (u.protocol !== "https:" && !loopback) return "hanya HTTPS yang diizinkan";
  return !loopback && isIP(host) && ipBlocked(host) ? PRIVAT : "";
}

// Bukan dns.lookup: ia antre di thread pool libuv (kira-kira dua sekaligus), batas waktu sudah jalan selama antre, dan
// pencarian yang antre tidak batal, jadi DNS mati satu merchant menahan merchant lain. Loopback tetap butuh berkas hosts.
const cari = ((host: string, opsi: LookupAllOptions, cb: (e: Error | null, a: LookupAddress[]) => void) => {
  if (LOOPBACK.includes(host)) return lookup(host, opsi, cb);
  const r = new Resolver({ timeout: 2000, tries: 2 });
  void Promise.allSettled([r.resolve4(host), r.resolve6(host)]).then((hasil) =>
    cb(null, hasil.flatMap((h, i) => (h.status === "fulfilled" ? h.value.map((address) => ({ address, family: i ? 6 : 4 })) : []))),
  );
}) as unknown as typeof lookup;

export function postOut(
  url: string,
  body: string,
  headers: Record<string, string>,
  timeoutMs: number,
  resolve: typeof lookup = cari,
): Promise<OutResult> {
  const tolak = urlBlocked(url);
  if (tolak) return Promise.resolve({ kind: "blocked", status: 0, error: tolak });
  const u = new URL(url);
  const loopback = LOOPBACK.includes(hostDari(u)); // lolos urlBlocked berarti diizinkan

  return new Promise((selesai) => {
    const batas = AbortSignal.timeout(timeoutMs);
    let alasan = "";
    const gagal = (e: NodeJS.ErrnoException) => {
      if (alasan) return selesai({ kind: "blocked", status: 0, error: alasan });
      const teks = batas.aborted ? "TimeoutError: timed out" : `${e.name}: ${e.message || e.code}`;
      selesai({ kind: "network", status: 0, error: cpSlice(teks, 200) });
    };
    // Pemeriksaan ada di lookup koneksi: alamat yang diperiksa sama dengan yang dihubungi.
    const periksa: LookupFunction = (host, opsi, cb) =>
      resolve(host, { ...opsi, all: true }, (e, alamat) => {
        if (e || !alamat.length) alasan = "DNS gagal";
        else if (!loopback && alamat.some((a) => ipBlocked(a.address))) alasan = PRIVAT;
        cb(alasan ? new Error(alasan) : null, alamat);
      });
    try {
      // autoSelectFamily: lookup selalu diminta daftar alamat (belum ada di tipe RequestOptions).
      const opsiKirim: https.RequestOptions & { autoSelectFamily: boolean; autoSelectFamilyAttemptTimeout: number } = {
        method: "POST",
        headers: { ...headers, "content-length": Buffer.byteLength(body), "accept-encoding": "identity" },
        agent: false,
        signal: batas,
        lookup: periksa,
        autoSelectFamily: true,
        // Bawaan 250 ms per alamat menggagalkan penerima yang lambat tersambung bila alamat berikutnya mati; Python memberi 15 detik.
        autoSelectFamilyAttemptTimeout: 5000,
      };
      const req = (u.protocol === "https:" ? https : http).request(u, opsiKirim);
      req.on("response", (res) => {
        const status = res.statusCode!;
        selesai(status >= 200 && status < 300 ? { kind: "ok", status, error: "" } : { kind: "rejected", status, error: `HTTP ${status}` });
        req.destroy();
      });
      req.on("error", gagal);
      // 101 bisa menutup koneksi tanpa response maupun error.
      req.on("close", () => gagal(new Error("koneksi ditutup tanpa jawaban")));
      req.end(body);
    } catch (e) {
      gagal(e as Error);
    }
  });
}
