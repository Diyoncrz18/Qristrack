"""Tes penjaga tanda pisah panjang (check_em_dash.py). Tanpa jaringan."""
import subprocess
import sys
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

# git gagal (ref tak dikenal) harus kode 2, bukan bersih
root = Path(__file__).resolve().parent.parent
check("ref tak dikenal kode 2", main(["ref-yang-tidak-ada-xyz"]) == 2)
check("tanpa argumen kode 2", main([]) == 2)
r = subprocess.run([sys.executable, str(root / "scripts" / "check_em_dash.py"), "ref-yang-tidak-ada-xyz"],
                   capture_output=True, text=True)
check("CLI kode 2 dan pesan", r.returncode == 2 and r.stderr.strip() != "")

print(f"Semua {N} pemeriksaan lolos.")
