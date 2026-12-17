"""Hover tooltips stay on screen: hovers every chart that has a .tip (dots, heat-map cells, and a sweep across the
plot) and reports how far each tooltip reaches. A tooltip is centred on its point; site.js's PPkeep slides it back
inside the screen with an 8 px margin, so nothing should start left of 8 px or end right of (width - 8 px).

usage: python3 tips.py [WxH ...]      (default 360x740 390x844 1440x900)
"""
import os
import sys

from playwright.sync_api import sync_playwright
from pagecfg import arrive_sync

BASE = os.environ.get('SITE_BASE', 'http://localhost:8780/')
SIZES = [tuple(map(int, a.split('x'))) for a in sys.argv[1:]] or [(360, 740), (390, 844), (1440, 900)]
POINTS = """i => { const t = document.querySelectorAll('.tip')[i], f = t.parentElement, h = f.querySelector('canvas') || f.querySelector('svg');
  if (!h) return []; const r = h.getBoundingClientRect(), pts = [];
  // hit targets: see-through circles (chart dots) and heat-map cells
  f.querySelectorAll('svg circle[fill=transparent], #mdl-heat rect').forEach(e => { const b = e.getBoundingClientRect();
    if (b.width > 4) pts.push([b.left + b.width / 2, b.top + b.height / 2]); });
  // the 3D county map (canvas) fades its tip in, so it gets fewer, slower points; plots get a fine sweep
  const [nx, ys] = h.tagName === 'CANVAS' ? [20, [.15, .3, .45, .6, .75, .9]] : [30, [.2, .5, .8]];
  for (let k = 0; k <= nx; k++) for (const fy of ys) pts.push([r.left + r.width * k / nx, r.top + Math.min(r.height, innerHeight - r.top) * fy]);
  return pts; }"""
bad = 0
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome')
    for vw, vh in SIZES:
        pg = b.new_page(viewport={'width': vw, 'height': vh})
        arrive_sync(pg, settle=0)
        for i in range(pg.evaluate("document.querySelectorAll('.tip').length")):
            name = pg.evaluate(f"(() => {{ const f = document.querySelectorAll('.tip')[{i}].parentElement, h = f.querySelector('canvas') || f.querySelector('svg'); if (!h) return null;"
                               f" const y = h.getBoundingClientRect().top + scrollY - 120; window.PPLenis ? PPLenis.scrollTo(y, {{immediate: true, force: true}}) : scrollTo(0, y);"
                               f" return f.id || f.className.toString().slice(0, 24); }})()")
            if not name:
                continue
            canvas = pg.evaluate(f"!!document.querySelectorAll('.tip')[{i}].parentElement.querySelector('canvas')")
            pg.wait_for_timeout(7000 if canvas else 1500)   # the 3D map builds once it is near the screen
            lo, hi, n = 1e9, -1e9, 0
            for x, y in pg.evaluate(f"({POINTS})({i})"):
                if not (0 <= x < vw and 0 <= y < vh):
                    continue
                pg.mouse.move(x, y)
                if canvas:
                    pg.wait_for_timeout(180)
                r = pg.evaluate(f"(() => {{ const t = document.querySelectorAll('.tip')[{i}], r = t.getBoundingClientRect(); return [r.left, r.right, +getComputedStyle(t).opacity]; }})()")
                if r[2] > .5:
                    lo, hi, n = min(lo, r[0]), max(hi, r[1]), n + 1
            pg.mouse.move(0, 0)
            ok = n == 0 or (lo >= 7.5 and hi <= vw - 7.5)
            bad += not ok
            print(f"{vw}x{vh} {name:24s} {'ok ' if ok else 'OFF'} {n:3d} tooltips" + (f", reach {lo:.0f}-{hi:.0f} of {vw}" if n else " (none shown: chart not hovered)"))
        pg.close()
    b.close()
print('ok' if not bad else f'{bad} charts let a tooltip off screen')
