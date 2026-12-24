"""Tes unit security (sesi, HMAC device, API key) dan webhooks (SSRF, tanda tangan,
percobaan ulang) memakai SQLite sementara dan penerima HTTP lokal. Hanya mode SQLite."""
import base64
import hashlib
import hmac
import io
import json
import os
import tempfile
import threading
import time
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_TMP = tempfile.mkdtemp(prefix="qris-unit-")
os.environ.pop("DATABASE_URL", None)
os.environ["DB_PATH"] = os.path.join(_TMP, "unit.db")
os.environ["BACKUP_DIR"] = os.path.join(_TMP, "backups")
os.environ["BACKUP_INTERVAL_HOURS"] = "0"
os.environ.pop("OPERATOR_EMAIL", None)
os.environ.pop("ALLOW_LOCAL_WEBHOOKS", None)

import db
import notify
import security
import services
import webhooks

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK  " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


def raises(fn, status, code):
    try:
        fn()
    except security.ApiError as e:
        return (e.status, e.code) == (status, code)
    return False


C = db.conn()  # conn() menyiapkan skema; db.init() menutup koneksi thread ini


WSEC = "whsec_dW5pdA=="


def add_merchant(mid, email, created, api_key=None, prev=None, prev_exp=None):
    C.execute(
        "INSERT INTO merchants (id,name,email,password_hash,api_key,api_key_hash,"
        "api_key_prev_hash,api_key_prev_expires,webhook_secret,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (mid, "Toko " + mid, email, "x", "hashed:" + mid,
         db.hash_api_key(api_key) if api_key else "",
         db.hash_api_key(prev) if prev else "", prev_exp, WSEC, created))
    C.commit()


KEY, OLD = "qris_kunci-utama-uji", "qris_kunci-lama-uji"
add_merchant("m1", "a@x.id", 1, api_key=KEY, prev=OLD, prev_exp=db.now_ms() + 60_000)
add_merchant("m2", "b@x.id", 2)
add_merchant("m3", "c@x.id", 3, prev=OLD + "2", prev_exp=db.now_ms() - 1000)

# ---- security: touch_key_used ----
security.touch_key_used("main", "m1")
t1 = C.execute("SELECT api_key_last_used_at v FROM merchants WHERE id='m1'").fetchone()["v"]
check("touch main: last_used terisi", t1 is not None and abs(t1 - db.now_ms()) < 5000)
C.execute("UPDATE merchants SET api_key_last_used_at=1 WHERE id='m1'"); C.commit()
security.touch_key_used("main", "m1")
check("touch main: dibatasi 1x per menit",
      C.execute("SELECT api_key_last_used_at v FROM merchants WHERE id='m1'").fetchone()["v"] == 1)
C.execute("INSERT INTO api_keys (id,merchant_id,key,created_at) VALUES ('k1','m1','hashed:k1',1)"); C.commit()
security.touch_key_used("key", "k1")
check("touch key: api_keys.last_used_at terisi",
      C.execute("SELECT last_used_at v FROM api_keys WHERE id='k1'").fetchone()["v"] is not None)

# ---- security: sesi ----
tok, csrf = security.create_session("m1")
check("sesi: token dan csrf berbeda", tok != csrf and len(tok) > 30)
s = security.get_session(tok)
check("sesi: baris + nama merchant", s["merchant_id"] == "m1" and s["merchant_name"] == "Toko m1" and s["csrf"] == csrf)
check("sesi: merchant pertama = operator", s["is_operator"])
tok2, _ = security.create_session("m2")
check("sesi: merchant kedua bukan operator", not security.get_session(tok2)["is_operator"])
os.environ["OPERATOR_EMAIL"] = "b@x.id"
check("sesi: OPERATOR_EMAIL menggeser operator", security.get_session(tok2)["is_operator"]
      and not security.get_session(tok)["is_operator"])
os.environ.pop("OPERATOR_EMAIL")
check("sesi: None dan token asing", security.get_session(None) is None and security.get_session("nope") is None)
C.execute("UPDATE sessions SET expires_at=? WHERE token=?", (db.now_ms() - 1, tok2)); C.commit()
check("sesi kedaluwarsa: ditolak", security.get_session(tok2) is None)
check("sesi kedaluwarsa: barisnya dihapus",
      C.execute("SELECT COUNT(*) n FROM sessions WHERE token=?", (tok2,)).fetchone()["n"] == 0)
security.delete_session(tok)
check("logout: sesi hilang", security.get_session(tok) is None)

# ---- security: auth_api_key ----
check("api key hilang 401", raises(lambda: security.auth_api_key({}), 401, "api_key_missing"))
check("api key salah 401", raises(lambda: security.auth_api_key({"X-API-Key": "qris_x"}), 401, "api_key_invalid"))
check("api key utama dikenali", security.auth_api_key({"X-API-Key": KEY})["id"] == "m1")
check("api key lama dalam masa tenggang", security.auth_api_key({"X-API-Key": OLD})["id"] == "m1")
check("api key lama lewat tenggang ditolak",
      raises(lambda: security.auth_api_key({"X-API-Key": OLD + "2"}), 401, "api_key_invalid"))

# ---- security: auth_device (HMAC + anti-replay) ----
SECRET = b"rahasia-device"
C.execute("INSERT INTO devices (id,merchant_id,secret,paired_at) VALUES ('d1','m1',?,1)", (SECRET,))
C.execute("INSERT INTO devices (id,merchant_id,secret,paired_at,revoked) VALUES ('d2','m1',?,1,1)", (SECRET,))
C.commit()


def sign(body=b'{"a":1}', ts=None, dev="d1", path="/v1/events", method="POST"):
    ts = str(int(time.time()) if ts is None else ts)
    mac = hmac.new(SECRET, f"{ts}\n{method}\n{path}\n{body.decode()}".encode(), hashlib.sha256).hexdigest()
    return {"X-KQ-Device": dev, "X-KQ-Timestamp": ts, "X-KQ-Signature": mac}, body


def call(h, body, path="/v1/events", method="POST"):
    return lambda: security.auth_device(h, method, path, body)


h, b = sign()
check("device sah dikembalikan", security.auth_device(h, "POST", "/v1/events", b)["id"] == "d1")
check("replay: tanda tangan sama ditolak", raises(call(h, b), 401, "signature_invalid"))
check("replay: satu baris seen_signatures",
      C.execute("SELECT COUNT(*) n FROM seen_signatures WHERE device_id='d1'").fetchone()["n"] == 1)
h, b = sign(dev="d9")
check("device tak dikenal 401", raises(call(h, b), 401, "device_unknown"))
h, b = sign(dev="d2")
check("device dicabut 403", raises(call(h, b), 403, "device_revoked"))
h, b = sign(); h["X-KQ-Timestamp"] = "abc"
check("timestamp bukan angka 401", raises(call(h, b), 401, "signature_invalid"))
h, b = sign(ts=int(time.time()) - 301)
check("timestamp lewat jendela 300 detik 401", raises(call(h, b), 401, "signature_invalid"))
h, _ = sign(b"ok")
check("body bukan UTF-8 401", raises(call(h, b"\xff\xfe"), 401, "signature_invalid"))
h, b = sign(b"lain")
check("body diubah: tanda tangan salah 401", raises(call(h, b"palsu"), 401, "signature_invalid"))
h, b = sign(b"x"); h["X-KQ-Signature"] = "\u00e9" * 64
check("tanda tangan non-ASCII 401 (bukan 500)", raises(call(h, b), 401, "signature_invalid"))
h, b = sign(b"y")
check("path berbeda: tanda tangan salah", raises(call(h, b, path="/v1/lain"), 401, "signature_invalid"))

# ---- webhooks: kunci dan secret ----
check("kunci whsec_ di-decode base64", webhooks._signing_key("whsec_dW5pdA==") == b"unit")
check("kunci whsec_ rusak dipakai apa adanya", webhooks._signing_key("whsec_a") == b"whsec_a")
check("kunci polos", webhooks._signing_key("polos") == b"polos")
C.execute("INSERT INTO webhook_endpoints (id,merchant_id,url,secret,secret_prev,secret_prev_expires,created_at) "
          "VALUES ('e1','m1','http://x','S1','S0',?,1)", (db.now_ms() + 60_000,))
C.execute("INSERT INTO webhook_endpoints (id,merchant_id,url,secret,secret_prev,secret_prev_expires,created_at) "
          "VALUES ('e2','m1','http://x','S2','S1',?,1)", (db.now_ms() - 1,))
C.commit()
check("secret: endpoint + sebelumnya selama tenggang", webhooks._secrets_for({"endpoint_id": "e1", "merchant_id": "m1"}) == ["S1", "S0"])
check("secret: sebelumnya kedaluwarsa dibuang", webhooks._secrets_for({"endpoint_id": "e2", "merchant_id": "m1"}) == ["S2"])
check("secret: tanpa endpoint pakai secret merchant",
      webhooks._secrets_for({"endpoint_id": None, "merchant_id": "m1"}) == ["whsec_dW5pdA=="])
check("secret: endpoint hilang jatuh ke merchant",
      webhooks._secrets_for({"endpoint_id": "zzz", "merchant_id": "m1"}) == ["whsec_dW5pdA=="])
check("secret: merchant tak ada", webhooks._secrets_for({"endpoint_id": None, "merchant_id": "zzz"}) == [""])

# ---- webhooks: penjaga SSRF ----
ub = webhooks._url_blocked
check("skema ftp ditolak", ub("ftp://x.id/") == "skema tidak didukung")
check("loopback ditolak secara bawaan", ub("http://127.0.0.1:9/") == "alamat loopback ditolak")
check("http non-loopback ditolak", ub("http://contoh.id/") == "hanya HTTPS yang diizinkan")
os.environ["ALLOW_LOCAL_WEBHOOKS"] = "1"
check("loopback boleh dengan ALLOW_LOCAL_WEBHOOKS=1", ub("http://localhost:9/") == "" and ub("http://[::1]:9/") == "")
os.environ.pop("ALLOW_LOCAL_WEBHOOKS")
check("IP privat ditolak", ub("https://10.0.0.5/") == "alamat privat ditolak")
check("link-local (metadata cloud) ditolak", ub("https://169.254.169.254/") == "alamat privat ditolak")
check("CGNAT ditolak", ub("https://100.64.0.1/") == "alamat privat ditolak")
check("multicast ditolak", ub("https://224.0.0.1/") == "alamat privat ditolak")
check("rentang fake-IP 198.18/15 diizinkan", ub("https://198.18.0.7/") == "")
check("IP publik diizinkan", ub("https://8.8.8.8/") == "")
_orig_gai = webhooks.socket.getaddrinfo


def _gagal(*a, **k):
    raise OSError("tanpa DNS")


webhooks.socket.getaddrinfo = _gagal
check("DNS gagal ditolak", ub("https://contoh.id/") == "DNS gagal")
webhooks.socket.getaddrinfo = _orig_gai

# ---- webhooks: pengiriman ke penerima lokal ----
HITS = []
REPLY = {"status": 200}


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        HITS.append({"headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        self.send_response(REPLY["status"])
        if REPLY["status"] == 302:
            self.send_header("Location", "http://127.0.0.1:1/dalam")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/hook"
os.environ["ALLOW_LOCAL_WEBHOOKS"] = "1"


def add_delivery(did, url=URL, payload=None, endpoint="e1", attempts=0, due=0):
    payload = json.dumps({"id": "evt_" + did, "type": "payment.paid"}) if payload is None else payload
    C.execute("INSERT INTO webhook_deliveries (id,merchant_id,event_type,url,payload,endpoint_id,attempts,"
              "next_retry_at,created_at) VALUES (?,?,?,?,?,?,?,?,1)",
              (did, "m1", "payment.paid", url, payload, endpoint, attempts, due))
    C.commit()


def row(did):
    return C.execute("SELECT * FROM webhook_deliveries WHERE id=?", (did,)).fetchone()


add_delivery("w1")
REPLY["status"] = 200
code, err = webhooks._deliver(row("w1"))
hit = HITS[-1]
check("deliver 200 sukses", (code, err) == (200, ""))
hd, ts = hit["headers"], hit["headers"]["webhook-timestamp"]
check("header: webhook-id dari payload", hd["webhook-id"] == "evt_w1")
good = [
    "v1," + base64.b64encode(hmac.new(webhooks._signing_key(s), f"evt_w1.{ts}.".encode() + hit["body"],
                                      hashlib.sha256).digest()).decode() for s in ("S1", "S0")]
check("tanda tangan Standard Webhooks: dua secret masa tenggang", hd["webhook-signature"].split(" ") == good)
legacy = hmac.new(b"S1", f"{ts}.".encode() + hit["body"], hashlib.sha256).hexdigest()
check("header legacy X-KQ-Signature", hd["x-kq-signature"] == legacy and hd["x-kq-timestamp"] == ts)
check("body terkirim utuh", json.loads(hit["body"])["type"] == "payment.paid")
add_delivery("w2", payload="bukan json")
webhooks._deliver(row("w2"))
check("payload bukan JSON: webhook-id jatuh ke id baris", HITS[-1]["headers"]["webhook-id"] == "w2")
REPLY["status"] = 500
check("deliver 500 dilaporkan", webhooks._deliver(row("w1")) == (500, "HTTP 500"))
REPLY["status"] = 302
check("redirect tidak diikuti (302 = gagal)", webhooks._deliver(row("w1")) == (302, "HTTP 302"))
n_hits = len(HITS)
add_delivery("w3", url="http://127.0.0.1:1/x")
code, err = webhooks._deliver(row("w3"))
check("koneksi ditolak: status 0 dan pesan galat", code == 0 and err and len(err) <= 200, err)
os.environ.pop("ALLOW_LOCAL_WEBHOOKS")
add_delivery("w4")
check("URL terblokir: tidak ada permintaan keluar",
      webhooks._deliver(row("w4")) == (0, "alamat loopback ditolak") and len(HITS) == n_hits)
os.environ["ALLOW_LOCAL_WEBHOOKS"] = "1"

# ---- webhooks: _tick (jadwal ulang, sukses, gagal permanen) ----
for i in ("w1", "w2", "w3", "w4"):
    C.execute("UPDATE webhook_deliveries SET next_retry_at=9999999999999 WHERE id=?", (i,))
C.commit()
REPLY["status"] = 200
add_delivery("t_ok")
add_delivery("t_retry", url=URL + "?gagal")
add_delivery("t_mati", attempts=len(webhooks.RETRY_DELAYS))
add_delivery("t_nanti", due=db.now_ms() + 3_600_000)
C.execute("UPDATE webhook_deliveries SET url=? WHERE id='t_retry'", ("http://127.0.0.1:1/x",)); C.commit()
C.execute("UPDATE webhook_deliveries SET url=? WHERE id='t_mati'", ("http://127.0.0.1:1/x",)); C.commit()
before = db.now_ms()
webhooks._tick()
r = row("t_ok")
check("tick: sukses -> delivered", (r["status"], r["status_code"], r["attempts"]) == ("delivered", 200, 1) and r["delivered_at"])
r = row("t_retry")
check("tick: gagal -> tetap pending, percobaan 1, jeda 60 detik",
      r["status"] == "pending" and r["attempts"] == 1 and r["status_code"] == 0
      and before + 59_000 <= r["next_retry_at"] <= db.now_ms() + 61_000 and r["error"])
r = row("t_mati")
check("tick: percobaan habis -> failed", r["status"] == "failed" and r["attempts"] == len(webhooks.RETRY_DELAYS) + 1)
r = row("t_nanti")
check("tick: belum jatuh tempo tidak disentuh", r["status"] == "pending" and r["attempts"] == 0)

# ---- webhooks: _tick menyewa baris sebelum mengirim ----
real_deliver = webhooks._deliver
seen = []


def intip_sewa(r):
    seen.append(row("k1")["next_retry_at"])
    return 200, ""


webhooks._deliver = intip_sewa
add_delivery("k1")
before = db.now_ms()
webhooks._tick()
webhooks._deliver = real_deliver
check("tick: baris disewa selama dikirim",
      seen and seen[0] >= before + 100_000 and row("k1")["status"] == "delivered", seen)


def rebut_k3(r):
    seen.append(r["id"])
    if r["id"] == "k2":
        C.execute("UPDATE webhook_deliveries SET next_retry_at=? WHERE id='k3'", (db.now_ms() + 120_000,))
        C.commit()
    return 200, ""


seen.clear()
webhooks._deliver = rebut_k3
add_delivery("k2")
add_delivery("k3", due=1)
webhooks._tick()
webhooks._deliver = real_deliver
check("tick: baris yang diambil pihak lain dilewati", seen == ["k2"] and row("k3")["attempts"] == 0, seen)


def kirim_ulang(r):
    C.execute("UPDATE webhook_deliveries SET status='pending', attempts=0, next_retry_at=? WHERE id='k4'",
              (db.now_ms(),))
    C.commit()
    return 200, ""


webhooks._deliver = kirim_ulang
add_delivery("k4")
webhooks._tick()
webhooks._deliver = real_deliver
r = row("k4")
check("tick: kirim ulang di tengah kiriman tidak tertimpa", r["status"] == "pending" and r["attempts"] == 0)

# ---- status HP: perubahan diklaim lewat UPDATE bersyarat ----
C.execute("INSERT INTO devices (id,merchant_id,name,secret,paired_at,last_seen_at,online_state) "
          "VALUES ('d_off','m3','HP uji',?,1,?,1)", (b"x", db.now_ms() - 3_600_000))
C.commit()
real_online = services.device_online


def dicatat_pihak_lain(r):
    C.execute("UPDATE devices SET online_state=0 WHERE id='d_off'")
    C.commit()
    return False


services.device_online = dicatat_pihak_lain
services.refresh_device_states("m3")
services.device_online = real_online
check("status HP: perubahan yang sudah dicatat pihak lain tidak dicatat lagi",
      C.execute("SELECT COUNT(*) v FROM api_events WHERE type='device.offline'").fetchone()["v"] == 0)

C.execute("UPDATE devices SET online_state=1 WHERE id='d_off'")
C.commit()


def berkontak_lagi(r):
    C.execute("UPDATE devices SET last_seen_at=? WHERE id='d_off'", (db.now_ms(),))
    C.commit()
    return False


services.device_online = berkontak_lagi
services.refresh_device_states("m3")
services.device_online = real_online
check("status HP: HP yang berkontak setelah dibaca tidak tercatat offline",
      C.execute("SELECT COUNT(*) v FROM api_events WHERE type='device.offline'").fetchone()["v"] == 0
      and C.execute("SELECT online_state v FROM devices WHERE id='d_off'").fetchone()["v"] == 1)

# ---- webhooks: log galat dan worker ----
webhooks._seen_errors.clear()
buf = io.StringIO()
with redirect_stdout(buf):
    webhooks._log_error(RuntimeError("gagal ke https://rahasia:pw@host/x?t=1"))
    webhooks._log_error(RuntimeError("gagal ke https://rahasia:pw@host/x?t=1"))
out = buf.getvalue()
check("log galat: satu baris per jenis", out.count("PERINGATAN") == 1)
check("log galat: URL disamarkan", "<url>" in out and "rahasia" not in out)
webhooks._seen_errors.update({("E", str(i)) for i in range(100)})
with redirect_stdout(io.StringIO()):
    webhooks._log_error(ValueError("baru"))
check("log galat: memori dibatasi 100", len(webhooks._seen_errors) == 1)


class FakeStop:
    """Pengganti webhooks._stop: berhenti setelah n putaran, tanpa menunggu."""

    def __init__(self, n):
        self.n = n

    def is_set(self):
        self.n -= 1
        return self.n < 0

    def wait(self, _t):
        pass


real_stop = webhooks._stop
add_delivery("r1")
C.execute("UPDATE webhook_deliveries SET attempts=0 WHERE id='r1'"); C.commit()
webhooks._stop = FakeStop(1801)  # melewati sapuan HP (30) dan pemeliharaan (1800)
buf = io.StringIO()
with redirect_stdout(buf):
    webhooks.run_forever()
# pemeliharaan jam-an menghapus baris lama (created_at=1), jadi bukti pengiriman = hit penerima
check("run_forever: mengirim webhook jatuh tempo", any(x["headers"]["webhook-id"] == "evt_r1" for x in HITS))
check("run_forever: pemeliharaan membuang baris webhook lama", row("t_ok") is None)
check("run_forever: tanpa galat tak terduga", "PERINGATAN" not in buf.getvalue(), buf.getvalue())

real_tick = webhooks._tick


def rusak():
    raise RuntimeError("tick rusak")


webhooks._tick = rusak
webhooks._stop = FakeStop(3)
webhooks._seen_errors.clear()
buf = io.StringIO()
with redirect_stdout(buf):
    webhooks.run_forever()
webhooks._tick = real_tick
check("run_forever: galat dicatat sekali dan loop lanjut", buf.getvalue().count("tick rusak") == 1)


def macet():  # seperti "database is locked": galat saat transaksi masih terbuka
    db.conn().execute("UPDATE merchants SET name=name")
    raise RuntimeError("database is locked")


webhooks._tick = macet
webhooks._stop = FakeStop(1)
with redirect_stdout(io.StringIO()):
    webhooks.run_forever()
webhooks._tick = real_tick
check("run_forever: galat tidak meninggalkan transaksi terbuka", not db.conn().in_transaction)

webhooks._stop = real_stop
add_delivery("r2")
th = webhooks.start()
for _ in range(100):
    if row("r2")["status"] == "delivered":
        break
    time.sleep(0.1)
check("start(): thread worker mengirim", row("r2")["status"] == "delivered" and th.name == "webhooks" and th.daemon)
real_stop.set()
th.join(5)
check("worker berhenti saat _stop di-set", not th.is_alive())

# ---- notify: Discord menjawab 403 (error code: 1010) untuk User-Agent bawaan urllib ----
C.execute("UPDATE merchants SET discord_webhook_url=? WHERE id='m1'", (URL,)); C.commit()
check("notifikasi Discord sampai ke penerima", notify.send_test("m1", "discord") == ("ok", "200"))
ua = HITS[-1]["headers"]["user-agent"]
check("notifikasi membawa User-Agent QRISTrack-Webhooks/1", ua == "QRISTrack-Webhooks/1", ua)

srv.shutdown()
print(f"Semua {N} pemeriksaan lolos.")
