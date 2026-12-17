"""Both MapLibre maps draw their data: the opening flight on the overview (county outlines, fields) and the county prisms
on results.html."""
import asyncio, json
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        pg = await b.new_page(viewport={'width': 1440, 'height': 900}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text[:150]))
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2500)
        await pg.evaluate("PPLenis.scrollTo(document.querySelector('.h3d').offsetTop + innerHeight * 2.2, {immediate: true, force: true})"); await pg.wait_for_timeout(2500)
        await pg.screenshot(path='maps_hero.png')
        await pg.goto('http://localhost:8780/results.html', wait_until='load'); await pg.wait_for_timeout(1500)
        await pg.evaluate("PPLenis.scrollTo(document.querySelector('.c3d-sec').offsetTop + 200, {immediate: true, force: true})"); await pg.wait_for_timeout(5000)
        await pg.screenshot(path='maps_c3d.png')
        cls = await pg.evaluate("document.documentElement.className")
        print(json.dumps({'classes': cls, 'errors': errs}))
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass
asyncio.run(main())
