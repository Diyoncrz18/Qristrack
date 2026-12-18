"""Tes sakelar server di testdb (QT_SERVER_CMD / QT_SERVER_CWD). Tanpa jaringan."""
import importlib
import os
import sys

import testdb

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


os.environ.pop("QT_SERVER_CMD", None); os.environ.pop("QT_SERVER_CWD", None)
importlib.reload(testdb)
check("bawaan: python main.py", testdb.server_cmd() == [sys.executable, "main.py"])
check("bawaan: cwd folder server", testdb.server_cwd() == testdb._HERE)

os.environ["QT_SERVER_CMD"] = "node .next/standalone/server.js"
os.environ["QT_SERVER_CWD"] = "../web"
importlib.reload(testdb)
cmd = testdb.server_cmd()
check("node diselesaikan ke path penuh", os.path.basename(cmd[0]).lower() in ("node", "node.exe"))
check("argumen dipertahankan", cmd[1:] == [".next/standalone/server.js"])
check("cwd relatif ke folder server",
      testdb.server_cwd() == os.path.abspath(os.path.join(testdb._HERE, "../web")))

os.environ["QT_SERVER_CMD"] = "perintah-yang-tidak-ada-xyz"
importlib.reload(testdb)
try:
    testdb.server_cmd(); ok = False
except SystemExit as e:
    ok = "perintah server tidak ditemukan" in str(e)
check("perintah tak ada ditolak jelas", ok)

os.environ["QT_SERVER_CMD"] = "node x.js"; os.environ.pop("TEST_DATABASE_URL", None)
importlib.reload(testdb)
try:
    testdb.launch(8788, "switch"); ok = False
except SystemExit as e:
    ok = "QT_SERVER_CMD butuh TEST_DATABASE_URL" in str(e)
check("server lain wajib Postgres", ok)
check("HOSTNAME diisi", testdb.server_env(8788, "switch", "")["HOSTNAME"] == "127.0.0.1")

os.environ.pop("QT_SERVER_CMD", None)
importlib.reload(testdb)
import socket
with socket.socket() as srv:
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    try:
        testdb.launch(srv.getsockname()[1], "switch"); ok = False
    except SystemExit as e:
        ok = "sudah dipakai" in str(e)
check("port terpakai ditolak sebelum server dimulai", ok)

print(f"Semua {N} pemeriksaan lolos.")
