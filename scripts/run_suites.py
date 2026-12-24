"""Pelari tunggal untuk semua suite tes, dipakai CI dan pengembang lokal.

Contoh:
  python scripts/run_suites.py --mode sqlite
  python scripts/run_suites.py --mode postgres --only test_e2e.py
Kode keluar: 0 semua lolos, 1 ada yang gagal, 2 salah pakai.
"""
import argparse
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 900

_API = ["server/test_contract_dasar.py", "server/test_contract_listener.py",
        "server/test_contract_bayar.py", "server/test_contract_api.py",
        "server/test_contract_webhook.py", "server/test_e2e.py", "server/test_api_v2.py",
        "server/test_superior.py", "server/test_db_compat.py", "server/test_parity.py"]
SUITES: dict[str, list[str]] = {
    "sqlite": ["server/test_testdb_switch.py", "server/test_unit_pure.py", "server/test_unit_db.py",
               "server/test_vektor_web.py"]
              + _API + ["mcp/test_mcp.py"],
    "postgres": list(_API),
    "nextjs": ["server/test_contract_dasar.py", "server/test_contract_listener.py",
               "server/test_contract_bayar.py", "server/test_contract_api.py",
               "server/test_contract_webhook.py", "server/test_api_v2.py"],
}

# Port yang dipakai suite. 8791 (live) dan 8795 (pratinjau) sengaja tidak masuk.
TEST_PORTS = (8788, 8789, 8790, 8792, 8793, 8796, 8797, 8798, 8799, 8800, 8801)
_ENV_DB = "TEST_DATABASE_URL"


def verdict(returncode: int, output: str) -> tuple[bool, str]:
    if returncode != 0:
        return False, f"kode keluar {returncode}"
    lines = [ln for ln in output.splitlines() if ln.strip()]
    last = lines[-1].strip() if lines else ""
    if not (last.startswith("Semua ") and last.endswith("lolos.")):
        return False, "tanpa baris Semua ... lolos."
    return True, ""


def ports_busy(ports: Iterable[int]) -> list[int]:
    busy = []
    for p in ports:
        s = socket.socket()
        s.settimeout(0.5)
        try:
            if s.connect_ex(("127.0.0.1", p)) == 0:
                busy.append(p)
        finally:
            s.close()
    return busy


def _run_one(path: Path, env: dict) -> tuple[int, str]:
    """Jalankan satu suite; keluaran diteruskan ke stdout sambil ditangkap."""
    proc = subprocess.Popen([sys.executable, str(path)], cwd=path.parent, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    expired = threading.Event()
    timer = threading.Timer(TIMEOUT, lambda: (expired.set(), proc.kill()))
    timer.start()
    chunks = []
    try:
        for line in proc.stdout:
            print(line, end="", flush=True)
            chunks.append(line)
        rc = proc.wait()
    finally:
        timer.cancel()
    out = "".join(chunks)
    if expired.is_set():
        return -1, out + f"\nwaktu habis ({TIMEOUT} detik)\n"
    return rc, out


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="Jalankan suite tes QRISTrack.")
    ap.add_argument("--mode", choices=sorted(SUITES), default="sqlite")
    ap.add_argument("--only", action="append", default=[], metavar="NAMA",
                    help="nama berkas suite (boleh berulang)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0

    if args.mode != "sqlite" and not os.environ.get(_ENV_DB):
        print(f"{_ENV_DB} wajib diisi untuk mode {args.mode}", file=sys.stderr)
        return 2

    suites = SUITES[args.mode]
    if args.only:
        suites = [s for s in suites if s.rsplit("/", 1)[-1] in args.only]
        known = {s.rsplit("/", 1)[-1] for s in SUITES[args.mode]}
        missing = [n for n in args.only if n not in known]
        if missing:
            print(f"suite tidak ada di mode {args.mode}: {', '.join(missing)}", file=sys.stderr)
            return 2

    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    for k in ("QT_SERVER_CMD", "QT_SERVER_CWD"):
        env.pop(k, None)
    if args.mode == "sqlite":
        env.pop(_ENV_DB, None)
    elif args.mode == "nextjs":
        env["QT_SERVER_CMD"] = "node .next/standalone/server.js"
        env["QT_SERVER_CWD"] = "../web"

    rows = []
    for rel in suites:
        print(f"\n=== {rel} ({args.mode}) ===", flush=True)
        busy = ports_busy(TEST_PORTS)
        if busy:
            ok, why = False, f"port terpakai: {busy}"
            print(why)
        else:
            rc, out = _run_one(ROOT / rel, env)
            ok, why = verdict(rc, out)
        rows.append((rel, "lolos" if ok else "GAGAL", why))

    w = max(len(r[0]) for r in rows)
    print("\n" + f"{'suite':<{w}} | hasil | alasan")
    for name, res, why in rows:
        print(f"{name:<{w}} | {res:<5} | {why}")
    return 0 if all(r[1] == "lolos" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
