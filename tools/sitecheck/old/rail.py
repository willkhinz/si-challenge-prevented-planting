"""The chapter rail names the right chapter and matches what is behind it (light or dark), after instant jumps down
and back up the story, not only during steady scrolling. Usage: rail.py"""
import asyncio, json, random
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
CHECK = r"""(() => { const m = innerHeight / 2, chs = [...document.querySelectorAll('[data-ch]')]; let want = 0; chs.forEach((s, k) => { if (s.getBoundingClientRect().top <= m) want = k; });
  const rail = document.querySelector('.chap'), links = [...rail.querySelectorAll('a')], got = links.findIndex(a => a.classList.contains('on')), r = rail.getBoundingClientRect();
  // what is behind the rail: the first element under its middle (not the rail) with a solid background, or a canvas/image
  const under = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2).filter(e => !rail.contains(e));
  let dark = null; for (const e of under) { if (/^(CANVAS|IMG|VIDEO)$/.test(e.tagName)) { dark = true; break; } for (const pe of [getComputedStyle(e, '::before'), getComputedStyle(e)]) { const c = pe.backgroundColor.match(/[\d.]+/g); if (c && (c.length < 4 || +c[3] > .8) && (pe === getComputedStyle(e) || pe.content !== 'none')) { dark = (+c[0] + +c[1] + +c[2]) / 3 < 100; break; } } if (dark !== null) break; }
  return {y: Math.round(scrollY), want: chs[want].dataset.ch, got: links[got] ? links[got].getAttribute('aria-label') : null, ondark: rail.classList.contains('ondark'), behindDark: dark}; })()"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); pg = await b.new_page(viewport={'width': 1440, 'height': 900})
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2500)
        total = await pg.evaluate('document.documentElement.scrollHeight - innerHeight'); random.seed(4)
        ys = [int(total * f) for f in (.08, .22, .35, .5, .62, .75, .9, .97)]; ys += ys[::-1] + random.sample(range(0, total, 300), 10)
        bad = []
        for y in ys:
            await pg.evaluate(f"PPLenis.scrollTo({y}, {{immediate: true, force: true}})"); await pg.wait_for_timeout(500)
            r = await pg.evaluate(CHECK)
            if r['want'] != r['got'] or (r['behindDark'] is not None and r['behindDark'] != r['ondark']): bad.append(r)
        print(json.dumps({'jumps': len(ys), 'wrong': bad}, indent=1)); await b.close()
asyncio.run(main())
