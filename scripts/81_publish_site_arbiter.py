"""Step 81: the folder to upload for the Arbiter Hacks V1 copy, dist/site_arbiter/ (Cloudflare Worker `unsown-arbiter`).

Runs step 52's publisher, pointed at site_arbiter/ instead of site/, as step 64 does for site_v2: only the pages, styles,
scripts and the pictures and data those files actually name go in. This copy has one more page (How it's built, built.html)
and no video deck. Folders fetched by number go in whole: the "Why radar" loops (as in step 64) and How it's built's layer
stack frames (js/built.js). Build first with the live address so link previews use absolute image paths:
    SITE_URL=https://unsown-arbiter.hinzwilliam52.workers.dev python3 scripts/80_build_site_arbiter.py
    python3 scripts/81_publish_site_arbiter.py
then rebuild without SITE_URL for local previews. The Worker serves a copy of dist/site_arbiter/ without .nojekyll, plus a
`_redirects` file with `/ /index.html 200`, like `unsown`.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
code = (ROOT / "scripts/52_publish_site.py").read_text()


def patch(old, new, what):
    global code
    assert code.count(old) == 1, f"step 52 changed ({what}); update step 81"
    code = code.replace(old, new)


patch('SITE, OUT = ROOT / "site", ROOT / "dist/site"', 'SITE, OUT = ROOT / "site_arbiter", ROOT / "dist/site_arbiter"', "paths")
patch('"simulate.html", "beyond.html", "specs.html",', '"simulate.html", "beyond.html", "built.html", "specs.html",', "pages")
patch('"how.html", "compare.html", "deck.html"]', '"how.html", "compare.html"]', "no deck")
code = code.replace('print(f"dist/site:', 'print(f"dist/site_arbiter:')
old = '(rel.startswith("assets/cx/") and "assets/cx/" in text)'
patch(old, old + ' or (rel.startswith("assets/radar/") and "assets/radar/" in text)'
               ' or (rel.startswith("assets/built/stack/") and "assets/built/stack/" in text)', "asset rule")
exec(compile(code, str(ROOT / "scripts/52_publish_site.py") + " (for site_arbiter)", "exec"),
     {"__name__": "__main__", "__file__": str(ROOT / "scripts/52_publish_site.py")})
