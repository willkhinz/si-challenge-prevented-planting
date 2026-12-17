"""The opening flight's colour legend must never sit on top of its caption: checks the overlap at many window sizes,
on the step where both are shown. Usage: legend.py"""
import asyncio
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(834, 1112), (844, 390), (852, 393), (874, 402), (900, 600), (932, 430), (1024, 768), (1180, 820), (1280, 720), (1366, 768), (1440, 900)]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal']); bad = 0
        for W, H in SIZES:
            m = W < 900 or H < 500
            ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=m, has_touch=m); pg = await ctx.new_page()
            await pg.goto('http://localhost:8780/index.html', wait_until='commit')
            await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
            await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(1200)
            worst = 0
            for f in [i / 40 for i in range(41)]:
                await pg.evaluate(f"(() => {{ const s = document.querySelector('.h3d'); PPLenis.scrollTo(s.offsetTop + (s.offsetHeight - innerHeight) * {f}, {{immediate: true, force: true}}); }})()"); await pg.wait_for_timeout(120)
                o = await pg.evaluate("""(() => { const L = document.querySelector('.h3d-legend'); if (!L || +getComputedStyle(L).opacity < .5) return 0; const l = L.getBoundingClientRect();
                  return Math.max(0, ...[...document.querySelectorAll('.h3d-cap')].filter(c => +getComputedStyle(c).opacity > .5).flatMap(c => [...c.children]).map(e => { const r = e.getBoundingClientRect();
                  return Math.max(0, Math.min(r.right, l.right) - Math.max(r.left, l.left)) * Math.max(0, Math.min(r.bottom, l.bottom) - Math.max(r.top, l.top)); })); })()""")
                worst = max(worst, o)
            bad += worst > 0; print(f'{W}x{H}: overlap {round(worst)} px²'); await ctx.close()
        print('sizes with overlap:', bad); await b.close()
asyncio.run(main())
