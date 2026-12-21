"""Vektor kebenaran dari Python untuk port TypeScript (web/lib/vektor-python.json).
Tanpa argumen: bangun ulang di memori dan bandingkan dengan berkas. Dengan --tulis: tulis berkas."""
import json
import os
import sys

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


def bangun():
    return {"teks_int": teks_int(), "nilai_json": nilai_json()}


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
