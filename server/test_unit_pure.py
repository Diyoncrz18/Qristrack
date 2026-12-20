"""Tes unit fungsi murni: amount_parser, qris, pembantu security, dan templates. Tanpa jaringan."""
import os
import re
import time
from datetime import datetime

# security mengimpor db; DB tidak disentuh di berkas ini, tapi jaga bawaan aman.
os.environ.pop("DATABASE_URL", None)

import amount_parser as ap
import qris
import security
import templates as tpl

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK  " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


# ---- amount_parser ----
x = ap.extract_amount
check("gopay: titik ribuan", x("Pembayaran diterima Rp50.123", "com.gojek.gopaymerchant") == 50123)
check("desimal ,00 dibuang", x("Rp 50.123,00", "com.bca.msb") == 50123)
check("teks kosong/None", x("") is None and x(None) is None)
check("tanpa Rp: None", x("tidak ada nominal di sini") is None)
check("generik: IDR", x("bayar 5000 IDR sukses") == 5000)
check("generik: kata nominal", x("total 7.500 lunas") == 7500)
check("bca: sebesar", x("transaksi sebesar Rp 12.000 berhasil", "com.bca.msb") == 12000)
check("dana: uang masuk", x("Pembayaran Masuk Rp10.001 diterima DANA Bisnis", "id.dana") == 10001)
check("dana: uang keluar ditolak", x("Kamu bayar Rp10.001 ke Toko", "id.dana") is None)
check("dana: tanpa kata masuk tidak jatuh ke generik", x("Promo Rp10.001", "id.dana") is None)
check("kustom didahulukan", x("bayar 777 Rp5.000", "com.bca.msb", [r"bayar (\d+)"]) == 777)
check("kustom berisiko diabaikan, jatuh ke bawaan", x("Rp9.000", None, [r"(\d+)+$"]) == 9000)
check("kustom regex rusak dilewati", x("Rp8.000", None, ["(", r"Rp\s?(\d+)"]) == 8)
check("grup None di alternasi tidak meledak", x("abc 42", None, [r"(zzz)|(\d+)"]) == 42)
check("digit unicode non-desimal ditolak", x("nominal ²", None, [r"nominal (\S)"]) is None)
check("nol ditolak", x("Rp0") is None)
check("lebih dari 15 digit ditolak", x("Rp1" + "0" * 15) is None)
check("batas 15 digit diterima", x("Rp" + "9" * 15) == 999_999_999_999_999)
check("teks dipotong 2000 karakter", x(" " * 2001 + "Rp5.000") is None)
check("_to_int bukan string", ap._to_int(None) is None and ap._to_int(5) is None)
check("_to_int ribuan", ap._to_int("1.250.000") == 1250000)
check("pola berisiko: bersarang", ap._pattern_risky(r"(\d+)+$"))
check("pola berisiko: terlalu panjang", ap._pattern_risky("a" * 301))
check("pola aman", not ap._pattern_risky(r"Rp(\d+)"))
check("validate: sah", ap.validate_pattern(r"Rp\s?(\d+)") is None)
check("validate: terlalu panjang", "terlalu panjang" in ap.validate_pattern("a" * 301))
check("validate: bersarang", "bersarang" in ap.validate_pattern(r"(a+)+"))
check("validate: regex rusak", ap.validate_pattern("(").startswith("Regex tidak valid"))
check("validate: tanpa grup", "grup tangkap" in ap.validate_pattern(r"Rp\d+"))

# ---- qris ----
check("crc16 vektor baku", qris.crc16_ccitt(b"123456789") == 0x29B1)
static = qris.build_static_sample()
check("sampel statis CRC sah", qris.verify_crc(static))
check("TLV bolak-balik", qris.build_tlv(qris.parse_tlv(static)) == static)
tags = dict(qris.parse_tlv(static))
check("sampel statis: tag 01 = 11 dan tanpa tag 54", tags["01"] == "11" and "54" not in tags)
check("CRC rusak ditolak", not qris.verify_crc(static[:-1] + ("0" if static[-1] != "0" else "1")))
check("tanpa tag 63 ditolak", not qris.verify_crc("000201"))
check("payload kosong ditolak", not qris.verify_crc(""))
for bad, why in (("0005AB", "panjang tidak cocok"), ("0002AB" + "x", "tidak habis")):
    try:
        qris.parse_tlv(bad); msg = ""
    except ValueError as e:
        msg = str(e)
    check(f"parse_tlv menolak: {why}", why in msg, msg)
dyn = qris.make_dynamic(static, 12345)
dt = dict(qris.parse_tlv(dyn))
check("dinamis: tag 01 = 12", dt["01"] == "12")
check("dinamis: nominal di tag 54", dt["54"] == "12345")
check("dinamis: CRC sah", qris.verify_crc(dyn))
order = [t for t, _ in qris.parse_tlv(dyn)]
check("dinamis: 54 sebelum 58 dan 63 terakhir", order.index("54") < order.index("58") and order[-1] == "63")
again = dict(qris.parse_tlv(qris.make_dynamic(dyn, 777)))
check("nominal ditimpa, bukan digandakan", again["54"] == "777"
      and [t for t, _ in qris.parse_tlv(qris.make_dynamic(dyn, 777))].count("54") == 1)
with_tip = qris.build_tlv([(t, v) for t, v in qris.parse_tlv(static) if t != "63"] + [("55", "01")])
order2 = [t for t, _ in qris.parse_tlv(qris.make_dynamic(with_tip, 100))]
check("tag 54 disisipkan sebelum tag 55", order2.index("54") < order2.index("55"))
for amt in (0, -5):
    try:
        qris.make_dynamic(static, amt); ok = False
    except ValueError:
        ok = True
    check(f"nominal {amt} ditolak", ok)
try:
    qris.make_dynamic(qris.build_tlv([("00", "02"), ("01", "11")]), 5); ok = False
except ValueError as e:
    ok = "bukan payload EMVCo" in str(e)
check("bukan EMVCo ditolak", ok)
custom = qris.build_static_sample("WARUNG X", "BANDUNG")
ct = dict(qris.parse_tlv(custom))
check("sampel kustom: nama dan kota", ct["59"] == "WARUNG X" and ct["60"] == "BANDUNG" and qris.verify_crc(custom))

# ---- security: fungsi murni ----
h = security.hash_password("rahasia")
check("hash: format pbkdf2", h.startswith(f"pbkdf2_sha256${security.PBKDF2_ITERATIONS}$"))
check("hash: garam acak", h != security.hash_password("rahasia"))
check("verify: benar", security.verify_password("rahasia", h))
check("verify: salah", not security.verify_password("salah", h))
check("verify: format rusak", not security.verify_password("x", "bukan-hash"))
check("verify: base64 rusak", not security.verify_password("x", "a$1$!!$!!"))
security.verify_password_dummy("apa saja")
first = security._dummy_hash
security.verify_password_dummy("lagi")
check("dummy: hash dibuat sekali lalu dipakai ulang", first and security._dummy_hash == first)
k1, k2 = security.new_api_key(), security.new_api_key()
check("api key: prefix dan unik", k1.startswith("qris_") and len(k1) > 40 and k1 != k2)
check("mask: prefix + 4 terakhir", security.masked_api_key("qris_", "ab12") == "qris_\u2026ab12")
check("mask: kosong", security.masked_api_key("", "") == "\u2014")
check("b64url tanpa padding", security.b64url(b"\xfb\xff\xfe") == "-__-" and "=" not in security.b64url(b"a"))
e = security.ApiError(403, "nope")
check("ApiError: pesan bawaan = kode", (e.status, e.code, e.message) == (403, "nope", "nope"))
e = security.ApiError(400, "x", "pesan")
check("ApiError: pesan kustom", e.message == "pesan")

# ---- templates: fungsi murni ----
# Sapaan diuji dengan jam tetap: tanpa ini cakupan baris bergantung pada jam CI berjalan.
_jam = lambda h: tpl._greeting(datetime(2026, 1, 1, h, 0, tzinfo=tpl.WIB))
check("sapaan: pagi 04.00 sampai 10.59", _jam(4) == _jam(10) == "Selamat pagi")
check("sapaan: siang 11.00 sampai 14.59", _jam(11) == _jam(14) == "Selamat siang")
check("sapaan: sore 15.00 sampai 17.59", _jam(15) == _jam(17) == "Selamat sore")
check("sapaan: malam 18.00 sampai 03.59", _jam(18) == _jam(0) == _jam(3) == "Selamat malam")

_lama = lambda s: re.sub(r"<table>(.*?)</table>",
                         r"<div class='table-wrap'><table>\1</table></div>", s, flags=re.S)
for _html in ("", "<p>tanpa tabel</p>", "<table><tr><td>1</td></tr></table>",
              "a<table>x</table>b<table>y\nz</table>c",
              "<table class='chart'>k</table><table>p</table>",
              "<table>tanpa penutup", "<table>a</table><table>tanpa penutup",
              "</table><table>a</table>"):
    check(f"bungkus tabel sama dengan regex lama: {_html!r}", tpl._wrap_tables(_html) == _lama(_html))
_t0 = time.perf_counter()
tpl._wrap_tables("<table>a" * 200_000)
check("bungkus tabel linear pada <table> tanpa penutup", time.perf_counter() - _t0 < 1.0)

print(f"Semua {N} pemeriksaan lolos.")
