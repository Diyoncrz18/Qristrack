"""Vektor kebenaran dari Python untuk port TypeScript (web/lib/vektor-python.json).
Tanpa argumen: bangun ulang di memori dan bandingkan dengan berkas. Dengan --tulis: tulis berkas.
Berkas kedua web/lib/openapi.json disalin dari openapi_spec.spec() dengan aturan yang sama."""
import base64
import binascii
import ipaddress
import json
import os
import sys
import time
from urllib.parse import parse_qs

import amount_parser as ap
import openapi_spec
import qris
import webhooks

JALUR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "lib", "vektor-python.json")
JALUR_OPENAPI = os.path.join(os.path.dirname(JALUR), "openapi.json")

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK  " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


TEKS_INT = [
    "12", " 12 ", "\uff11\uff12", "\u0663", "1_000", "+7", "-3", "1__0", "_1", "1_", "", " ",
    "1.0", "1e3", "\u00b2", "0x10", "\u00a012\u2003", "12\x85", "\x1c5\x1f", "\ufeff12",
    "9" * 4300, "9" * 4301,
]

# Teks JSON mentah; backslash literal supaya Python yang mengurai, bukan literal Python.
NILAI_JSON = [
    "0", "1", "-0", "1.0", "-0.0", "1.5", "1e16", "1e15", "1e-5", "0.0001", "-1.5e-7",
    "123456789012345680", "12345678901234567890", "1e400", "true", "false", "null",
    '""', '"a\'b"', '"a\\"b\'"', "[]", "{}", '[1, "a", null, true, 1.5]',
    '{"a": [1, {"b": "x"}]}', '"\\ud800"',
    '["\\u0000\\n\\t\\u00e9\\u200b\\ud83d\\ude00\\\\"]', '["\\ud800", "it\'s"]',
]


# (teks, pkg, pola): kasus test_unit_pure.py, test_e2e.py, dan tepi regex/Unicode.
EKSTRAK = [
    ("Pembayaran diterima Rp50.123", "com.gojek.gopaymerchant", None),
    ("Rp 50.123,00", "com.bca.msb", None),
    ("", None, None), (None, None, None),
    ("tidak ada nominal di sini", None, None),
    ("bayar 5000 IDR sukses", None, None),
    ("total 7.500 lunas", None, None),
    ("transaksi sebesar Rp 12.000 berhasil", "com.bca.msb", None),
    ("Pembayaran Masuk Rp10.001 diterima DANA Bisnis", "id.dana", None),
    ("Kamu bayar Rp10.001 ke Toko", "id.dana", None),
    ("Promo Rp10.001", "id.dana", None),
    ("bayar 777 Rp5.000", "com.bca.msb", [r"bayar (\d+)"]),
    ("Rp9.000", None, [r"(\d+)+$"]),
    ("Rp8.000", None, ["(", r"Rp\s?(\d+)"]),
    ("abc 42", None, [r"(zzz)|(\d+)"]),
    ("nominal \u00b2", None, [r"nominal (\S)"]),
    ("Rp0", None, None),
    ("Rp1" + "0" * 15, None, None),
    ("Rp" + "9" * 15, None, None),
    (" " * 2001 + "Rp5.000", None, None),
    ("Rp \u00b2\u00b2", "id.dana", [r"Rp\s?(\S+)"]),
    ("Rp \u00b2\u00b2 lalu Rp10.000", "id.dana", [r"Rp\s?(\S+)"]),
    ("Pembayaran diterima Rp50.123", "id.dana", None),
    ("Rp\u0665\u0660\u0660\u0660 diterima", "id.dana", []),
    ("Rp\uff15.000 masuk", "com.contoh", []),
    ("\u00e9Kamu bayar Rp10.001 diterima", "id.dana", []),
    ("Kamu\u00a0bayar Rp10.001", "id.dana", []),
    ("rp 12.000 DITERIMA", "id.dana", []),
    ("\U0001f600" * 1999 + " Rp5.000", None, []),
    ("\U0001f600" * 1995 + " Rp5.000", None, []),
    ("Dana masuk: 12.345", "com.bca.msb", [r"masuk\:\s(?P<n>[\d.]+)"]),
    ("total 7", None, [r"(?i)TOTAL\s(\d+)"]),
    ("a{b 99", None, [r"a{b (\d+)"]),
    ("x]9", None, [r"x](\d)"]),
    ("n=5\n", None, [r"n=(\d)$"]),
    ("A\r1", None, [r"A.(\d)"]),
    ("ab12", None, [r"\bab(\d+)"]),
    ("\u00e9ab12", None, [r"\bab(\d+)"]),
    ("12 x", None, [r"(\d+)\Z"]),
    ("v 3", None, [r"v\s{,2}(\d)"]),
    ("1x", None, [r"(\d)(?P=n)"]),
    ("Rp9", None, [r"[]a](\d)"]),
    ("Rp1.000", None, [r"(?#a\)b)Rp(?P<n>[\d.]+)"]),
]


B64 = [
    "", "YQ==", "YQ", "YQ=", "YQ===", "=YQ==", "YWJj", "YW Jj", "YW!Jj", "YQ==YWJj", "Y", "YWJjZA",
    "YWJjZA=", "YWJjZA==", "-_-_", "+/+/", "\u00e9", "YR==",
    base64.urlsafe_b64encode(b"1766102400000|inv_1").decode(),
]

DUMPS = [
    r'{"b": 1, "a": [true, null, -5]}', r'{"s": "\u00e9\ud83d\ude00\u0000\u007f\"\\/\b\f\n\r\t\u001f"}',
    r'{"x": "\ud800"}', r'{"z": {"y": 1, "x": {}}, "a": []}', '"teks"', "12345678901234567",
]

QS = [
    "limit=", "limit=&limit=5", "limit=+2+", "a=%ZZ", "a=%C3%28", "a=1;b=2", "a+b=c+d",
    "types=a,b&types=c", "x", "=y", "limit=%EF%BC%92",
]

# Tanpa alamat IPv4-mapped (str() berubah di Python 3.13) dan tanpa alamat berzona.
IP = [
    "203.0.113.10", "2001:DB8::1", "2001:db8:0:0:0:0:0:1", "2001:0db8:0000:0000:0001:0000:0000:0001",
    "2001:db8::", "::", "::1", "1.2.3.04", "1.2.3", "bukan-ip", "",
]


def b64():
    out = []
    for s in B64:
        try:
            hasil = base64.urlsafe_b64decode(s.encode()).hex()
        except binascii.Error:
            hasil = None
        out.append({"s": s, "hex": hasil})
    return out


def dumps():
    return [{"json": t, "hasil": json.dumps(json.loads(t), sort_keys=True)} for t in DUMPS]


def qs():
    return [{"q": q, "hasil": {k: v[0] for k, v in parse_qs(q).items()}} for q in QS]


def ip():
    out = []
    for s in IP:
        try:
            hasil = str(ipaddress.ip_address(s))
        except ValueError:
            hasil = None
        out.append({"s": s, "hasil": hasil})
    return out


def _dinamis_statis():
    bawaan = qris.build_static_sample()
    ulang = qris.make_dynamic(bawaan, 12345)
    non_ascii = qris.build_tlv(
        [(t, "TOKO \u00e9" if t == "59" else v) for t, v in qris.parse_tlv(bawaan) if t != "63"]
    )
    # tag 55 tepat setelah 53: cabang sisip-sebelum-55 di make_dynamic
    sebelum_55 = []
    for t, v in qris.parse_tlv(bawaan):
        if t != "63":
            sebelum_55.append((t, v))
            if t == "53":
                sebelum_55.append(("55", "02"))
    return [
        (bawaan, 12345),
        (qris.build_static_sample("QRIS TEST"), 40001),
        (qris.build_static_sample("WARUNG X", "BANDUNG"), 1),
        (ulang, 777),
        (qris.build_tlv(qris.parse_tlv(bawaan)[:-1] + [("55", "01")]), 100),
        (qris.build_tlv(sebelum_55), 100),
        (bawaan, 0),
        (bawaan, -5),
        (qris.build_tlv([("00", "02"), ("01", "11")]), 1),
        ("000201" + "5402+1", 1),
        ("0002\u06601", 1),
        ("000201" + "54+19", 1),
        ("000201" + "54\u066019", 1),
        ("000201" + "54-10", 1),
        (non_ascii, 5),
        ("", 1),
        ("00", 1),
    ]


def dinamis():
    out = []
    for statis, nominal in _dinamis_statis():
        try:
            hasil = qris.make_dynamic(statis, nominal)
        except ValueError:
            hasil = None
        out.append({"statis": statis, "nominal": nominal, "hasil": hasil})
    return out


def sampel():
    return {"bawaan": qris.build_static_sample(), "uji": qris.build_static_sample("QRIS TEST")}


def teks_int():
    out = []
    for s in TEKS_INT:
        try:
            hasil = str(int(s))
        except ValueError:
            hasil = None
        out.append({"s": s, "hasil": hasil})
    return out


def nilai_json():
    out = []
    for t in NILAI_JSON:
        v = json.loads(t)
        out.append({"json": t, "str": str(v), "truthy": bool(v)})
    return out


def pola_bawaan():
    return {"provider": ap.PROVIDER_PATTERNS, "generik": ap._GENERIC, "keluar": ap._OUTGOING.pattern,
            "bersarang": ap._NESTED_QUANT.pattern, "ketat": sorted(ap.STRICT_PROVIDERS)}


def ekstrak():
    return [{"teks": t, "pkg": k, "pola": p, "hasil": ap.extract_amount(t, k, p)} for t, k, p in EKSTRAK]


def ssrf():
    urls = [f"{skema}://{host}/" for skema in ("http", "https") for host in ("127.0.0.1", "localhost", "[::1]")]
    urls += ["http://8.8.8.8/", "https://8.8.8.8/", "ftp://8.8.8.8/", "https://127.0.0.2/", "https://10.0.0.5:8443/x"]
    lama = os.environ.get("ALLOW_LOCAL_WEBHOOKS")
    out = []
    for lokal in (False, True):
        os.environ["ALLOW_LOCAL_WEBHOOKS"] = "1" if lokal else "0"
        out += [{"url": u, "lokal": lokal, "hasil": webhooks._url_blocked(u)} for u in urls]
    if lama is None:
        del os.environ["ALLOW_LOCAL_WEBHOOKS"]
    else:
        os.environ["ALLOW_LOCAL_WEBHOOKS"] = lama
    return out


def teks_ip(ip):
    # Bukan str() atau exploded: teks alamat IPv4-mapped berubah di tengah seri Python 3.12.
    h = f"{int(ip):032x}"
    return str(ip) if ip.version == 4 else ":".join(h[i:i + 4] for i in range(0, 32, 4))


def ip_blokir():
    alamat = []
    for c in (ipaddress._IPv4Constants, ipaddress._IPv6Constants):
        for n in c._private_networks + c._private_networks_exceptions:
            alamat += [teks_ip(n[0]), teks_ip(n[-1])]
    alamat += ["100.64.0.0", "100.127.255.255", "100.128.0.0", "198.18.0.0", "198.19.255.255", "224.0.0.1",
               "ff02::1", "8.8.8.8", "2001:4860:4860::8888", "::ffff:10.0.0.1", "::ffff:8.8.8.8"]
    out = []
    for a in dict.fromkeys(alamat):
        if a == "127.0.0.1" or ipaddress.ip_address(a) == ipaddress.ip_address("::1"):
            continue  # loopback sudah diuji di ssrf
        url = f"https://[{a}]/" if ":" in a else f"https://{a}/"
        out.append({"ip": a, "blokir": webhooks._url_blocked(url) != ""})
    return out


KUNCI = [
    "whsec_dW5pdA==", "whsec_a", "whsec_dW5pdA", "whsec_dW5p dA==", "whsec_ab-_cd==", "whsec_\u00e9", "whsec_",
    "polos", "",
]

# (payload, secrets)
KIRIMAN = [
    ('{"id": "evt_1", "type": "payment.paid"}', ["whsec_dW5pdA=="]),
    ('{"id": "evt_2"}', ["whsec_dW5pdA==", "polos"]),
    ('{"id": "evt_3"}', [""]),
    ('{"id": "evt_4", "catatan": "\U0001f4b0 lunas"}', ["whsec_dW5pdA=="]),
    ("bukan json", ["whsec_dW5pdA=="]),
    ('{"type": "tanpa id"}', ["whsec_dW5pdA=="]),
    ('[{"id": "evt_7"}]', ["whsec_dW5pdA=="]),
]


def kunci():
    return [{"secret": s, "hex": webhooks._signing_key(s).hex()} for s in KUNCI]


def kiriman():
    """Header yang disusun _deliver, ditangkap tanpa jaringan dan tanpa database."""
    ts, dikirim, out = 1766102400, [], []

    def tangkap(req, timeout):
        dikirim.append(req)
        raise OSError("tidak dikirim")

    lama = webhooks.open_no_redirect, webhooks._url_blocked, webhooks._secrets_for, time.time
    try:
        webhooks.open_no_redirect, webhooks._url_blocked, time.time = tangkap, lambda url: "", lambda: ts
        for i, (payload, secrets) in enumerate(KIRIMAN):
            webhooks._secrets_for = lambda row, s=secrets: s
            webhooks._deliver({"id": f"whd_{i}", "url": "https://contoh.test/", "payload": payload})
            out.append({"id": f"whd_{i}", "payload": payload, "secrets": secrets, "ts": str(ts),
                        "header": {k.lower(): v for k, v in dikirim[-1].header_items()}})
    finally:
        webhooks.open_no_redirect, webhooks._url_blocked, webhooks._secrets_for, time.time = lama
    return out


def bangun():
    return {"teks_int": teks_int(), "nilai_json": nilai_json(), "pola_bawaan": pola_bawaan(), "ekstrak": ekstrak(),
            "dinamis": dinamis(), "sampel": sampel(), "b64": b64(), "dumps": dumps(), "qs": qs(), "ip": ip(),
            "ssrf": ssrf(), "ip_blokir": ip_blokir(),
            "kunci": kunci(), "kiriman": kiriman()}


def serialkan(d):
    return json.dumps(d, ensure_ascii=True, indent=1) + "\n"


if "--tulis" in sys.argv:
    for jalur, isi in ((JALUR, bangun()), (JALUR_OPENAPI, openapi_spec.spec())):
        with open(jalur, "w", encoding="utf-8", newline="\n") as f:
            f.write(serialkan(isi))
        print("ditulis", os.path.normpath(jalur))
    sys.exit(0)

with open(JALUR, encoding="utf-8", newline="") as f:
    ada = json.loads(f.read())
baru = bangun()
for bagian in baru:
    check(f"vektor {bagian} mutakhir", ada.get(bagian) == baru[bagian])

with open(JALUR_OPENAPI, encoding="utf-8") as f:
    check("openapi mutakhir", json.loads(f.read()) == openapi_spec.spec())

print(f"Semua {N} pemeriksaan lolos.")
