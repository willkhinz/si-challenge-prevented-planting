"""Headline shapes on a small screen: every big headline's lines, flagging any line that is a single word.
Usage: headshape.py [WxH]"""
import asyncio, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
W, H = tuple(map(int, (sys.argv[1] if len(sys.argv) > 1 else '360x740').split('x')))
JS = r"""() => [...document.querySelectorAll('.t-hero,.t-head,.t-sub,.h3d-cap h2,.curtain .line')].filter(h => h.offsetParent && !h.closest('.splash')).map(h => {
  const words = []; const tw = document.createTreeWalker(h, NodeFilter.SHOW_TEXT);
  for (let n; (n = tw.nextNode());) { if (n.parentElement.closest('.vh,[aria-hidden=true]')) continue; const re = /[^ \n\t]+/g; let m; while ((m = re.exec(n.data))) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); const b = r.getClientRects(); if (b.length) words.push([m[0], b[0].top]); } }
  const lines = []; words.forEach(([w, t]) => { const L = lines[lines.length - 1]; if (L && Math.abs(L.t - t) < 8) L.w.push(w); else lines.push({t, w: [w]}); });
  return lines.map(l => l.w.join(' ').replace(/ /g, ' ')); })"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); await pg.goto(URL, wait_until='load'); await pg.evaluate('document.fonts.ready'); await pg.wait_for_timeout(2000)
        heads = await pg.evaluate(JS); bad = 0
        for L in heads:
            single = [l for l in L if len(l.split(' ')) == 1 and len(L) > 1]
            if single: bad += 1
            print(('!! ' if single else '   ') + ' / '.join(L))
        print(f'{W}x{H}: {len(heads)} headlines, {bad} with a one-word line')
        await b.close()
asyncio.run(main())
