"""Typography: every visible text block of two or more lines whose last line is a single word (an orphan), at the
given size. Usage: orphans.py [d|m|WxH] [motion]  (motion: headlines split into word masks, as most visitors see them)"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'; MOTION = 'motion' in sys.argv[2:]
W, H = (390, 844) if TAG == 'm' else (1440, 900) if TAG == 'd' else tuple(map(int, TAG.split('x')))
JS = r"""() => {
  const out = [];
  const vis = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return false; } return true; };
  document.querySelectorAll('main p, main li, main h1, main h2, main h3, main figcaption, main dd, main .stats span, main td, footer p, footer li').forEach(el => {
    if (!vis(el) || el.closest('[aria-hidden=true],.vh,.splash,.ribbons,.bigmq,.kin') || el.querySelector('p,li,div')) return;
    const words = []; const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n; (n = tw.nextNode());) { if (n.parentElement.closest('.vh,[aria-hidden=true]')) continue; const re = /\S+/g; let m; while ((m = re.exec(n.data))) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); const b = r.getClientRects(); if (b.length) words.push([m[0], b[b.length - 1].top, b[b.length - 1].height]); } }
    if (words.length < 4) return;
    const lines = []; words.forEach(([w, t, h]) => { const L = lines[lines.length - 1]; if (L && Math.abs(L.t - t) < h * .5) L.w.push(w); else lines.push({t, w: [w]}); });
    if (lines.length < 2) return;
    const last = lines[lines.length - 1].w;
    if (last.length === 1 && last[0].replace(/[^\w]/g, '').length < 12) out.push(`${el.tagName.toLowerCase()}.${(el.className || '').toString().split(' ')[0]} [${lines.length} lines] "...${lines[lines.length - 2].w.slice(-3).join(' ')} / ${last[0]}"`);
  });
  return out;
}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        ctx = await b.new_context(viewport={'width': W, 'height': H}, reduced_motion='no-preference' if MOTION else 'reduce', is_mobile=W < 900, has_touch=W < 900)
        pg = await ctx.new_page(); await pg.goto(URL, wait_until='load'); await pg.evaluate('document.fonts.ready'); await pg.wait_for_timeout(2500)
        r = await pg.evaluate(JS); print(TAG, 'motion' if MOTION else 'still', len(r), 'orphans', '| split headlines:', await pg.evaluate("document.querySelectorAll('.sp').length")); [print('  ', x) for x in r]
        await b.close()
asyncio.run(main())
