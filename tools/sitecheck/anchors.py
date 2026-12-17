"""In-page links (footnote numbers, chevron links, "See it on the map" buttons ...) on one page: each click glides to its
target and leaves it just below the top nav (top = the nav's height; 0 on the overview, which has no nav at the top),
keeps the address and doesn't let the page grow under the reader. Links to other pages are checked by links.py.

usage: PAGE=results.html python3 anchors.py      or   python3 each.py anchors.py   (every page)
"""
import asyncio
import os

from playwright.async_api import async_playwright
from pagecfg import arrive

os.chdir(os.path.dirname(os.path.abspath(__file__)))


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        pg = await (await b.new_context(viewport={'width': 1440, 'height': 900})).new_page()
        await arrive(pg)
        links = await pg.evaluate("""[...new Set([...document.querySelectorAll('main a[href^="#"], .foot a[href^="#"]')]
            .map(a => a.getAttribute('href')).filter(h => h !== '#main' && h.length > 1))]""")
        bad = 0
        for href in links:
            tid = href[1:]
            sel = f'a[href="{href}"]'
            if not await pg.locator(sel).first.is_visible():
                print('skip  ', href, '(link not visible: in a closed table or a hidden tab)'); continue
            await pg.locator(sel).first.scroll_into_view_if_needed(); await pg.wait_for_timeout(600)
            h0 = await pg.evaluate('document.documentElement.scrollHeight')
            await pg.locator(sel).first.click(force=True); await pg.wait_for_timeout(2600)
            top, nav, h1, hash_ = await pg.evaluate(f"""[Math.round(document.getElementById('{tid}').getBoundingClientRect().top),
                (n => n ? Math.max(0, Math.round(n.getBoundingClientRect().bottom)) : 0)(document.querySelector('.lnav')), document.documentElement.scrollHeight, location.hash]""")
            # a target near the end of the page can't come up to the nav: then it is enough that the page is at its end
            end = await pg.evaluate('Math.ceil(scrollY + innerHeight) >= document.documentElement.scrollHeight - 2')
            ok = (abs(top - nav) <= 2 or (end and top > nav)) and h1 == h0 and hash_ == href
            bad += not ok
            print('ok    ' if ok else 'BAD   ', f'{href:18s} top {top} (nav ends {nav})' + (' at page end' if end else '') + ('' if h1 == h0 else f' page grew {h0} -> {h1}'))
        print('ok' if not bad else f'{bad} links land off target')
        await b.close()
asyncio.run(main())
