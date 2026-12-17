"""Drop the first request for the first 6 satellite tiles (a flaky connection) and check the map asks for them again."""
import asyncio, json
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        pg = await b.new_page(viewport={'width': 1440, 'height': 900}); seen, dropped, logs, times = {}, [], [], {}
        t0 = __import__('time').time()
        pg.on('console', lambda m: m.type in ('error', 'warning') and logs.append(m.type + ': ' + m.text[:120]))
        pg.on('pageerror', lambda e: logs.append('UNCAUGHT: ' + str(e)[:120]))
        async def route(r):
            u = r.request.url; seen[u] = seen.get(u, 0) + 1; times.setdefault(u, []).append(round(__import__('time').time() - t0, 2))
            if len(dropped) < 6 and seen[u] == 1: dropped.append(u); await r.abort('connectionreset')
            else: await r.continue_()
        await pg.route('**/World_Imagery/**', route)
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_timeout(12000)
        print(json.dumps({'dropped': len(dropped), 'retried': sum(seen[u] > 1 for u in dropped),
                          'requests_per_dropped_tile': [seen[u] for u in dropped], 'tiles_total': len(seen), 'times': [times[u] for u in dropped], 'multi_non_dropped': sum(1 for u, n in seen.items() if n > 1 and u not in dropped), 'console': logs[:8]}, indent=1))
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass
asyncio.run(main())
