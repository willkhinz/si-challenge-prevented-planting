"""The page on a slow connection (Chrome's network throttling, fresh cache): when does the opening let the reader in,
what does the opening map look like 2, 6, 12 and 20 s after the lift, are there timeouts or errors, and how many bytes
came down; with `waterfall`, every download over 20 kB with its start and end. Usage: python3 slownet.py d|m [fast3g|slow4g] [waterfall]"""
import asyncio, sys, json, time, os
BASE = os.environ.get('SITE_BASE', 'http://localhost:8780/')   # SITE_BASE=http://localhost:8791/ with gzserve.py for real-host compression
from playwright.async_api import async_playwright
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
NET = sys.argv[2] if len(sys.argv) > 2 else 'slow4g'
W, H = (1440, 900) if TAG == 'd' else (390, 844)
PROFILES = {'slow4g': (150, 1.6e6, 750e3), 'fast3g': (563, 1.44e6, 675e3)}   # latency ms, down / up bits per second
async def main():
    lat, down, up = PROFILES[NET]
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm')
        pg = await ctx.new_page(); errs = []; warns = []; total = [0]
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('console', lambda m: (errs if m.type == 'error' else warns if m.type == 'warning' else []).append(m.text[:200]))
        cdp = await ctx.new_cdp_session(pg)
        await cdp.send('Network.enable')
        await cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': lat, 'downloadThroughput': down / 8, 'uploadThroughput': up / 8})
        reqs = {}
        cdp.on('Network.requestWillBeSent', lambda e: reqs.setdefault(e['requestId'], {'url': e['request']['url'], 't0': e['timestamp']}))
        def fin(e):
            total[0] += e.get('encodedDataLength', 0); r = reqs.get(e['requestId'])
            if r: r['t1'] = e['timestamp']; r['kb'] = e.get('encodedDataLength', 0) / 1e3
        cdp.on('Network.loadingFinished', fin)
        def failed(e):
            r = reqs.get(e['requestId'])
            if r: r['t1'] = e['timestamp']; r['kb'] = 21; r['fail'] = e.get('errorText', '') + (' (cancelled)' if e.get('canceled') else '')
        cdp.on('Network.loadingFailed', failed)
        await pg.add_init_script("const __i=setInterval(()=>{ const d=document.documentElement; if(d && d.classList.contains('has3d')){ window.__has3dAt=+(performance.now()/1000).toFixed(1); clearInterval(__i); } }, 100)")
        t0 = time.time(); await pg.goto(BASE + 'index.html', wait_until='commit')
        await pg.wait_for_function("document.documentElement && document.body && (document.querySelector('.splash.ask') || !document.documentElement.classList.contains('intro'))", timeout=60000)
        ask = round(time.time() - t0, 1); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=20000); lifted = round(time.time() - t0, 1)
        rows = []
        for t in (2, 6, 12, 20):
            await pg.wait_for_timeout(int((t - (rows[-1][0] if rows else 0)) * 1000))
            st = await pg.evaluate("""(()=>({cls:document.documentElement.className, canvas:!!document.querySelector('#h3dm canvas'),
              still:(()=>{const s=document.querySelector('.h3d .h3d-still, .h3d img'); return s?getComputedStyle(s).display+'/'+getComputedStyle(s).opacity:null})()}))()""")
            await pg.screenshot(path=f'shots/slow_{TAG}_{NET}_{t}.png')
            rows.append((t, st))
        if 'waterfall' in sys.argv:
            base = min(r['t0'] for r in reqs.values())
            for r in sorted(reqs.values(), key=lambda r: r['t0']):
                if r.get('kb', 0) > 20: print(f"{r['t0']-base:6.1f}s -> {r.get('t1', 0)-base:6.1f}s {('FAILED ' + r['fail']) if 'fail' in r else str(round(r['kb'])) + ' kB':>10}  {r['url'].split('?')[0][-70:]}")
            print('has3d at', await pg.evaluate("window.__has3dAt"), 's after navigation start')
        print(json.dumps({'net': NET, 'size': TAG, 'opening asks at s': ask, 'lifted at s': lifted, 'after lift': rows, 'MB': round(total[0] / 1e6, 2), 'errors': errs[:6], 'warnings': warns[:6]}, indent=1))
        await b.close()
asyncio.run(main())
