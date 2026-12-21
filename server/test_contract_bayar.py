"""Kontrak jalur bayar HP: pair, events, check, tagihan listener, tandai lunas.
Kotak hitam: hanya HTTP dan helper testdb, jalan terhadap server Python maupun
Next.js. Kebenaran: server Python.
Jalankan: python test_contract_bayar.py
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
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
from qris import build_static_sample, make_dynamic  # noqa: E402

PASS = []
sys.stdout.reconfigure(errors="backslashreplace")  # extra bisa memuat emoji/U+FFFD


def check(name, cond, extra=""):
    PASS.append(cond)
    print(f"{'OK ' if cond else 'GAGAL'} {name} {extra}")
    assert cond, name


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(_NoRedirect)
PORT = 8790
BASE = f"http://127.0.0.1:{PORT}"
SECRET = b"k" * 32
HOUR = 3_600_000
MIN15 = 15 * 60_000
PAIR = "/v1/listener/pair"
EV = "/v1/listener/events"
CK = "/v1/listener/check"
INV = "/v1/listener/invoices"
HB = "/v1/listener/heartbeat"


def MP(i):
    return f"/v1/listener/invoices/{i}/mark-paid"


def req(method, path, body=None, headers=None):
    r = urllib.request.Request(BASE + path, data=body, method=method,
                               headers=headers or {})
    try:
        with _opener.open(r, timeout=15) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


_used_sigs = set()
_sig_lock = threading.Lock()


def signed(path, body, method="POST", device="d_bayar", secret=SECRET):
    # Python di SQLite meninggalkan DB terkunci bila tanda tangan yang sama
    # dikirim dua kali; geser ts mundur sampai tanda tangan belum pernah dipakai.
    base_ts = int(time.time())
    with _sig_lock:
        for k in range(100):
            ts = str(base_ts - k)
            canonical = f"{ts}\n{method}\n{path}\n{body}"
            sig = hmac.new(secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
            if (device, sig) not in _used_sigs:
                _used_sigs.add((device, sig))
                break
        else:
            raise RuntimeError("tanda tangan habis")
    return {"X-KQ-Device": device, "X-KQ-Timestamp": ts, "X-KQ-Signature": sig}


def call(method, path, obj, device="d_bayar"):
    body = obj if isinstance(obj, str) else json.dumps(obj)
    s, _, b = req(method, path, None if method in ("GET", "HEAD") and not body
                  else body.encode("utf-8"), signed(path, body, method, device))
    return s, b


def pair(obj, xff=None):
    body = obj if isinstance(obj, str) else json.dumps(obj)
    h = {"X-Forwarded-For": xff} if xff else {}
    s, _, b = req("POST", PAIR, body.encode("utf-8"), h)
    return s, b


def raw_413(path):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    c.putrequest("POST", path)
    c.putheader("Content-Length", "70000")
    c.endheaders()
    r = c.getresponse()
    b = r.read()
    c.close()
    return r.status, b


def err(b):
    j = json.loads(b)
    return j["code"], j["message"]


def e(code):
    return (code, code)


def api_events(mid, typ):
    return [json.loads(r["data"]) for r in testdb.query(
        "SELECT * FROM api_events WHERE merchant_id=? AND type=?", (mid, typ))]


def one(sql, params=()):
    return testdb.query(sql, params)[0]


def send_ev(ev, device="d_bayar"):
    s, b = call("POST", EV, {"events": [ev]}, device)
    return s, json.loads(b)


def result(ev):
    s, j = send_ev(ev)
    assert s == 200, (s, j)
    r = j["results"][0]
    return r["outcome"], r["amount"]


def seed_inv(iid, mid, payable, status="pending", created=None, expires=None,
             qris="qr_a", livemode=1, desc=""):
    created = now if created is None else created
    expires = created + MIN15 if expires is None else expires
    testdb.execute(
        "INSERT INTO invoices (id, merchant_id, qris_id, amount, unique_code, payable, "
        "description, reference_id, livemode, status, created_at, expires_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (iid, mid, qris, payable - 1, 1, payable, desc, "", livemode, status,
         created, expires))


DB_FILE = os.path.join(os.path.dirname(__file__), "test_contract_bayar.db")
testdb.cleanup("contract_bayar", DB_FILE)
proc = testdb.launch(PORT, "contract_bayar", DB_FILE)
try:
    testdb.wait_ready(BASE, proc)
    now = int(time.time() * 1000)

    # ---------- data awal ----------
    for mid, name, email, key, hook in (
            ("m_bayar", "Bayar", "bayar@contoh.test", "k_bayar", "http://127.0.0.1:9/hook"),
            ("m_lain", "Lain", "lain@contoh.test", "k_lain", None)):
        testdb.execute(
            "INSERT INTO merchants (id, name, email, password_hash, api_key, webhook_url, created_at) "
            "VALUES (?,?,?,?,?,?,?)", (mid, name, email, "x", key, hook, now))
    for qid, label, merchant_name, usable, at in (
            ("qr_a", "Kasir A", "TOKO A", 1, now), ("qr_b", "Kasir B", "TOKO B", 1, now + 1),
            ("qr_mati", "Mati", "TOKO C", 0, now + 2)):
        testdb.execute(
            "INSERT INTO qris_accounts (id, merchant_id, label, provider, static_payload, usable, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (qid, "m_bayar", label, "dana", build_static_sample(merchant_name), usable, at))
    for did, mid in (("d_bayar", "m_bayar"), ("d_lain", "m_lain")):
        testdb.execute(
            "INSERT INTO devices (id, merchant_id, name, secret, paired_at, last_seen_at, online_state, revoked) "
            "VALUES (?,?,?,?,?,?,?,?)", (did, mid, did, SECRET, now, None, 0, 0))
    for code, exp, used in (("KODESAH1", now + MIN15, None), ("KODEDUA1", now + MIN15, None),
                            ("KODETIGA", now + MIN15, None), ("KODEEMPT", now + MIN15, None),
                            ("KODELAMA", now - 1000, None), ("KODEPAKAI", now + MIN15, "d_lama")):
        testdb.execute("INSERT INTO pair_codes (code, merchant_id, expires_at, used_by) VALUES (?,?,?,?)",
                       (code, "m_bayar", exp, used))
    seed_inv("inv_paid", "m_bayar", 10001, desc="Kopi")
    seed_inv("inv_late", "m_bayar", 20005, "expired", expires=now - 10 * 60_000)
    seed_inv("inv_lama", "m_bayar", 30007, "expired", expires=now - 2 * HOUR)
    seed_inv("inv_custom", "m_bayar", 12345)
    seed_inv("inv_ujimode", "m_bayar", 40001, created=now + HOUR, expires=now + 2 * HOUR, livemode=0)
    seed_inv("inv_tunda", "m_bayar", 50500)
    testdb.execute("INSERT INTO parser_templates (merchant_id, pkg, pattern, updated_at) VALUES (?,?,?,?)",
                   ("m_bayar", "com.bca.msb", r"masuk\:\s(?P<n>[\d.]+)", now))

    # ---------- A. pair ----------
    s, b = pair({"code": "KODESAH1", "name": "HP Kasir", "appVersion": "0.3.0", "deviceHash": "abc"})
    j = json.loads(b)
    check("pair sah 200", s == 200 and set(j) == {"deviceId", "deviceSecret", "config"}
          and re.fullmatch(r"[0-9a-f]{32}", j["deviceId"]) and "=" not in j["deviceSecret"]
          and len(base64.urlsafe_b64decode(j["deviceSecret"] + "==")) == 32, str((s, b)))
    new_id = j["deviceId"]
    new_secret = base64.urlsafe_b64decode(j["deviceSecret"] + "==")
    cfg = j["config"]
    check("pair: config",
          cfg["qris"] == [{"id": "qr_a", "label": "Kasir A", "provider": "dana"},
                          {"id": "qr_b", "label": "Kasir B", "provider": "dana"},
                          {"id": "qr_mati", "label": "Mati", "provider": "dana"}]
          and [q["usable"] for q in cfg["accountQris"]] == [True, True, False]
          and len(cfg["packages"]) == 10 and cfg["heartbeatSeconds"] == 180, str(cfg))
    d = one("SELECT * FROM devices WHERE id=?", (new_id,))
    check("pair: baris perangkat",
          d["merchant_id"] == "m_bayar" and d["name"] == "HP Kasir" and d["app_version"] == "0.3.0"
          and d["device_hash"] == "abc" and d["online_state"] == 1
          and bytes(d["secret"]) == new_secret, str(d))
    check("pair: kode ditandai terpakai",
          one("SELECT used_by FROM pair_codes WHERE code='KODESAH1'")["used_by"] == new_id)
    on = [x for x in api_events("m_bayar", "device.online") if x["data"]["device"]["id"] == new_id]
    check("pair: device.online HP baru", len(on) == 1)
    body = '{"battery":90}'
    s, _, b = req("POST", HB, body.encode(), signed(HB, body, device=new_id, secret=new_secret))
    check("pair: rahasia dipakai heartbeat", s == 200, str((s, b)))

    for name, obj in (("kode terpakai", {"code": "KODESAH1"}),
                      ("kode kedaluwarsa", {"code": "KODELAMA"}),
                      ("kode milik perangkat lain", {"code": "KODEPAKAI"}),
                      ("kode bukan string", {"code": 123}),
                      ("kode surrogate", {"code": "ABC\ud800"}),
                      ("body kosong", "")):
        s, b = pair(obj)
        check(f"pair: {name}", s == 400 and err(b) == e("pair_code_invalid"), str((s, b)))

    s, b = pair({"code": "KODEDUA1", "name": "N" * 500, "appVersion": "V" * 500, "deviceHash": "H" * 500})
    d = one("SELECT * FROM devices WHERE id=?", (json.loads(b).get("deviceId"),)) if s == 200 else {}
    check("pair: metadata dipotong", s == 200 and d["name"] == "N" * 100
          and d["app_version"] == "V" * 32 and d["device_hash"] == "H" * 128, str((s, b)))
    s, b = pair({"code": "KODETIGA", "name": "", "appVersion": 5, "deviceHash": ["x"]})
    d = one("SELECT * FROM devices WHERE id=?", (json.loads(b).get("deviceId"),)) if s == 200 else {}
    check("pair: nilai bawaan", s == 200 and d["name"] == "Perangkat"
          and d["app_version"] is None and d["device_hash"] is None, str((s, b)))
    s, b = pair({"name": "\ud800" + "😀" * 150, "code": "KODEEMPT"})
    d = one("SELECT * FROM devices WHERE id=?", (json.loads(b).get("deviceId"),)) if s == 200 else {}
    check("pair: surrogate dan emoji", s == 200 and d["name"] == "\ufffd" + "😀" * 99, str((s, b)))

    s, b = pair("{")
    check("pair: JSON rusak", s == 400 and err(b) == e("invalid_json"), str((s, b)))
    s, b = pair("[1]")
    check("pair: JSON bukan objek", s == 400 and err(b) == e("invalid_json"), str((s, b)))
    s, _, b = req("GET", PAIR)
    check("pair: GET butuh tanda tangan", s == 401 and err(b) == e("device_unknown"), str((s, b)))

    rs = [pair({"code": "SALAH123"}, "203.0.113.10") for _ in range(21)]
    check("pair: batas per IP 429", [s for s, _ in rs[:20]] == [400] * 20 and rs[20][0] == 429
          and err(rs[20][1]) == ("rate_limited", "Terlalu banyak percobaan pairing."), str(rs[20]))
    s, b = pair({"code": "SALAH123"}, "203.0.113.11")
    check("pair: IP lain tidak terblokir", s == 400, str((s, b)))
    s, b = pair({"code": "SALAH123"}, "203.0.113.10, 10.0.0.1")
    check("pair: XFF multi-entri memakai entri pertama", s == 429, str((s, b)))
    s, b = pair({"code": "SALAH123"}, "bukan-ip")
    check("pair: XFF tidak sah tidak memakai bucket itu", s == 400, str((s, b)))

    # ---------- B. events ----------
    dana = {"id": "ev-dana-1", "pkg": "id.dana", "title": "Pembayaran Masuk",
            "text": "Rp10.001 diterima di Gorengan Leon.", "postedAt": now}
    s, b = call("POST", EV, {"events": [dana]})
    first = json.loads(b)
    check("event DANA masuk -> paid", s == 200 and first == {
        "results": [{"id": "ev-dana-1", "outcome": "paid", "amount": 10001}]}, str((s, b)))
    inv = one("SELECT * FROM invoices WHERE id='inv_paid'")
    check("invoice lunas oleh event", inv["status"] == "paid"
          and inv["paid_event_id"] == "m_bayar:ev-dana-1" and inv["paid_at"], str(inv))
    row = one("SELECT * FROM events WHERE id='m_bayar:ev-dana-1'")
    check("baris event", row["device_id"] == "d_bayar" and row["pkg"] == "id.dana"
          and row["big_text"] is None and row["group_summary"] == 0 and row["posted_at"] == now
          and row["amount"] == 10001 and row["outcome"] == "paid" and row["invoice_id"] == "inv_paid",
          str(row))
    paid = [x for x in api_events("m_bayar", "payment.paid") if x["data"]["invoice"]["id"] == "inv_paid"]
    check("payment.paid tercatat", len(paid) == 1 and paid[0]["data"]["invoice"]["status"] == "paid"
          and paid[0]["livemode"] is True, str(paid))
    wd = testdb.query("SELECT * FROM webhook_deliveries WHERE merchant_id='m_bayar' "
                      "AND event_type='payment.paid' AND invoice_id='inv_paid'")
    check("webhook payment.paid diantrekan", len(wd) == 1 and wd[0]["url"] == "http://127.0.0.1:9/hook",
          str(wd))
    s, b = call("POST", EV, {"events": [dana]})
    paid = [x for x in api_events("m_bayar", "payment.paid") if x["data"]["invoice"]["id"] == "inv_paid"]
    check("event ganda: hasil tersimpan", s == 200 and json.loads(b) == first and len(paid) == 1,
          str((s, b)))

    out = result({"id": "ev-keluar", "pkg": "id.dana", "text": "Kamu bayar Rp10.001 ke Toko"})
    check("DANA uang keluar invalid", out == ("invalid", None), str(out))
    out = result({"id": "ev-promo", "pkg": "id.dana", "text": "Promo Rp10.001"})
    check("DANA tanpa kata masuk invalid", out == ("invalid", None), str(out))
    out = result({"id": "ev-lain", "pkg": "com.contoh.lain", "text": "Rp5.000 masuk"})
    check("paket lain ignored dengan nominal", out == ("ignored", 5000), str(out))
    out = result({"id": "ev-unmatched", "pkg": "id.dana", "text": "Anda menerima Rp77.777"})
    um = [x for x in api_events("m_bayar", "payment.unmatched")
          if x["data"]["event_id"] == "m_bayar:ev-unmatched"]
    check("tanpa tagihan -> unmatched", out == ("unmatched", 77777) and len(um) == 1
          and um[0]["data"] == {"amount": 77777, "pkg": "id.dana", "event_id": "m_bayar:ev-unmatched"},
          str((out, um)))
    out = result({"id": "ev-telat", "pkg": "id.dana", "text": "Rp20.005 diterima"})
    check("pembayaran telat -> paid_late", out == ("paid_late", 20005)
          and one("SELECT status FROM invoices WHERE id='inv_late'")["status"] == "paid", str(out))
    out = result({"id": "ev-lama", "pkg": "id.dana", "text": "Rp30.007 diterima"})
    check("lewat masa tenggang -> unmatched", out == ("unmatched", 30007)
          and one("SELECT status FROM invoices WHERE id='inv_lama'")["status"] == "expired", str(out))
    out = result({"id": "ev-uji", "pkg": "id.dana", "text": "Rp40.001 diterima"})
    check("tagihan mode uji tidak dicocokkan", out == ("unmatched", 40001), str(out))
    out = result({"id": "ev-bca", "pkg": "com.bca.msb", "text": "Dana masuk: 12.345 dari pelanggan"})
    check("pola kustom gaya Python", out == ("paid", 12345)
          and one("SELECT status FROM invoices WHERE id='inv_custom'")["status"] == "paid", str(out))

    s, j = send_ev({"id": 12345, "pkg": "com.contoh.lain", "text": "halo"})
    check("id angka dipertahankan", s == 200 and j["results"][0]["id"] == "12345"
          and len(testdb.query("SELECT id FROM events WHERE id='m_bayar:12345'")) == 1, str((s, j)))
    s, j = send_ev({"id": "a/b c", "pkg": "com.contoh.lain", "text": "penanda-b16"})
    r = testdb.query("SELECT id FROM events WHERE text='penanda-b16'")
    check("id tidak aman diganti uuid", s == 200 and j["results"][0]["id"] == "a/b c" and len(r) == 1
          and re.fullmatch(r"m_bayar:[0-9a-f]{32}", r[0]["id"]), str((s, j, r)))
    s, j = send_ev({"pkg": "com.contoh.lain", "text": "tanpa-id"})
    check("id kosong menjadi uuid", s == 200 and re.fullmatch(r"[0-9a-f]{32}", j["results"][0]["id"]),
          str((s, j)))
    s, j = send_ev({"id": "ev-campur", "pkg": "com.contoh.lain", "title": 7, "text": "x\ud800y",
                    "lines": ["a", "b"], "groupSummary": 1, "postedAt": 10**30})
    row = one("SELECT * FROM events WHERE id='m_bayar:ev-campur'")
    check("nilai bukan string dan surrogate", s == 200 and row["title"] == "7"
          and row["text"] == "x\ufffdy" and row["lines"] == "['a', 'b']"
          and row["group_summary"] == 1 and row["posted_at"] is None, str((s, row)))
    s, b = call("POST", EV, {"events": [
        {"id": "ev-pecahan", "pkg": "com.contoh.lain", "text": "a", "postedAt": 1.5},
        {"id": "ev-bool", "pkg": "com.contoh.lain", "text": "a", "postedAt": True},
        {"id": "ev-negatif", "pkg": "com.contoh.lain", "text": "a", "postedAt": -1}]})
    rows = testdb.query("SELECT posted_at FROM events WHERE id IN "
                        "('m_bayar:ev-pecahan','m_bayar:ev-bool','m_bayar:ev-negatif')")
    check("postedAt tidak wajar disimpan NULL", s == 200 and len(rows) == 3
          and all(x["posted_at"] is None for x in rows), str((s, rows)))
    s, j = send_ev({"id": "ev-panjang", "pkg": "com.contoh.lain", "text": "😀" * 2500})
    check("teks dipotong 2000 code point", s == 200
          and one("SELECT text FROM events WHERE id='m_bayar:ev-panjang'")["text"] == "😀" * 2000)
    s, j = send_ev({"id": "ev-pkg", "pkg": "com.contoh\ud800", "text": "a"})
    check("pkg surrogate ignored", s == 200 and j["results"][0]["outcome"] == "ignored"
          and one("SELECT pkg FROM events WHERE id='m_bayar:ev-pkg'")["pkg"] == "com.contoh\ufffd",
          str((s, j)))
    for obj in ({}, {"events": None}):
        s, b = call("POST", EV, obj)
        check(f"events kosong {obj}", s == 200 and json.loads(b) == {"results": []}, str((s, b)))
    s, b = call("POST", EV, {"events": {"a": 1}})
    check("events bukan list", s == 400 and err(b) == e("events_invalid"), str((s, b)))
    s, b = call("POST", EV, {"events": [1]})
    check("anggota bukan objek", s == 400 and err(b) == e("events_invalid"), str((s, b)))
    s, b = call("POST", EV, {"events": [{}] * 51})
    check("lebih dari 50 event", s == 413 and err(b) == e("batch_too_large"), str((s, b)))
    s, b = call("POST", EV, {"events": [{"text": "x" * 50000}]})
    check("body lebih dari 49152 byte", s == 413 and err(b) == e("batch_too_large"), str((s, b)))
    s, b = raw_413(EV)
    check("body lebih dari 64 KB", s == 413 and err(b) == e("body_too_large"), str((s, b)))
    s, b = call("POST", EV, "{")
    check("events: JSON rusak", s == 400 and err(b) == e("invalid_json"), str((s, b)))

    tunda = json.dumps({"events": [{"id": "ev-tunda", "pkg": "id.dana", "text": "Rp50.500 diterima"}]})
    bar = threading.Barrier(2)
    res = []

    def fire(body):
        bar.wait()
        res.append(call("POST", EV, body))

    th = [threading.Thread(target=fire, args=(tunda + sp,)) for sp in ("", " ")]
    for t in th:
        t.start()
    for t in th:
        t.join()
    paid = [x for x in api_events("m_bayar", "payment.paid") if x["data"]["invoice"]["id"] == "inv_tunda"]
    check("event ganda bersamaan", len(res) == 2 and all(s == 200 for s, _ in res)
          and all(json.loads(b)["results"][0]["outcome"] == "paid" for _, b in res) and len(paid) == 1,
          str(res))

    # ---------- C. check ----------
    s, b = call("POST", CK, {"amount": 10001})
    j = json.loads(b)
    check("check menemukan pembayaran", s == 200 and j["found"] is True
          and j["payment"]["id"] == "inv_paid" and j["payment"]["status"] == "paid"
          and j["events"][0] == {"id": "m_bayar:ev-dana-1", "pkg": "id.dana", "amount": 10001,
                                 "outcome": "paid", "postedAt": now}, str((s, b)))
    p = j["payment"]
    check("check: bentuk payment", set(p) == {
        "id", "amount", "uniqueCode", "payable", "description", "referenceId", "livemode", "status",
        "createdAt", "expiresAt", "paidAt", "qrString", "qrisLabel"}
        and p["qrisLabel"] == "Kasir A" and p["referenceId"] == ""
        and p["qrString"] == make_dynamic(build_static_sample("TOKO A"), 10001), str(p))
    s, b = call("POST", CK, {"amount": 10001}, "d_lain")
    check("check tidak melihat event merchant lain", s == 200 and json.loads(b)["found"] is False, str((s, b)))
    s, b = call("POST", CK, {"amount": 77777})
    j = json.loads(b)
    check("check: event tanpa tagihan", s == 200 and j["found"] is True and j["payment"] is None
          and j["events"][0]["outcome"] == "unmatched", str((s, b)))
    s, b = call("POST", CK, {"amount": 1})
    j = json.loads(b)
    check("check: tidak ada", s == 200 and j["found"] is False and j["events"] == []
          and j["payment"] is None, str((s, b)))
    rs = [call("POST", CK, {"amount": a}) for a in ("10001", 10001.0)]
    check("check: amount string dan float bulat",
          all(s == 200 and json.loads(b)["found"] is True for s, b in rs), str(rs))
    s, b = call("POST", CK, {})
    check("check: amount kosong", s == 200 and json.loads(b)["found"] is False, str((s, b)))
    rs = [call("POST", CK, {"amount": a})[0] for a in (" 12 ", "\uff11\uff12", "1_0", "+7")]
    check("check: amount gaya int Python", rs == [200] * 4, str(rs))
    rs = [(a, *call("POST", CK, {"amount": a})) for a in (
        True, 1.5, "abc", -1, 10**30, [1], {"a": 1}, "1.0")]
    check("check: amount tidak sah",
          all(s == 400 and err(b) == e("amount_invalid") for _, s, b in rs), str(rs))

    # ---------- D. tagihan listener ----------
    def mk(obj, device="d_bayar"):
        s, b = call("POST", INV, obj, device)
        return s, (json.loads(b) if s == 201 else b)

    s, j = mk({"amount": 50000, "description": "Nasi"})
    p = j["payment"] if s == 201 else {}
    check("buat tagihan 201", s == 201 and p["amount"] == 50000 and p["uniqueCode"] == 1
          and p["payable"] == 50001 and p["status"] == "pending" and p["livemode"] is True
          and p["referenceId"] == "" and p["description"] == "Nasi" and p["qrisLabel"] == "Kasir A"
          and p["qrString"] == make_dynamic(build_static_sample("TOKO A"), 50001)
          and p["expiresAt"] - p["createdAt"] == 900000 and p["paidAt"] is None, str((s, j)))
    s, j = mk({"amount": 50000})
    check("kode unik berikutnya", s == 201 and j["payment"]["uniqueCode"] == 2, str((s, j)))
    cols = ("INSERT INTO invoices (id, merchant_id, qris_id, amount, unique_code, payable, "
            "description, reference_id, livemode, status, created_at, expires_at) VALUES ")
    testdb.execute(
        cols + ",".join(["(?,?,?,?,?,?,?,?,?,?,?,?)"] * 99),
        tuple(v for i in range(1, 100) for v in (
            f"inv_isi{i}", "m_bayar", "qr_a", 60000, i, 60000 + i, "", "", 1, "pending",
            now - HOUR, now + HOUR)))
    s, j = mk({"amount": 60000})
    check("kode unik melewati kelipatan 100", s == 201 and j["payment"]["uniqueCode"] == 101, str((s, j)))
    seed_inv("inv_g1", "m_bayar", 70001, "expired", expires=now - 10 * 60_000)
    seed_inv("inv_g2", "m_bayar", 70002, "expired", expires=now - 2 * HOUR)
    s, j = mk({"amount": 70000})
    check("masa tenggang tidak dipakai ulang", s == 201 and j["payment"]["uniqueCode"] == 2, str((s, j)))
    s, j = mk({"amount": 1000, "qrisId": "qr_b"})
    check("qrisId tertentu", s == 201 and j["payment"]["qrisLabel"] == "Kasir B", str((s, j)))
    rs = [call("POST", INV, {"amount": 1000, "qrisId": q}) for q in ("qr_x", "qr_mati", 5)]
    check("qrisId tidak sah", all(s == 400 and err(b) == e("qris_not_found") for s, b in rs), str(rs))
    s, j = mk({"amount": 1000, "qrisId": ""})
    check("qrisId kosong memakai bawaan", s == 201 and j["payment"]["qrisLabel"] == "Kasir A", str((s, j)))
    testdb.execute("UPDATE merchants SET qris_strategy='round_robin', last_qris_id=NULL WHERE id='m_bayar'")
    labels = [mk({"amount": 2000})[1]["payment"]["qrisLabel"] for _ in range(3)]
    check("round robin bergantian", labels == ["Kasir A", "Kasir B", "Kasir A"]
          and one("SELECT last_qris_id FROM merchants WHERE id='m_bayar'")["last_qris_id"] == "qr_a",
          str(labels))
    testdb.execute("UPDATE merchants SET qris_strategy='first' WHERE id='m_bayar'")
    rs = [(a, *call("POST", INV, {} if a == "KOSONG" else {"amount": a})) for a in (
        "KOSONG", 0, -5, True, 1.5, "abc", None, [1], 10**30)]
    check("invoices: amount tidak sah",
          all(s == 400 and err(b) == e("amount_invalid") for _, s, b in rs), str(rs))
    rs = [mk({"amount": a}) for a in ("5000", 5000.0)]
    check("invoices: amount string dan float bulat",
          all(s == 201 and j["payment"]["amount"] == 5000 for s, j in rs), str(rs))
    rs = [call("POST", INV, {"amount": 1000, "description": d}) for d in (5, "x" * 256, "a\ud800")]
    check("keterangan tidak sah", all(s == 400 and err(b) == e("description_invalid") for s, b in rs),
          str(rs))
    s, j = mk({"amount": 1000, "description": None})
    check("keterangan None menjadi kosong", s == 201 and j["payment"]["description"] == "", str((s, j)))
    s, j = mk({"amount": 1000, "description": "😀" * 255})
    check("keterangan 255 emoji diterima", s == 201 and j["payment"]["description"] == "😀" * 255,
          str((s, j))[:200])
    s, b = call("POST", INV, "{")
    check("invoices: JSON rusak", s == 400 and err(b) == e("invalid_json"), str((s, b)))
    s, j = mk({"amount": 1000}, "d_lain")
    check("tanpa QRIS: qrString kosong", s == 201 and j["payment"]["qrString"] == ""
          and j["payment"]["qrisLabel"] == "", str((s, j)))
    id_lain = j["payment"]["id"]

    bar = threading.Barrier(2)
    res = []

    def fire2():
        bar.wait()
        res.append(mk({"amount": 90000}))

    th = [threading.Thread(target=fire2) for _ in range(2)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    check("tagihan bersamaan", len(res) == 2 and all(s == 201 for s, _ in res)
          and {j["payment"]["uniqueCode"] for _, j in res} == {1, 2}, str(res))

    seed_inv("inv_kedaluwarsa", "m_bayar", 95001, created=now + HOUR + 1, expires=now - 1000)
    s, b = call("GET", INV, "")
    pays = json.loads(b)["payments"] if s == 200 else []
    ca = [x["createdAt"] for x in pays]
    check("daftar tagihan", s == 200 and len(pays) == 50 and ca == sorted(ca, reverse=True)
          and [x["status"] for x in pays if x["id"] == "inv_kedaluwarsa"] == ["expired"], str((s, len(pays))))
    check("daftar tagihan tanpa tagihan merchant lain", all(x["id"] != id_lain for x in pays))
    exp = [x for x in api_events("m_bayar", "payment.expired") if x["data"]["invoice"]["id"] == "inv_kedaluwarsa"]
    check("kedaluwarsa tercatat", len(exp) == 1
          and one("SELECT status FROM invoices WHERE id='inv_kedaluwarsa'")["status"] == "expired")
    uji = [x for x in pays if x["id"] == "inv_ujimode"]
    check("mode uji: qrString sintetis", len(uji) == 1 and uji[0]["livemode"] is False
          and uji[0]["qrisLabel"] == "QRIS TEST"
          and uji[0]["qrString"] == make_dynamic(build_static_sample("QRIS TEST"), 40001), str(uji))
    s, _, b = req("HEAD", INV, None, signed(INV, "", "GET"))
    check("HEAD daftar tagihan", s == 200 and b == b"", str((s, b)))

    # ---------- E. tandai lunas ----------
    seed_inv("inv_manual", "m_bayar", 80001)
    seed_inv("inv_batal", "m_bayar", 80002, "cancelled")
    seed_inv("inv_exp", "m_bayar", 80003, "expired", expires=now - 10 * 60_000)
    seed_inv("inv_orang", "m_lain", 80004, qris=None)
    s, b = call("POST", MP("inv_manual"), "")
    row = one("SELECT * FROM invoices WHERE id='inv_manual'")
    check("tandai lunas 200", s == 200 and json.loads(b) == {"ok": True} and row["status"] == "paid"
          and row["paid_event_id"] is None and row["paid_at"], str((s, b, row)))
    mp = [x for x in api_events("m_bayar", "payment.paid") if x["data"]["invoice"]["id"] == "inv_manual"]
    check("payment.paid dari tandai lunas", len(mp) == 1)
    for name, path in (("tandai lunas ulang", MP("inv_manual")), ("tagihan dibatalkan", MP("inv_batal")),
                       ("milik merchant lain", MP("inv_orang")),
                       ("path tanpa id", "/v1/listener/invoices/mark-paid")):
        s, b = call("POST", path, "")
        check(name, s == 404 and err(b) == e("invoice_not_found"), str((s, b)))
    check("milik merchant lain: status tetap pending",
          one("SELECT status FROM invoices WHERE id='inv_orang'")["status"] == "pending")
    ev_lain = {"id": "ev-lain-1", "pkg": "id.dana", "title": "Pembayaran Masuk",
               "text": "Rp80.004 diterima di Gorengan Leon.", "postedAt": now}
    s, j = send_ev(ev_lain)
    check("event tidak melunasi tagihan merchant lain", s == 200
          and j["results"] == [{"id": "ev-lain-1", "outcome": "unmatched", "amount": 80004}]
          and one("SELECT status FROM invoices WHERE id='inv_orang'")["status"] == "pending", str((s, j)))
    s, b = call("POST", MP("inv_exp"), "")
    check("tagihan kedaluwarsa diterima", s == 200
          and one("SELECT status FROM invoices WHERE id='inv_exp'")["status"] == "paid", str((s, b)))
    s, b = call("GET", MP("inv_manual"), "")
    check("GET tandai lunas", s == 404 and err(b) == e("not_found"), str((s, b)))

    print(f"Semua {len(PASS)} pemeriksaan lolos.")
finally:
    proc.terminate()
    proc.wait(10)
