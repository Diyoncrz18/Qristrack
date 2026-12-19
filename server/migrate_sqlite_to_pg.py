"""Alat sekali jalan: salin isi SQLite (app.db) ke skema Postgres yang kosong.

Pemakaian (DATABASE_URL di env, tidak pernah dicetak):
    python -I migrate_sqlite_to_pg.py --sqlite <path> --yes

Kode keluar: 0 sukses, 1 galat database (rollback), 2 tabel tujuan tidak
kosong, 3 verifikasi tidak cocok (rollback), 4 argumen/lingkungan salah.
SQLite hanya dibuka baca-saja. Seluruh penyalinan satu transaksi Postgres.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _lite_count(lite, t):
    return lite.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="migrate_sqlite_to_pg.py", add_help=True)
    ap.add_argument("--sqlite", required=True, help="path berkas SQLite sumber")
    ap.add_argument("--yes", action="store_true", help="konfirmasi menyalin")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 4
    if not a.yes:
        print("Tambahkan --yes untuk mengonfirmasi penyalinan.")
        return 4
    if not os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://")):
        print("DATABASE_URL belum diisi atau bukan URL postgres. Tidak ada yang dilakukan.")
        return 4
    if not os.path.isfile(a.sqlite):
        print(f"Berkas SQLite tidak ditemukan: {a.sqlite}")
        return 4

    import db
    import psycopg

    lite = sqlite3.connect("file:" + a.sqlite.replace("\\", "/").replace("?", "%3f").replace("#", "%23")
                           + "?mode=ro", uri=True)
    try:
        db.init()
        c = db.conn()
        tabel_pg = [r["table_name"] for r in c.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema=? "
            "AND table_type='BASE TABLE' ORDER BY table_name", (db.DB_SCHEMA,)).fetchall()]
        tabel_lite = [r[0] for r in lite.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        asing = sorted(set(tabel_lite) - set(tabel_pg))
        if asing:
            print("Tabel SQLite tidak ada di Postgres: " + ", ".join(asing))
            return 1
        ada = set(tabel_lite)

        # Tujuan harus kosong; salinan ke tabel berisi akan bentrok atau bercampur.
        isi = {t: c.execute(f'SELECT COUNT(*) AS n FROM "{db.DB_SCHEMA}"."{t}"').fetchone()["n"]  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
               for t in tabel_pg}
        tidak_kosong = {t: n for t, n in isi.items() if n}
        if tidak_kosong:
            print("Tabel tujuan sudah berisi, migrasi dibatalkan:")
            for t, n in tidak_kosong.items():
                print(f"  {t}: {n} baris")
            return 2

        for t in sorted(ada):
            cols_pg = {r["column_name"] for r in c.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema=? AND table_name=?", (db.DB_SCHEMA, t)).fetchall()}
            hilang = [r[1] for r in lite.execute(f'PRAGMA table_info("{t}")') if r[1] not in cols_pg]
            if hilang:
                print(f"PERINGATAN: kolom SQLite tanpa pasangan di Postgres, tidak disalin "
                      f"({t}): {', '.join(hilang)}")

        n_lite = {}
        tabel_ini = ""
        try:
            for t in tabel_pg:
                tabel_ini = t
                n_lite[t] = _lite_count(lite, t) if t in ada else 0
                if not n_lite[t]:
                    continue
                info = lite.execute(f'PRAGMA table_info("{t}")').fetchall()
                pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
                cols_pg = {r["column_name"] for r in c.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema=? AND table_name=?", (db.DB_SCHEMA, t)).fetchall()}
                cols = [r[1] for r in info if r[1] in cols_pg]
                order = ", ".join(f'"{k}"' for k in pk) or "rowid"
                # shortcut: fetchall per tabel, data produksi kecil; ganti ke batch bila membesar.
                rows = lite.execute(f'SELECT {", ".join(chr(34) + k + chr(34) for k in cols)} '  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
                                    f'FROM "{t}" ORDER BY {order}').fetchall()
                sql = (f'INSERT INTO "{db.DB_SCHEMA}"."{t}" ({", ".join(chr(34) + k + chr(34) for k in cols)}) '  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
                       f'VALUES ({", ".join(["%s"] * len(cols))})')
                with c._raw.cursor() as cur:
                    cur.executemany(sql, rows)

            tabel_ini = "contact_messages (sequence)"
            c.execute("SELECT setval(pg_get_serial_sequence(?, 'id'), "  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
                      f'COALESCE(MAX(id),0)+1, false) FROM "{db.DB_SCHEMA}"."contact_messages"',
                      (f"{db.DB_SCHEMA}.contact_messages",))

            n_pg = {t: c.execute(f'SELECT COUNT(*) AS n FROM "{db.DB_SCHEMA}"."{t}"').fetchone()["n"]  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
                    for t in tabel_pg}
            tabel_ini = "invoices (verifikasi)"
            inv_lite = (lite.execute("SELECT COALESCE(SUM(payable),0), COUNT(*) FILTER (WHERE status='paid') "
                                     "FROM invoices").fetchone() if "invoices" in ada else (0, 0))
            r = c.execute(f'SELECT COALESCE(SUM(payable),0) AS s, COUNT(*) FILTER (WHERE status=\'paid\') AS p '  # noqa: S608 nama tabel/kolom dari kode, nilai lewat parameter
                          f'FROM "{db.DB_SCHEMA}"."invoices"').fetchone()
            inv_pg = (int(r["s"]), r["p"])
        except (psycopg.Error, sqlite3.Error) as e:
            c.rollback()
            print(f"Galat saat menyalin tabel {tabel_ini}: {type(e).__name__}: {e}")
            print("Transaksi dibatalkan, tidak ada data yang tersimpan di Postgres.")
            return 1

        print(f"{'tabel':<22}{'SQLite':>10}{'Postgres':>10}")
        for t in tabel_pg:
            print(f"{t:<22}{n_lite[t]:>10}{n_pg[t]:>10}{'' if n_lite[t] == n_pg[t] else '  BEDA'}")
        print(f"invoices SUM(payable): SQLite {inv_lite[0]}, Postgres {inv_pg[0]}")
        print(f"invoices status paid:  SQLite {inv_lite[1]}, Postgres {inv_pg[1]}")
        if n_lite != n_pg or tuple(inv_lite) != inv_pg:
            c.rollback()
            print("Verifikasi GAGAL. Transaksi dibatalkan, tidak ada data yang tersimpan.")
            return 3
        c.commit()
        print("Migrasi selesai dan terverifikasi.")
        return 0
    finally:
        lite.close()
        db.release()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
