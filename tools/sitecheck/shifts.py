"""Layout shifts (content jumping) during load and a full read-through, with the elements that moved.
Cumulative Layout Shift under 0.1 is "good" by Google's measure. Usage: shifts.py [d|m]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, H = (390, 844) if TAG == 'm' else (1440, 900)
INIT = r"""window.__ls = []; try { new PerformanceObserver(l => l.getEntries().forEach(e => { if (e.hadRecentInput) return;
  __ls.push({t: Math.round(e.startTime), v: +e.value.toFixed(4), y: Math.round(scrollY), src: (e.sources || []).map(s => { const n = s.node; const d = n && n.nodeType === 1 ? n : n && n.parentElement;
    return d ? (d.tagName + '.' + (d.className.baseVal ?? d.className).toString().slice(0, 30) + (d.id ? '#' + d.id : '') + ' ' + Math.round(s.previousRect.y) + '->' + Math.round(s.currentRect.y)) : '?'; }).slice(0, 3)}); })).observe({type: 'layout-shift', buffered: true}); } catch (e) {}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm')
        await ctx.add_init_script(INIT); pg = await ctx.new_page()
        if PAGE.startswith('index'):
            await pg.goto(URL, wait_until='commit')
            await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=15000); load = await pg.evaluate('__ls.slice()')
            await pg.keyboard.press('ArrowDown'); await pg.wait_for_function("!document.querySelector('.splash')", timeout=8000); await pg.wait_for_timeout(1000)
        else:
            await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(2500); load = await pg.evaluate('__ls.slice()')
        total = await pg.evaluate('document.documentElement.scrollHeight - innerHeight')
        await pg.evaluate(f"PPLenis.scrollTo({total}, {{duration: {total / 900}, easing: t => t, force: true}})"); await pg.wait_for_timeout(int(total / 900 * 1000) + 1500)
        allv = await pg.evaluate('__ls'); await b.close()
    later = allv[len(load):]
    print(json.dumps({'size': TAG, 'while loading (behind the opening)': {'sum': round(sum(e['v'] for e in load), 4), 'n': len(load)},
                      'reading': {'sum': round(sum(e['v'] for e in later), 4), 'n': len(later), 'biggest': sorted(later, key=lambda e: -e['v'])[:8]}}, indent=1))
asyncio.run(main())
