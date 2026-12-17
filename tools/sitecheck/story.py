"""Check the overview (index.html): opening on every load and reload, landing at the top, old page addresses landing on
their chapter page (how.html -> story.html#how, compare.html -> results.html#compare, just below the top nav), and a walk
through the whole overview in viewport-sized steps (screens saved to shots/st_<tag>_NN.png)."""
import asyncio
import sys
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/

U = 'http://localhost:8780/'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, Hh = (390, 844) if TAG == 'm' else (1440, 900)
STATE = "({intro:document.documentElement.classList.contains('intro'), sp:!!document.querySelector('.splash'), y:Math.round(scrollY), url:location.pathname+location.hash})"


async def lift(pg, mobile):
    await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000)
    if mobile:
        await pg.evaluate("""async ()=>{const mk=y=>new Touch({identifier:1,target:document.body,clientX:195,clientY:y});
          document.body.dispatchEvent(new TouchEvent('touchstart',{touches:[mk(600)],targetTouches:[mk(600)],changedTouches:[mk(600)],bubbles:true,cancelable:true}));
          for(let k=1;k<=8;k++){{const t=mk(600-220*k/8); document.body.dispatchEvent(new TouchEvent('touchmove',{touches:[t],targetTouches:[t],changedTouches:[t],bubbles:true,cancelable:true}));} await new Promise(r=>setTimeout(r,20));}
          document.body.dispatchEvent(new TouchEvent('touchend',{touches:[],targetTouches:[],changedTouches:[mk(380)],bubbles:true,cancelable:true}));}""")
    else:
        await pg.mouse.move(W / 2, Hh / 2)
        for _ in range(5):
            await pg.mouse.wheel(0, 60); await pg.wait_for_timeout(30)
    await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)
    await pg.wait_for_timeout(400)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        mobile = TAG == 'm'
        ctx = await b.new_context(viewport={'width': W, 'height': Hh}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append('console: ' + m.text))
        await pg.goto(U + 'index.html', wait_until='commit')
        await lift(pg, mobile); print('first load, after lift', await pg.evaluate(STATE))
        if '--walk' in sys.argv:
            total = await pg.evaluate('document.documentElement.scrollHeight'); print('page height', total)
            y, n = 0, 0
            while y < total:
                await pg.evaluate(f'window.PPLenis ? PPLenis.scrollTo({y}, {{immediate:true, force:true}}) : scrollTo(0,{y})')
                await pg.wait_for_timeout(1100)
                await pg.screenshot(path=f'shots/st_{TAG}_{n:02d}.png'); n += 1
                y += int(Hh * .9); total = await pg.evaluate('document.documentElement.scrollHeight')
            print('screens', n)
        # reload partway down: the opening must play again and the story must start at the top
        await pg.evaluate('window.PPLenis ? PPLenis.scrollTo(6000, {immediate:true, force:true}) : scrollTo(0,6000)'); await pg.wait_for_timeout(300)
        print('scrolled to', await pg.evaluate('Math.round(scrollY)'))
        await pg.reload(wait_until='commit'); await pg.wait_for_timeout(1200)
        print('reload, under splash', await pg.evaluate(STATE))
        await lift(pg, mobile); print('reload, after lift', await pg.evaluate(STATE))
        # an old page address lands on its chapter page, just below the top nav (no opening there)
        for old, page, ch in (('how.html', 'story.html', 'how'), ('compare.html', 'results.html', 'compare'), ('index.html#model', 'model.html', 'model')):
            await pg.goto(U + old, wait_until='commit'); await pg.wait_for_url(f'**/{page}#{ch}', timeout=5000)
            await pg.wait_for_load_state('load'); await pg.wait_for_timeout(1500)
            r = await pg.evaluate(f"({{...{STATE}, top: Math.round(document.getElementById('{ch}').getBoundingClientRect().top), nav: Math.round(document.querySelector('.lnav').getBoundingClientRect().bottom)}})")
            print(old, '->', r)
        print('errors', errs[:8]); await b.close()

asyncio.run(main())
