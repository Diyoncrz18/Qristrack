"""Pemeriksa kebijakan workflow GitHub Actions (pelengkap actionlint dan zizmor).

Pemakaian (dari akar repo): python scripts/check_workflows.py
Memindai .github/workflows/*.yml. Kode keluar: 0 bersih, 1 ada pelanggaran.
Pemeriksaan berbasis baris (tanpa parser YAML), cukup untuk gaya workflow repo ini.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USES = re.compile(r"^(\s*)(-\s+)?uses:\s*(\S+)")
RUN = re.compile(r"^(\s*)(-\s+)?run:\s*(.*)$")
EVENT = re.compile(r"\$\{\{\s*github\.event\.")
SHA40 = re.compile(r"@[0-9a-f]{40}$")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _strip_comment(line: str) -> str:
    return re.sub(r"(^|\s)#.*$", "", line)


def _step_lines(lines: list[str], i: int, key_indent: int) -> list[str]:
    """Baris setelah lines[i] yang masih satu langkah (indentasi >= kunci langkah)."""
    out = []
    for ln in lines[i + 1:]:
        if ln.strip() and _indent(ln) < key_indent:
            break
        out.append(ln)
    return out


GATES = ("ci-ok", "security-ok")


def _gate_violations(path: str, lines: list[str]) -> list[str]:
    """Job ci-ok/security-ok wajib mencantumkan di needs persis semua job lain."""
    start = next((i for i, ln in enumerate(lines) if ln.rstrip() == "jobs:"), None)
    if start is None:
        return []
    ids: dict[str, int] = {}  # id job -> indeks baris
    job_indent = None
    for i in range(start + 1, len(lines)):
        ln = lines[i]
        if not ln.strip():
            continue
        if _indent(ln) == 0:
            break
        job_indent = _indent(ln) if job_indent is None else job_indent
        m = re.match(r"^(\S[^:]*):\s*$", ln.strip())
        if _indent(ln) == job_indent and m:
            ids[m.group(1)] = i
    found = []
    for gate in GATES:
        if gate not in ids:
            continue
        body = _step_lines(lines, ids[gate], job_indent + 1)
        text = "\n".join(body)
        m = re.search(r"^\s*needs:\s*\[([^\]]*)\]", text, re.M)
        if m:
            listed = {x.strip() for x in m.group(1).split(",") if x.strip()}
        else:
            m = re.search(r"^(\s*)needs:\s*$((?:\n\1\s+-\s*\S+)+)", text, re.M)
            listed = set(re.findall(r"-\s*(\S+)", m.group(2))) if m else set()
        want = set(ids) - {gate}
        if listed != want:
            diff = f"kurang {sorted(want - listed)}, lebih {sorted(listed - want)}"
            found.append(f"{path}:{ids[gate] + 1}: needs di {gate} harus persis semua job lain ({diff})")
    return found


def violations(path: str, text: str) -> list[str]:
    found: list[str] = []
    raw = text.splitlines()
    lines = [_strip_comment(ln) for ln in raw]
    is_ci = Path(path).name == "ci.yml"
    run_indent = None  # indentasi kunci run: bila sedang di dalam blok multibaris

    def add(n: int, msg: str) -> None:
        found.append(f"{path}:{n}: {msg}")

    for i, ln in enumerate(lines):
        n = i + 1
        in_run = run_indent is not None
        if in_run and ln.strip() and _indent(ln) <= run_indent:
            run_indent = None
            in_run = False
        # Di nilai run dan isi blok, '#' bukan komentar YAML (GitHub tetap meng-expand
        # ${{ }}), jadi periksa baris mentah. Komentar YAML sungguhan ikut terdeteksi.
        m = RUN.match(raw[i])
        if m and not in_run:
            in_run = True
            if m.group(3).strip()[:1] in ("|", ">"):
                run_indent = len(m.group(1)) + (len(m.group(2)) if m.group(2) else 0)
        if in_run:
            if EVENT.search(raw[i]):
                add(n, "github.event.* di dalam run: (lewatkan lewat env:)")
            if re.search(r"\|\|\s*true\b", raw[i]):
                add(n, "'|| true' dilarang")
        m = USES.match(ln)
        if m and not m.group(3).startswith("./"):
            ref = m.group(3)
            if not SHA40.search(ref):
                add(n, f"uses: {ref} tidak dipatok ke SHA 40 karakter")
            if ref.startswith("actions/checkout@"):
                key_indent = len(m.group(1)) + (len(m.group(2)) if m.group(2) else 0)
                body = "\n".join(_step_lines(lines, i, key_indent))
                if not re.search(r"persist-credentials:\s*false\b", body):
                    add(n, "actions/checkout tanpa persist-credentials: false")
        if "pull_request_target" in ln:
            add(n, "pull_request_target dilarang")
        if re.search(r"continue-on-error:\s*true\b", ln):
            add(n, "continue-on-error: true dilarang")
        if not in_run and re.search(r"\|\|\s*true\b", ln):
            add(n, "'|| true' dilarang")
        if is_ci and "secrets." in ln:
            add(n, "secrets.* dilarang di ci.yml")
    return found + _gate_violations(path, lines)


def main() -> int:
    out: list[str] = []
    for f in sorted((ROOT / ".github" / "workflows").glob("*.y*ml")):
        out += violations(str(f.relative_to(ROOT)).replace("\\", "/"), f.read_text(encoding="utf-8"))
    for v in out:
        print("GAGAL:", v, file=sys.stderr)
    if not out:
        print("Workflow sesuai kebijakan.")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
