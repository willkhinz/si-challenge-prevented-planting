"""Step 64: the folder to upload for the storytelling version, dist/site_v2/ (Will, Dec 16: "lets make this the live one").

Runs step 52's publisher unchanged, pointed at site_v2/ instead of site/: only the pages, styles, scripts and the pictures and
data those files actually name go in. Build first with the live address so link previews use absolute image paths:
    SITE_URL=https://unsown.hinzwilliam52.workers.dev python3 scripts/62_build_site_v2.py
    python3 scripts/64_publish_site_v2.py
then rebuild without SITE_URL for local previews. The Cloudflare Worker `unsown` serves a copy of dist/site_v2/ without
.nojekyll, plus a `_redirects` file with `/ /index.html 200` (see the deploy notes).
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
code = (ROOT / "scripts/52_publish_site.py").read_text()
old = 'SITE, OUT = ROOT / "site", ROOT / "dist/site"'
assert code.count(old) == 1, "step 52's paths changed; update step 64"
code = code.replace(old, 'SITE, OUT = ROOT / "site_v2", ROOT / "dist/site_v2"')
code = code.replace('print(f"dist/site:', 'print(f"dist/site_v2:')
# the "Why radar" frames are fetched by number (js/radar.js), so their folder goes in whole, like the county explorer's
old = '(rel.startswith("assets/cx/") and "assets/cx/" in text)'
assert code.count(old) == 1, "step 52's asset rule changed; update step 64"
code = code.replace(old, old + ' or (rel.startswith("assets/radar/") and "assets/radar/" in text)')
exec(compile(code, str(ROOT / "scripts/52_publish_site.py") + " (for site_v2)", "exec"), {"__name__": "__main__", "__file__": str(ROOT / "scripts/52_publish_site.py")})
