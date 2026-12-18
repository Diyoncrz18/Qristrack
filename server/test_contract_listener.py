"""Kontrak heartbeat HP dan autentikasi HMAC perangkat. Kotak hitam: hanya HTTP
dan helper testdb, jalan terhadap server Python maupun Next.js.
Jalankan: python test_contract_listener.py
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import testdb  # noqa: E402

PASS = []


def check(name, cond, extra=""):
    PASS.append(cond)
    print(f"{'OK ' if cond else 'GAGAL'} {name} {extra}")
    assert cond, name


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(_NoRedirect)
PORT = 8789
BASE = f"http://127.0.0.1:{PORT}"
HB = "/v1/listener/heartbeat"
SECRET = b"k" * 32


def req(method, path, body=None, headers=None):
    r = urllib.request.Request(BASE + path, data=body, method=method,
                               headers=headers or {})
    try:
        with _opener.open(r, timeout=10) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def post(path, body, headers):
    return req("POST", path, body.encode("utf-8"), headers)


def signed(path, body, ts=None, secret=SECRET, device="d_kontrak"):
    ts = str(int(time.time())) if ts is None else str(ts)
    canonical = f"{ts}\nPOST\n{path}\n{body}"
    sig = hmac.new(secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"X-KQ-Device": device, "X-KQ-Timestamp": ts, "X-KQ-Signature": sig}


def code(b):
    return json.loads(b)["code"]


DB_FILE = os.path.join(os.path.dirname(__file__), "test_contract_listener.db")
testdb.cleanup("contract_listener", DB_FILE)
proc = testdb.launch(PORT, "contract_listener", DB_FILE)
try:
    testdb.wait_ready(BASE, proc)
    now = int(time.time() * 1000)
    testdb.execute(
        "INSERT INTO merchants (id, name, email, password_hash, api_key, webhook_url, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        ("m_kontrak", "Kontrak", "kontrak@contoh.test", "x", "k_kontrak",
         "http://127.0.0.1:9/hook", now))
    testdb.execute(
        "INSERT INTO qris_accounts (id, merchant_id, label, provider, static_payload, usable, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        ("qr_kontrak", "m_kontrak", "Toko Uji", "dana", "000201", 1, now))
    for did, name, revoked in (("d_kontrak", "HP Uji", 0), ("d_cabut", "HP Cabut", 1)):
        testdb.execute(
            "INSERT INTO devices (id, merchant_id, name, secret, paired_at, last_seen_at, online_state, revoked) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (did, "m_kontrak", name, SECRET, now, None, 0, revoked))

    body = '{"battery":80}'
    s, h, b = post(HB, body, signed(HB, body))
    j = json.loads(b)
    check("heartbeat sah 200", s == 200)
    check("config heartbeatSeconds", j["config"]["heartbeatSeconds"] == 180)
    check("config qris", j["config"]["qris"] == [{"id": "qr_kontrak", "label": "Toko Uji", "provider": "dana"}])
    check("config accountQris", j["config"]["accountQris"][0]["usable"] is True)
    check("config paket DANA", "id.dana" in j["config"]["packages"])
    check("config sisa", j["config"]["minAppVersion"] == "" and j["config"]["announcement"] is None)
    check("sleeping false", j["sleeping"] is False)
    d = testdb.query("SELECT * FROM devices WHERE id='d_kontrak'")[0]
    check("last_heartbeat = body", d["last_heartbeat"] == body)
    check("online_state 1", d["online_state"] == 1 and d["last_seen_at"])
    ev = testdb.query("SELECT * FROM api_events WHERE merchant_id='m_kontrak'")
    check("satu event device.online", [e["type"] for e in ev] == ["device.online"])
    env = json.loads(ev[0]["data"])
    check("amplop event", env["id"].startswith("evt_") and env["livemode"] is True
          and env["data"] == {"device": {"id": "d_kontrak", "name": "HP Uji", "online": True}}
          and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", env["created_at"]))
    wd = testdb.query("SELECT * FROM webhook_deliveries WHERE merchant_id='m_kontrak'")
    check("webhook diantrekan", len(wd) == 1 and wd[0]["event_type"] == "device.online"
          and wd[0]["url"] == "http://127.0.0.1:9/hook" and json.loads(wd[0]["payload"])["type"] == "device.online")

    body = '{"battery":78}'
    s, _, b = post(HB, body, signed(HB, body, secret=b"z" * 32))
    check("rahasia salah", s == 401 and code(b) == "signature_invalid", str((s, b)))

    now_s = int(time.time())
    body = '{"battery":77}'
    s, _, b = post(HB, body, signed(HB, body, ts=now_s - 310))
    check("timestamp lampau", s == 401 and code(b) == "signature_invalid")
    s, _, b = post(HB, body, signed(HB, body, ts=now_s + 310))
    check("timestamp masa depan", s == 401 and code(b) == "signature_invalid")
    s, _, b = post(HB, body, signed(HB, body, ts=now_s - 290))
    check("timestamp dalam jendela", s == 200)
    s, _, b = post(HB, body, signed(HB, body, ts="abc"))
    check("timestamp bukan angka", s == 401 and code(b) == "signature_invalid")

    body = '{"battery":76}'
    s, _, b = post(HB, body, signed(HB, body, device="d_tidak_ada"))
    check("perangkat tak dikenal", s == 401 and code(b) == "device_unknown")
    s, _, b = post(HB, body, signed(HB, body, device="d_cabut"))
    check("perangkat dicabut", s == 403 and code(b) == "device_revoked")

    body = '{\n  "t": "Gorengan Léon"\n}'
    s, _, b = post(HB, body, signed(HB, body))
    check("body non-ASCII diterima", s == 200)

    ev = testdb.query("SELECT * FROM api_events WHERE merchant_id='m_kontrak'")
    check("heartbeat kedua tanpa event baru", [e["type"] for e in ev] == ["device.online"])

    p404 = "/v1/listener/tidak-ada"
    s, _, b = post(p404, "{}", signed(p404, "{}"))
    check("path tak dikenal", s == 404 and code(b) == "not_found")

    # Server Python di SQLite: replay (INSERT seen_signatures gagal) meninggalkan
    # koneksi thread dengan transaksi terbuka, sehingga request berikutnya 500
    # "database is locked" sampai proses diulang. Karena itu dua pemeriksaan replay
    # dijalankan paling akhir dan server dihidupkan ulang di antaranya.
    # replay: header identik dua kali
    body = '{"battery":79}'
    hdr = signed(HB, body)
    s1, _, _ = post(HB, body, hdr)
    s2, _, b2 = post(HB, body, hdr)
    check("replay ditolak", s1 == 200 and s2 == 401 and code(b2) == "signature_invalid")

    proc.terminate()
    proc.wait(10)
    proc = testdb.launch(PORT, "contract_listener", DB_FILE)
    testdb.wait_ready(BASE, proc)

    body = '{"battery":75}'
    hdr = signed(HB, body)
    bar = threading.Barrier(2)
    statuses = []

    def fire():
        bar.wait()
        statuses.append(post(HB, body, hdr)[0])

    ts_ = [threading.Thread(target=fire) for _ in range(2)]
    for t in ts_:
        t.start()
    for t in ts_:
        t.join()
    check("replay bersamaan", sorted(statuses) == [200, 401], str(statuses))

    print(f"Semua {len(PASS)} pemeriksaan lolos.")
finally:
    proc.terminate()
    proc.wait(10)
