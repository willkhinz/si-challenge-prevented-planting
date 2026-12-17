"""Step 47: assemble the website (site/*.html) from site/src/*.html and the shared partials.

The site is one storytelling page, site/src/index.html. It starts with {{HEAD:title|description}}, then {{NAV}}, and
ends with {{FOOT:page name}} <li>footnote</li> ... {{/FOOT}}. Partials: site/src/_head.html, _nav.html, _foot.html.
The old pages (how, results, compare, specs) became chapters of the story; their addresses now redirect to the chapter,
so links already shared still work. The multi-page version is kept in site/archive/multipage/.
Edit the sources, then run this script (step 46 must have run first for the assets).
"""
import hashlib
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "site/src", ROOT / "site"
# where the site is hosted, e.g. SITE_URL=https://example.org/unsown/ . Link previews (Facebook, X, LinkedIn) need the
# share image as a full address; without it the image path stays relative, which iMessage, Slack and Discord accept
SITE = os.environ.get("SITE_URL", "").rstrip("/") + "/" if os.environ.get("SITE_URL") else ""
head, nav, foot = ((SRC / f"_{n}.html").read_text() for n in ("head", "nav", "foot"))
# version stamp for every stylesheet, script and data file, so browsers (and the tunnel) never serve stale copies
V = hashlib.sha1(b"".join(p.read_bytes() for d in ("css", "js", "assets") for p in sorted((OUT / d).rglob("*"))
                          if p.suffix in (".css", ".js", ".json", ".glb", ".webp", ".jpg"))).hexdigest()[:8]

for f in sorted(SRC.glob("[!_]*.html")):
    s, page = f.read_text(), f.stem
    m = re.search(r"\{\{HEAD:([^|}]*)\|([^}]*)\}\}", s)
    s = s[:m.start()] + head.replace("{{TITLE}}", m.group(1)).replace("{{DESC}}", m.group(2)) + s[m.end():]
    s = s.replace("{{NAV}}", nav, 1)
    m = re.search(r"\{\{FOOT:([^}]+)\}\}(.*?)\{\{/FOOT\}\}", s, re.S)
    fn = m.group(2).strip()
    block = foot.replace(
        "{{FOOTNOTES}}", f'<div class="fn" id="footnotes"><ol>\n{fn}\n</ol></div>' if fn else "")
    s = s[:m.start()] + block + s[m.end():]
    # with a known home, name it as the page's one address (search engines) and in link previews; nothing without one
    canon = f'<link rel="canonical" href="{SITE}">\n<meta property="og:url" content="{SITE}">\n' if SITE else ""
    s = s.replace("{{V}}", V).replace("{{SITE}}", SITE).replace("{{CANON}}", canon)
    s = re.sub(r'((?:src|href)="(?:css|js|assets)/[^"?]+\.(?:css|js))"', rf'\1?v={V}"', s)
    s = re.sub(r"(?<=\d)–(?=\d)", "\u2060–\u2060", s)   # number ranges (0.95–0.99) never break across lines
    # headlines never end on one word: the last two words are joined by a no-break space. A space goes before each <br>,
    # so phones (which drop the forced breaks, see .t-head br in site.css) can balance the whole sentence instead.
    def glue(m):
        t = re.sub(r"(?<! )<br>", " <br>", m.group(2))
        words = re.sub(r"<[^>]+>", " ", t).split()
        # only short pairs in headlines of 3+ words: a long pair ("Compare methods.") would be too wide for a 320 px screen
        if len(words) >= 3 and len(words[-2]) + len(words[-1]) + 1 <= 14:
            t = re.sub(r" (?=[^ <>]+(?:<[^>]+>[^ <>]*)*\s*$)", "\u00a0", t, count=1)
        return m.group(1) + t + m.group(3)
    s = re.sub(r'(<h[1-3] class="(?:t-hero|t-head|t-sub)[^"]*"[^>]*>)(.*?)(</h[1-3]>)', glue, s, flags=re.S)
    # the band names stay with the word before them ("NISAR L-band", "Sentinel-1 C-band"), in page text only
    s = re.sub(r">[^<]+<", lambda m: re.sub(r" (?=[LC]-band\b)", "\u00a0", m.group(0)), s)
    # and a date never splits over two lines ("Jul 22", "June 30"): month and day joined by a no-break space
    MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)(?:uary|ruary|ch|il|e|y|ust|tember|ober|ember)?"
    s = re.sub(r">[^<]+<", lambda m: re.sub(r"\b(" + MON + r") (?=\d{1,2}\b)", "\\1\u00a0", m.group(0)), s)
    assert "{{" not in s, (f.name, s[s.index("{{"):s.index("{{") + 40])
    s = s.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n<!-- built by scripts/47_build_site.py from site/src/; edit the source, not this file -->\n", 1)
    (OUT / f.name).write_text(s)
    print("built", f.name, len(s), "bytes, version", V)

# the old pages now live inside the story: send their addresses to the matching chapter
STUB = """<!DOCTYPE html>
<!-- built by scripts/47_build_site.py: this page became a chapter of index.html -->
<html lang="en"><head><meta charset="utf-8"><title>Unsown · {name}</title>
<meta name="robots" content="noindex"><link rel="canonical" href="index.html#{to}">
<meta http-equiv="refresh" content="0; url=index.html#{to}">
<script>location.replace('index.html#{to}')</script></head>
<body><p><a href="index.html#{to}">{name} is now part of the Unsown story. Continue.</a></p></body></html>
"""
for old, to, name in (("how", "how", "How it works"), ("results", "results", "Results"), ("compare", "compare", "Compare"),
                      ("specs", "specs", "Tech Specs")):
    (OUT / f"{old}.html").write_text(STUB.format(to=to, name=name))
    print("redirect", f"{old}.html", "->", f"index.html#{to}")
