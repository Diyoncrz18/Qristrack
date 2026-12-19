"""Tes pemeriksa kebijakan workflow (check_workflows.py). Tanpa jaringan."""
from check_workflows import violations

N = 0
SHA = "a" * 40


def check(name, cond, extra=""):
    global N
    N += 1
    print(("OK " if cond else "GAGAL ") + name + (f" {extra}" if extra and not cond else ""))
    assert cond, name


CO_OK = f"    - uses: actions/checkout@{SHA} # v4\n      with:\n        persist-credentials: false\n"

check("tag tanpa SHA ditolak", violations("ci.yml", "    - uses: actions/checkout@v4\n") != [])
check("SHA penuh diterima", violations("ci.yml", CO_OK) == [])
check("pull_request_target ditolak", violations("x.yml", "on: pull_request_target\n") != [])
check("event di run ditolak", violations("x.yml", "      run: echo ${{ github.event.pull_request.title }}\n") != [])
check("|| true ditolak", violations("x.yml", "      run: pytest || true\n") != [])
# tambahan di luar brief
check("uses lokal diterima", violations("x.yml", "    - uses: ./.github/actions/foo\n") == [])
check("SHA pendek ditolak", violations("x.yml", "    - uses: actions/setup-node@abc123\n") != [])
check("continue-on-error true ditolak", violations("x.yml", "    continue-on-error: true\n") != [])
check("continue-on-error false diterima", violations("x.yml", "    continue-on-error: false\n") == [])
check("secrets ditolak di ci.yml", violations("ci.yml", "  token: ${{ secrets.X }}\n") != [])
check("secrets diterima di berkas lain", violations("other.yml", "  token: ${{ secrets.X }}\n") == [])
multi = "      run: |\n        echo hi\n        echo ${{ github.event.head_commit.message }}\n"
check("event di run multibaris ditolak", violations("x.yml", multi) != [])
multi_ok = "      run: |\n        echo hi\n      env:\n        T: ${{ github.event.pull_request.title }}\n"
check("event di env diterima", violations("x.yml", multi_ok) == [])
check("checkout tanpa persist-credentials ditolak",
      violations("x.yml", f"    - uses: actions/checkout@{SHA} # v4\n    - run: ls\n") != [])
check("persist-credentials true ditolak",
      violations("x.yml", f"    - uses: actions/checkout@{SHA}\n      with:\n        persist-credentials: true\n") != [])
two = CO_OK + f"    - uses: actions/checkout@{SHA}\n"
check("checkout kedua tanpa with ditolak", violations("x.yml", two) != [])
dash = "      - run: |\n          echo hi\n        env:\n          T: ${{ github.event.x }}\n"
check("run dengan tanda strip, sibling env diterima", violations("x.yml", dash) == [])
# '#' di nilai run atau isi blok bukan komentar YAML; GitHub tetap meng-expand ${{ }}
check("event di komentar shell dalam blok run ditolak",
      violations("x.yml", "      run: |\n        # ${{ github.event.issue.title }}\n        ls\n") != [])
check("event setelah # di run satu baris ditolak",
      violations("x.yml", '      run: echo "PR #1 ${{ github.event.pull_request.title }}"\n') != [])
check("event tanpa spasi ditolak", violations("x.yml", "      run: echo ${{github.event.x}}\n") != [])
check("|| true setelah # di run ditolak",
      violations("x.yml", '      run: echo "a #b" && pytest || true\n') != [])
check("komentar tidak dihitung", violations("x.yml", "# pytest || true dan pull_request_target\n") == [])
print(f"Semua {N} pemeriksaan lolos.")
