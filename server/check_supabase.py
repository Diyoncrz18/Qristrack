"""Audit keamanan koneksi Postgres/Supabase (hanya baca, tidak menulis).
Jalankan: python -I check_supabase.py   (butuh DATABASE_URL postgres)
Opsional: SUPABASE_URL + SUPABASE_ANON_KEY untuk menguji Data API.
Kode keluar: 0 semua aman, 1 ada temuan, 4 DATABASE_URL tidak ada/bukan postgres."""
from __future__ import annotations

import os
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db  # noqa: E402

APP_ROLE = os.environ.get("EXPECTED_DB_ROLE", "qris_app")
API_ROLES = ("anon", "authenticated")
TABEL = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", db.SCHEMA)
temuan = 0


def lapor(ok: bool, teks: str) -> None:
    global temuan
    temuan += not ok
    print(("OK " if ok else "TEMUAN ") + teks, flush=True)


def periksa_db(c) -> None:
    sk = db.DB_SCHEMA
    lapor(bool(TABEL), f"daftar tabel aplikasi: {len(TABEL)} tabel")
    user, super_ = c.execute("SELECT current_user, (SELECT rolsuper FROM pg_roles "
                             "WHERE rolname = current_user)").fetchone()
    lapor(user == APP_ROLE and not super_,
          f"role koneksi: {user} (diharapkan {APP_ROLE}, superuser: {'ya' if super_ else 'tidak'})")
    ada = [r for r in API_ROLES if c.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", (r,)).fetchone()]
    for r in API_ROLES:
        if r not in ada:
            lapor(True, f"role {r} tidak ada (bukan Supabase, tidak berbahaya)")
            continue
        usage = c.execute("SELECT has_schema_privilege(%s, %s, 'USAGE')", (r, sk)).fetchone()[0]
        lapor(not usage, f"role {r} {'punya' if usage else 'tidak punya'} USAGE pada skema {sk}")
    rls = dict(c.execute(
        "SELECT c.relname, c.relrowsecurity FROM pg_class c JOIN pg_namespace n "
        "ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relkind = 'r'", (sk,)).fetchall())
    buruk = [t for t in TABEL if not rls.get(t)]
    lapor(not buruk, f"RLS aktif di {len(TABEL) - len(buruk)}/{len(TABEL)} tabel skema {sk}"
          + (f", bermasalah: {', '.join(buruk)}" if buruk else ""))
    bocor = [f"{r}.{t}" for r in ada for t in TABEL if t in rls and c.execute(
        "SELECT has_table_privilege(%s, %s, 'SELECT')", (r, f"{sk}.{t}")).fetchone()[0]]
    lapor(not bocor, "hak tabel: " + (f"SELECT terbuka untuk {', '.join(bocor)}"
                                     if bocor else "anon/authenticated tidak bisa SELECT"))
    di_public = [r[0] for r in c.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename = ANY(%s)",
        (TABEL,)).fetchall()]
    lapor(not di_public, "tabel aplikasi di public: "
          + (", ".join(di_public) if di_public else "tidak ada"))


def periksa_data_api() -> None:
    base, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_ANON_KEY", "")
    if not (base and key):
        return
    req = urllib.request.Request(base.rstrip("/") + "/rest/v1/invoices?select=id",  # noqa: S310 URL dari konfigurasi operator, bukan input pengguna
                                 headers={"apikey": key, "Authorization": f"Bearer {key}",
                                          "Accept-Profile": db.DB_SCHEMA})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 URL dari konfigurasi operator, bukan input pengguna
            status = r.status
    except urllib.error.HTTPError as e:
        status = e.code
    except Exception as e:  # jaringan putus: pemeriksaan tak bisa dipercaya
        lapor(False, f"tidak bisa memeriksa Data API: {type(e).__name__}")
        return
    lapor(status != 200, f"Data API /rest/v1/invoices dengan kunci anon membalas {status}"
          + (" (data terbuka!)" if status == 200 else ""))


def main() -> int:
    if db.BACKEND != "postgres":
        print("DATABASE_URL belum diisi atau bukan postgres://, tidak ada yang diperiksa.")
        return 4
    import psycopg
    with psycopg.connect(db.DATABASE_URL) as c:
        c.read_only = True  # audit tidak boleh menulis apa pun
        periksa_db(c)
        c.rollback()
    periksa_data_api()
    print("SEMUA AMAN" if not temuan else f"{temuan} TEMUAN, perbaiki sebelum dipakai produksi")
    return 1 if temuan else 0


if __name__ == "__main__":
    sys.exit(main())
