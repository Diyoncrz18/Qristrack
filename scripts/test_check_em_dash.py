"""Tes penjaga tanda pisah panjang (check_em_dash.py). Tanpa jaringan."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check_em_dash import added_em_dash_lines, main

N = 0
D = chr(0x2014)


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


d = "diff --git a/x.py b/x.py\n+++ b/x.py\n@@ -1,0 +5,2 @@\n+ok\n+a" + D + "b\n"
check("satu temuan", added_em_dash_lines(d) == [("x.py", 6, "a" + D + "b")])
check("baris dihapus diabaikan", added_em_dash_lines("+++ b/y\n@@ -3 +3,0 @@\n-" + D + "\n") == [])
check("bersih", added_em_dash_lines("+++ b/z\n@@ -0,0 +1 @@\n+halo\n") == [])
check("berkas dihapus tidak memicu", added_em_dash_lines("+++ /dev/null\n@@ -1 +0,0 @@\n-" + D + "\n") == [])
check("pustaka vendor di server/static dilewati, berkas sesudahnya tetap diperiksa",
      added_em_dash_lines("+++ b/server/static/lib.js\n@@ -0,0 +1 @@\n+a" + D + "\n"
                          "+++ b/server/app.py\n@@ -0,0 +1 @@\n+b" + D + "\n")
      == [("server/app.py", 1, "b" + D)])

# git gagal (ref tak dikenal) harus kode 2, bukan bersih
root = Path(__file__).resolve().parent.parent
check("ref tak dikenal kode 2", main(["ref-yang-tidak-ada-xyz"]) == 2)
check("tanpa argumen kode 2", main([]) == 2)
r = subprocess.run([sys.executable, str(root / "scripts" / "check_em_dash.py"), "ref-yang-tidak-ada-xyz"],
                   capture_output=True, text=True)
check("CLI kode 2 dan pesan", r.returncode == 2 and r.stderr.strip() != "")

# repo git sementara dengan color.ui=always: kode ANSI tidak boleh menyembunyikan temuan
tmp = tempfile.mkdtemp()
try:
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp, check=True, capture_output=True)  # noqa: S607

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("config", "color.ui", "always")
    Path(tmp, "a.txt").write_text("awal\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "dasar")
    git("branch", "dasar")
    Path(tmp, "a.txt").write_text("awal\nx" + D + "y\n", encoding="utf-8")
    git("commit", "-q", "-am", "tambah")
    r = subprocess.run([sys.executable, str(root / "scripts" / "check_em_dash.py"), "dasar"],
                       cwd=tmp, capture_output=True, text=True)
    check("color.ui=always tetap terdeteksi kode 1", r.returncode == 1 and "a.txt:2" in r.stdout, r.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"Semua {N} pemeriksaan lolos.")
