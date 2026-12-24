"""Pembantu tes: menjalankan suite black-box di SQLite (bawaan) atau
Postgres (bila env TEST_DATABASE_URL ada). Proses uji sendiri tetap
bermode SQLite; hanya server yang diuji yang memakai DATABASE_URL."""
from __future__ import annotations

import os
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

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
               BACKUP_INTERVAL_HOURS="0",
               TRUST_PROXY="1",  # hanya dibaca Next.js; Python memercayai XFF dari peer loopback
               HOSTNAME="127.0.0.1",  # dibaca server.js standalone Next.js
               CRON_SECRET="rahasia-cron-uji")  # noqa: S106 nilai uji, hanya dibaca Next.js
    if BACKEND == "postgres":
        env.update(DATABASE_URL=URL, DB_SCHEMA=f"test_{suite}")
    else:
        env.pop("DATABASE_URL", None)
        env["DB_PATH"] = db_file
    return env


def server_cmd() -> list[str]:
    """Perintah server: python main.py, atau QT_SERVER_CMD (mis. node untuk Next.js)."""
    raw = os.environ.get("QT_SERVER_CMD", "")
    if not raw:
        return [sys.executable, "main.py"]
    parts = shlex.split(raw, posix=True)
    exe = shutil.which(parts[0])  # node menjadi node.exe di Windows
    if not exe:
        raise SystemExit(f"perintah server tidak ditemukan: {parts[0]}")
    return [exe] + parts[1:]


def server_cwd() -> str:
    rel = os.environ.get("QT_SERVER_CWD", "")
    return os.path.abspath(os.path.join(_HERE, rel)) if rel else _HERE


def launch(port: int, suite: str, db_file: str = "") -> subprocess.Popen:
    """Jalankan server uji. Server selain Python butuh Postgres; skema dibuat
    Python (db.init) karena server lain tidak menjalankan DDL."""
    other = bool(os.environ.get("QT_SERVER_CMD", ""))
    if other and BACKEND != "postgres":
        raise SystemExit("QT_SERVER_CMD butuh TEST_DATABASE_URL")
    with socket.socket() as sk:
        sk.settimeout(1)
        if sk.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(f"port {port} sudah dipakai proses lain; hentikan dulu "
                             "agar tes tidak lolos palsu terhadap server sisa")
    env = server_env(port, suite, db_file)
    cmd = server_cmd()
    print(f"[testdb] menjalankan {' '.join(cmd)} (cwd={server_cwd()}, backend={BACKEND})")
    if other:
        subprocess.run([sys.executable, "-c", "import db; db.init()"],
                       cwd=_HERE, env=env, check=True)
    return subprocess.Popen(cmd, cwd=server_cwd(), env=env,  # noqa: S603 perintah disusun dari konfigurasi uji, tanpa shell
                            stdout=server_out(suite), stderr=subprocess.STDOUT)


def wait_ready(base: str, proc: subprocess.Popen, timeout: float = 90.0) -> None:
    """Tunggu GET /healthz 200; gagal bila proses mati atau waktu habis."""
    end = time.time() + timeout
    while proc.poll() is None and time.time() < end:
        try:
            with urllib.request.urlopen(base + "/healthz", timeout=1) as r:  # noqa: S310 URL dari konfigurasi operator, bukan input pengguna
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.3)
    raise SystemExit(f"server tidak siap: lihat test_{SUITE}.pg.log")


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
    c = sqlite3.connect(DB_FILE, timeout=30)  # server dan pekerjanya ikut menulis; 5 detik kurang di mesin sibuk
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
