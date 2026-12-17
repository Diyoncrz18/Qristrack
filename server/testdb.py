"""Pembantu tes: menjalankan suite black-box di SQLite (bawaan) atau
Postgres (bila env TEST_DATABASE_URL ada). Proses uji sendiri tetap
bermode SQLite; hanya server yang diuji yang memakai DATABASE_URL."""
from __future__ import annotations

import os
import sqlite3
import subprocess

URL = os.environ.get("TEST_DATABASE_URL", "")
BACKEND = "postgres" if URL else "sqlite"
SUITE = ""      # suite terakhir yang disiapkan server_env (target query/execute)
DB_FILE = ""    # berkas SQLite suite itu (hanya mode sqlite)
_HERE = os.path.dirname(os.path.abspath(__file__))


def server_env(port: int, suite: str, db_file: str) -> dict:
    global SUITE, DB_FILE
    SUITE, DB_FILE = suite, db_file
    env = dict(os.environ, PORT=str(port), HOST="127.0.0.1",
               ALLOW_REGISTRATION="1", ALLOW_LOCAL_WEBHOOKS="1",
               BACKUP_INTERVAL_HOURS="0")
    if BACKEND == "postgres":
        env.update(DATABASE_URL=URL, DB_SCHEMA=f"test_{suite}")
    else:
        env.pop("DATABASE_URL", None)
        env["DB_PATH"] = db_file
    return env


def server_out(suite: str):
    """Tujuan stdout/stderr server: pipa di SQLite (seperti dulu); di
    Postgres ke berkas test_<suite>.pg.log agar galat sisi server terbaca."""
    if BACKEND == "postgres":
        return open(os.path.join(_HERE, f"test_{suite}.pg.log"), "wb")
    return subprocess.PIPE


def _pg(suite: str, autocommit: bool = False):
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(URL, row_factory=dict_row, autocommit=autocommit,
                           options=f"-c search_path=test_{suite}")


def query(sql: str, params: tuple = ()) -> list[dict]:
    if BACKEND == "postgres":
        import db
        with _pg(SUITE) as c:
            return c.execute(db.translate_sql(sql), params).fetchall()
    c = sqlite3.connect(DB_FILE)
    c.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in c.execute(sql, params).fetchall()]
    finally:
        c.close()


def execute(sql: str, params: tuple = ()) -> int:
    if BACKEND == "postgres":
        import db
        with _pg(SUITE) as c:  # keluar dari with = commit
            return c.execute(db.translate_sql(sql), params).rowcount
    c = sqlite3.connect(DB_FILE)
    try:
        n = c.execute(sql, params).rowcount
        c.commit()
        return n
    finally:
        c.close()


def cleanup(suite: str, db_file: str = "") -> None:
    """Hapus data suite sebelum server dimulai. db_file juga dihapus di
    mode postgres karena blok dalam-proses suite masih membuatnya."""
    if BACKEND == "postgres":
        with _pg(suite, autocommit=True) as c:
            c.execute(f"DROP SCHEMA IF EXISTS test_{suite} CASCADE")
    for suffix in ("", "-wal", "-shm"):
        if db_file and os.path.exists(db_file + suffix):
            os.remove(db_file + suffix)
