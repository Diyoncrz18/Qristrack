"""Kontrak kiriman webhook, notifikasi chat, coba ulang, penjaga SSRF, sapuan HP
offline, dan retensi. Kotak hitam: hanya HTTP, penerima lokal, dan helper testdb,
jalan terhadap server Python maupun Next.js. Kebenaran: server Python.
Jalankan: python test_contract_webhook.py

Server Python yang diuji punya pekerja sendiri (tiap 2 detik), jadi hasil kiriman
selalu ditunggu lewat tunggu(), tidak dibaca langsung setelah cron().
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(__file__))
import testdb  # noqa: E402

PASS = []
sys.stdout.reconfigure(errors="backslashreplace")  # extra bisa memuat emoji


def check(name, cond, extra=""):
    PASS.append(cond)
    print(f"{'OK ' if cond else 'GAGAL'} {name}" + ("" if cond else f" {str(extra)[:900]}"))
    assert cond, name


NEXT = bool(os.environ.get("QT_SERVER_CMD"))
PORT = 8801
BASE = f"http://127.0.0.1:{PORT}"
HP_SECRET = b"k" * 32
HOUR = 3_600_000
HARI = 86_400_000
JEDA = [60, 300, 1800, 7200, 18000, 36000, 86400, 172800]  # detik antarpercobaan
EV = "/v1/listener/events"
LUNAS = "\U0001F4B0 Lunas {} \u2014 {}"
OFFLINE = "\u26a0\ufe0f HP listener offline: {}"
SEMUA = "whsec_" + base64.b64encode(b"s" * 32).decode()
BARU = "whsec_" + base64.b64encode(b"b" * 32).decode()
LAMA = "whsec_" + base64.b64encode(b"l" * 32).decode()


# ---------- penerima ----------
class _Penangan(BaseHTTPRequestHandler):
    TUNDA = {"/diam": 20, "/lambat": 0.5, "/lama": 3}
    STATUS = {"/gagal": 500, "/pindah": 302, "/lama": 500}  # selain ini 200, kecuali /ganti

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.catatan.append((self.path, {
            "metode": self.command,
            "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body, "t": time.time()}))
        tunda, status = self.TUNDA.get(self.path, 0), self.STATUS.get(self.path, 200)
        if self.path == "/ganti":
            status = self.server.status
        elif self.path == "/lama" and len(self.server.hits("/lama")) > 1:
            tunda, status = 0, 200  # hanya kiriman pertama yang lambat dan gagal
        time.sleep(tunda)
        try:
            self.send_response(status)
            if self.path == "/pindah":
                self.send_header("Location", "/tujuan")
            self.send_header("Content-Length", "0")
            self.end_headers()
        except ConnectionError:
            pass  # pengirim sudah menyerah (/diam)

    do_GET = do_POST  # redirect yang diikuti datang sebagai GET

    def log_message(self, *args):
        pass


class Penerima(ThreadingHTTPServer):
    request_queue_size = 128  # banyak kiriman bersamaan

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Penangan)
        self.catatan = []
        self.status = 200  # balasan /ganti
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def url(self, path):
        return f"http://127.0.0.1:{self.server_port}{path}"

    def hits(self, path):
        return [h for p, h in self.catatan if p == path]


# ---------- helper ----------
def ms():
    return int(time.time() * 1000)


def tunggu(fungsi, detik=10):
    akhir = time.time() + detik
    while not (ya := fungsi()) and time.time() < akhir:
        time.sleep(0.1)
    return bool(ya)


def req(method, path, body=None, headers=None, base=BASE):
    r = urllib.request.Request(base + path, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=70) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


_used_sigs = set()


def signed(path, body, method="POST", device="d_m_wh", secret=HP_SECRET):
    # Tanda tangan yang sama ditolak sebagai replay; geser ts mundur sampai
    # tanda tangan belum pernah dipakai.
    base_ts = int(time.time())
    for k in range(100):
        ts = str(base_ts - k)
        sig = hmac.new(secret, f"{ts}\n{method}\n{path}\n{body}".encode(), hashlib.sha256).hexdigest()
        if (device, sig) not in _used_sigs:
            _used_sigs.add((device, sig))
            return {"X-KQ-Device": device, "X-KQ-Timestamp": ts, "X-KQ-Signature": sig}
    raise RuntimeError("tanda tangan habis")


def rp(n):
    return "Rp" + f"{n:,}".replace(",", ".")


def isi_event(*nominal):
    return json.dumps({"events": [
        {"id": f"ev-{n}", "pkg": "id.dana", "title": "Pembayaran Masuk",
         "text": f"{rp(n)} diterima di Toko."} for n in nominal]})


def kirim_event(device, *nominal):
    """Satu batch event DANA; balikan (status, daftar outcome)."""
    body = isi_event(*nominal)
    s, b = req("POST", EV, body.encode(), signed(EV, body, device=device))
    return s, [r["outcome"] for r in json.loads(b)["results"]] if s == 200 else b


def api(path, key):
    s, b = req("POST", path, b"", {"X-API-Key": key})
    return s, json.loads(b)


# Notifikasi dikirim thread daemon: tanpa join ia hilang saat proses selesai.
_CRON_PY = """
import sys, threading
import maintenance, services, webhooks
webhooks._tick()
services.refresh_all_device_states()
if sys.argv[1:]:
    maintenance.sweep_retention()
for t in threading.enumerate():
    if t.name == "notify":
        t.join()
"""


def cron(retensi=False):
    """Satu putaran tugas terjadwal; gagal berarti suite berhenti."""
    if NEXT:
        s, b = req("GET", "/api/internal/cron" + ("?retensi=1" if retensi else ""),
                   headers={"Authorization": "Bearer rahasia-cron-uji"})
        if s != 200:
            raise RuntimeError(f"cron menjawab {s}: {b[:300]!r}")
        return json.loads(b)
    subprocess.run([sys.executable, "-c", _CRON_PY] + ["retensi"] * retensi,
                   cwd=os.path.dirname(os.path.abspath(__file__)), env=ENV, check=True, timeout=120)
    return None


def cron_ditolak(base, *otorisasi):
    """Panggilan cron dengan tiap header Authorization itu (None: tanpa header) yang tidak dijawab 401."""
    lolos = []
    for nilai in otorisasi:
        s, b = req("GET", "/api/internal/cron", headers={} if nilai is None else {"Authorization": nilai}, base=base)
        if s != 401 or json.loads(b)["code"] != "unauthorized":
            lolos.append((nilai, s, b))
    return lolos


def cron_paralel(n):
    with ThreadPoolExecutor(n) as ex:
        list(ex.map(lambda _: cron(), range(n)))


def kirim_db(id, url, payload=None, endpoint_id=None, merchant="m_wh", attempts=0, due=None):
    if payload is None:
        payload = json.dumps({"id": "evt_" + id, "type": "payment.paid"})
    testdb.execute(
        "INSERT INTO webhook_deliveries (id, merchant_id, event_type, url, payload, endpoint_id, "
        "status, attempts, next_retry_at, created_at) VALUES (?,?,'payment.paid',?,?,?,'pending',?,?,?)",
        (id, merchant, url, payload, endpoint_id, attempts, ms() if due is None else due, ms()))


def baris(id):
    return testdb.query("SELECT * FROM webhook_deliveries WHERE id=?", (id,))[0]


def hasil(id, attempts=1, detik=10):
    """Baris kiriman setelah percobaan ke-`attempts` tercatat."""
    tunggu(lambda: baris(id)["attempts"] == attempts, detik)
    return baris(id)


def jeda(r):
    """Detik dari tibanya kiriman terakhir baris r ke jadwal berikutnya. Bukan dari
    jam baca: di mesin sibuk cron() bisa selesai beberapa detik kemudian."""
    tiba = max((h["t"] for _, h in penerima.catatan
                if h["headers"].get("webhook-id") == "evt_" + r["id"]), default=0)
    return r["next_retry_at"] / 1000 - tiba


def tempo(id, due):
    testdb.execute("UPDATE webhook_deliveries SET next_retry_at=? WHERE id=?", (due, id))


def muatan(path, tipe=None):
    """Payload JSON semua hit di path, opsional hanya payload.type tertentu."""
    semua = [json.loads(h["body"]) for h in penerima.hits(path)]
    return [p for p in semua if tipe is None or p["type"] == tipe]


def terkirim(path, inv, tipe="payment.paid"):
    """(baris, hit) kiriman tagihan inv ke path setelah barisnya delivered."""
    def ambil():
        return testdb.query("SELECT * FROM webhook_deliveries WHERE url=? AND invoice_id=? "
                            "AND event_type=?", (penerima.url(path), inv, tipe))
    tunggu(lambda: [r["status"] for r in ambil()] == ["delivered"])
    return ambil(), [h for h in penerima.hits(path) for p in [json.loads(h["body"])]
                     if p["type"] == tipe and p["data"]["invoice"]["id"] == inv]


def ttd(secret, wid, ts, body):
    """Tanda tangan Standard Webhooks, dihitung tanpa modul webhooks. secret
    bytes berarti kunci jadi (untuk secret yang base64-nya rusak)."""
    if isinstance(secret, str):
        secret = (base64.b64decode(secret[len("whsec_"):]) if secret.startswith("whsec_")
                  else secret.encode())
    mac = hmac.new(secret, f"{wid}.{ts}.".encode() + body, hashlib.sha256)
    return "v1," + base64.b64encode(mac.digest()).decode()


def sah(hit, *secrets):
    """Header tanda tangan hit cocok dengan tepat secrets, urut."""
    h = hit["headers"]
    return h["webhook-signature"] == " ".join(
        ttd(s, h["webhook-id"], h["webhook-timestamp"], hit["body"]) for s in secrets)


DB_FILE = os.path.join(os.path.dirname(__file__), "test_contract_webhook.db")
testdb.cleanup("contract_webhook", DB_FILE)
penerima = Penerima()
proc = testdb.launch(PORT, "contract_webhook", DB_FILE)
ENV = testdb.server_env(PORT, "contract_webhook", DB_FILE)
u = penerima.url
try:
    testdb.wait_ready(BASE, proc)
    now = ms()

    # ---------- data awal ----------
    for mid, hook, secret, chat in (
            ("m_wh", None, "polos", ("/discord", "/slack")),
            ("m_lama", "/ok-lama", "whsec_a", None),  # base64 rusak
            ("m_kosong", "/ok-kosong", None, None),
            ("m_hp", None, None, ("/discord-hp", None))):
        discord, slack = (p and u(p) for p in chat or (None, None))
        testdb.execute(
            "INSERT INTO merchants (id, name, email, password_hash, api_key, webhook_url, webhook_secret, "
            "discord_webhook_url, slack_webhook_url, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (mid, mid, f"{mid}@contoh.test", "x", "hashed:" + mid, hook and u(hook), secret,
             discord, slack, now))
        for mode, awalan in (("live", "qris_"), ("test", "qris_test_")):
            key = f"{awalan}webhook_{mid}"
            testdb.execute(
                "INSERT INTO api_keys (id, merchant_id, name, key, key_hash, key_prefix, key_last4, "
                "scopes, mode, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (f"k_{mode}_{mid}", mid, mode, f"hashed:{mode}_{mid}",
                 hashlib.sha256(key.encode()).hexdigest(), awalan, key[-4:],
                 "invoices:read,invoices:write,events:read", mode, now))
    for eid, mid, path, events, secret, prev, prev_exp in (
            ("ep_semua", "m_wh", "/ok-semua", "*", SEMUA, None, None),
            ("ep_saring", "m_wh", "/ok-saring", "payment.expired, payment.cancelled", SEMUA, None, None),
            # Dua ini hanya payment.paid agar batch 50 tidak menjadi 150 kiriman.
            ("ep_rotasi", "m_wh", "/ok-rotasi", "payment.paid", BARU, LAMA, now + HOUR),
            ("ep_basi", "m_wh", "/ok-basi", "payment.paid", BARU, LAMA, now - 1),
            ("ep_hp", "m_hp", "/ok-hp", "*", SEMUA, None, None)):
        testdb.execute(
            "INSERT INTO webhook_endpoints (id, merchant_id, url, secret, secret_prev, "
            "secret_prev_expires, events, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (eid, mid, u(path), secret, prev, prev_exp, events, now))
    for did, mid, name, online, seen in (
            ("d_m_wh", "m_wh", "HP", 1, now), ("d_m_lama", "m_lama", "HP", 1, now),
            ("d_m_kosong", "m_kosong", "HP", 1, now),
            ("h_mati", "m_hp", "HP Kasir", 0, now - HOUR),
            ("h_nama_panjang", "m_hp", None, 0, now - HOUR)):  # id > 8 karakter agar potongannya terlihat
        testdb.execute(
            "INSERT INTO devices (id, merchant_id, name, secret, paired_at, last_seen_at, online_state, "
            "revoked) VALUES (?,?,?,?,?,?,?,0)", (did, mid, name, HP_SECRET, now, seen, online))
    for iid, mid, payable, ref, desc, live in (
            ("inv_lunas", "m_wh", 10001, "ORD-1", "", 1),
            ("inv_batal", "m_wh", 10102, "BATAL", "", 1),
            ("inv_uji", "m_wh", 10203, "UJI-1", "", 0),
            ("inv_keterangan", "m_wh", 10304, "", "Kopi susu", 1),
            ("inv_tanpa_rujukan", "m_wh", 10405, "", "", 1),
            ("inv_kanal", "m_wh", 10506, "KANAL", "", 1),
            ("inv_putus", "m_wh", 10607, "PUTUS", "", 1),
            ("inv_lama", "m_lama", 20001, "", "", 1),
            ("inv_kosong", "m_kosong", 30001, "", "", 1),
            ("inv_hp", "m_hp", 40001, "", "", 1)):
        testdb.execute(
            "INSERT INTO invoices (id, merchant_id, amount, unique_code, payable, description, "
            "reference_id, livemode, status, created_at, expires_at) VALUES (?,?,?,?,?,?,?,?,'pending',?,?)",
            (iid, mid, payable - 1, 1, payable, desc, ref, live, now, now + HOUR))

    # ---------- A. percobaan pertama (tanpa cron) ----------
    out = kirim_event("d_m_wh", 10001)
    rs, hs = terkirim("/ok-semua", "inv_lunas")
    check("lunas terkirim", out == (200, ["paid"]) and len(rs) == len(hs) == 1
          and len(muatan("/ok-semua", "payment.paid")) == 1, (out, rs, hs))
    r, hit = rs[0], hs[0]
    h, p = hit["headers"], json.loads(hit["body"])
    check("lunas terkirim: id ada di api_events", len(testdb.query(
        "SELECT id FROM api_events WHERE id=? AND merchant_id='m_wh' AND type='payment.paid'",
        (p["id"],))) == 1, p)
    ts = h["webhook-timestamp"]
    check("header kiriman", hit["metode"] == "POST" and h["content-type"] == "application/json"
          and h["user-agent"] == "QRISTrack-Webhooks/1" and h["webhook-id"] == p["id"]
          and abs(int(ts) - hit["t"]) <= 10 and sah(hit, SEMUA) and h["x-kq-timestamp"] == ts
          and h["x-kq-signature"] == hmac.new(SEMUA.encode(), f"{ts}.".encode() + hit["body"],
                                              hashlib.sha256).hexdigest()
          and h["content-length"] == str(len(hit["body"])) and "transfer-encoding" not in h
          and h["accept-encoding"] == "identity"
          and hit["body"] == r["payload"].encode(), (hit, r["payload"]))
    check("baris delivered", r["status"] == "delivered" and r["status_code"] == 200
          and r["attempts"] == 1 and r["error"] == "" and 0 <= ms() - r["delivered_at"] <= 10_000, r)

    hs = [terkirim(path, "inv_lunas")[1] for path in ("/ok-rotasi", "/ok-basi")]
    check("rotasi secret", [len(x) for x in hs] == [1, 1] and sah(hs[0][0], BARU, LAMA)
          and sah(hs[1][0], BARU), hs)

    tanpa_lunas = penerima.hits("/ok-saring") == []
    s, j = api("/api/v2/invoices/inv_batal/cancel", "qris_webhook_m_wh")
    rs, hs = terkirim("/ok-saring", "inv_batal", "payment.cancelled")
    check("saring event", tanpa_lunas and s == 200 and len(rs) == len(hs) == 1
          and [x["type"] for x in muatan("/ok-saring")] == ["payment.cancelled"], (tanpa_lunas, s, j, rs, hs))

    for nama, hp, nominal, path, inv, kunci in (
            ("webhook_url lama", "d_m_lama", 20001, "/ok-lama", "inv_lama", b"whsec_a"),
            ("secret kosong", "d_m_kosong", 30001, "/ok-kosong", "inv_kosong", b"")):
        out = kirim_event(hp, nominal)
        rs, hs = terkirim(path, inv)
        check(nama, out == (200, ["paid"]) and len(rs) == len(hs) == 1 and sah(hs[0], kunci)
              and rs[0]["endpoint_id"] is None, (out, rs, hs))

    s, j = api("/api/v2/invoices/inv_uji/simulate", "qris_test_webhook_m_wh")
    rs, hs = terkirim("/ok-semua", "inv_uji")
    check("mode uji", s == 200 and len(rs) == len(hs) == 1
          and json.loads(hs[0]["body"])["livemode"] is False, (s, j, rs, hs))

    out = kirim_event("d_m_wh", *range(900_001, 900_051))
    Q50 = "SELECT status FROM webhook_deliveries WHERE merchant_id='m_wh' AND event_type='payment.unmatched'"
    tunggu(lambda: [r["status"] for r in testdb.query(Q50)] == ["delivered"] * 50, 30)
    st = [r["status"] for r in testdb.query(Q50)]
    wids = [h["headers"]["webhook-id"] for h in penerima.hits("/ok-semua")
            if json.loads(h["body"])["type"] == "payment.unmatched"]
    check("batch 50", out == (200, ["unmatched"] * 50) and st == ["delivered"] * 50
          and len(wids) == len(set(wids)) == 50, (out, st, len(wids)))

    # ---------- B. notifikasi (tanpa cron) ----------
    TEKS = [LUNAS.format("Rp10.001", "ORD-1"), LUNAS.format("Rp10.203", "UJI-1"),
            LUNAS.format("Rp10.304", "Kopi susu"), LUNAS.format("Rp10.405", "inv_tanp")]
    KANAL = (("Discord", "/discord", "content"), ("Slack", "/slack", "text"))
    for nama, path, kolom in KANAL:
        tunggu(lambda path=path: len(penerima.hits(path)) >= 2)
        check(f"{nama} lunas", muatan(path).count({kolom: TEKS[0]}) == 1
              and all((h["metode"], h["headers"]["content-type"]) == ("POST", "application/json")
                      for h in penerima.hits(path)),
              penerima.hits(path))
        check(f"{nama}: mode uji juga diberi tahu", muatan(path).count({kolom: TEKS[1]}) == 1, muatan(path))
    out = kirim_event("d_m_wh", 10304, 10405)
    for nama, path, kolom in KANAL:
        tunggu(lambda path=path: len(penerima.hits(path)) >= 4)
        check(f"{nama}: rujukan", out == (200, ["paid"] * 2)
              and all(muatan(path).count({kolom: t}) == 1 for t in TEKS[2:]), (out, muatan(path)))
        # Pembatalan dan 50 event tak cocok di bagian A tidak ikut tercatat.
        check(f"{nama}: tanpa notifikasi untuk batal dan tak cocok", len(penerima.hits(path)) == 4, muatan(path))

    testdb.execute("UPDATE merchants SET discord_webhook_url=? WHERE id='m_wh'", (u("/gagal"),))
    out = kirim_event("d_m_wh", 10506)
    rs, hs = terkirim("/ok-semua", "inv_kanal")
    tunggu(lambda: len(penerima.hits("/slack")) >= 5 and penerima.hits("/gagal"))
    check("kanal gagal tidak mengganggu", out == (200, ["paid"]) and len(rs) == len(hs) == 1
          and rs[0]["status"] == "delivered" and len(penerima.hits("/discord")) == 4
          and muatan("/slack")[4:] == [{"text": LUNAS.format("Rp10.506", "KANAL")}]
          and muatan("/gagal") == [{"content": LUNAS.format("Rp10.506", "KANAL")}],
          (out, rs, muatan("/slack"), muatan("/gagal")))

    if NEXT:  # after() jalan begitu klien putus; thread pekerja Python tidak bergantung pada klien
        try:
            # Pemicu tertunda jalan saat COMMIT: event sudah dicatat, tetapi belum terlihat koneksi lain.
            testdb.execute("CREATE FUNCTION tahan_commit() RETURNS trigger LANGUAGE plpgsql AS "
                           "$$ BEGIN PERFORM pg_sleep(2); RETURN NULL; END $$")
            testdb.execute("CREATE CONSTRAINT TRIGGER tahan_commit AFTER INSERT ON api_events "
                           "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION tahan_commit()")
            klien = http.client.HTTPConnection("127.0.0.1", PORT)
            body = isi_event(10607)
            klien.request("POST", EV, body.encode(), signed(EV, body))
            ditahan = tunggu(lambda: testdb.query("SELECT 1 FROM pg_stat_activity WHERE wait_event='PgSleep'"))
            klien.close()
            ditahan = ditahan and not testdb.query("SELECT 1 FROM webhook_deliveries WHERE invoice_id='inv_putus'")
            rs, hs = terkirim("/ok-semua", "inv_putus")

            def chat():  # Discord m_wh sudah dialihkan ke /gagal di atas
                return [h for h in penerima.hits("/gagal")
                        if json.loads(h["body"]) == {"content": LUNAS.format("Rp10.607", "PUTUS")}]
            tunggu(chat)
            check("klien putus sebelum commit", ditahan and len(rs) == len(hs) == 1 and len(chat()) == 1
                  and chat()[0]["headers"].get("user-agent") == "QRISTrack-Webhooks/1", (ditahan, rs, hs, chat()))
        finally:
            testdb.execute("DROP FUNCTION IF EXISTS tahan_commit CASCADE")

    # ---------- C. coba ulang ----------
    if NEXT:  # Python tidak punya route cron
        kirim_db("w_tutup", u("/ok-tutup"))
        lolos = cron_ditolak(BASE, None, "Bearer salah", "Bearer undefined", "Bearer ", "rahasia-cron-uji")
        s, _ = req("PUT", "/api/internal/cron", headers={"Authorization": "Bearer rahasia-cron-uji"})
        r = baris("w_tutup")
        check("cron tertutup", lolos == [] and s == 405 and r["attempts"] == 0
              and penerima.hits("/ok-tutup") == [], (lolos, s, r))

        with socket.socket() as sk:
            sk.bind(("127.0.0.1", 0))
            port2 = sk.getsockname()[1]
        env2 = dict(ENV, PORT=str(port2))
        del env2["CRON_SECRET"]
        proc2 = subprocess.Popen(testdb.server_cmd(), cwd=testdb.server_cwd(), env=env2,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            testdb.wait_ready(f"http://127.0.0.1:{port2}", proc2)
            lolos = cron_ditolak(f"http://127.0.0.1:{port2}", None, "Bearer undefined", "Bearer ")
            r = baris("w_tutup")
            check("cron tanpa CRON_SECRET", lolos == [] and r["attempts"] == 0
                  and penerima.hits("/ok-tutup") == [], (lolos, r))
        finally:
            proc2.terminate()
            proc2.wait(10)

    pool = ThreadPoolExecutor(1)
    kirim_db("w_diam", u("/diam"))
    diam = pool.submit(cron)
    tunggu(lambda: penerima.hits("/diam") or diam.done())  # sudah disewa: cron() berikut tidak ikut menunggu

    kirim_db("w_nanti", u("/ok-nanti"), due=ms() + HOUR)
    kirim_db("w_500", u("/gagal"))
    kirim_db("w_302", u("/pindah"))
    penerima.status = 500
    kirim_db("w_pulih", u("/ganti"))
    for n in range(9):
        kirim_db(f"w_jadwal_{n}", u("/gagal"), attempts=n)
    cron()
    r = hasil("w_500")
    check("gagal 500", r["status"] == "pending" and r["status_code"] == 500 and r["attempts"] == 1
          and r["error"] == "HTTP 500" and 55 <= jeda(r) <= 65, (jeda(r), r))
    for n in range(9):
        r = hasil(f"w_jadwal_{n}", n + 1)
        check(f"jadwal penuh: percobaan {n + 1}", r["attempts"] == n + 1 and r["status_code"] == 500
              and (r["status"] == "failed" if n == 8 else r["status"] == "pending"
                   and abs(jeda(r) - JEDA[n]) <= 5), (jeda(r), r))
    r = hasil("w_302")
    check("302 tidak diikuti", r["status"] == "pending" and r["status_code"] == 302 and r["error"] == "HTTP 302"
          and penerima.hits("/pindah") and penerima.hits("/tujuan") == [], r)

    r = hasil("w_pulih")
    gagal_dulu = (r["status"], r["status_code"], r["error"]) == ("pending", 500, "HTTP 500")
    penerima.status = 200
    tempo("w_pulih", ms())
    kirim_db("w_rusak", u("/ok-rusak"), payload="bukan json")
    kirim_db("w_hapus", u("/ok-hapus"), endpoint_id="hilang")
    kirim_db("w_tolak", "http://127.0.0.1:1/")
    cron()
    r = hasil("w_pulih", 2)
    check("pulih", gagal_dulu and r["status"] == "delivered" and r["status_code"] == 200
          and r["attempts"] == 2 and r["error"] == "", (gagal_dulu, r))
    r, hs = hasil("w_rusak"), penerima.hits("/ok-rusak")
    check("payload bukan JSON", r["status"] == "delivered" and hs and hs[0]["body"] == b"bukan json"
          and hs[0]["headers"]["webhook-id"] == "w_rusak" and sah(hs[0], "polos"), (r, hs))
    r, hs = hasil("w_hapus"), penerima.hits("/ok-hapus")
    check("endpoint terhapus", r["status"] == "delivered" and hs and sah(hs[0], "polos"), (r, hs))
    r = hasil("w_tolak")
    check("koneksi ditolak", r["status"] == "pending" and r["status_code"] == 0 and r["attempts"] == 1
          and 1 <= len(r["error"]) <= 200, r)

    diam.result()
    r = hasil("w_diam", detik=30)
    detik = jeda(r) - JEDA[0]  # dari tiba di penerima sampai hasilnya tercatat
    check("waktu habis", r["status"] == "pending" and r["status_code"] == 0 and r["attempts"] == 1
          and "timed out" in r["error"].lower() and 14 <= detik <= 25, (detik, r))

    for n in range(45):
        kirim_db(f"w_antre_{n}", u("/ok-antre"))
    cron()
    QA = "SELECT status, attempts FROM webhook_deliveries WHERE id LIKE 'w_antre_%'"
    tunggu(lambda: all(r["status"] == "delivered" for r in testdb.query(QA)), 30)
    wids = sorted(h["headers"]["webhook-id"] for h in penerima.hits("/ok-antre"))
    check("antrean 45", testdb.query(QA) == [{"status": "delivered", "attempts": 1}] * 45
          and wids == sorted(f"evt_w_antre_{n}" for n in range(45)), (testdb.query(QA), wids))
    r = baris("w_nanti")  # beberapa putaran sudah lewat sejak baris ini dibuat
    check("belum jatuh tempo", r["status"] == "pending" and r["attempts"] == 0
          and penerima.hits("/ok-nanti") == [], r)

    # ---------- D. penjaga SSRF ----------
    SSRF = (("alamat privat ditolak", "https://10.0.0.5/"),
            ("alamat privat ditolak", "https://169.254.169.254/latest"),
            ("alamat privat ditolak", "https://100.64.0.1/"),
            ("alamat privat ditolak", "https://[fd00::1]/"),
            ("alamat privat ditolak", "https://224.0.0.1/"),
            ("hanya HTTPS yang diizinkan", "http://10.0.0.5/"),
            ("skema tidak didukung", "ftp://contoh.id/"),
            ("DNS gagal", "https://tidak-ada.invalid/"))
    for n, (_, url) in enumerate(SSRF):
        kirim_db(f"w_ssrf_{n}", url)
    cron()
    for n, (alasan, url) in enumerate(SSRF):
        r = hasil(f"w_ssrf_{n}")
        check(f"{alasan}: {url}", r["status"] == "pending" and r["status_code"] == 0
              and r["attempts"] == 1 and r["error"] == alasan, r)

    # ---------- E. HP offline ----------
    def offline(n):
        """Tunggu lalu periksa: tepat n device.offline per HP, di log, webhook, dan Discord."""
        tunggu(lambda: len(penerima.hits("/ok-hp")) >= 2 * n and len(penerima.hits("/discord-hp")) >= 2 * n)
        hp = ["h_mati"] * n + ["h_nama_panjang"] * n
        log = [json.loads(r["data"])["data"]["device"]["id"] for r in testdb.query(
            "SELECT data FROM api_events WHERE merchant_id='m_hp' AND type='device.offline'")]
        hook = [p["data"]["device"]["id"] for p in muatan("/ok-hp", "device.offline")]
        chat = [p["content"] for p in muatan("/discord-hp")]
        state = [r["online_state"] for r in testdb.query("SELECT online_state FROM devices WHERE merchant_id='m_hp'")]
        return (sorted(log) == sorted(hook) == hp and state == [0, 0] and len(penerima.hits("/ok-hp")) == 2 * n
                and sorted(chat) == [OFFLINE.format("HP Kasir")] * n + [OFFLINE.format("h_nama_p")] * n,
                (log, hook, chat, state))

    HIDUP = "UPDATE devices SET online_state=1 WHERE merchant_id='m_hp'"
    testdb.execute(HIDUP)
    cron()
    check("HP offline: satu kejadian per HP", *offline(1))
    cron()
    check("HP offline: sapuan berikutnya tidak menambah", *offline(1))
    testdb.execute(HIDUP)
    cron_paralel(4)
    check("sapuan bersamaan", *offline(2))

    if NEXT:  # di Python kegagalan pekerja hanya masuk log
        testdb.execute(HIDUP)
        testdb.execute("UPDATE devices SET last_seen_at=0 WHERE id IN ('d_m_lama','d_m_kosong')")
        kirim_db("w_sebagian", u("/ok-sebagian"))
        try:
            testdb.execute("CREATE FUNCTION tolak_hp() RETURNS trigger LANGUAGE plpgsql AS "
                           "$$ BEGIN RAISE EXCEPTION 'ditolak pemicu uji'; END $$")
            testdb.execute("CREATE TRIGGER tolak_hp BEFORE UPDATE ON devices FOR EACH ROW "
                           "WHEN (NEW.merchant_id='m_hp') EXECUTE FUNCTION tolak_hp()")
            s, b = req("GET", "/api/internal/cron", headers={"Authorization": "Bearer rahasia-cron-uji"})
        finally:
            testdb.execute("DROP FUNCTION IF EXISTS tolak_hp CASCADE")
            testdb.execute("UPDATE devices SET online_state=0 WHERE merchant_id='m_hp'")  # pemicu membatalkan sapuan
        r = baris("w_sebagian")
        lain = testdb.query("SELECT online_state FROM devices WHERE id IN ('d_m_lama','d_m_kosong')")
        check("satu pekerjaan gagal: 500, sisanya tetap selesai",
              s == 500 and json.loads(b) == {"code": "cron_failed", "message": "hp_offline"}
              and r["status"] == "delivered" and lain == [{"online_state": 0}] * 2, (s, b, r, lain))

    # ---------- F. retensi (data sama dengan test_e2e.py) ----------
    for sql, isi in (
            ("INSERT INTO seen_signatures (device_id, signature, seen_at) VALUES ('d',?,?)",
             (("lama", 31), ("baru", 0))),
            ("INSERT INTO idempotency_keys (merchant_id, key, request_hash, response_status, response_body, "
             "created_at) VALUES ('m',?,'h',200,'{}',?)", (("lama", 8), ("baru", 0))),
            ("INSERT INTO events (id, merchant_id, received_at) VALUES (?,'m',?)",
             (("e-lama", 181), ("e-baru", 0))),
            ("INSERT INTO api_events (id, merchant_id, type, livemode, data, created_at) "
             "VALUES (?,'m','payment.paid',1,'{}',?)", (("a-lama", 181), ("a-baru", 0))),
            ("INSERT INTO contact_messages (name, email, message, created_at) VALUES ('X',?,'halo',?)",
             (("x@x.id", 400),))):
        for kunci, hari in isi:
            testdb.execute(sql, (kunci, now - hari * HARI))
    for wid, status, hari in (("w-lama-ok", "delivered", 91), ("w-lama-gagal", "failed", 91),
                              ("w-lama-pending", "pending", 91), ("w-baru", "delivered", 0)):
        # Jatuh tempo nanti: yang diuji umur baris, bukan pengirimannya.
        testdb.execute(
            "INSERT INTO webhook_deliveries (id, merchant_id, event_type, url, payload, status, "
            "next_retry_at, created_at) VALUES (?,'m','payment.paid','https://x','{}',?,?,?)",
            (wid, status, now + HOUR, now - hari * HARI))
    j = cron(retensi=True)
    if NEXT:
        check("retensi: jumlah terhapus", j["ok"] is True and j["retensi"] == {
            "seen_signatures": 1, "idempotency_keys": 1, "webhook_deliveries": 2, "events": 1, "api_events": 1}, j)
    for nama, sql, sisa in (
            ("seen_signatures", "SELECT signature AS k FROM seen_signatures WHERE device_id='d'", ["baru"]),
            ("idempotency_keys", "SELECT key AS k FROM idempotency_keys WHERE merchant_id='m'", ["baru"]),
            ("webhook_deliveries: pending tua tetap ada",
             "SELECT id AS k FROM webhook_deliveries WHERE merchant_id='m'", ["w-baru", "w-lama-pending"]),
            ("events", "SELECT id AS k FROM events WHERE merchant_id='m'", ["e-baru"]),
            ("api_events", "SELECT id AS k FROM api_events WHERE merchant_id='m'", ["a-baru"]),
            ("contact_messages: tidak dihapus", "SELECT email AS k FROM contact_messages", ["x@x.id"])):
        ada = sorted(r["k"] for r in testdb.query(sql))
        check(f"retensi {nama}", ada == sisa, ada)
    if NEXT:
        testdb.execute("UPDATE webhook_deliveries SET status='failed' WHERE id='w-lama-pending'")
        with testdb._pg(testdb.SUITE) as c:  # "Kirim ulang" belum di-commit saat sapuan berjalan
            c.execute("UPDATE webhook_deliveries SET status='pending' WHERE id='w-lama-pending'")
            cron(retensi=True)
        ada = testdb.query("SELECT status FROM webhook_deliveries WHERE id='w-lama-pending'")
        check("retensi: kirim ulang bersamaan tidak terhapus", ada == [{"status": "pending"}], ada)

    # ---------- G. tanpa dobel ----------
    kirim_db("w_sewa", u("/ok-sewa"), due=ms() + 100_000)
    for n in range(30):
        kirim_db(f"w_lambat_{n}", u("/lambat"))
    cron_paralel(4)
    QL = "SELECT status, attempts FROM webhook_deliveries WHERE id LIKE 'w_lambat_%'"
    tunggu(lambda: all(r["status"] == "delivered" for r in testdb.query(QL)), 30)
    wids = sorted(h["headers"]["webhook-id"] for h in penerima.hits("/lambat"))
    check("banyak pekerja satu kiriman", wids == sorted(f"evt_w_lambat_{n}" for n in range(30))
          and testdb.query(QL) == [{"status": "delivered", "attempts": 1}] * 30, (len(wids), wids, testdb.query(QL)))

    r = baris("w_sewa")
    check("sewa dihormati", r["status"] == "pending" and r["attempts"] == 0
          and penerima.hits("/ok-sewa") == [], r)
    tempo("w_sewa", ms() - 1000)
    cron()
    r = hasil("w_sewa")
    check("sewa habis dikirim ulang", r["status"] == "delivered" and r["attempts"] == 1
          and len(penerima.hits("/ok-sewa")) == 1, r)

    kirim_db("w_ulang", u("/lama"))
    pertama = pool.submit(cron)
    tunggu(lambda: penerima.hits("/lama"))
    time.sleep(1)
    di_tengah = len(penerima.hits("/lama")) == 1 and baris("w_ulang")["attempts"] == 0
    testdb.execute("UPDATE webhook_deliveries SET status='pending', attempts=0, next_retry_at=? "
                   "WHERE id='w_ulang'", (ms(),))
    cron()
    pertama.result()
    tunggu(lambda: len(penerima.hits("/lama")) >= 2 and baris("w_ulang")["status"] == "delivered", 15)
    # Hasil 500 kiriman pertama tiba 3 detik setelah hit-nya dan tidak boleh menimpa yang baru.
    time.sleep(max(0, penerima.hits("/lama")[0]["t"] + 5 - time.time()))
    r = baris("w_ulang")
    check("kirim ulang di tengah kiriman", di_tengah and len(penerima.hits("/lama")) == 2
          and r["status"] == "delivered" and r["attempts"] == 1 and r["status_code"] == 200
          and r["error"] == "", (di_tengah, len(penerima.hits("/lama")), r))

    if NEXT:
        # Sisa bagian C yang jatuh tempo lagi (mis. /diam) akan menahan pekerja Python 15 detik.
        testdb.execute("UPDATE webhook_deliveries SET next_retry_at=? WHERE status='pending'", (ms() + HOUR,))
        for n in range(20):
            testdb.execute(
                "INSERT INTO invoices (id, merchant_id, amount, unique_code, payable, status, created_at, "
                "expires_at) VALUES (?,'m_wh',?,1,?,'pending',?,?)",
                (f"inv_campur_{n}", 50_000 + n, 50_001 + n, ms(), ms() + HOUR))
        pekerja = subprocess.Popen([sys.executable, "-c", "import webhooks; webhooks.run_forever()"],
                                   cwd=os.path.dirname(os.path.abspath(__file__)), env=ENV,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            kirim_db("w_siap", u("/ok-siap"))  # tanpa cron() hanya pekerja Python yang bisa mengirimnya
            siap = hasil("w_siap", detik=30)["status"] == "delivered"
            for n in range(60):
                kirim_db(f"w_campur_{n}", u("/lambat"))

            def campur():
                return testdb.query("SELECT url, payload, status, attempts FROM webhook_deliveries "
                                    "WHERE id LIKE 'w_campur_%' OR invoice_id LIKE 'inv_campur_%'")
            with ThreadPoolExecutor(3) as ex:
                putaran = [ex.submit(cron) for _ in range(3)]
                out = kirim_event("d_m_wh", *range(50_001, 50_021))
                for t in putaran:
                    t.result()
            tunggu(lambda: all(r["status"] == "delivered" for r in campur()), 40)
            rs = campur()
            # 60 baris ke /lambat, lalu 20 payment.paid ke tiga endpoint m_wh yang menerimanya.
            harap = sorted((r["url"], json.loads(r["payload"])["id"]) for r in rs)
            ids = {i for _, i in harap}
            tiba = sorted((u(p), h["headers"]["webhook-id"]) for p, h in penerima.catatan
                          if h["headers"].get("webhook-id") in ids)
            check("server Python dan Next.js berbagi database", siap and pekerja.poll() is None
                  and out == (200, ["paid"] * 20) and len(rs) == 60 + 20 * 3 and tiba == harap
                  and all((r["status"], r["attempts"]) == ("delivered", 1) for r in rs),
                  (siap, pekerja.poll(), out, len(rs), len(tiba), [r for r in rs if r["status"] != "delivered"][:3]))
        finally:
            pekerja.terminate()
            pekerja.wait(10)

    # ---------- H. status tagihan dan antrean webhook satu transaksi ----------
    if NEXT:  # Python meng-commit status lebih dulu, baru mencatat event
        for iid, payable, ref in (("inv_gagal", 60001, "GAGAL"), ("inv_gagal_api", 60002, "GAGAL-API"),
                                  ("inv_rollback", 60003, "ROLLBACK"), ("inv_gagal_lunas", 60004, "GAGAL-LUNAS")):
            testdb.execute(
                "INSERT INTO invoices (id, merchant_id, amount, unique_code, payable, reference_id, status, "
                "created_at, expires_at) VALUES (?,'m_wh',?,1,?,?,'pending',?,?)",
                (iid, payable - 1, payable, ref, ms(), ms() + HOUR))

        def status(inv):
            return testdb.query("SELECT status FROM invoices WHERE id=?", (inv,))[0]["status"]

        def tercatat(inv, tipe="payment.paid"):
            semua = testdb.query("SELECT data FROM api_events WHERE merchant_id='m_wh' AND type=?", (tipe,))
            return [r for r in semua if json.loads(r["data"])["data"]["invoice"]["id"] == inv]

        def event_hp(nominal):
            return testdb.query("SELECT outcome FROM events WHERE id=?", (f"m_wh:ev-{nominal}",))

        def tandai_lunas():
            jalur = "/v1/listener/invoices/inv_gagal_lunas/mark-paid"
            return req("POST", jalur, b"", signed(jalur, "", device="d_m_wh"))[0]

        try:
            testdb.execute("ALTER TABLE api_events RENAME TO api_events_x")
            gagal = kirim_event("d_m_wh", 60001)
            sisa = (status("inv_gagal"), event_hp(60001))
            gagal_api = req("POST", "/api/v2/invoices/inv_gagal_api/cancel", b"",
                            {"X-API-Key": "qris_webhook_m_wh"})[0]
            sisa_api = status("inv_gagal_api")
            gagal_lunas = tandai_lunas()
            sisa_lunas = status("inv_gagal_lunas")
        finally:
            testdb.execute("ALTER TABLE api_events_x RENAME TO api_events")
        out = kirim_event("d_m_wh", 60001)
        rs, hs = terkirim("/ok-semua", "inv_gagal")
        check("gagal mencatat event tidak menghilangkan webhook",
              gagal[0] == 500 and sisa == ("pending", []) and out == (200, ["paid"])
              and len(tercatat("inv_gagal")) == len(rs) == len(hs) == 1, (gagal, sisa, out, rs, hs))
        s, j = api("/api/v2/invoices/inv_gagal_api/cancel", "qris_webhook_m_wh")
        rs, hs = terkirim("/ok-semua", "inv_gagal_api", "payment.cancelled")
        check("gagal mencatat event: batal lewat API tetap bisa diulang",
              gagal_api == 500 and sisa_api == "pending" and s == 200
              and len(tercatat("inv_gagal_api", "payment.cancelled")) == len(rs) == len(hs) == 1,
              (gagal_api, sisa_api, s, j, rs, hs))
        s = tandai_lunas()
        rs, hs = terkirim("/ok-semua", "inv_gagal_lunas")
        check("gagal mencatat event: tandai lunas tetap bisa diulang",
              gagal_lunas == 500 and sisa_lunas == "pending" and s == 200
              and len(tercatat("inv_gagal_lunas")) == len(rs) == len(hs) == 1,
              (gagal_lunas, sisa_lunas, s, rs, hs))

        def kiriman():
            return testdb.query("SELECT id FROM webhook_deliveries WHERE invoice_id='inv_rollback'")

        def hit():
            return [h for _, h in penerima.catatan if b"inv_rollback" in h["body"]]

        def chat():  # Discord m_wh dialihkan ke /gagal di bagian B
            return [p for p in muatan("/gagal") + muatan("/slack")
                    if LUNAS.format("Rp60.003", "ROLLBACK") in p.values()]

        try:
            # Pemicu tertunda gagal saat COMMIT, sesudah after() dijadwalkan.
            testdb.execute("CREATE FUNCTION batalkan_commit() RETURNS trigger LANGUAGE plpgsql AS "
                           "$$ BEGIN RAISE EXCEPTION 'ditolak pemicu uji'; END $$")
            testdb.execute("CREATE CONSTRAINT TRIGGER batalkan_commit AFTER INSERT ON api_events "
                           "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION batalkan_commit()")
            gagal = kirim_event("d_m_wh", 60003)
            time.sleep(6)  # dispatchEvent menyerah sesudah kira-kira 5 detik
            sisa = (status("inv_rollback"), event_hp(60003), tercatat("inv_rollback"), kiriman(), hit(), chat())
        finally:
            testdb.execute("DROP FUNCTION IF EXISTS batalkan_commit CASCADE")
        out = kirim_event("d_m_wh", 60003)
        rs, hs = terkirim("/ok-semua", "inv_rollback")
        tunggu(lambda: len(chat()) >= 2)
        check("transaksi batal setelah dijadwalkan tidak mengirim",
              gagal[0] == 500 and sisa == ("pending", [], [], [], [], []) and out == (200, ["paid"])
              and len(rs) == len(hs) == 1 and len(chat()) == 2, (gagal, sisa, out, rs, hs, chat()))

    print(f"Semua {len(PASS)} pemeriksaan lolos.")
finally:
    proc.terminate()
    proc.wait(10)
    penerima.shutdown()
    penerima.server_close()
