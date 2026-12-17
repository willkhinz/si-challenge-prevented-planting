"""Every link between the site's pages lands somewhere real (no browser needed for part 1).

1. Static: in each built page (site/*.html), every href="#id" names an id on that page, and every href="page.html#id"
   names a page which exists and an id on it. Ids made by scripts (the compare tool, footnote links in templates) are
   collected from the page source as well.
2. Live (needs the local server on :8780): old one-page addresses (index.html#results ...) and the old pages
   (how.html, compare.html) arrive on the right page and chapter, with the chapter just below the top nav.

usage: python3 tools/sitecheck/links.py [static]
"""
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parents[2] / "site"
pages = {p.name: p.read_text() for p in SITE.glob("*.html")}
check = [n for n, s in pages.items() if " data-page=" in s]   # the six site pages (not deck.html, review.html, stubs)
ids = {n: set(re.findall(r'\sid="([^"$]+)"', s)) for n, s in pages.items()}
bad, n = [], 0
for name in check:
    s = pages[name]
    for href in re.findall(r'href="([^"]+)"', s):
        if href.startswith(("http", "mailto:", "data:", "css/", "assets/", "js/", "https")) or "${" in href:
            continue
        n += 1
        page, _, frag = href.partition("#")
        page = page or name
        if page not in pages:
            bad.append(f"{name}: {href} (no page {page})")
        elif frag and frag not in ids[page]:
            bad.append(f"{name}: {href} (no #{frag} on {page})")
print(f"{n} links in {len(check)} pages;", "all land" if not bad else f"{len(bad)} broken:")
for b in bad:
    print("  ", b)
if sys.argv[1:] == ["static"]:
    sys.exit(1 if bad else 0)

from playwright.sync_api import sync_playwright   # noqa: E402

CASES = [("index.html#deeper", "deeper.html", "deeper"), ("index.html#results", "results.html", "results"), ("index.html#model", "model.html", "model"),
         ("index.html#compare", "results.html", "compare"), ("index.html#specs", "specs.html", "specs"),
         ("index.html#how", "story.html", "how"), ("how.html", "story.html", "how"), ("compare.html", "results.html", "compare"),
         ("specs.html#ai", "specs.html", "ai"), ("results.html#map", "results.html", "map")]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    for start, want, frag in CASES:
        pg.goto("http://localhost:8780/" + start, wait_until="load")
        pg.wait_for_timeout(2500)
        url = pg.url.split("/")[-1]
        top = pg.evaluate(f"Math.round(document.getElementById('{frag}')?.getBoundingClientRect().top ?? -1)")
        nav = pg.evaluate("Math.round(document.querySelector('.lnav').getBoundingClientRect().bottom)")
        ok = url.startswith(want) and url.endswith("#" + frag) and abs(top - max(nav, 0)) <= 2
        bad += [] if ok else [start]
        print(f"{'ok ' if ok else 'BAD'} {start:22s} -> {url:24s} #{frag} top {top} (nav ends {nav})")
    b.close()
print("ok" if not bad else f"{len(bad)} problems")
