"""Tes pelari suite (run_suites.py). Tanpa jaringan selain soket loopback."""
import os
import socket

from run_suites import SUITES, main, ports_busy, verdict

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


check("lolos normal", verdict(0, "OK a\n\nSemua 3 pemeriksaan lolos.\n") == (True, ""))
check("paritas lolos", verdict(0, "Semua 9 pemeriksaan paritas lolos.\n")[0])
check("kode 0 tanpa Semua gagal", verdict(0, "OK a\nGAGAL b\n")[0] is False)
check("kode 1 gagal", verdict(1, "Semua 3 pemeriksaan lolos.\n") == (False, "kode keluar 1"))

# soket listen di port bebas terdeteksi; port tertutup tidak
srv = socket.socket()
srv.bind(("127.0.0.1", 0))
srv.listen(1)
busy = srv.getsockname()[1]
tmp = socket.socket()
tmp.bind(("127.0.0.1", 0))
free = tmp.getsockname()[1]
tmp.close()
try:
    check("port sibuk terdeteksi", ports_busy([busy]) == [busy] and ports_busy([free]) == [])
finally:
    srv.close()

check("mode nextjs: kontrak dan API v2", [p.split("/")[-1] for p in SUITES["nextjs"]]
      == ["test_contract_dasar.py", "test_contract_listener.py", "test_contract_bayar.py",
          "test_contract_api.py", "test_contract_webhook.py", "test_api_v2.py"])

saved = os.environ.pop("TEST_DATABASE_URL", None)
try:
    rc = main(["--mode", "postgres"])
finally:
    if saved is not None:
        os.environ["TEST_DATABASE_URL"] = saved
check("postgres tanpa URL kode 2", rc == 2)
check("mode tak dikenal kode 2", main(["--mode", "mysql"]) == 2)

print(f"Semua {N} pemeriksaan lolos.")
