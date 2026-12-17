"""One-word last lines on every slide of site/deck.html (orphans.py's check, slide by slide). Usage: deck_orphans.py"""
import asyncio, re
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
JS = re.search(r'JS = r"""(.*?)"""', open('orphans.py').read(), re.S).group(1)
JS = JS.replace("document.querySelectorAll('main p, main li, main h1, main h2, main h3, main figcaption, main dd, main .stats span, main td, footer p, footer li')", "document.querySelectorAll('.slide.on :is(p,li,h1,h2,h3,figcaption,dd,td,span.l,div.e)')").replace("el.closest('[aria-hidden=true],.vh,.splash,.ribbons,.bigmq,.kin')", "el.closest('[aria-hidden=true],.vh,.strip')")
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); pg = await b.new_page(viewport={'width': 1600, 'height': 900})
        await pg.goto('http://localhost:8780/deck.html', wait_until='load'); await pg.evaluate('document.fonts.ready'); await pg.wait_for_timeout(1200)
        n = await pg.evaluate("document.querySelectorAll('.slide').length"); total = 0
        for i in range(n):
            for x in await pg.evaluate(JS): print(f'slide {i + 1}:', x); total += 1
            await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(250)
        print(n, 'slides,', total, 'orphans'); await b.close()
asyncio.run(main())
