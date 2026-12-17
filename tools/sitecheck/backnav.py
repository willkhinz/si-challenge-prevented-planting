"""Leaving the page by a link and coming back with Back: the page should come back where the visitor left it, with the
opening played again if it was a fresh load (then landing where they were), smooth scrolling working, the maps drawing and no errors (whether the browser restores it from its
back/forward cache or loads it again). Usage: python3 backnav.py d|m"""
import asyncio, sys, json
from playwright.async_api import async_playwright
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, H = (1440, 900) if TAG == 'd' else (390, 844)
STATE = """(()=>{const nav=performance.getEntriesByType('navigation')[0]; const c=document.querySelector('#h3dm canvas, #c3d canvas');
  return {y:Math.round(scrollY), type:nav&&nav.type, persisted:window.__persisted||false, html:document.documentElement.className,
    splash:!!document.querySelector('.splash'), lenisStopped:!!(window.PPLenis&&PPLenis.isStopped)}})()"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm')
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console: ' + m.text[:160]))
        await pg.add_init_script("addEventListener('pageshow', e => { window.__persisted = e.persisted; })")
        await pg.goto('http://localhost:8780/index.html')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2000)
        out = {}
        for name, frac in (('in the opening map', .05), ('at Results', None)):
            if frac is None: await pg.evaluate("PPLenis.scrollTo(document.getElementById('results').getBoundingClientRect().top+scrollY,{immediate:true,force:true})")
            else: await pg.evaluate(f"PPLenis.scrollTo(document.documentElement.scrollHeight*{frac},{{immediate:true,force:true}})")
            await pg.wait_for_timeout(1500); before = await pg.evaluate(STATE)
            await pg.goto('http://localhost:8780/deck.html'); await pg.wait_for_timeout(800)
            await pg.go_back(); await pg.wait_for_timeout(500)
            if await pg.evaluate("!!document.querySelector('.splash')"):   # loaded again: the opening plays, lift it as a reader would
                await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
                await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)
            await pg.wait_for_timeout(1500); after = await pg.evaluate(STATE)
            # does smooth scrolling still answer the wheel?
            y0 = await pg.evaluate('scrollY'); await pg.mouse.move(W / 2, H / 2); await pg.mouse.wheel(0, 600); await pg.wait_for_timeout(1500)
            moved = await pg.evaluate('scrollY') - y0
            await pg.screenshot(path=f'shots/back_{TAG}_{len(out)}.png')
            out[name] = {'before': before, 'after': after, 'wheel moved': moved}
        print(json.dumps(out, indent=1)); print('errors', errs[:5])
        await b.close()
asyncio.run(main())
