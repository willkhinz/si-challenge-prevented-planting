"""The page on a network that blocks outside servers (jsDelivr: three.js and Lenis; Google Fonts: Inter; optionally the
Esri map tiles): the opening must still lift, the still pictures replace the 3D, every part of the story must appear,
and nothing may be left half-built. Usage: offline.py [d|m] [tiles]"""
import asyncio, json, sys, re
from playwright.async_api import async_playwright
from pagecfg import URL
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'; TILES = 'tiles' in sys.argv[2:]
W, H = (390, 844) if TAG == 'm' else (1440, 900)
CHECK = re.search(r'CHECK = r"""(.*?)"""', open('audit.py').read(), re.S).group(1)
BLOCK = re.compile(r'cdn\.jsdelivr\.net|fonts\.(googleapis|gstatic)\.com' + (r'|arcgisonline\.com' if TILES else ''))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm'); pg = await ctx.new_page()
        errs, blocked = [], []
        async def route(r):
            if BLOCK.search(r.request.url): blocked.append(r.request.url.split('/')[2]); await r.abort('blockedbyclient')
            else: await r.continue_()
        await pg.route('**/*', route)
        pg.on('pageerror', lambda e: errs.append('uncaught: ' + str(e)[:140]))
        pg.on('console', lambda m: m.type == 'error' and 'ERR_BLOCKED' not in m.text and 'Failed to load resource' not in m.text and errs.append('console: ' + m.text[:140]))
        await pg.goto(URL, wait_until='commit')
        t = {}
        try: await pg.wait_for_function("document.querySelector('.splash.ask') || !document.documentElement.classList.contains('intro')", timeout=12000); t['opening'] = 'waiting for scroll' if await pg.evaluate("!!document.querySelector('.splash.ask')") else 'skipped (no motion layer)'
        except Exception: t['opening'] = 'STUCK'
        await pg.keyboard.press('ArrowDown'); await pg.wait_for_timeout(2500)
        t['splash gone'] = await pg.evaluate("!document.querySelector('.splash') || getComputedStyle(document.querySelector('.splash')).display === 'none'")
        t['classes'] = await pg.evaluate('document.documentElement.className')
        t['scroll engine'] = 'lenis' if await pg.evaluate('!!window.PPLenis') else 'native'
        total = await pg.evaluate('document.documentElement.scrollHeight'); y, n, issues = 0, 0, []
        while y < total:
            await pg.evaluate(f'window.PPLenis ? PPLenis.scrollTo({y}, {{immediate: true, force: true}}) : scrollTo(0, {y})'); await pg.wait_for_timeout(900)
            r = await pg.evaluate(CHECK)
            if r['hidden'] or r['wide'] or r['broken'] or r['docW'] > W: issues.append({'y': y, **{k: v for k, v in r.items() if v and k != 'docW'}})
            if n % 6 == 0: await pg.screenshot(path=f'shots/off_{TAG}_{n:02d}.png')
            n += 1; y += int(H * .85); total = await pg.evaluate('document.documentElement.scrollHeight')
        t['font'] = await pg.evaluate("getComputedStyle(document.body).fontFamily.slice(0, 60) + ' | Inter loaded: ' + document.fonts.check('16px Inter')")
        print(json.dumps({'size': TAG, 'blocked': sorted(set(blocked)), **t, 'screens': n, 'issues': issues[:6], 'errors': errs[:8]}, indent=1))
        await b.close()
asyncio.run(main())
