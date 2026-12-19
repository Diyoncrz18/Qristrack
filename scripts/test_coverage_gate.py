"""Tes gerbang cakupan (coverage_gate.py). Tanpa jaringan."""
import tempfile

from coverage_gate import below_threshold, main, missing_modules, total_problems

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
check("fail_under hilang dilaporkan", total_problems(90.0, None) != [])
check("fail_under nol dilaporkan", total_problems(90.0, 0) != [])
check("total di bawah ambang dilaporkan", total_problems(70.0, 79) == ["total 70.00% < 79%"])
check("total di atas ambang lolos", total_problems(80.0, 79) == [])
with tempfile.TemporaryDirectory() as folder_kosong:
    check("folder data kosong gagal", main([folder_kosong]) == 1)
print(f"Semua {N} pemeriksaan lolos.")
