"""Penjaga tanda pisah panjang (U+2014) pada baris yang ditambahkan PR.

Pakai: python scripts/check_em_dash.py <base-ref>
Kode keluar: 0 bersih, 1 ada temuan, 2 salah pakai atau git gagal.
"""
import re
import subprocess
import sys

EM = chr(0x2014)
_HUNK = re.compile(r"^@@ -\S+ \+(\d+)")
# Pustaka pihak ketiga yang disalin apa adanya (Swagger UI, jsQR, qrcode):
# isinya bukan tulisan proyek, jadi tidak diperiksa.
VENDORED = ("server/static/",)


def added_em_dash_lines(diff_text: str) -> list[tuple[str, int, str]]:
    """Kembalikan (berkas, nomor_baris_baru, isi) untuk baris '+' yang memuat U+2014."""
    out = []
    path, line = None, 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            p = raw[4:]
            path = None if p == "/dev/null" else p.removeprefix("b/")
            if path and path.startswith(VENDORED):
                path = None
        elif m := _HUNK.match(raw):
            line = int(m.group(1))
        elif raw.startswith("+") and path:
            if EM in raw:
                out.append((path, line, raw[1:]))
            line += 1
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("pakai: check_em_dash.py <base-ref>", file=sys.stderr)
        return 2
    r = subprocess.run(["git", "diff", "--no-color", "--no-ext-diff", "-U0", f"{argv[0]}...HEAD"],  # noqa: S603, S607
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(f"git diff gagal: {r.stderr.strip()}", file=sys.stderr)
        return 2
    found = added_em_dash_lines(r.stdout)
    for path, line, _ in found:
        print(f"{path}:{line}")
    if found:
        print(f"{len(found)} baris baru memuat tanda pisah panjang (U+2014).", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
