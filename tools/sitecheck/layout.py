"""Layout consistency: in each section, the eyebrow, headline and lead paragraph should share one left edge (or one
centre line), and the gaps eyebrow->headline->paragraph should be the same everywhere. Lists every section's edges and
gaps and flags the odd ones out. Usage: layout.py [d|m|WxH]"""
import asyncio, json, sys, collections
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, H = (390, 844) if TAG == 'm' else (1440, 900) if TAG == 'd' else tuple(map(int, TAG.split('x')))
JS = r"""() => [...document.querySelectorAll('.eyebrow')].filter(e => e.offsetParent).map(e => {
  const h = e.nextElementSibling, c = h && h.nextElementSibling, r = x => x && x.getBoundingClientRect();
  const re = r(e), rh = r(h), rc = c && c.matches('p') ? r(c) : null, al = getComputedStyle(e).textAlign;
  // left edge of the first line of text, not of the box (centred text)
  const ink = el => { const g = document.createRange(); g.selectNodeContents(el); const b = g.getClientRects(); return b.length ? Math.round(b[0].left) : null; };
  return {eyebrow: e.textContent.trim().slice(0, 20), align: al, lefts: [ink(e), h && ink(h), c && c.matches('p') ? ink(c) : null],
          boxes: [Math.round(re.left), rh && Math.round(rh.left), rc && Math.round(rc.left)],
          gapHead: rh ? Math.round(rh.top - re.bottom) : null, gapCopy: rc ? Math.round(rc.top - rh.bottom) : null, h: h && h.className.split(' ')[0]};
})"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); ctx = await b.new_context(viewport={'width': W, 'height': H}, reduced_motion='reduce', is_mobile=W < 900, has_touch=W < 900)
        pg = await ctx.new_page(); await pg.goto(URL, wait_until='load'); await pg.evaluate('document.fonts.ready'); await pg.wait_for_timeout(2000)
        rows = await pg.evaluate(JS)
        gh = collections.Counter((r['h'], r['gapHead']) for r in rows); gc = collections.Counter((r['h'], r['gapCopy']) for r in rows if r['gapCopy'] is not None)
        nh = collections.Counter(r['h'] for r in rows); nc = collections.Counter(r['h'] for r in rows if r['gapCopy'] is not None)
        for r in rows:
            flag = []   # an odd one out needs others to differ from: 3+ headlines of that style on the page
            if r['align'] in ('left', 'start') and len({x for x in r['boxes'] if x is not None}) > 1: flag.append('box edges differ')
            if nh[r['h']] >= 3 and gh[(r['h'], r['gapHead'])] == 1: flag.append(f"odd eyebrow gap {r['gapHead']}")
            if r['gapCopy'] is not None and nc[r['h']] >= 3 and gc[(r['h'], r['gapCopy'])] == 1: flag.append(f"odd copy gap {r['gapCopy']}")
            print(('!! ' if flag else '   ') + f"{r['eyebrow']:<20} {r['align']:<6} {r['h']:<7} boxes {r['boxes']} gaps {r['gapHead']}/{r['gapCopy']} {'; '.join(flag)}")
        print('eyebrow->headline gaps by headline style:', dict(gh)); print('headline->copy gaps:', dict(gc))
        await b.close()
asyncio.run(main())
