"""Step 62: build the storytelling version of the website, site_v2/ (Will, Dec 16: "create a new version of the site. Dont deploy
it or replace the original one ... keep the apple design, keep the colors, fonts, etc, and the general layout, however ... make it
even more into the storytelling/scrolldown thing where you walk the user through the site, the model, the research ... keep the
content the same, but just make it even more impressive and interactive").

site_v2/ is a separate copy: its own page sources (site_v2/src), styles, scripts and assets. This step runs step 47's builder
unchanged, pointed at site_v2/ instead of site/, so the two versions are built the same way and the original is never touched.
Serve it with the "site-v2" preview (.claude/launch.json, port 8772) or `python3 -m http.server 8772 --directory site_v2`.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
code = (ROOT / "scripts/47_build_site.py").read_text()
old = 'SRC, OUT = ROOT / "site/src", ROOT / "site"'
assert code.count(old) == 1, "step 47's paths changed; update step 62"
code = code.replace(old, 'SRC, OUT = ROOT / "site_v2/src", ROOT / "site_v2"')
code = code.replace("built by scripts/47_build_site.py from site/src/", "built by scripts/62_build_site_v2.py from site_v2/src/")

# The closing marquee (_foot.html, bigmq): every page gets two lines of its own words and its own symbol (Will, Dec 17: "all
# sections need to be unique ... Every section needs to be entirely unique"). The overview has no marquee (step 47 drops it).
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
    "specs": (("How everything was tested", "How I used AI"), ("Ground truth", "Reproduce the results")),
}


def _mq(page, foot):
    if "{{MQ1}}" not in foot:          # the overview: no marquee
        return foot
    (a, b), g = MQ[page], GLYPH[page]
    line = lambda ps: "".join(p + g for p in ps)
    return foot.replace("{{MQ1}}", line(a)).replace("{{MQ2}}", line(b))


old = "    label, href = NEXT[page]\n"
assert code.count(old) == 1, "step 47's page loop changed; update step 62"
code = code.replace(old, "    pfoot = _mq(page, pfoot)\n" + old)
exec(compile(code, str(ROOT / "scripts/47_build_site.py") + " (for site_v2)", "exec"),
     {"__name__": "__main__", "__file__": str(ROOT / "scripts/47_build_site.py"), "_mq": _mq})
