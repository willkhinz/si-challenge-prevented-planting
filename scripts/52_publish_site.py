"""Step 52: the folder to upload, dist/site/. It holds only what the public website needs: the story page, the redirects
for the old page addresses, the video slides, the styles and scripts, and the pictures and data those files actually use.
Left out: site/src/ (the sources), site/archive/ (earlier drafts), site/review.html (the review board) and unused figures.
Any static host works (GitHub Pages, Netlify, ...), at the top of a domain or in a sub-folder.

Run step 47 first, with SITE_URL set once the site has its address, then:
    .venv/bin/python scripts/52_publish_site.py
Upload the contents of dist/site/.
"""
import html
import os
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE, OUT = ROOT / "site", ROOT / "dist/site"
PAGES = ["index.html", "deeper.html", "story.html", "model.html", "results.html", "counties.html", "simulate.html", "beyond.html", "specs.html",   # the pages (Dec 4; counties Dec 10; simulate Dec 15)
         "how.html", "compare.html", "deck.html"]                                                   # two old addresses, the video deck
DIRS = ["css", "js"]
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/") + "/" if os.environ.get("SITE_URL") else ""

if OUT.exists():
    shutil.rmtree(OUT)                       # only ever our own build output
OUT.mkdir(parents=True)
for p in PAGES:
    shutil.copy2(SITE / p, OUT / p)
for d in DIRS:
    shutil.copytree(SITE / d, OUT / d)

# a picture or data file goes in only if a published page, style or script names it
text = "\n".join(f.read_text(errors="ignore") for f in OUT.rglob("*") if f.suffix in (".html", ".css", ".js", ".mjs"))
used, skipped = [], []
for f in sorted((SITE / "assets").rglob("*")):
    if f.is_dir():
        continue
    rel = f.relative_to(SITE).as_posix()
    # the county explorer fetches assets/cx/<fips>.json by code, so its folder goes in whole when the page is published
    if rel in text or f.name in text or (rel.startswith("assets/cx/") and "assets/cx/" in text):
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dest)
        used.append(rel)
    else:
        skipped.append(rel)

# a plain "not found" page for hosts that show 404.html (GitHub Pages, Netlify)
home = SITE_URL or "./"
head = (SITE / "src/_head.html").read_text()
icon = re.search(r'<link rel="icon"[^>]*>', head).group(0)
(OUT / "404.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Unsown · Page not found</title><meta name="robots" content="noindex">{icon}
<style>html,body{{margin:0;height:100%;font-family:-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;
background:#f5f5f7;color:#1d1d1f;-webkit-font-smoothing:antialiased}}main{{min-height:100%;display:grid;place-content:center;
text-align:center;justify-items:center;padding:22px}}h1{{font-size:clamp(32px,6vw,56px);font-weight:600;letter-spacing:-.02em;margin:0 0 12px}}
p{{font-size:19px;color:#6e6e73;margin:0 0 28px}}a{{display:inline-block;background:#0071e3;color:#fff;text-decoration:none;
font-size:17px;padding:11px 22px;border-radius:980px}}a:focus-visible{{outline:2px solid #0071e3;outline-offset:3px}}</style></head>
<body><main><h1>This page isn't here.</h1><p>Every chapter is listed on the Dive deeper page.</p>
<a href="{html.escape(home + 'deeper.html')}">Dive deeper</a></main></body></html>
""")
(OUT / ".nojekyll").write_text("")          # GitHub Pages: serve the files exactly as they are

size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
print(f"dist/site: {sum(1 for f in OUT.rglob('*') if f.is_file())} files, {size / 1e6:.1f} MB"
      f"{' for ' + SITE_URL if SITE_URL else ' (no SITE_URL: link previews use relative image paths)'}")
print("left out, not used by the published pages:", ", ".join(skipped) or "nothing")
