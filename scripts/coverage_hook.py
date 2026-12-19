"""Pasang kait cakupan untuk subproses Python (berkas .pth).

Pemakaian: python scripts/coverage_hook.py install
Setelah terpasang, setiap proses Python dengan COVERAGE_PROCESS_START terisi
akan mengukur cakupan, termasuk server yang dijalankan suite sebagai subproses.
"""
import site
import sys
from pathlib import Path

PTH = "coverage_startup.pth"
ISI = "import coverage; coverage.process_startup()\n"


def main(argv: list[str]) -> int:
    if argv != ["install"]:
        print("pemakaian: coverage_hook.py install", file=sys.stderr)
        return 2
    target = Path(site.getsitepackages()[0]) / PTH
    target.write_text(ISI, encoding="utf-8")
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
