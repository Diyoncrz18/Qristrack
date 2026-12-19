"""Gerbang cakupan kode server: gabung data subproses, cek total dan modul kritis.

Pemakaian (dari akar repo): python scripts/coverage_gate.py <folder-data>
Kode keluar: 0 lolos, 1 gagal (tanpa data, total atau modul kritis di bawah ambang),
2 salah pakai.
"""
import json
import sys
import tempfile
from pathlib import Path

import coverage

ROOT = Path(__file__).resolve().parent.parent
RCFILE = ROOT / "server" / ".coveragerc"
CRITICAL = {"security.py": 90, "amount_parser.py": 90, "qris.py": 90, "webhooks.py": 90}


def below_threshold(percent_by_file: dict[str, float], thresholds: dict[str, int]) -> list[str]:
    out = []
    for name, need in thresholds.items():
        if name not in percent_by_file:
            out.append(f"{name} tidak terukur")
        elif percent_by_file[name] < need:
            out.append(f"{name} {percent_by_file[name]:.1f}% < {need}%")
    return out


def production_modules() -> set[str]:
    """Modul produksi server: server/*.py kecuali test_*.py dan testdb.py."""
    return {f.name for f in (ROOT / "server").glob("*.py")
            if not f.name.startswith("test_") and f.name != "testdb.py"}


def missing_modules(expected: set[str], measured: set[str]) -> list[str]:
    return [f"{n} tidak terukur" for n in sorted(expected - measured)]


def total_problems(total: float, fail_under: float | None) -> list[str]:
    """fail_under hilang atau nol berarti gerbang total mati: dianggap masalah."""
    if not fail_under:
        return ["fail_under tidak diatur (atau 0) di server/.coveragerc"]
    return [f"total {total:.2f}% < {fail_under}%"] if total < fail_under else []


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("pemakaian: coverage_gate.py <folder-data>", file=sys.stderr)
        return 2
    data_dir = Path(argv[0]).resolve()
    if not list(data_dir.glob(".coverage.*")):
        print(f"GAGAL: tidak ada berkas data .coverage.* di {data_dir}", file=sys.stderr)
        return 1

    cov = coverage.Coverage(data_file=str(data_dir / ".coverage"), config_file=str(RCFILE))
    cov.combine(data_paths=[str(data_dir)], keep=True)
    cov.load()
    # Modul yang tak pernah diimpor tidak ada di data; daftarkan kosong agar
    # tampil 0% di laporan (report-time `source` tidak menambahkannya).
    data = cov.get_data()
    seen = {Path(f).name for f in data.measured_files()}
    for n in production_modules() - seen:
        data.touch_file(str(ROOT / "server" / n))
    total = cov.report(file=sys.stdout)  # menampilkan tabel + baris yang belum tersentuh

    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "cov.json"
        cov.json_report(outfile=str(js))
        files = json.loads(js.read_text(encoding="utf-8"))["files"]
    pct = {Path(f).name: v["summary"]["percent_covered"] for f, v in files.items()}

    problems = missing_modules(production_modules(), set(pct)) + below_threshold(pct, CRITICAL)
    need_total = cov.config.fail_under or 0
    problems += total_problems(total, cov.config.fail_under)
    print("\nSemua modul produksi:")
    for name in sorted(pct):
        print(f"  {name:<24} {pct[name]:6.1f}%")
    print("\nModul kritis:")
    for name in CRITICAL:
        print(f"  {name:<18} {pct.get(name, 0.0):6.1f}% (min {CRITICAL[name]}%)")
    print(f"  {'TOTAL':<18} {total:6.2f}% (min {need_total}%)")
    for p in problems:
        print("GAGAL:", p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
