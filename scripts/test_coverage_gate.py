"""Tes gerbang cakupan (coverage_gate.py). Tanpa jaringan."""
import tempfile

from coverage_gate import below_threshold, main, missing_modules

N = 0


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


check("di atas ambang lolos", below_threshold({"security.py": 93.4}, {"security.py": 90}) == [])
check("di bawah ambang gagal", below_threshold({"qris.py": 71.0}, {"qris.py": 90}) == ["qris.py 71.0% < 90%"])
check("berkas hilang gagal", below_threshold({}, {"webhooks.py": 90}) == ["webhooks.py tidak terukur"])
check("modul produksi hilang dilaporkan",
      missing_modules({"a.py", "b.py"}, {"a.py"}) == ["b.py tidak terukur"])
with tempfile.TemporaryDirectory() as folder_kosong:
    check("folder data kosong gagal", main([folder_kosong]) == 1)
print(f"Semua {N} pemeriksaan lolos.")
