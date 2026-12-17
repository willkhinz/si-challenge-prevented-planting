"""Compositor-level smoothness: trace a steady scroll and count the frames Chrome itself reports as dropped
(PipelineReporter STATE_DROPPED / partial), per chapter. Usage: droptrace.py [d|m] [px_per_s] [dpr] [label]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/

TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 800
DPR = float(sys.argv[3]) if len(sys.argv) > 3 else 2
LABEL = sys.argv[4] if len(sys.argv) > 4 else 'run'
W, H = (390, 844) if TAG == 'm' else (1440, 900)
CATS = 'blink.user_timing,disabled-by-default-devtools.timeline.frame,cc,benchmark,devtools.timeline,viz,gpu,disabled-by-default-cc.debug.scheduler.frames'


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=DPR)
        pg = await ctx.new_page(); cdp = await ctx.new_cdp_session(pg)
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(1500)
        ch = await pg.evaluate("[...document.querySelectorAll('[data-ch]')].map(s => [s.dataset.ch, s.getBoundingClientRect().top + scrollY])")
        total = await pg.evaluate('document.documentElement.scrollHeight - innerHeight'); dur = total / SPEED
        events, done = [], asyncio.Event()
        cdp.on('Tracing.dataCollected', lambda e: events.extend(e['value']))
        cdp.on('Tracing.tracingComplete', lambda e: done.set())
        await cdp.send('Tracing.start', {'categories': CATS, 'transferMode': 'ReportEvents'})
        await pg.wait_for_timeout(300)
        await pg.evaluate(f"performance.mark('scroll-start'); PPLenis.scrollTo({total}, {{duration: {dur}, easing: t => t, force: true}}); setTimeout(() => performance.mark('scroll-end'), {int(dur * 1000)})")
        await pg.wait_for_timeout(int(dur * 1000) + 800)
        await cdp.send('Tracing.end'); await done.wait(); await b.close()
    marks = {e['name']: e['ts'] for e in events if e.get('name') in ('scroll-start', 'scroll-end')}
    t0, t1 = marks['scroll-start'], marks['scroll-end']
    def chapter(ts):
        y = (ts - t0) / (t1 - t0) * total; name = ch[0][0]
        for n, top in ch:
            if y + H * .5 >= top: name = n
        return name
    rows, states = {}, {}
    for e in events:
        if e.get('name') != 'PipelineReporter' or e.get('ph') not in ('b', 'X'): continue
        a = (e.get('args') or {}).get('frame_reporter') or {}
        if a.get('frame_type') == 'FORKED': continue          # a forked copy of a frame already counted
        st = a.get('state'); ts = e['ts']
        if not st or ts < t0 or ts > t1: continue
        states[st] = states.get(st, 0) + 1
        r = rows.setdefault(chapter(ts), {'frames': 0, 'dropped': 0, 'partial': 0})
        if st == 'STATE_DROPPED': print('dropped at y =', round((ts - t0) / (t1 - t0) * total), 'of', round(total))
        r['frames'] += 1; r['dropped'] += st == 'STATE_DROPPED'; r['partial'] += st == 'STATE_PRESENTED_PARTIAL' and a.get('affects_smoothness', False)
    out = {'label': LABEL, 'size': TAG, 'dpr': DPR, 'states': states,
           'chapters': {c: {**r, 'drop%': round(100 * (r['dropped'] + r['partial']) / max(1, r['frames']), 1)} for c, r in rows.items()}}
    print(json.dumps(out, indent=1)); json.dump(out, open(f'trace_{LABEL}_{TAG}.json', 'w'), indent=1)

asyncio.run(main())
