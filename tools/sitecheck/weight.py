"""What the first screen downloads: every response until the opening is lifted plus 4 s (desktop and phone)."""
import asyncio, sys
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
async def run(p, tag):
    W, H = (390, 844) if tag == 'm' else (1440, 900)
    b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
    ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=tag == 'm', has_touch=tag == 'm')
    pg = await ctx.new_page(); cdp = await ctx.new_cdp_session(pg); await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
    urls, sizes = {}, {}
    cdp.on('Network.responseReceived', lambda e: urls.__setitem__(e['requestId'], e['response']['url']))
    cdp.on('Network.loadingFinished', lambda e: sizes.__setitem__(e['requestId'], e['encodedDataLength']))
    await pg.goto('http://localhost:8780/index.html', wait_until='commit')
    await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
    await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(4000)
    rows = sorted(((sizes.get(k, 0), u) for k, u in urls.items()), reverse=True)
    tiles = sum(s for s, u in rows if 'World_Imagery' in u); own = [(s, u) for s, u in rows if 'World_Imagery' not in u]
    print(f'{tag}: total {sum(s for s, _ in rows) / 1e6:.2f} MB, map tiles {tiles / 1e6:.2f} MB, other {sum(s for s, _ in own) / 1e6:.2f} MB')
    for s, u in own[:16]: print(f'   {s / 1024:7.0f} KB  {u.split("?")[0][-70:]}')
    await b.close()
async def main():
    async with async_playwright() as p:
        for t in sys.argv[1:] or ['d', 'm']: await run(p, t)
asyncio.run(main())
