"""Vektor kebenaran dari Python untuk port TypeScript (web/lib/vektor-python.json).
Tanpa argumen: bangun ulang di memori dan bandingkan dengan berkas. Dengan --tulis: tulis berkas."""
import json
import os
import sys

import amount_parser as ap

JALUR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "lib", "vektor-python.json")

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
]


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


def bangun():
    return {"teks_int": teks_int(), "nilai_json": nilai_json(), "pola_bawaan": pola_bawaan(), "ekstrak": ekstrak()}


def serialkan(d):
    return json.dumps(d, ensure_ascii=True, indent=1) + "\n"


if "--tulis" in sys.argv:
    with open(JALUR, "w", encoding="utf-8", newline="\n") as f:
        f.write(serialkan(bangun()))
    print("ditulis", os.path.normpath(JALUR))
    sys.exit(0)

with open(JALUR, encoding="utf-8", newline="") as f:
    ada = json.loads(f.read())
baru = bangun()
for bagian in baru:
    check(f"vektor {bagian} mutakhir", ada.get(bagian) == baru[bagian])

print(f"Semua {N} pemeriksaan lolos.")
