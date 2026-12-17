"""Screenshots of the places with toggles, labels and maps, at a Chromebook-size screen (1366x768, default) or any WxH:
the opening map, the 3D county map, the 2D compare map, the Compare pickers, the studio. Usage: python3 pills.py [WxH] [tag]"""
import asyncio, sys
from playwright.async_api import async_playwright
W, H = map(int, (sys.argv[1] if len(sys.argv) > 1 else '1366x768').split('x')); TAG = sys.argv[2] if len(sys.argv) > 2 else 'now'
SPOTS = [('hero', "0"), ('hero-open', "document.getElementById('h3d').offsetHeight*.14"), ('counties', "document.getElementById('c3d').getBoundingClientRect().top+scrollY-innerHeight*.28"),
         ('map2d', "document.getElementById('map').getBoundingClientRect().top+scrollY+innerHeight*.35"), ('compare', "document.getElementById('compare').getBoundingClientRect().top+scrollY+innerHeight*.2"),
         ('studio', "document.getElementById('how').getBoundingClientRect().top+scrollY")]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        pg = await b.new_page(viewport={'width': W, 'height': H}, is_mobile=W < 900, has_touch=W < 900, device_scale_factor=1 if W > 900 else 2)
        await pg.goto('http://localhost:8780/index.html')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=15000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2500)
        for name, y in SPOTS:
            await pg.evaluate(f"PPLenis.scrollTo({y},{{immediate:true,force:true}})"); await pg.wait_for_timeout(2500)
            await pg.screenshot(path=f'shots/pills_{TAG}_{W}_{name}.png')
        await b.close()
asyncio.run(main())
