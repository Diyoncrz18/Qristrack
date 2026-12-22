"""Kontrak API merchant /api/v1 dan /api/v2: autentikasi, laju, buat tagihan,
idempotensi, daftar, detail, batal, simulasi, events. Kotak hitam: hanya HTTP
dan helper testdb, jalan terhadap server Python maupun Next.js. Kebenaran:
server Python.
Jalankan: python test_contract_api.py
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import re
import sys
import threading
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
import openapi_spec  # noqa: E402
import testdb  # noqa: E402
from qris import build_static_sample, make_dynamic  # noqa: E402

PASS = []
sys.stdout.reconfigure(errors="backslashreplace")  # extra bisa memuat emoji/surrogate


def check(name, cond, extra=""):
    PASS.append(cond)
    print(f"{'OK ' if cond else 'GAGAL'} {name}" + ("" if cond else f" {str(extra)[:600]}"))
    assert cond, name


PORT = 8800
BASE = f"http://127.0.0.1:{PORT}"
HOUR = 3_600_000
HEX32 = re.compile(r"[0-9a-f]{32}")
V1 = "/api/v1/invoices"
INV = "/api/v2/invoices"
SEMUA = "invoices:read,invoices:write,events:read"

# Key plaintext (server hanya menyimpan SHA-256-nya).
MAIN = "qris_kontrak_api_utama_0001"
PREV = "qris_kontrak_api_lama_0002"
LAIN = "qris_kontrak_lain_utama_0003"
PREV_LEWAT = "qris_kontrak_lain_lama_0004"
BUAT = "qris_kontrak_buat_utama_0005"
DAFTAR = "qris_kontrak_daftar_utama_0006"
EV = "qris_kontrak_ev_utama_0007"
BACA = "qris_kontrak_baca_0101"
TULIS = "qris_kontrak_tulis_0102"
DETAIL = "qris_kontrak_detail_0103"
UJI = "qris_test_kontrak_uji_0104"
BATAS = "qris_kontrak_batas_0105"
MATI = "qris_kontrak_mati_0106"
LEWAT = "qris_kontrak_lewat_0107"
TENGGANG = "qris_kontrak_tenggang_0108"
LAJU = "qris_kontrak_laju_0109"
SPASI = "qris_kontrak_spasi_0110"
BUAT2 = "qris_kontrak_buat2_0111"
UJI_DAFTAR = "qris_test_kontrak_uji_daftar_0112"
BATAS_DAFTAR = "qris_kontrak_batas_daftar_0113"
UJI_EV = "qris_test_kontrak_uji_ev_0114"
BATAS_EV = "qris_kontrak_batas_ev_0115"

V1_KEYS = {"id", "amount", "uniqueCode", "payable", "description", "referenceId", "livemode",
           "status", "createdAt", "expiresAt", "paidAt", "qrString", "qrisLabel"}
V2_KEYS = {"id", "amount", "unique_code", "payable", "fee", "currency", "description",
           "reference_id", "livemode", "status", "qr_string", "qris_label", "created_at",
           "expires_at", "paid_at", "pay_url"}


# ---------- helper ----------
def call(method, path, body=None, key=MAIN, headers=None, raw=None, bearer=False):
    """(status, headers, body_bytes). key=None: tanpa header kunci; headers
    boleh berisi Host (http.client lalu tidak menulis Host sendiri)."""
    h = {}
    if key is not None:
        if bearer:
            h["Authorization"] = "Bearer " + key
        else:
            h["X-API-Key"] = key
    h.update(headers or {})
    data = raw if raw is not None else (None if body is None else json.dumps(body))
    if isinstance(data, str):
        data = data.encode("utf-8")
    if data is not None:
        h.setdefault("Content-Type", "application/json")
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    try:
        c.request(method, path, data, h)
        r = c.getresponse()
        return r.status, r.headers, r.read()
    finally:
        c.close()


def prob(b):
    return json.loads(b)


def err(b):
    j = json.loads(b)
    return j["code"], j["message"]


def e(code):
    return (code, code)


def pr(r, status, code, **fields):
    """Respons problem: status, code, dan field yang disebut saja."""
    s, _, b = r
    if s != status:
        return False
    p = prob(b)
    return p.get("code") == code and p.get("status") == status \
        and all(p.get(k) == v for k, v in fields.items())


def fields(r):
    return [x["field"] for x in prob(r[2]).get("errors", [])]


def raw_413(path):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    try:
        c.putrequest("POST", path)
        c.putheader("Content-Length", "70000")
        c.endheaders()
        r = c.getresponse()
        return r.status, r.headers, r.read()
    finally:
        c.close()


def iso(ms):
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(k):
    return hashlib.sha256(k.encode()).hexdigest()


def b64(s):
    return base64.urlsafe_b64encode(s.encode()).decode()


def body(r):
    return json.loads(r[2])


def ids(r):
    return [x["id"] for x in body(r).get("data", [])]


def evs(r):
    return [x["id"] for x in body(r).get("events", [])]


def secs(p):
    t = [datetime.strptime(p[k], "%Y-%m-%dT%H:%M:%SZ") for k in ("created_at", "expires_at")]
    return (t[1] - t[0]).total_seconds()


def one(sql, params=()):
    return testdb.query(sql, params)[0]


def api_events(mid, typ, inv=None):
    """[(baris, amplop)] api_events merchant bertipe typ, opsional per tagihan."""
    out = []
    for r in testdb.query("SELECT * FROM api_events WHERE merchant_id=? AND type=? "
                          "ORDER BY created_at, id", (mid, typ)):
        env = json.loads(r["data"])
        if inv is None or ((env.get("data") or {}).get("invoice") or {}).get("id") == inv:
            out.append((r, env))
    return out


def status_of(iid):
    return one("SELECT status FROM invoices WHERE id=?", (iid,))["status"]


DB_FILE = os.path.join(os.path.dirname(__file__), "test_contract_api.db")
testdb.cleanup("contract_api", DB_FILE)
proc = testdb.launch(PORT, "contract_api", DB_FILE)
try:
    testdb.wait_ready(BASE, proc)
    now = int(time.time() * 1000)
    T = now - HOUR

    # ---------- data awal ----------
    for mid, key, prev, prev_exp in (("m_api", MAIN, PREV, now + HOUR),
                                     ("m_lain", LAIN, PREV_LEWAT, now - 1),
                                     ("m_buat", BUAT, None, None),
                                     ("m_daftar", DAFTAR, None, None),
                                     ("m_ev", EV, None, None)):
        testdb.execute(
            "INSERT INTO merchants (id, name, email, password_hash, api_key, api_key_hash, "
            "api_key_prefix, api_key_last4, api_key_prev_hash, api_key_prev_expires, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (mid, mid, f"{mid}@contoh.test", "x", "hashed:" + mid, sha(key), "qris_", key[-4:],
             sha(prev) if prev else "", prev_exp, now))
    for kid, mid, key, extra in (
            ("k_baca", "m_api", BACA, {"scopes": "invoices:read"}),
            ("k_tulis", "m_api", TULIS, {"scopes": "invoices:write"}),
            ("k_detail", "m_api", DETAIL, {}),
            ("k_uji", "m_api", UJI, {"mode": "test"}),
            ("k_batas", "m_api", BATAS, {"qris_ids": "qr_1"}),
            ("k_mati", "m_api", MATI, {"revoked": 1}),
            ("k_lewat", "m_api", LEWAT, {"expires_at": now - 1}),
            ("k_tenggang", "m_api", TENGGANG, {"expires_at": now + HOUR}),
            ("k_laju", "m_api", LAJU, {}),
            ("k_spasi", "m_api", SPASI, {"scopes": " events:read ,, invoices:read "}),
            ("k_buat2", "m_buat", BUAT2, {}),
            ("k_uji_daftar", "m_daftar", UJI_DAFTAR, {"mode": "test"}),
            ("k_batas_daftar", "m_daftar", BATAS_DAFTAR, {"qris_ids": "qd_1,qd_x"}),
            ("k_uji_ev", "m_ev", UJI_EV, {"mode": "test"}),
            ("k_batas_ev", "m_ev", BATAS_EV, {"qris_ids": "qe_1"})):
        testdb.execute(
            "INSERT INTO api_keys (id, merchant_id, name, key, key_hash, key_prefix, key_last4, "
            "scopes, mode, qris_ids, expires_at, revoked, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (kid, mid, kid, "hashed:" + kid, sha(key),
             "qris_test_" if key.startswith("qris_test_") else "qris_", key[-4:],
             extra.get("scopes", SEMUA), extra.get("mode", "live"), extra.get("qris_ids", ""),
             extra.get("expires_at"), extra.get("revoked", 0), now))
    for qid, mid, label, provider, name, nmid, usable, at in (
            ("qr_1", "m_api", "Kasir 1", "dana", "TOKO SATU", "ID111", 1, now),
            ("qr_2", "m_api", "Kasir 2", "gopay", "TOKO DUA", None, 1, now + 1),
            ("qr_mati", "m_api", "Mati", "dana", "TOKO MATI", "", 0, now + 2),
            ("qd_1", "m_daftar", "Daftar 1", "dana", "TOKO D1", "", 1, now),
            ("qd_2", "m_daftar", "Daftar 2", "dana", "TOKO D2", "", 1, now + 1),
            ("qe_1", "m_ev", "Ev 1", "dana", "TOKO E1", "", 1, now),
            ("qe_2", "m_ev", "Ev 2", "dana", "TOKO E2", "", 1, now + 1)):
        testdb.execute(
            "INSERT INTO qris_accounts (id, merchant_id, label, provider, static_payload, nmid, "
            "usable, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (qid, mid, label, provider, build_static_sample(name), nmid, usable, at))
    for did, name, ver, seen, state, paired, revoked in (
            ("d_on", "HP Aktif", "0.3.0", now, 1, now - 2 * HOUR, 0),
            ("d_off", "HP Lama", "0.2.0", now - HOUR, 1, now - HOUR, 0),
            ("d_cabut", "HP Cabut", "0.1.0", now, 1, now - 3 * HOUR, 1)):
        testdb.execute(
            "INSERT INTO devices (id, merchant_id, name, secret, app_version, paired_at, "
            "last_seen_at, online_state, revoked) VALUES (?,?,?,?,?,?,?,?,?)",
            (did, "m_api", name, b"k" * 32, ver, paired, seen, state, revoked))
    inv_rows = [
        # id, merchant, qris, amount, status, created, expires, livemode, reference
        ("ap_kedaluwarsa", "m_api", "qr_1", 21000, "pending", T + 1, now - 1000, 1, ""),
        ("ap_detail", "m_api", "qr_1", 22000, "pending", T + 2, now + HOUR, 1, ""),
        ("ap_tanpa_qris", "m_api", None, 23000, "pending", T + 3, now + HOUR, 1, ""),
        ("ap_batal", "m_api", "qr_1", 24000, "pending", T + 4, now + HOUR, 1, ""),
        ("ap_batal_luar", "m_api", "qr_2", 25000, "pending", T + 5, now + HOUR, 1, ""),
        ("ap_batal_dalam", "m_api", "qr_1", 26000, "pending", T + 6, now + HOUR, 1, ""),
        ("ap_live_sim", "m_api", "qr_1", 27000, "pending", T + 7, now + HOUR, 1, ""),
        ("ap_uji", "m_api", None, 28000, "pending", T + 8, now + HOUR, 0, ""),
        ("ap_uji_batal", "m_api", None, 29000, "pending", T + 9, now + HOUR, 0, ""),
        ("al_1", "m_lain", None, 31000, "pending", T + 1, now + HOUR, 1, ""),
        ("da_exp", "m_daftar", "qd_2", 41000, "pending", T, now - 1000, 1, ""),
        ("da_1", "m_daftar", "qd_1", 42000, "paid", T + 1, now + HOUR, 1, "R-1"),
        ("da_2", "m_daftar", "qd_2", 43000, "cancelled", T + 2, now + HOUR, 1, "R-1"),
        ("da_3a", "m_daftar", "qd_2", 44000, "expired", T + 3, now + HOUR, 1, ""),
        ("da_3b", "m_daftar", "qd_2", 45000, "expired", T + 3, now + HOUR, 1, ""),
        ("da_4", "m_daftar", "qd_1", 46000, "pending", T + 4, now + HOUR, 1, ""),
        ("da_uji", "m_daftar", None, 47000, "pending", T + 5, now + HOUR, 0, ""),
        ("inv_e1", "m_ev", "qe_1", 51000, "paid", T, now + HOUR, 1, ""),
        ("inv_e2", "m_ev", "qe_2", 52000, "paid", T, now + HOUR, 1, ""),
        ("inv_e3", "m_ev", "qe_1", 53000, "pending", T, now + HOUR, 1, "")]
    for iid, mid, qid, amount, st, created, expires, live, ref in inv_rows:
        testdb.execute(
            "INSERT INTO invoices (id, merchant_id, qris_id, amount, unique_code, payable, "
            "description, reference_id, livemode, status, created_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (iid, mid, qid, amount, 1, amount + 1, "", ref, live, st, created, expires))
    SEEDED = {}
    for eid, typ, inv, at, live in (
            ("evt_e1", "payment.paid", "inv_e1", T + 1, True),
            ("evt_e2a", "device.online", None, T + 2, True),
            ("evt_e2b", "payment.paid", "inv_e2", T + 2, True),
            ("evt_e3", "payment.paid", "inv_e2", T + 3, True),
            ("evt_e4", "payment.paid", "inv_e1", T + 4, True),
            ("evt_e5", "payment.unmatched", None, T + 5, True),
            ("evt_e6", "payment.expired", "inv_e1", T + 7, True),
            ("evt_uji", "payment.paid", None, T + 6, False)):
        SEEDED[eid] = {"id": eid, "type": typ, "livemode": live, "created_at": iso(at),
                       "data": {"invoice": {"id": inv}} if inv else {}}
        testdb.execute(
            "INSERT INTO api_events (id, merchant_id, type, livemode, data, created_at) "
            "VALUES (?,?,?,?,?,?)", (eid, "m_ev", typ, 1 if live else 0, json.dumps(SEEDED[eid]), at))

    # ---------- A. API v1 ----------
    s, _, b = call("GET", V1, key=None)
    check("v1 tanpa key", s == 401 and err(b) == e("api_key_missing"), (s, b))
    s, _, b = call("GET", V1, key=MAIN, bearer=True)
    check("v1 Bearer tidak dibaca", s == 401 and err(b) == e("api_key_missing"), (s, b))
    s, _, b = call("GET", V1, key="salah")
    check("v1 key salah", s == 401 and err(b) == e("api_key_invalid"), (s, b))
    s, _, b = call("GET", V1, key=BACA)
    check("v1 key tambahan ditolak", s == 401 and err(b) == e("api_key_invalid"), (s, b))
    s, _, b = call("GET", V1, key=PREV)
    check("v1 key lama dalam tenggang", s == 200, (s, b))

    s, _, b = call("POST", V1, {"amount": "5000", "description": "Kopi", "qrisId": "qr_2"})
    j = json.loads(b) if s == 201 else {}
    p = j.get("payment", {})
    check("v1 buat 201", s == 201 and set(j) == {"payment"} and set(p) == V1_KEYS
          and p["amount"] == 5000 and p["qrisLabel"] == "Kasir 2"
          and p["qrString"] == make_dynamic(build_static_sample("TOKO DUA"), p["payable"])
          and p["referenceId"] == "" and p["livemode"] is True, (s, b))
    rs = [call("POST", V1, {} if a == "TANPA" else {"amount": a})
          for a in (True, 1.5, [1], {}, "abc", 0, "TANPA")]
    check("v1 amount tidak sah", all(s == 400 and err(b) == e("amount_invalid") for s, _, b in rs),
          [(s, b) for s, _, b in rs])
    r0 = call("POST", V1, {"amount": 1000, "description": None})
    rs = [call("POST", V1, {"amount": 1000, "description": d}) for d in (["x"], "a\ud800")]
    check("v1 keterangan", r0[0] == 201 and body(r0)["payment"]["description"] == ""
          and all(s == 400 and err(b) == e("description_invalid") for s, _, b in rs),
          (r0, [(s, b) for s, _, b in rs]))
    s, _, b = call("POST", V1, {"amount": 1000, "qrisId": "qr_mati"})
    check("v1 qrisId tidak sah", s == 400 and err(b) == e("qris_not_found"), (s, b))
    s, h, b = call("POST", V1, raw="{")
    check("v1 JSON rusak", s == 400 and err(b) == e("invalid_json")
          and h.get("Content-Type") == "application/json", (s, h.get("Content-Type"), b))

    s, _, b = call("GET", V1)
    check("v1 kedaluwarsa otomatis", s == 200 and status_of("ap_kedaluwarsa") == "expired"
          and len(api_events("m_api", "payment.expired", "ap_kedaluwarsa")) == 1, (s, b[:200]))
    pays = json.loads(b)["payments"] if s == 200 else []
    ca = [x["createdAt"] for x in pays]
    uji = [x for x in pays if x["id"] == "ap_uji"]
    check("v1 daftar", s == 200 and len(pays) <= 50 and ca == sorted(ca, reverse=True)
          and len(uji) == 1 and uji[0]["livemode"] is False, (s, len(pays), uji))
    rs = [call("GET", V1 + "/ap_detail"), call("GET", V1 + "/ap_detail/lain")]
    r_al = call("GET", V1 + "/al_1")
    r_post = call("POST", V1 + "/ap_detail")
    r_lain = call("GET", "/api/v1/lain")
    r_put = call("PUT", V1)
    check("v1 detail", all(s == 200 and json.loads(b)["payment"]["id"] == "ap_detail" for s, _, b in rs)
          and r_al[0] == 404 and err(r_al[2]) == e("invoice_not_found")
          and r_post[0] == 404 and err(r_post[2]) == e("not_found")
          and r_lain[0] == 404 and err(r_lain[2]) == e("not_found")
          and r_put[0] == 405 and err(r_put[2])[0] == "method_not_allowed",
          [(s, b[:120]) for s, _, b in rs + [r_al, r_post, r_lain, r_put]])

    rs = [call("GET", V1, key=LAIN) for _ in range(130)]
    st = [s for s, _, _ in rs]
    check("v1 laju 429", st[:120] == [200] * 120 and st[120:] == [429] * 10
          and err(rs[120][2]) == ("rate_limited", "Terlalu banyak request. Batas 120 request/menit."),
          (st, rs[120][2]))

    # ---------- B. v2 umum, laju, qris, perangkat ----------
    s, h, b = call("GET", "/api/v2/openapi.json", key=None)
    check("openapi sama dengan Python", s == 200 and h.get("Content-Type") == "application/json"
          and json.loads(b) == openapi_spec.spec(), (s, h.get("Content-Type")))
    s, _, b = call("HEAD", "/api/v2/openapi.json", key=None)
    check("openapi HEAD", s == 200 and b == b"", (s, b[:100]))
    r = call("POST", "/api/v2/openapi.json", key=None)
    check("openapi POST butuh key", pr(r, 401, "unauthorized"), r)

    s, h, b = call("GET", INV + "?limit=5", key=None)
    check("tanpa key 401", s == 401 and h.get("Content-Type") == "application/problem+json"
          and HEX32.fullmatch(h.get("X-Request-Id") or "") is not None
          and json.loads(b) == {"type": "https://qrislistener.local/problems/unauthorized",
                                "title": "Tidak terautentikasi", "status": 401,
                                "detail": "Sertakan header X-API-Key atau Authorization: Bearer.",
                                "instance": "/api/v2/invoices?limit=5", "code": "unauthorized"},
          (s, dict(h), b))
    rs = [call("GET", INV, key=k, headers={"Origin": "https://contoh.id"}) for k in (None, MAIN)]
    check("Origin ditolak lebih dulu", all(pr(r, 403, "browser_not_allowed",
                                              title="Permintaan browser tidak diizinkan",
                                              detail="API key hanya untuk server-ke-server.")
                                           for r in rs), rs)
    st = [call("GET", INV, key=None, headers={"Authorization": "Bearer   " + MAIN + "  "})[0],
          call("GET", INV, key=None, headers={"Authorization": "bearer " + MAIN})[0],
          call("GET", INV, key=MAIN, bearer=True, headers={"X-API-Key": "salah"})[0],
          call("GET", INV, key=MAIN, bearer=True, headers={"X-API-Key": ""})[0]]
    check("Bearer", st == [200, 401, 401, 200], st)
    st = [call("GET", INV, key=k)[0] for k in (MATI, LEWAT, TENGGANG)]
    check("key tambahan", st == [401, 401, 200], st)
    st = [call("GET", INV, key=k)[0] for k in (PREV, PREV_LEWAT)]
    check("key utama lama", st == [200, 401], st)
    s, _, _ = call("GET", INV, key=BACA)
    cutoff = int(time.time() * 1000) - 60_000
    k_used = one("SELECT last_used_at FROM api_keys WHERE id='k_baca'")["last_used_at"]
    m_used = one("SELECT api_key_last_used_at FROM merchants WHERE id='m_api'")["api_key_last_used_at"]
    check("last_used_at terisi", s == 200 and (k_used or 0) >= cutoff and (m_used or 0) >= cutoff,
          (s, k_used, m_used, cutoff))
    t = [prob(call("GET", INV, key=None, headers={"Accept-Language": al})[2]).get("title")
         for al in ("en-US,en;q=0.9", "EN", "id-ID")]
    check("judul Inggris", t == ["Unauthorized", "Unauthorized", "Tidak terautentikasi"], t)
    r = call("POST", INV, {"amount": 1000}, key=BACA)
    rs = [call("GET", path, key=TULIS) for path in (INV, "/api/v2/qris", "/api/v2/events")]
    s_sp = call("GET", "/api/v2/events", key=SPASI)[0]
    check("scope kurang", pr(r, 403, "forbidden_scope", title="Scope tidak cukup",
                             detail="Endpoint ini memerlukan scope invoices:write.")
          and [pr(x, 403, "forbidden_scope") and prob(x[2])["detail"] for x in rs]
          == [f"Endpoint ini memerlukan scope {sc}." for sc in
              ("invoices:read", "invoices:read", "events:read")]
          and s_sp == 200, (r, rs, s_sp))
    r = call("GET", "/api/v2/tidakada?a=1", key=DAFTAR)
    check("kedaluwarsa sebelum routing", pr(r, 404, "not_found", title="Endpoint tidak ditemukan",
                                            instance="/api/v2/tidakada?a=1")
          and status_of("da_exp") == "expired"
          and len(api_events("m_daftar", "payment.expired", "da_exp")) == 1, r)
    rs = [call("POST", "/api/v2/qris"), call("GET", INV + "/ap_detail/cancel")]
    check("endpoint tak dikenal", all(pr(x, 404, "not_found") for x in rs), rs)
    s, h, b = raw_413(INV)
    check("413 v2", s == 413 and h.get("Content-Type") == "application/json"
          and err(b) == e("body_too_large"), (s, h.get("Content-Type"), b))
    s, _, b = call("DELETE", INV)
    check("DELETE v2 405", s == 405 and err(b)[0] == "method_not_allowed", (s, b))

    s, h, b = call("GET", "/api/v2/qris", key=LAJU)
    check("header laju", s == 200 and h.get("RateLimit-Limit") == "120"
          and h.get("RateLimit-Remaining") == "119" and h.get("RateLimit-Reset") == "60"
          and HEX32.fullmatch(h.get("X-Request-Id") or "") is not None, (s, dict(h)))
    rs = [call("GET", "/api/v2/qris", key=LAJU) for _ in range(120)]
    st = [x[0] for x in rs]
    h = rs[-1][1]
    reset = h.get("RateLimit-Reset") or ""
    check("laju per key", st[:119] == [200] * 119
          and pr(rs[-1], 429, "rate_limited", title="Terlalu banyak request",
                 detail="Batas 120 request/menit per API key.")
          and h.get("RateLimit-Remaining") == "0" and h.get("Retry-After") == reset
          and reset.isdigit() and 1 <= int(reset) <= 60, (st, dict(h), rs[-1][2]))
    s, _, b = call("GET", "/api/v2/qris", key=BACA)
    check("key lain tidak terblokir", s == 200, (s, b))
    s, _, b = call("GET", INV, key=LAIN)
    check("v1 tidak menghabiskan v2", s == 200, (s, b[:200]))

    r = call("GET", "/api/v2/qris")
    check("qris live", r[0] == 200 and body(r)["data"] == [
        {"id": "qr_1", "label": "Kasir 1", "provider": "dana", "nmid": "ID111", "usable": True},
        {"id": "qr_2", "label": "Kasir 2", "provider": "gopay", "nmid": "", "usable": True}], r)
    r = call("GET", "/api/v2/qris", key=UJI)
    d = body(r)["data"] if r[0] == 200 else []
    check("qris mode uji", r[0] == 200 and [x["id"] for x in d] == ["qr_1", "qr_2", "qr_mati"]
          and d[-1]["usable"] is False, r)
    r = call("GET", "/api/v2/qris", key=BATAS)
    check("qris terbatas", r[0] == 200 and ids(r) == ["qr_1"], r)
    r = call("GET", "/api/v2/devices")
    check("perangkat", r[0] == 200 and body(r)["data"] == [
        {"id": "d_on", "name": "HP Aktif", "app_version": "0.3.0", "online": True,
         "last_seen_at": iso(now)},
        {"id": "d_off", "name": "HP Lama", "app_version": "0.2.0", "online": False,
         "last_seen_at": iso(now - HOUR)}], r)
    off = api_events("m_api", "device.offline")
    check("device.offline tercatat", len(off) == 1
          and off[0][1]["data"]["device"] == {"id": "d_off", "name": "HP Lama", "online": False}
          and one("SELECT online_state FROM devices WHERE id='d_off'")["online_state"] == 0, off)

    # ---------- C. v2 buat tagihan ----------
    def mk(obj=None, key=MAIN, headers=None, raw=None):
        return call("POST", INV, obj, key=key, headers=headers, raw=raw)

    rs = [mk(raw="{", key=BUAT) for _ in range(120)]
    r = mk({"amount": 1000}, key=BUAT2)
    check("batas buat per akun", all(pr(x, 400, "invalid_json", title="Body bukan JSON valid") for x in rs)
          and pr(r, 429, "rate_limited", detail="Batas 120 pembuatan invoice/menit per akun.")
          and r[1].get("Retry-After") == "60" and r[1].get("RateLimit-Limit") == "120",
          ([x[0] for x in rs], r[0], dict(r[1]), r[2]))

    s, h, b = mk({"amount": 50000, "description": "Topup", "reference_id": "ORD-1"})
    p = json.loads(b) if s == 201 else {}
    check("201 dan Location", s == 201 and h.get("Location") == INV + "/" + p["id"]
          and set(p) == V2_KEYS and p["fee"] == 0 and p["currency"] == "IDR"
          and p["qris_label"] == "Kasir 1"
          and p["qr_string"] == make_dynamic(build_static_sample("TOKO SATU"), p["payable"])
          and secs(p) == 900 and p["paid_at"] is None
          and p["pay_url"] == f"http://127.0.0.1:{PORT}/pay/" + p["id"]
          and h.get("RateLimit-Limit") == "120", (s, dict(h), b))
    urls = []
    for hd, pre in (({"X-Forwarded-Proto": "https"}, f"https://127.0.0.1:{PORT}/pay/"),
                    ({"X-Forwarded-Proto": "HTTPS"}, f"http://127.0.0.1:{PORT}/pay/"),
                    ({"Host": "toko.contoh"}, "https://toko.contoh/pay/")):
        r = mk({"amount": 1000}, headers=hd)
        p = body(r)
        urls.append((r[0], p.get("pay_url"), r[0] == 201 and p["pay_url"] == pre + p["id"]))
    check("pay_url", [u[2] for u in urls] == [True] * 3, urls)
    rs = [mk({"amount": 1000, "expires_in_minutes": m}) for m in (1, 1440)]
    check("masa berlaku", [x[0] for x in rs] == [201, 201]
          and [secs(body(x)) for x in rs] == [60, 86400], rs)

    r = mk({"amount": 1.5, "description": 5, "reference_id": None, "expires_in_minutes": 0,
            "qris_id": 1, "expected_nmid": 2, "require_detection": "ya"})
    check("validasi berurutan", pr(r, 422, "validation_failed", title="Validasi gagal", detail="")
          and prob(r[2])["errors"] == [
              {"field": "amount",
               "message": "Wajib bilangan bulat positif (rupiah), maksimal 999999999999999."},
              {"field": "description", "message": "Maksimal 255 karakter."},
              {"field": "reference_id", "message": "Maksimal 255 karakter."},
              {"field": "expires_in_minutes", "message": "Bilangan bulat 1\u20131440."},
              {"field": "qris_id", "message": "Harus berupa string."},
              {"field": "expected_nmid", "message": "Harus berupa string."},
              {"field": "require_detection", "message": "Harus boolean (true/false)."}], r)
    rs = [mk({} if a == "TANPA" else {"amount": a})
          for a in (True, 1.0, "5", 0, -1, 10**15, None, "TANPA")]
    check("amount tidak sah", all(x[0] == 422 and fields(x) == ["amount"] for x in rs),
          [(x[0], x[2][:150]) for x in rs])
    rs = [mk({"amount": 1000, "expires_in_minutes": m}) for m in (True, 1441, 1.0)]
    check("expires_in_minutes tidak sah",
          all(x[0] == 422 and fields(x) == ["expires_in_minutes"] for x in rs),
          [(x[0], x[2][:150]) for x in rs])
    r_ok = mk({"amount": 1000, "description": "😀" * 255})
    r_no = mk({"amount": 1000, "description": "😀" * 256})
    check("keterangan 255 emoji", r_ok[0] == 201 and body(r_ok)["description"] == "😀" * 255
          and r_no[0] == 422 and fields(r_no) == ["description"], (r_ok[0], r_no[0], r_no[2][:200]))
    rs = [mk({"amount": 1000, "description": "a\ud800"}),
          mk({"amount": 1000, "reference_id": "a\ud800"}),
          mk({"amount": 1000, "qris_id": "x\ud800"})]
    check("teks surrogate", pr(rs[0], 422, "description_invalid", title="Invoice tidak bisa dibuat")
          and "errors" not in prob(rs[0][2]) and pr(rs[1], 422, "reference_invalid")
          and pr(rs[2], 422, "qris_not_found"), rs)
    r = mk(raw="[1]")
    check("JSON bukan objek", pr(r, 400, "invalid_json"), r)
    r_q2 = mk({"amount": 1000, "qris_id": "qr_2"})
    rs = [mk({"amount": 1000, "qris_id": q}) for q in ("qr_mati", "qr_x")]
    check("qris_id", r_q2[0] == 201 and body(r_q2)["qris_label"] == "Kasir 2"
          and all(pr(x, 422, "qris_not_found") for x in rs), (r_q2, rs))
    testdb.execute("UPDATE merchants SET qris_strategy='round_robin', last_qris_id=NULL WHERE id='m_api'")
    labels = [body(mk({"amount": 2000})).get("qris_label") for _ in range(3)]
    testdb.execute("UPDATE merchants SET qris_strategy='first' WHERE id='m_api'")
    check("round robin", labels == ["Kasir 1", "Kasir 2", "Kasir 1"], labels)
    r1 = mk({"amount": 1000, "expected_nmid": "ID111"})
    r2 = mk({"amount": 1000, "expected_nmid": "ID999"})
    r3 = mk({"amount": 1000, "expected_nmid": "ID999"}, headers={"Accept-Language": "en"})
    r4 = mk({"amount": 1000, "qris_id": "qr_2", "expected_nmid": ""})
    check("expected_nmid", r1[0] == 201
          and pr(r2, 409, "nmid_mismatch", title="Invoice tidak bisa dibuat")
          and pr(r3, 409, "nmid_mismatch", title="NMID mismatch") and r4[0] == 201,
          (r1[0], r2, r3, r4[0]))
    r1 = mk({"amount": 1000, "require_detection": True})
    r2 = mk({"amount": 1000, "require_detection": True}, key=LAIN)
    r3 = mk({"amount": 1000, "require_detection": False}, key=LAIN)
    check("require_detection", r1[0] == 201 and pr(r2, 409, "detection_offline")
          and r3[0] == 201 and body(r3)["qr_string"] == "" and body(r3)["qris_label"] == "",
          (r1[0], r2, r3))
    r1 = mk({"amount": 1000, "qris_id": "qr_2"}, key=BATAS)
    r2 = mk({"amount": 1000}, key=BATAS)
    check("key terbatas QRIS", pr(r1, 422, "qris_not_found")
          and r2[0] == 201 and body(r2)["qris_label"] == "Kasir 1", (r1, r2))
    r = mk({"amount": 7000, "qris_id": "qr_x", "expected_nmid": "zzz", "require_detection": True},
           key=UJI)
    p = body(r) if r[0] == 201 else {}
    check("mode uji", r[0] == 201 and p["livemode"] is False and p["qris_label"] == "QRIS TEST"
          and p["qr_string"] == make_dynamic(build_static_sample("QRIS TEST"), p["payable"]), r)

    idem = {"Idempotency-Key": "order-1"}
    r1 = mk({"amount": 12000}, headers=idem)
    r2 = mk({"amount": 12000}, headers=idem)
    r3 = mk({"amount": 12001}, headers=idem)
    r4 = mk(raw='{"amount":12000}', headers=idem)
    r5 = mk({"amount": 12000}, key=LAIN, headers=idem)
    check("idempotensi", r1[0] == 201 and r1[1].get("Location") == INV + "/" + body(r1)["id"]
          and r2[0] == 201 and body(r2) == body(r1) and r2[1].get("Idempotency-Replayed") == "true"
          and r2[1].get("Location") is None and r2[1].get("RateLimit-Limit") is not None
          and pr(r3, 422, "idempotency_key_reused", title="Idempotency-Key dipakai ulang",
                 detail="Kunci yang sama dipakai dengan body berbeda.")
          and pr(r4, 422, "idempotency_key_reused")
          and r5[0] == 201 and body(r5)["id"] != body(r1)["id"],
          (r1, r2, r3, r4, r5))
    idem = {"Idempotency-Key": "order-mati"}
    r1 = mk({"amount": 13000, "qris_id": "qr_mati"}, headers=idem)
    testdb.execute("UPDATE qris_accounts SET usable=1 WHERE id='qr_mati'")
    r2 = mk({"amount": 13000, "qris_id": "qr_mati"}, headers=idem)
    testdb.execute("UPDATE qris_accounts SET usable=0 WHERE id='qr_mati'")
    row = testdb.query("SELECT response_status FROM idempotency_keys WHERE merchant_id='m_api' "
                       "AND key='order-mati'")
    check("idempotensi gagal tidak disimpan", r1[0] == 422 and r2[0] == 201
          and [x["response_status"] for x in row] == [201], (r1, r2, row))
    r = mk({"amount": 14000}, headers={"Idempotency-Key": "k" * 300})
    row = testdb.query("SELECT key FROM idempotency_keys WHERE merchant_id='m_api' AND key=?",
                       ("k" * 255,))
    check("idempotensi dipotong 255", r[0] == 201 and len(row) == 1, (r[0], row))

    bar = threading.Barrier(16)
    race = []

    def fire():
        bar.wait()
        race.append(mk({"amount": 77000, "description": "balapan"},
                       headers={"Idempotency-Key": "order-race"}))

    th = [threading.Thread(target=fire) for _ in range(16)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    n = one("SELECT count(*) AS n FROM invoices WHERE merchant_id='m_api' "
            "AND description='balapan'")["n"]
    check("idempotensi bersamaan", len(race) == 16 and all(x[0] == 201 for x in race)
          and len({body(x)["id"] for x in race}) == 1 and n == 1,
          ([(x[0], x[2][:80]) for x in race], n))

    # ---------- D. v2 daftar, detail, batal, simulasi ----------
    def lst(q="", key=DAFTAR):
        return call("GET", INV + q, key=key)

    r = lst()
    check("daftar urut", r[0] == 200 and ids(r) == ["da_4", "da_3b", "da_3a", "da_2", "da_1", "da_exp"]
          and body(r)["pagination"] == {"next_cursor": None, "has_more": False}, r)
    p1 = lst("?limit=2")
    c2 = (body(p1)["pagination"]["next_cursor"] if p1[0] == 200 else "") or ""
    p2 = lst("?limit=2&cursor=" + c2)
    c3 = (body(p2)["pagination"]["next_cursor"] if p2[0] == 200 else "") or ""
    p3 = lst("?limit=2&cursor=" + c3)
    check("limit dan kursor", ids(p1) == ["da_4", "da_3b"] and body(p1)["pagination"]["has_more"] is True
          and c2 == b64(f"{T + 3}|da_3b") and ids(p2) == ["da_3a", "da_2"]
          and ids(p3) == ["da_1", "da_exp"] and body(p3)["pagination"]["next_cursor"] is None,
          (p1, p2, p3))
    n_by = {q: len(ids(lst(q))) for q in ("?limit=0", "?limit=1000", "?limit=",
                                          "?limit=%202%20", "?limit=%EF%BC%92")}
    r = lst("?limit=abc")
    check("limit dijepit", n_by == {"?limit=0": 1, "?limit=1000": 6, "?limit=": 6,
                                    "?limit=%202%20": 2, "?limit=%EF%BC%92": 2}
          and pr(r, 422, "validation_failed")
          and prob(r[2])["errors"] == [{"field": "limit", "message": "Harus bilangan bulat."}],
          (n_by, r))
    r_exp, r_kosong, r_bogus = lst("?status=expired"), lst("?status="), lst("?status=bogus")
    check("filter status", ids(r_exp) == ["da_3b", "da_3a", "da_exp"] and len(ids(r_kosong)) == 6
          and pr(r_bogus, 422, "validation_failed")
          and prob(r_bogus[2])["errors"] == [{"field": "status", "message": "Status tidak dikenal."}],
          (r_exp, r_kosong, r_bogus))
    r = lst("?reference_id=R-1")
    check("filter reference_id", ids(r) == ["da_2", "da_1"], r)
    bad = ["!!!", b64("tanpa-pemisah"), b64(f"{10**30}|x"), b64("-5|x"), b64("abc|x"),
           c2.rstrip("=")]
    rs = [lst("?limit=2&cursor=" + c) for c in bad]
    check("kursor tidak sah", all(pr(x, 422, "validation_failed")
                                  and prob(x[2])["errors"] == [{"field": "cursor",
                                                                "message": "Kursor tidak valid."}]
                                  for x in rs), list(zip(bad, rs, strict=True)))
    r = lst("?limit=2&cursor=" + c2[:4] + "%21" + c2[4:])
    check("kursor dengan sisipan", r[0] == 200 and body(r) == body(p2), (r, p2))
    r = lst(key=UJI_DAFTAR)
    check("daftar mode uji", r[0] == 200 and ids(r) == ["da_uji"], r)
    r = lst(key=BATAS_DAFTAR)
    check("daftar terbatas", r[0] == 200 and ids(r) == ["da_4", "da_1"], r)

    s, h, b = call("GET", INV + "/ap_detail", key=DETAIL)
    etag = '"' + hashlib.sha256(json.dumps(json.loads(b), sort_keys=True).encode()).hexdigest()[:32] \
        + '"' if s == 200 else None
    check("detail", s == 200 and len(json.loads(b)) == 16 and set(json.loads(b)) == V2_KEYS
          and h.get("ETag") == etag and h.get("RateLimit-Limit") is not None, (s, dict(h), b))
    s, h, b = call("GET", INV + "/ap_detail", key=DETAIL, headers={"If-None-Match": etag or ""})
    s2, _, _ = call("GET", INV + "/ap_detail", key=DETAIL, headers={"If-None-Match": '"lain"'})
    check("304", s == 304 and b == b"" and h.get("ETag") == etag and s2 == 200, (s, dict(h), b, s2))
    rs = [call("GET", INV + "/" + i, key=k) for i, k in (
        ("tidakada", DETAIL), ("al_1", DETAIL), ("ap_uji", DETAIL), ("ap_detail", UJI),
        ("ap_batal_luar", BATAS))]
    check("detail tidak ditemukan", all(pr(x, 404, "invoice_not_found", title="Invoice tidak ditemukan")
                                        for x in rs), rs)
    r = call("GET", INV + "/ap_tanpa_qris", key=BATAS)
    check("detail tanpa QRIS untuk key terbatas", r[0] == 200 and body(r)["id"] == "ap_tanpa_qris", r)

    def cancel(iid, key):
        return call("POST", f"{INV}/{iid}/cancel", key=key)

    r1 = cancel("ap_batal", DETAIL)
    ev = api_events("m_api", "payment.cancelled", "ap_batal")
    r2 = cancel("ap_batal", DETAIL)
    r3 = cancel("ap_batal_dalam", BACA)
    r4 = cancel("al_1", DETAIL)
    r5 = cancel("ap_batal_luar", BATAS)
    r6 = cancel("ap_batal_dalam", BATAS)
    check("batal", r1[0] == 200 and body(r1)["status"] == "cancelled"
          and len(ev) == 1 and ev[0][0]["livemode"] == 1
          and pr(r2, 409, "invoice_not_pending", title="Invoice tidak bisa dibatalkan",
                 detail="Hanya invoice pending yang bisa dibatalkan.")
          and pr(r3, 403, "forbidden_scope") and pr(r4, 404, "invoice_not_found")
          and pr(r5, 404, "invoice_not_found") and r6[0] == 200 and body(r6)["status"] == "cancelled",
          (r1, ev, r2, r3, r4, r5, r6))
    r = cancel("ap_uji_batal", UJI)
    ev = api_events("m_api", "payment.cancelled", "ap_uji_batal")
    check("batal mode uji", r[0] == 200 and body(r)["status"] == "cancelled"
          and len(ev) == 1 and ev[0][0]["livemode"] == 0, (r, ev))

    def simulate(iid, key):
        return call("POST", f"{INV}/{iid}/simulate", key=key)

    r1 = simulate("ap_uji", DETAIL)
    r2 = simulate("ap_live_sim", UJI)
    r3 = simulate("ap_uji", UJI)
    row = one("SELECT paid_event_id FROM invoices WHERE id='ap_uji'")
    ev = api_events("m_api", "payment.paid", "ap_uji")
    r4 = simulate("ap_uji", UJI)
    rs = [simulate("tidakada", UJI), simulate("al_1", UJI)]
    r5 = simulate("ap_uji_batal", BACA)
    check("simulasi", pr(r1, 403, "test_mode_only", title="Khusus mode uji",
                         detail="Simulasi hanya untuk API key mode uji.")
          and pr(r2, 403, "test_mode_only", detail="")
          and r3[0] == 200 and body(r3)["status"] == "paid" and body(r3)["paid_at"] is not None
          and row["paid_event_id"] == "simulation"
          and len(ev) == 1 and ev[0][0]["livemode"] == 0 and ev[0][1]["data"]["paid_via"] == "simulation"
          and pr(r4, 409, "invoice_not_pending", title="Invoice tidak bisa disimulasikan",
                 detail="Hanya invoice pending yang bisa disimulasikan.")
          and all(pr(x, 404, "invoice_not_found") for x in rs) and pr(r5, 403, "forbidden_scope"),
          (r1, r2, r3, row, ev, r4, rs, r5))

    # ---------- E. v2 events ----------
    EVP = "/api/v2/events"

    def get_ev(q="", key=EV):
        return call("GET", EVP + q, key=key)

    urut = ["evt_e1", "evt_e2a", "evt_e2b", "evt_e3", "evt_e4", "evt_e5", "evt_e6"]
    r = get_ev()
    check("events urut", r[0] == 200 and body(r)["events"] == [SEEDED[x] for x in urut]
          and body(r)["next"] == "evt_e6", r)
    r = get_ev(key=BUAT2)  # BUAT sudah 120 request di menit ini (batas per key)
    check("events kosong", r[0] == 200 and body(r) == {"events": [], "next": None}, r)
    r1 = get_ev("?limit=2")
    r2 = get_ev("?after=evt_e2a&limit=2")
    r3 = get_ev("?limit=0")
    id_api = one("SELECT id FROM api_events WHERE merchant_id='m_api' ORDER BY id LIMIT 1")["id"]
    rs_after = [get_ev("?after=evt_tidakada"), get_ev("?after=" + id_api)]
    rs_int = [get_ev("?limit=x"), get_ev("?wait=x")]
    check("after dan limit", evs(r1) == ["evt_e1", "evt_e2a"] and body(r1)["next"] == "evt_e2a"
          and evs(r2) == ["evt_e2b", "evt_e3"] and len(evs(r3)) == 1
          and all(pr(x, 422, "validation_failed") and prob(x[2])["errors"]
                  == [{"field": "after", "message": "Kursor event tidak dikenal."}] for x in rs_after)
          and all(pr(x, 422, "validation_failed") and prob(x[2])["errors"]
                  == [{"field": "wait/limit", "message": "Harus bilangan bulat."}] for x in rs_int),
          (r1, r2, r3, rs_after, rs_int))
    r1 = get_ev("?types=payment.paid,device.online,payment.paid")
    r2 = get_ev("?types=%20payment.unmatched%20,%20")
    r3 = get_ev("?types=" + ",".join(f"tipe.{i}" for i in range(20)))
    r4 = get_ev("?types=" + ",".join(f"tipe.{i}" for i in range(21)))
    check("types", evs(r1) == ["evt_e1", "evt_e2a", "evt_e2b", "evt_e3", "evt_e4"]
          and evs(r2) == ["evt_e5"] and r3[0] == 200
          and pr(r4, 422, "validation_failed")
          and prob(r4[2])["errors"] == [{"field": "types", "message": "Maksimal 20 tipe event."}],
          (r1, r2, r3, r4))
    r = get_ev(key=UJI_EV)
    check("events mode uji", r[0] == 200 and evs(r) == ["evt_uji"], r)
    r1 = get_ev(key=BATAS_EV)
    r2 = get_ev("?types=payment.paid&limit=1", key=BATAS_EV)
    r3 = get_ev("?types=payment.paid&limit=1&after=evt_e1", key=BATAS_EV)
    r4 = get_ev("?after=evt_e6", key=BATAS_EV)
    check("events terbatas", evs(r1) == ["evt_e1", "evt_e4", "evt_e6"]
          and evs(r2) == ["evt_e1"] and body(r2)["next"] == "evt_e1" and evs(r3) == ["evt_e4"]
          and r4[0] == 200 and body(r4) == {"events": [], "next": "evt_e6"}, (r1, r2, r3, r4))

    t0 = time.time()
    r = get_ev("?types=payment.refunded&wait=2")
    dt = time.time() - t0
    check("long-poll habis waktu", r[0] == 200 and body(r) == {"events": [], "next": None}
          and dt >= 1.9, (r, dt))
    t0 = time.time()
    r = get_ev("?types=payment.refunded&wait=-5")
    dt = time.time() - t0
    check("wait negatif", r[0] == 200 and dt < 1.5, (r, dt))

    lp = {}

    def poll():
        t1 = time.time()
        lp["r"] = get_ev("?types=payment.cancelled&wait=10")
        lp["dt"] = time.time() - t1

    th = threading.Thread(target=poll)
    t_start = time.time()
    th.start()
    time.sleep(0.5)  # di antara putaran poll (1 detik)
    if testdb.BACKEND == "postgres":
        hang = one("SELECT count(*) AS n FROM pg_stat_activity WHERE state = 'idle in transaction' "
                   "AND pid <> pg_backend_pid() AND datname = current_database() "
                   "AND state_change < now() - interval '200 ms'")["n"]
        no_hang = hang == 0
    else:
        # SQLite memakai WAL: pembaca tidak memblokir penulis, jadi cek ini hanya
        # menangkap transaksi tulis yang menggantung (tulis dari luar harus berhasil).
        t1 = time.time()
        try:
            testdb.execute("UPDATE merchants SET name=name WHERE id='m_ev'")
            hang = round(time.time() - t1, 3)
            no_hang = hang < 1.0
        except Exception as ex:
            hang, no_hang = repr(ex), False
    time.sleep(max(0.0, t_start + 1.5 - time.time()))
    rc = call("POST", INV + "/inv_e3/cancel", key=EV)
    th.join(20)
    r = lp.get("r", (0, {}, b"{}"))
    got = body(r).get("events", []) if r[0] == 200 else []
    check("long-poll menerima event", rc[0] == 200 and r[0] == 200 and len(got) == 1
          and got[0]["type"] == "payment.cancelled" and got[0]["data"]["invoice"]["id"] == "inv_e3"
          and 1.5 <= lp.get("dt", 0) <= 4.5, (rc, r, lp.get("dt")))
    check("long-poll tanpa transaksi menggantung", no_hang, hang)

    # 6 berurutan > batas 5 aktif per merchant: slot bocor membuat poll kembali tanpa menunggu.
    waits = []
    for _ in range(6):
        t1 = time.time()
        r = get_ev("?types=tipe.tidakada&wait=1")
        waits.append((r[0], round(time.time() - t1, 3)))
    check("long-poll melepas slot", all(s == 200 and d >= 0.9 for s, d in waits), waits)

    print(f"Semua {len(PASS)} pemeriksaan lolos.")
finally:
    proc.terminate()
    proc.wait(10)
