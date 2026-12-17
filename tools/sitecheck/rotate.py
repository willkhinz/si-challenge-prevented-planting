"""Turning a phone mid-page: at each stop, 390x844 -> 844x390 -> 390x844. After every turn: is the text that was in the
reading line (30% down) still on screen and back on that line after turning back (the visitor keeps their place), is anything wider than the screen, any errors?
Usage: python3 rotate.py [WxH WxH]  (default 390x844 844x390, a phone; desktop sizes test a window being resized)"""
import sys
import asyncio, json
from playwright.async_api import async_playwright
from pagecfg import URL as BASE, OPENS   # PAGE=results.html python3 rotate.py: one stop per section of that page
STOPS = ['h3d:.5', 'h3d:3', 'ribbons:.2', 'inshort:.3', 'dive:.5', 'end']   # the overview's; other pages: one per section
PICK = """(()=>{const y=innerHeight*.3; let best=null, bh=1e9;   // the smallest piece of the story on the reading line, 30% down
  for (const fx of [.5,.3,.7,.15,.85]) for (const e of document.elementsFromPoint(innerWidth*fx, y)) { if (!e.closest('main section')) continue;
    const h=e.getBoundingClientRect().height; if (h>0 && h<=innerHeight && h<bh) { best=e; bh=h; } break; }
  if (!best) return null; const k='rot'+Math.random().toString(36).slice(2,7); best.dataset.rot=k; return {k, t:(best.textContent||best.tagName).trim().slice(0,40)}})()"""
STATE = """(k=>{const e=k&&document.querySelector('[data-rot="'+k+'"]'); const r=e&&e.getBoundingClientRect();
  return {y:Math.round(scrollY), docW:document.documentElement.scrollWidth, W:innerWidth, H:innerHeight,
    kept: e && r.height ? (r.bottom>0 && r.top<innerHeight) : null, at: r ? Math.round(r.top) : null}})"""   # kept null: hidden in this layout (phone-only figures)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        A, B = [dict(zip(('width', 'height'), map(int, a.split('x')))) for a in (sys.argv[1:3] if len(sys.argv) > 2 else ('390x844', '844x390'))]
        phone = A['width'] < 900
        ctx = await b.new_context(viewport=A, is_mobile=phone, has_touch=phone, device_scale_factor=2 if phone else 1)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console: ' + m.text[:160]))
        await pg.goto(BASE)
        if OPENS:
            await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
            await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)
        await pg.wait_for_timeout(2000)
        stops = STOPS if OPENS else [f'@{i}:.3' for i in range(await pg.evaluate("document.querySelectorAll('main > section').length"))] + ['end']
        bad = []
        for stop in stops:
            await pg.set_viewport_size(A); await pg.wait_for_timeout(800)
            await pg.keyboard.press('Shift')   # the reader does something (the page keeps a turned phone's place until they do)
            if stop == 'end': await pg.evaluate("PPLenis.scrollTo(document.documentElement.scrollHeight,{immediate:true,force:true})")
            else:
                sid, f = stop.split(':')
                await pg.evaluate(f"(()=>{{const s='{sid}'[0]==='@'?document.querySelectorAll('main > section')[+'{sid}'.slice(1)]:(document.getElementById('{sid}')||document.querySelector('.{sid}')); PPLenis.scrollTo(s.getBoundingClientRect().top+scrollY+{f}*innerHeight,{{immediate:true,force:true}})}})()")
            await pg.wait_for_timeout(1500)
            pick = await pg.evaluate(PICK); k = pick and pick['k']
            row = {'stop': stop, 'text': pick and pick['t'], 'before': await pg.evaluate(STATE, k)}
            for name, vp in (('land', B), ('back', A)):
                await pg.set_viewport_size(vp); await pg.wait_for_timeout(1500)
                row[name] = await pg.evaluate(STATE, k)
            print(json.dumps(row))
            if any(row[n]['docW'] > row[n]['W'] or row[n]['kept'] is False for n in ('land', 'back')) or abs(row['back']['y'] - row['before']['y']) > 4: bad.append(stop)
        print('lost place or too wide at:', bad, '| errors:', errs[:5])
        await b.close()
asyncio.run(main())
