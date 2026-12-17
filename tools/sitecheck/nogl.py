"""the page with WebGL unavailable: the 3D hero, studio model and county prisms must step aside for their fallbacks"""
import asyncio, json, re
from playwright.async_api import async_playwright
from pagecfg import arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
CHECK = re.search(r'CHECK = r"""(.*?)"""', open('audit.py').read(), re.S).group(1)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--disable-webgl', '--disable-3d-apis', '--disable-gpu'])
        for W, H, tag in ((1440, 900, 'd'), (390, 844, 'm')):
            pg = await (await b.new_context(viewport={'width': W, 'height': H}, is_mobile=tag == 'm', has_touch=tag == 'm')).new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text[:150]))
            await arrive(pg, settle=1200)
            cls = await pg.evaluate("document.documentElement.className")
            total = await pg.evaluate('document.documentElement.scrollHeight'); y, n, issues = 0, 0, []
            while y < total and n < 30:
                await pg.evaluate(f'PPLenis.scrollTo({y},{{duration:.5,force:true}})'); await pg.wait_for_timeout(1500)
                r = await pg.evaluate(CHECK)
                if r['hidden'] or r['wide'] or r['broken']: issues.append({'n': n, **{k: v for k, v in r.items() if v and k != 'docW'}})
                await pg.screenshot(path=f'shots/nogl_{tag}_{n:02d}.png'); n += 1; y += int(H * .85)
            print(tag, json.dumps({'html': cls, 'height': total, 'issues': issues, 'errors': errs[:6]}))
        await b.close()
asyncio.run(main())
