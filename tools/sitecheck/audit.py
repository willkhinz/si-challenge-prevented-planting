"""Glitch hunt: walk the story a screen at a time like a reader, let motion settle, screenshot, and flag
- text/media inside the viewport that is still invisible (a reveal that never fired),
- anything wider than the viewport (sideways scroll), broken images, console errors."""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/

TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
BASE = os.environ.get('SITE_BASE', 'http://localhost:8780/')   # e.g. SITE_BASE=http://localhost:8790/site/ for the upload folder
W, H = (390, 844) if TAG == 'm' else (1440, 900) if TAG == 'd' else tuple(map(int, TAG.split('x')))
CHECK = r"""() => {
  const out = {hidden: [], wide: [], broken: []}, vw = innerWidth, vh = innerHeight;
  const vis = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .05) return false; } return true; };
  document.querySelectorAll('main h1,main h2,main h3,main p,main li,main img,main canvas,main figure,main dd,main .stats b,main .chip,main .btn,main .chev,footer p').forEach(el => {
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return;
    if (r.top > vh * .15 && r.bottom < vh * .85 && !vis(el) && !el.closest('.h3d-cap,.scopy,.splash,.sat-still,[aria-hidden=true],.tabpanel[hidden]')) out.hidden.push((el.tagName + '.' + el.className).slice(0, 40) + ': ' + (el.textContent || el.alt || '').trim().slice(0, 50));
    if (r.right > vw + 2 && !el.closest('.ribbons,.bigmq,.mq,.rail,.cmp-in,.tbl-wrap,.steps,[style*=overflow]')) out.wide.push((el.tagName + '.' + el.className).slice(0, 40) + ' right=' + Math.round(r.right));
  });
  document.querySelectorAll('img').forEach(i => { if (i.complete && i.naturalWidth === 0 && i.getBoundingClientRect().top < vh * 2) out.broken.push(i.getAttribute('src')); });
  out.docW = document.documentElement.scrollWidth;
  return out;
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm' or W < 900 or H < 500, has_touch=TAG == 'm' or W < 900 or H < 500)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console: ' + m.text[:160]))
        # a download the page itself cancelled (MapLibre drops tiles that scrolled out of view) is not a failure
        pg.on('requestfailed', lambda r: r.failure != 'net::ERR_ABORTED' and errs.append(f'failed ({r.failure}): ' + r.url[-80:]))
        pg.on('response', lambda r: r.status >= 400 and errs.append(f'HTTP {r.status}: ' + r.url[-80:]))
        await arrive(pg, settle=0)
        y, n, issues = 0, 0, []
        total = await pg.evaluate('document.documentElement.scrollHeight')
        while y < total:
            await pg.evaluate(f'PPLenis.scrollTo({y}, {{duration: .6, force: true}})')
            await pg.wait_for_timeout(2000)
            r = await pg.evaluate(CHECK)
            if r['hidden'] or r['wide'] or r['broken'] or r['docW'] > W:
                issues.append({'n': n, 'y': y, **{k: v for k, v in r.items() if v and k != 'docW'}, 'docW': r['docW']})
            await pg.screenshot(path=f'shots/au_{TAG}_{n:02d}.png'); n += 1
            y += int(H * .85); total = await pg.evaluate('document.documentElement.scrollHeight')
        print(json.dumps({'screens': n, 'height': total, 'issues': issues, 'errors': errs[:12]}, indent=1), flush=True)
        # close the page first, then give Chrome 10 s to quit: after a long session it sometimes never returns from closing
        # (seen Dec 4 on deeper.html; closing the tab itself is instant, so readers are not affected)
        await pg.close()
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass

asyncio.run(main())
