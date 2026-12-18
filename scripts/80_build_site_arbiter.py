"""Step 80: build the Arbiter Hacks V1 copy of the site, site_arbiter/ (Devpost, General track).

site_arbiter/ is a separate copy of site_v2/ (the SI Challenge site, which stays exactly as it is): its own page sources
(site_arbiter/src), styles, scripts and assets. Will, Dec 17: "keep the old page exactly the same but just switch wording for
arbiter and then if you need to add stuff for the arbiter comp do so", and "i love our current landing page so pelase keep as
much of it as you can". So this step runs step 47's page builder exactly as step 62 does for site_v2, pointed at
site_arbiter/, and adds one chapter:
  - built.html, "How it's built" (chapter 7, before the Tech Specs reference): the data, the pipeline, the model, how it
    was checked, what it's built with, and what comes next; its pictures are its own, shown nowhere else.
The closing buttons run ... Beyond 2026 -> How it's built -> Tech Specs, and the landing page's opening caption gets a
button to the live simulation. Everything else (figures, text, footnotes) is the SI site's, with its wording changed for
Arbiter Hacks. Serve it with the "site-arbiter" preview (.claude/launch.json, port 8773). Deploy:
scripts/81_publish_site_arbiter.py, then the Cloudflare Worker `unsown-arbiter`.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
code = (ROOT / "scripts/47_build_site.py").read_text()


def patch(old, new, what):
    global code
    assert code.count(old) == 1, f"step 47 changed ({what}); update step 80"
    code = code.replace(old, new)


patch('SRC, OUT = ROOT / "site/src", ROOT / "site"', 'SRC, OUT = ROOT / "site_arbiter/src", ROOT / "site_arbiter"', "paths")
# the new chapter goes before Tech Specs, which stays last (it carries the footnotes)
patch('"simulate", "beyond", "specs"]', '"simulate", "beyond", "built", "specs"]', "pages")
patch('"beyond": ("Next: Tech Specs", "specs.html"),',
      '"beyond": ("Next: How it’s built", "built.html"), "built": ("Next: Tech Specs", "specs.html"),', "closing buttons")
code = code.replace("built by scripts/47_build_site.py from site/src/", "built by scripts/80_build_site_arbiter.py from site_arbiter/src/")
code = code.replace("built by scripts/47_build_site.py: this address moved", "built by scripts/80_build_site_arbiter.py: this address moved")


# The closing marquee (_foot.html, bigmq): each page's own two lines of words and its own symbol, as in step 62.
def _svg(body):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{body}</svg>'


S = 'fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"'
GLYPH = {
    "deeper": _svg(f'<rect x="2" y="2.5" width="20" height="5" rx="2" fill="currentColor"/><rect x="3.2" y="10.7" width="17.6" '
                   f'height="3.6" rx="1.8" {S}/><rect x="3.2" y="18" width="17.6" height="3.6" rx="1.8" {S}/>'),          # chapters
    "story": _svg(f'<path d="M12 2.6C9 6.7 4.8 11.6 4.8 15.4a7.2 7.2 0 0 0 14.4 0C19.2 11.6 15 6.7 12 2.6Z" {S}/>'
                  '<circle cx="12" cy="15.6" r="3.2" fill="currentColor"/>'),                                             # a raindrop
    "model": _svg(f'<path d="M12 7.6v3.2M12 10.8 6 16.2M12 10.8l6 5.4" {S}/><circle cx="12" cy="5" r="3" fill="currentColor"/>'
                  f'<circle cx="5.4" cy="18.8" r="2.9" {S}/><circle cx="18.6" cy="18.8" r="2.9" fill="currentColor"/>'),   # a tree
    "results": _svg(f'<circle cx="12" cy="12" r="9.8" {S}/><path d="M7.4 12.4l3.1 3.1 6.1-6.4" {S}/>'),                   # checked
    "counties": _svg(f'<path d="M3.2 3.2h10.6v5.4h7v12.2H3.2Z" {S}/><rect x="7.4" y="11.6" width="6.2" height="5.6" rx="1.2" '
                     'fill="currentColor"/>'),                                                                            # a county
    "simulate": _svg(f'<path d="M2.6 12h18.8" {S}/><circle cx="15" cy="12" r="4.6" fill="currentColor"/>'),              # a slider
    "beyond": _svg(f'<circle cx="12" cy="12" r="9.8" {S}/><circle cx="12" cy="12" r="5.4" {S}/>'
                   '<circle cx="12" cy="12" r="1.9" fill="currentColor"/>'),                                             # year rings
    "built": _svg(f'<path d="M12 2.8 2.8 7.6 12 12.4l9.2-4.8Z" fill="currentColor"/><path d="M2.8 12.2 12 17l9.2-4.8" {S}/>'
                  f'<path d="M2.8 16.6 12 21.4l9.2-4.8" {S}/>'),                                                        # layers
    "specs": _svg(f'<circle cx="12" cy="12" r="6.6" {S}/><path d="M12 1.8v4.4M12 17.8v4.4M1.8 12h4.4M17.8 12h4.4" {S}/>'),  # a crosshair
}
MQ = {   # each phrase is in that page's own text, and none is on the overview's ribbons
    "deeper": (("The whole project", "One chapter at a time"), ("Read them in order", "Or go straight to the part you care about")),
    "story": (("The official count comes months later", "Wet springs are cloudy springs"), ("Behind the neighbors", "One number per county")),
    "model": (("400 decision trees", "Every question is a straight cut"), ("Taught by the clearest day", "Right pattern, total too low")),
    "results": (("Radar alone matched FSA", "The signal comes early"), ("Long waves matched FSA more closely", "Every county, raised to scale")),
    "counties": (("Pick a county", "See all of it"), ("Every model's estimate", "Where every number comes from")),
    "simulate": (("Change the rule", "Watch where it breaks"), ("Every setting is yours to change", "A normal year to a flood year")),
    "beyond": (("Past years warn", "The worst year, with a different satellite"), ("A year without its own data", "Where it misses")),
    "built": (("Every step is a script", "Data in, estimates out"), ("Checked on counties it never saw", "What comes next")),
    "specs": (("How everything was tested", "How I used AI"), ("Ground truth", "Reproduce the results")),
}


def _mq(page, foot):
    if "{{MQ1}}" not in foot:          # the overview: no marquee
        return foot
    (a, b), g = MQ[page], GLYPH[page]
    line = lambda ps: "".join(p + g for p in ps)
    return foot.replace("{{MQ1}}", line(a)).replace("{{MQ2}}", line(b))


patch("    label, href = NEXT[page]\n", "    pfoot = _mq(page, pfoot)\n    label, href = NEXT[page]\n", "page loop")
exec(compile(code, str(ROOT / "scripts/47_build_site.py") + " (for site_arbiter)", "exec"),
     {"__name__": "__main__", "__file__": str(ROOT / "scripts/47_build_site.py"), "_mq": _mq})
