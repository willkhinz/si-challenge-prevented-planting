"""Step 47: assemble the website (site/*.html) from site/src/*.html and the shared partials.

Each page source starts with {{HEAD:title|description}}, then {{NAV}} or {{NAV:pill text|pill href}}, and ends with
{{FOOT:page name}} <li>footnote</li> ... {{/FOOT}}. Partials: site/src/_head.html, _nav.html, _foot.html.
Edit the sources, then run this script (step 46 must have run first for the assets).
"""
import hashlib
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "site/src", ROOT / "site"
head, nav, foot = ((SRC / f"_{n}.html").read_text() for n in ("head", "nav", "foot"))
# version stamp for every stylesheet, script and data file, so browsers (and the tunnel) never serve stale copies
V = hashlib.sha1(b"".join(p.read_bytes() for d in ("css", "js", "assets") for p in sorted((OUT / d).rglob("*"))
                          if p.suffix in (".css", ".js", ".json"))).hexdigest()[:8]

for f in sorted(SRC.glob("[!_]*.html")):
    s, page = f.read_text(), f.stem
    m = re.search(r"\{\{HEAD:([^|}]*)\|([^}]*)\}\}", s)
    s = s[:m.start()] + head.replace("{{TITLE}}", m.group(1)).replace("{{DESC}}", m.group(2)) + s[m.end():]
    m = re.search(r"\{\{NAV(?::([^|}]*)\|([^}]*))?\}\}", s)
    n = nav.replace(f'data-p="{page}"', f'data-p="{page}" aria-current="page"')
    n = n.replace("{{PILL}}", m.group(1) or "See results").replace("{{PILLHREF}}", m.group(2) or "results.html")
    s = s[:m.start()] + n + s[m.end():]
    m = re.search(r"\{\{FOOT:([^}]+)\}\}(.*?)\{\{/FOOT\}\}", s, re.S)
    fn = m.group(2).strip()
    block = foot.replace("{{PAGE}}", m.group(1)).replace(
        "{{FOOTNOTES}}", f'<div class="fn" id="footnotes"><ol>\n{fn}\n</ol></div>' if fn else "")
    s = s[:m.start()] + block + s[m.end():]
    s = s.replace("{{V}}", V)
    s = re.sub(r'((?:src|href)="(?:css|js|assets)/[^"?]+\.(?:css|js))"', rf'\1?v={V}"', s)
    assert "{{" not in s, (f.name, s[s.index("{{"):s.index("{{") + 40])
    s = s.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n<!-- built by scripts/47_build_site.py from site/src/; edit the source, not this file -->\n", 1)
    (OUT / f.name).write_text(s)
    print("built", f.name, len(s), "bytes, version", V)
