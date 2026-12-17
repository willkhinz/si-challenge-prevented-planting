"""Smoothness profile: scroll the whole story at a steady reading speed and record every frame.
Per chapter: frames, % of frames over 25 ms (a visible hitch at 60 Hz), the worst frame, and which scripts the
browser's long-animation-frame reports blame. Usage: perf.py [d|m] [px_per_s] [tag]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/

TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 700
LABEL = sys.argv[3] if len(sys.argv) > 3 else 'run'
DPR = float(sys.argv[4]) if len(sys.argv) > 4 else 1
CPU = float(sys.argv[5]) if len(sys.argv) > 5 else 1
W, H = (390, 844) if TAG == 'm' else (1440, 900)

SETUP = r"""() => {
  window.__f = []; window.__loaf = [];
  const tick = t => { __f.push([t, scrollY]); requestAnimationFrame(tick); }; requestAnimationFrame(tick);
  try { new PerformanceObserver(l => l.getEntries().forEach(e => __loaf.push({t: e.startTime, d: e.duration, block: e.blockingDuration,
      render: e.renderStart ? e.startTime + e.duration - e.renderStart : 0, style: e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0,
      scripts: (e.scripts || []).map(s => ({src: (s.sourceURL || '').split('/').pop().split('?')[0] + ':' + (s.sourceFunctionName || s.invoker || ''), d: Math.round(s.duration), fl: Math.round(s.forcedStyleAndLayoutDuration || 0)}))})))
    .observe({type: 'long-animation-frame', buffered: false}); } catch (e) { window.__noloaf = String(e); }
  const ch = [...document.querySelectorAll('[data-ch]')].map(s => [s.dataset.ch, s.getBoundingClientRect().top + scrollY]);
  return {ch, gpu: (() => { const g = document.createElement('canvas').getContext('webgl'); const d = g && g.getExtension('WEBGL_debug_renderer_info'); return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'none'; })()};
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal', '--enable-features=LongAnimationFrameTiming'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=DPR)
        pg = await ctx.new_page()
        if CPU > 1:
            cdp = await ctx.new_cdp_session(pg); await cdp.send('Emulation.setCPUThrottlingRate', {'rate': CPU})
        await pg.goto('http://localhost:8780/index.html', wait_until='commit')
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000)
        await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)
        await pg.wait_for_timeout(1500)
        info = await pg.evaluate(SETUP)
        total = await pg.evaluate('document.documentElement.scrollHeight - innerHeight')
        dur = total / SPEED
        await pg.evaluate(f"PPLenis.scrollTo({total}, {{duration: {dur}, easing: t => t, force: true, lerp: undefined}})")
        await pg.wait_for_timeout(int(dur * 1000) + 1200)
        f = await pg.evaluate('__f'); loaf = await pg.evaluate('__loaf'); noloaf = await pg.evaluate('window.__noloaf || ""')
        await b.close()
    ch = info['ch'] + [['(end)', 1e9]]
    def chapter(y):
        name = 'Orbit to field'
        for n, top in ch:
            if y + H * .5 >= top: name = n
        return name
    rows, cur = {}, None
    for (t0, y0), (t1, y1) in zip(f, f[1:]):
        if y1 < 2 or y0 > total - 2: continue
        c = chapter(y1); r = rows.setdefault(c, {'frames': 0, 'slow': 0, 'worst': 0, 'sum': 0})
        dt = t1 - t0; r['frames'] += 1; r['sum'] += dt; r['slow'] += dt > 25; r['worst'] = max(r['worst'], dt)
    blame = {}
    for e in loaf:
        y = next((yy for tt, yy in f if tt >= e['t']), 0); c = chapter(y)
        for s in e['scripts']:
            k = (c, s['src']); blame[k] = blame.get(k, 0) + s['d']
    out = {'label': LABEL, 'size': TAG, 'dpr': DPR, 'cpu_slowdown': CPU, 'gpu': info['gpu'][:60], 'speed': SPEED, 'loaf_api': not noloaf,
           'all': {'frames': sum(r['frames'] for r in rows.values()), 'slow%': round(100 * sum(r['slow'] for r in rows.values()) / max(1, sum(r['frames'] for r in rows.values())), 1)},
           'chapters': {c: {'fps': round(1000 * r['frames'] / r['sum'], 1), 'slow%': round(100 * r['slow'] / r['frames'], 1), 'worst_ms': round(r['worst'])} for c, r in rows.items()},
           'loaf': {'count': len(loaf), 'style_layout_ms': round(sum(e['style'] for e in loaf)), 'render_ms': round(sum(e['render'] for e in loaf))},
           'blame_top': sorted(([f'{c} | {s}', round(v)] for (c, s), v in blame.items()), key=lambda x: -x[1])[:14]}
    print(json.dumps(out, indent=1))
    json.dump(out, open(f'perf_{LABEL}_{TAG}.json', 'w'), indent=1)

asyncio.run(main())
