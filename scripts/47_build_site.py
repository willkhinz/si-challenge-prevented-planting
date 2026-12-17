"""Step 47: assemble the website (site/*.html) from site/src/*.html and the shared partials.

Will, Dec 4: "separate it into different pages ... a quick overview, and then it says dive deeper ... a full story,
... about the model", then "our front page needs to be like very concise ... a really big button at the bottom, like
massive full page that says dive deeper. And then it gives specific details for each section". Eight pages (seven, then Every county on Dec 10), in order:
  index.html    Overview: the opening flight, "In short" and one full-screen Dive deeper button. No nav bar at all
                ("only make the top navigation bar visible once they've done the overview part"), no Next button
  deeper.html   Dive deeper: one card per chapter (what it covers, three of its numbers, a link to each part)
  story.html    The story: the problem, why radar, how it works, the surprise
  model.html    Inside the model: the walk-through, how it was taught, what the radar picks up
  results.html  Results, county by county
  simulate.html Simulation (Dec 15): the school report's simulation of the simple radar rule, running in the browser
  counties.html Every county (Dec 10): pick any of the 97 and see the estimates, the data that went in and every field
  beyond.html   Beyond 2026: other years, forecasts, limits, the conclusion
  specs.html    Tech Specs
A page source starts with {{HEAD:title|description}}, then ({{SPLASH}} on the overview) {{NAV}}, and ends with
{{FOOT}}. Partials: site/src/_head.html, _splash.html, _nav.html, _foot.html, _footnotes.html (every footnote of the
site; each page lists the ones it cites, keeping their site-wide numbers). A link to an id on another page ("#model")
is pointed at that page ("model.html#model"), so sources can link by id alone. how.html and compare.html (older
addresses) redirect to their chapter; the one-page version is kept in site/archive/onepage-dec4/, the first five-page
version in site/archive/multipage/.
Edit the sources, then run this script (step 46 must have run first for the assets).
"""
import hashlib
import json
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "site/src", ROOT / "site"
# where the site is hosted, e.g. SITE_URL=https://example.org/unsown/ . Link previews (Facebook, X, LinkedIn) need the
# share image as a full address; without it the image path stays relative, which iMessage, Slack and Discord accept
SITE = os.environ.get("SITE_URL", "").rstrip("/") + "/" if os.environ.get("SITE_URL") else ""
head, splash, nav, foot, notes = ((SRC / f"_{n}.html").read_text() for n in ("head", "splash", "nav", "foot", "footnotes"))
FN = {int(n): body for n, body in re.findall(r'<li id="fn(\d+)">(.*?)</li>', notes, re.S)}
PAGES = ["index", "deeper", "story", "model", "results", "counties", "simulate", "beyond", "specs"]
# the closing button of each page (full screen; scrolling on through it opens the next page). The overview's is its
# "Dive deeper" button (Will, Dec 4: "a really big button at the bottom, like massive full page that says dive deeper")
NEXT = {"index": ("Dive deeper", "deeper.html"), "deeper": ("Start the story", "story.html"), "story": ("Next: Inside the model", "model.html"),
        "model": ("Next: Results", "results.html"), "results": ("Next: Every county", "counties.html"),
        "counties": ("Next: Simulation", "simulate.html"), "simulate": ("Next: Beyond 2026", "beyond.html"),
        "beyond": ("Next: Tech Specs", "specs.html"), "specs": ("Back to all chapters", "deeper.html")}
# version stamp for every stylesheet, script and data file, so browsers (and the tunnel) never serve stale copies
V = hashlib.sha1(b"".join(p.read_bytes() for d in ("css", "js", "assets") for p in sorted((OUT / d).rglob("*"))
                          if p.suffix in (".css", ".js", ".json", ".glb", ".webp", ".jpg"))).hexdigest()[:8]

src = {p: (SRC / f"{p}.html").read_text() for p in PAGES}
assert sorted(f.stem for f in SRC.glob("[!_]*.html")) == sorted(PAGES), "a page source is not in PAGES"
ids = {p: set(re.findall(r'\sid="([^"$]+)"', s)) for p, s in src.items()}
owner = {}
for p in PAGES:
    for i in sorted(ids[p]):
        owner.setdefault(i, p)
ids_shared = set(re.findall(r'\sid="([^"$]+)"', nav + foot))   # on every page
# old one-page addresses (index.html#results ...): the overview sends a chapter's id on to its page, at once
chapters = {i: p for p in PAGES[1:] for i in re.findall(r'<(?:section|header)[^>]*\sid="([^"]+)"', src[p])}
REDIRECT = ("const m=" + json.dumps(chapters, separators=(",", ":")) + ",h=decodeURIComponent(location.hash.slice(1));"
            "if(m[h])location.replace(m[h]+'.html#'+h);")

for page in PAGES:
    s = src[page]
    m = re.search(r"\{\{HEAD:([^|}]*)\|([^}]*)\}\}", s)
    s = s[:m.start()] + head.replace("{{TITLE}}", m.group(1)).replace("{{DESC}}", m.group(2)) + s[m.end():]
    s = s.replace("{{REDIRECT}}", REDIRECT if page == "index" else "")
    s = s.replace("{{SPLASH}}", splash, 1)
    # the overview keeps only the skip link: no bar over it
    pnav = nav[:nav.index("<header")] if page == "index" else nav.replace(f'data-p="{page}" ', f'data-p="{page}" aria-current="page" ')
    s = s.replace("{{NAV}}", pnav, 1)
    # the footnotes this page cites (links, and the fn: field of the Compare tool's methods), with their site-wide numbers
    cited = sorted({int(n) for n in re.findall(r'href="#fn(\d+)"', s) + re.findall(r"\bfn: (\d+)", s)})
    missing = [n for n in cited if n not in FN]
    assert not missing, (page, "cites footnotes which _footnotes.html lacks", missing)
    # the footer, and with it the numbered notes, is on the last page only (Will: "remove the footers except for the
    # last page so it moves cleanly"); it lists every note, and the other pages' note links go there
    last = page == PAGES[-1]
    fn = "\n".join(f'<li id="fn{n}" value="{n}">{FN[n]}</li>' for n in (sorted(FN) if last else cited))
    if not last:
        s = re.sub(r'href="#fn(\d+)"', rf'href="{PAGES[-1]}.html#fn\1"', s).replace('href="#fn${', f'href="{PAGES[-1]}.html#fn${{')
    # the overview has no "Seen from orbit" marquee with its small Next button: the big Dive deeper button is the way on
    pfoot = re.sub(r'<section class="bigmq".*?</section>\n', "", foot, flags=re.S) if page == "index" else foot
    if page != PAGES[-1]:
        pfoot = re.sub(r'<!-- the footer is on the last page.*?</footer>\n', "", pfoot, flags=re.S)
    label, href = NEXT[page]
    sub = ('<span class="sub" data-reveal>The story, inside the model, every result, every county, the years beyond 2026 and the tech specs, '
           'one chapter at a time.</span>') if page == "index" else ""
    # the full-screen closing button: "Next: Results" -> a small "Next" over a huge "Results"
    kicker, title = label.split(": ", 1) if ": " in label else ("", label)
    block = (pfoot.replace("{{NEXTK}}", f'<span class="k" data-reveal>{kicker}</span>' if kicker else "")
             .replace("{{NEXTT}}", title).replace("{{NEXTSUB}}", sub)
             .replace("{{NEXTID}}", ' id="dive"' if page == "index" else "").replace("{{NEXT}}", label).replace("{{NEXTHREF}}", href)
             .replace("{{FOOTNOTES}}", f'<div class="fn" id="footnotes"><ol>\n{fn}\n</ol></div>' if fn else ""))
    s = s.replace("{{FOOT}}", block, 1)
    # a link to an id on another page goes to that page
    here = ids[page] | (ids_shared if page == PAGES[-1] else set())

    def to(m):
        i = m.group(1)
        if i in here or i.startswith("fn"):
            return m.group(0)
        assert i in owner, (page, "links to #" + i + ", which no page has")
        return f'href="{owner[i]}.html#{i}"'
    s = re.sub(r'href="#([^"$]+)"', to, s)
    # with a known home, name it as the page's one address (search engines) and in link previews; nothing without one
    url = SITE + ("" if page == "index" else f"{page}.html")
    canon = f'<link rel="canonical" href="{url}">\n<meta property="og:url" content="{url}">\n' if SITE else ""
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
    assert "{{" not in s, (page, s[s.index("{{"):s.index("{{") + 40])
    s = s.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n<!-- built by scripts/47_build_site.py from site/src/; edit the source, not this file -->\n", 1)
    (OUT / f"{page}.html").write_text(s)
    print("built", f"{page}.html", len(s), "bytes, footnotes", "all (footer)" if page == PAGES[-1] else cited or "none", "| version", V)

# older addresses: send them to the matching chapter
STUB = """<!DOCTYPE html>
<!-- built by scripts/47_build_site.py: this address moved -->
<html lang="en"><head><meta charset="utf-8"><title>Unsown · {name}</title>
<meta name="robots" content="noindex"><link rel="canonical" href="{to}">
<meta http-equiv="refresh" content="0; url={to}">
<script>location.replace('{to}')</script></head>
<body><p><a href="{to}">{name} has moved. Continue.</a></p></body></html>
"""
for old, to, name in (("how", "story.html#how", "How it works"), ("compare", "results.html#compare", "Compare")):
    (OUT / f"{old}.html").write_text(STUB.format(to=to, name=name))
    print("redirect", f"{old}.html", "->", to)
