"""Print / save-as-PDF check: emulate print media and write a Letter PDF, (a) straight after load with the opening
still up and (b) after a reader has scrolled to the end. Usage: printpdf.py"""
import asyncio
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        for tag in ('fresh', 'scrolled'):
            pg = await b.new_page(viewport={'width': 1440, 'height': 900})
            await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(2500)
            if tag == 'scrolled' and PAGE.startswith('index'):
                await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
                await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)
                await pg.evaluate("PPLenis.scrollTo(document.documentElement.scrollHeight, {duration: 4, force: true})"); await pg.wait_for_timeout(5500)
            await pg.emulate_media(media='print'); await pg.wait_for_timeout(600)
            await pg.pdf(path=f'print_{tag}.pdf' if PAGE.startswith('index') else f'print_{PAGE[:-5]}_{tag}.pdf', format='Letter', print_background=True)
            await pg.close()
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass
asyncio.run(main())
