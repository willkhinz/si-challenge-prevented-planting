"""keyboard walk: Tab through the page; every stop should be on screen and show a focus ring"""
import asyncio, json
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
INFO = r"""() => { const e = document.activeElement; if (!e || e === document.body) return null;
  const r = e.getBoundingClientRect(), s = getComputedStyle(e), sp = e.querySelector && e.querySelector('span') ? getComputedStyle(e.querySelector('span')) : null;
  const ring = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || (s.boxShadow && s.boxShadow !== 'none') || (sp && sp.outlineStyle !== 'none' && parseFloat(sp.outlineWidth) > 0) || (e.nextElementSibling && getComputedStyle(e.nextElementSibling).outlineStyle !== 'none');
  return {el: (e.tagName + (e.id ? '#' + e.id : '') + ' ' + (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g, ' ')).slice(0, 60),
          onscreen: r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth, ring, w: Math.round(r.width), h: Math.round(r.height)}; }"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        pg = await (await b.new_context(viewport={'width': 1440, 'height': 900})).new_page()
        await pg.goto(URL, wait_until='commit' if PAGE.startswith('index') else 'load')
        if PAGE.startswith('index'): await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000)
        await pg.keyboard.press('Tab')       # Tab also lifts the opening
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(500)
        seen, bad = [], []
        for k in range(140):
            await pg.keyboard.press('Tab'); await pg.wait_for_timeout(450)
            i = await pg.evaluate(INFO)
            if not i: continue
            seen.append(i['el'])
            if not i['onscreen'] or not i['ring'] or i['w'] < 8 or i['h'] < 8: bad.append({'k': k, **i})
            if k in (0, 1, 2, 30, 60): await pg.screenshot(path=f'shots/tab_{k}.png')
        print('stops', len(seen), 'unique', len(set(seen)))
        print('first stops:', seen[:12])
        print('problems:', json.dumps(bad[:25], indent=0))
        await b.close()
asyncio.run(main())
