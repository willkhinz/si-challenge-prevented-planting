"""Walk the video slide deck with the arrow key, screenshot every slide, report errors and broken images."""
import asyncio, json
from playwright.async_api import async_playwright
from PIL import Image
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); pg = await b.new_page(viewport={'width': 1600, 'height': 900}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text[:150]))
        pg.on('requestfailed', lambda r: errs.append('failed ' + r.url[-70:]))
        await pg.goto('http://localhost:8780/deck.html', wait_until='load'); await pg.wait_for_timeout(1500)
        n = await pg.evaluate("document.querySelectorAll('.slide').length"); shots = []
        for i in range(n):
            f = f'shots/deck_{i:02d}.png'; await pg.screenshot(path=f); shots.append(f)
            await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(450)
        broken = await pg.evaluate("[...document.images].filter(i => i.complete && !i.naturalWidth).map(i => i.src)")
        over = await pg.evaluate("""[...document.querySelectorAll('.slide')].map((s, i) => { s.style.display = 'flex'; const r = s.scrollHeight > s.clientHeight + 2 || s.scrollWidth > s.clientWidth + 2; s.style.display = ''; return r ? i + 1 : 0; }).filter(Boolean)""")
        print(json.dumps({'slides': n, 'errors': errs, 'broken': broken, 'overflowing_slides': over}))
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass
    ims = [Image.open(f).resize((400, 225)) for f in shots]; cols = 4; rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGB', (cols * 406, rows * 231), (90, 90, 90))
    for i, im in enumerate(ims): sh.paste(im, ((i % cols) * 406, (i // cols) * 231))
    sh.save('deck_sheet.png')
asyncio.run(main())
