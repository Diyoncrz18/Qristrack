"""Kontrak dasar HTTP: healthz, HEAD, metode tak didukung, OPTIONS, garis
miring. Kotak hitam, jalan terhadap server Python maupun Next.js.
Jalankan: python test_contract_dasar.py
"""
from __future__ import annotations

import http.client
import json
import os
import sys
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
PORT = 8788
BASE = f"http://127.0.0.1:{PORT}"


def err(b):
    j = json.loads(b)
    return j["code"], j["message"]


def req(method, path, body=None, headers=None):
    r = urllib.request.Request(BASE + path, data=body, method=method,
                               headers=headers or {})
    try:
        with _opener.open(r, timeout=10) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


DB_FILE = os.path.join(os.path.dirname(__file__), "test_contract_dasar.db")
testdb.cleanup("contract_dasar", DB_FILE)
proc = testdb.launch(PORT, "contract_dasar", DB_FILE)
try:
    testdb.wait_ready(BASE, proc)

    s, h, b = req("GET", "/healthz")
    check("healthz 200 ok", s == 200 and json.loads(b) == {"ok": True})
    check("healthz JSON", h["Content-Type"].startswith("application/json"))
    s, h, b = req("HEAD", "/healthz")
    check("HEAD healthz tanpa body", s == 200 and b == b"")
    for m, p in (("PUT", "/healthz"), ("DELETE", "/api/v2/invoices"),
                 ("PATCH", "/v1/listener/heartbeat")):
        s, h, b = req(m, p)
        check(f"{m} {p} 405", s == 405 and json.loads(b)["code"] == "method_not_allowed"
              and json.loads(b)["message"] == "Metode HTTP tidak didukung; gunakan GET, HEAD, atau POST.", b.decode())
        check(f"{m} {p} Allow", h["Allow"] == "GET, HEAD, POST, OPTIONS")
    s, h, b = req("OPTIONS", "/api/v2/invoices")
    check("OPTIONS 204", s == 204 and h["Allow"] == "GET, HEAD, POST, OPTIONS")
    s, h, b = req("POST", "/v1/listener/heartbeat/", b"{}")
    check("garis miring akhir: 401 device_unknown",
          s == 401 and err(b) == ("device_unknown", "device_unknown"), str((s, b)))
    s, h, b = req("POST", "/healthz", b"{}")
    check("POST /healthz 200", s == 200 and json.loads(b) == {"ok": True}, str((s, b)))
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    c.putrequest("POST", "/healthz"); c.putheader("Content-Length", "70000"); c.endheaders()
    r = c.getresponse(); b = r.read(); c.close()
    check("POST /healthz besar 413", r.status == 413 and err(b) == ("body_too_large", "body_too_large"), str((r.status, b)))

    print(f"Semua {len(PASS)} pemeriksaan lolos.")
finally:
    proc.terminate()
    proc.wait(10)
