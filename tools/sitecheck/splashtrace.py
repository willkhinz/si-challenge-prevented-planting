"""Compositor view of the opening while the page loads: frames Chrome itself reports as dropped (not just late on
the main thread), per opening phase. Usage: splashtrace.py [d|m] [cpu] [dpr]"""
import asyncio, json, sys, collections
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
TAG = sys.argv[1] if len(sys.argv) > 1 else 'm'; CPU = float(sys.argv[2]) if len(sys.argv) > 2 else 4; DPR = float(sys.argv[3]) if len(sys.argv) > 3 else 3
W, H = (390, 844) if TAG == 'm' else (1440, 900)
CATS = 'blink.user_timing,disabled-by-default-devtools.timeline.frame,cc,benchmark,viz,gpu,devtools.timeline'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=DPR)
        await ctx.add_init_script("""(function tick(t) { const s = document.querySelector('.splash'), c = s ? s.className : 'none'; if (c !== window.__c) { window.__c = c; performance.mark('ph:' + c); } requestAnimationFrame(tick); })();""")
        pg = await ctx.new_page(); cdp = await ctx.new_cdp_session(pg); await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
        if CPU > 1: await cdp.send('Emulation.setCPUThrottlingRate', {'rate': CPU})
        ev, done = [], asyncio.Event(); cdp.on('Tracing.dataCollected', lambda e: ev.extend(e['value'])); cdp.on('Tracing.tracingComplete', lambda e: done.set())
        await cdp.send('Tracing.start', {'categories': CATS, 'transferMode': 'ReportEvents'})
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=30000); await pg.wait_for_timeout(600)
        await cdp.send('Tracing.end'); await done.wait(); await b.close()
    marks = sorted((e['ts'], e['name'][3:]) for e in ev if e.get('name', '').startswith('ph:'))
    def phase(ts):
        n = 'before'
        for t, c in marks:
            if ts >= t: n = c
        return n
    rows = collections.OrderedDict((c, collections.Counter()) for _, c in marks)
    for e in ev:
        if e.get('name') != 'PipelineReporter' or e.get('ph') not in ('b', 'X'): continue
        a = (e.get('args') or {}).get('frame_reporter') or {}
        if a.get('frame_type') == 'FORKED' or not a.get('state'): continue
        if marks and e['ts'] >= marks[0][0]: rows.setdefault(phase(e['ts']), collections.Counter())[a['state'].replace('STATE_', '')] += 1
    print(json.dumps({'size': TAG, 'cpu': CPU, 'phases': {k: dict(v) for k, v in rows.items()}}, indent=1))
asyncio.run(main())
