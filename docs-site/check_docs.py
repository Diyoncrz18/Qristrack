"""Pemeriksa situs dokumentasi: halaman vs NAV, tautan dan jangkar internal, satu h1, tanpa em dash.

Jalankan dari mana saja: python docs-site/check_docs.py
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def slugify(text: str) -> str:
    # Harus sama dengan slugify() di assets/docs.js.
    s = re.sub(r"[^a-z0-9\s-]", "", text.lower().strip())
    return re.sub(r"-+", "-", re.sub(r"\s+", "-", s))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.h1 = set(), [], 0
        self.page = None
        self._head = None  # [tag, id_eksplisit, teks]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self.page = a.get("data-page")
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag in ("h2", "h3"):
            self._head = [tag, a.get("id"), ""]
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag in ("link", "script", "img") and (a.get("href") or a.get("src")):
            self.links.append(a.get("href") or a.get("src"))

    def handle_data(self, data):
        if self._head:
            self._head[2] += data

    def handle_endtag(self, tag):
        if self._head and tag == self._head[0]:
            self.ids.add(self._head[1] or slugify(self._head[2]))
            self._head = None


def main() -> int:
    errors = []
    nav = re.findall(r"\['([a-z0-9-]+)', '[^']+'\]", (ROOT / "assets/docs.js").read_text(encoding="utf-8"))
    files = sorted(p.stem for p in ROOT.glob("*.html"))
    if sorted(nav) != files:
        errors.append(f"NAV {sorted(nav)} tidak sama dengan berkas {files}")

    pages = {}
    for stem in files:
        p = Page()
        p.feed((ROOT / f"{stem}.html").read_text(encoding="utf-8"))
        pages[stem] = p
        if p.page != stem:
            errors.append(f"{stem}.html: data-page='{p.page}'")
        if p.h1 != 1:
            errors.append(f"{stem}.html: {p.h1} h1")

    for stem, p in pages.items():
        for href in p.links:
            if re.match(r"^(https?:|mailto:)", href):
                continue
            path, _, frag = href.partition("#")
            target = path or f"{stem}.html"
            if not (ROOT / target).exists():
                errors.append(f"{stem}.html: tautan rusak {href}")
            elif frag and target.endswith(".html") and frag not in pages[Path(target).stem].ids:
                errors.append(f"{stem}.html: jangkar tidak ada {href}")

    for f in ROOT.rglob("*"):
        if f.is_file() and f.suffix in (".html", ".css", ".js", ".py", ".md") and "\u2014" in f.read_text(encoding="utf-8"):
            errors.append(f"{f.relative_to(ROOT)}: mengandung em dash")

    for e in errors:
        print("GAGAL:", e)
    print(f"{len(files)} halaman diperiksa, {len(errors)} masalah.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
