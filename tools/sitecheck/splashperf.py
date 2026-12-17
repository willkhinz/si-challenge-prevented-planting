"""Smoothness of the opening (U-N-S-O-W-N splash) while the page loads behind it: every frame from the first paint
until the opening has lifted, the long tasks in that time and which scripts caused them.
Usage: splashperf.py [d|m] [cpu_slowdown] [dpr]"""
import asyncio, json, sys, collections
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'; CPU = float(sys.argv[2]) if len(sys.argv) > 2 else 1; DPR = float(sys.argv[3]) if len(sys.argv) > 3 else 2
W, H = (390, 844) if TAG == 'm' else (1440, 900)
INIT = r"""window.__f = []; window.__loaf = []; window.__ph = [];
(function tick(t) { __f.push(t); const s = document.querySelector('.splash'), c = s ? s.className.replace(/\s+/g, '.') : (document.body ? 'gone' : 'none');
  if (__ph.length === 0 || __ph[__ph.length - 1][1] !== c) __ph.push([Math.round(t), c]); requestAnimationFrame(tick); })(performance.now());
try { new PerformanceObserver(l => l.getEntries().forEach(e => __loaf.push({t: Math.round(e.startTime), d: Math.round(e.duration), block: Math.round(e.blockingDuration),
  scripts: (e.scripts || []).filter(s => s.duration > 15).map(s => (s.sourceURL || '').split('/').pop().split('?')[0] + ':' + (s.sourceFunctionName || s.invoker || '').slice(0, 40) + ' ' + Math.round(s.duration) + 'ms')}))).observe({type: 'long-animation-frame', buffered: true}); } catch (e) {}
"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal', '--enable-features=LongAnimationFrameTiming'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=DPR)
        await ctx.add_init_script(INIT); pg = await ctx.new_page()
        cdp = await ctx.new_cdp_session(pg); await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
        if CPU > 1: await cdp.send('Emulation.setCPUThrottlingRate', {'rate': CPU})
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=30000); await pg.wait_for_timeout(1500)
        await pg.keyboard.press('ArrowDown'); await pg.wait_for_function("!document.querySelector('.splash')", timeout=15000); await pg.wait_for_timeout(800)
        f, loaf, ph = await pg.evaluate('__f'), await pg.evaluate('__loaf'), await pg.evaluate('__ph')
        await b.close()
    t_ask = next((t for t, c in ph if 'ask' in c), None); t_gone = next((t for t, c in ph if c == 'gone'), f[-1]); t_lift = next((t for t, c in ph if t_ask and t > t_ask and 'ask' not in c), t_gone)
    def stats(a, z):
        d = [y - x for x, y in zip(f, f[1:]) if a <= x < z]
        return {'frames': len(d), 'slow>25ms': sum(x > 25 for x in d), 'slow>50ms': sum(x > 50 for x in d), 'worst_ms': round(max(d, default=0))}
    first = f[1] if len(f) > 1 else 0
    out = {'size': TAG, 'cpu': CPU, 'dpr': DPR, 'phases_ms': ph[:12],
           'playing (first paint -> waiting for scroll)': stats(first, t_ask or 1e9), 'waiting': stats(t_ask or 0, t_lift), 'lifting': stats(t_lift, t_gone),
           'long frames': [l for l in loaf if l['t'] < t_gone][:14]}
    print(json.dumps(out, indent=1))
asyncio.run(main())
