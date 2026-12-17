"""Why a frame drops: trace a steady phone scroll and list the longest browser tasks (layout, paint, raster, GPU, script)
in the 60 ms before each dropped frame. Usage: dropwhy.py [d|m] [px_per_s] [dpr] [from_y] [to_y]"""
import asyncio, json, sys, collections
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
TAG = sys.argv[1] if len(sys.argv) > 1 else 'm'; SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 800; DPR = float(sys.argv[3]) if len(sys.argv) > 3 else 3
Y0 = float(sys.argv[4]) if len(sys.argv) > 4 else 0; Y1 = float(sys.argv[5]) if len(sys.argv) > 5 else 0
W, H = (390, 844) if TAG == 'm' else (1440, 900)
CATS = 'devtools.timeline,disabled-by-default-devtools.timeline,blink,cc,gpu,viz,benchmark,disabled-by-default-devtools.timeline.frame,blink.user_timing,toplevel'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=DPR)
        pg = await ctx.new_page(); cdp = await ctx.new_cdp_session(pg)
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(1500)
        total = await pg.evaluate('document.documentElement.scrollHeight - innerHeight'); y1 = Y1 or total
        # travel to the start at the same speed so everything above has revealed as in a real read
        await pg.evaluate(f"PPLenis.scrollTo({Y0}, {{duration: {max(.1, Y0 / SPEED)}, easing: t => t, force: true}})"); await pg.wait_for_timeout(int(Y0 / SPEED * 1000) + 600)
        ev, done = [], asyncio.Event()
        cdp.on('Tracing.dataCollected', lambda e: ev.extend(e['value'])); cdp.on('Tracing.tracingComplete', lambda e: done.set())
        await cdp.send('Tracing.start', {'categories': CATS, 'transferMode': 'ReportEvents'}); await pg.wait_for_timeout(300)
        dur = (y1 - Y0) / SPEED
        await pg.evaluate(f"performance.mark('s0'); PPLenis.scrollTo({y1}, {{duration: {dur}, easing: t => t, force: true}}); setTimeout(() => performance.mark('s1'), {int(dur * 1000)})")
        await pg.wait_for_timeout(int(dur * 1000) + 600); await cdp.send('Tracing.end'); await done.wait(); await b.close()
    mk = {e['name']: e['ts'] for e in ev if e.get('name') in ('s0', 's1')}; t0, t1 = mk['s0'], mk['s1']
    drops = [e['ts'] for e in ev if e.get('name') == 'PipelineReporter' and e.get('ph') in ('b', 'X') and ((e.get('args') or {}).get('frame_reporter') or {}).get('state') == 'STATE_DROPPED' and ((e.get('args') or {}).get('frame_reporter') or {}).get('frame_type') != 'FORKED' and t0 <= e['ts'] <= t1]
    print('dropped frames:', len(drops))
    for ts in drops:
        y = Y0 + (ts - t0) / (t1 - t0) * (y1 - Y0); win = [e for e in ev if e.get('ph') == 'X' and ts - 60000 <= e['ts'] <= ts + 5000 and e.get('dur', 0) > 1500]
        agg = collections.Counter()
        for e in win: agg[e['name']] += e['dur']
        print(f'\n at y={y:.0f}:', ', '.join(f'{k} {v / 1000:.1f}ms' for k, v in agg.most_common(10)))
        for e in sorted(win, key=lambda e: -e['dur'])[:6]:
            a = e.get('args') or {}; d = a.get('data') or a.get('beginData') or {}
            print(f'   {e["dur"] / 1000:6.1f} ms  {e["name"]}  tid={e.get("tid")}  {str({k: d[k] for k in list(d)[:4]})[:150]}')
asyncio.run(main())
