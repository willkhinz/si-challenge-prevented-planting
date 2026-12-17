"""Chapter rail colour vs the page behind it, every half screen down the page (desktop only; the rail is hidden <= 1180 px).
The rail should use its dark style (.ondark) wherever the pixels behind it are dark (screenshot with the rail hidden, so
maps and photos count). Prints every mismatch; optional args: start stop step [up] (default: whole page, half a
screen per step; "up" walks back up the same range); 'mixed' means the rail straddles a light and a dark part."""
import io
from PIL import Image
import asyncio, sys
from playwright.async_api import async_playwright
BASE = 'http://localhost:8780/index.html'
JS = """(()=>{const c=document.querySelector('.chap'), rr=c.getBoundingClientRect(); const el=document.elementsFromPoint(rr.left+rr.width/2, innerHeight/2).find(e=>!c.contains(e));
  return {y:Math.round(scrollY), ondark:c.classList.contains('ondark'), box:[rr.left,rr.top,rr.width,rr.height], under:((el&&(el.closest('section,footer,.curtain')||el).className)||'').toString().slice(0,30)}})()"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        pg = await b.new_page(viewport={'width': 1440, 'height': 900})
        await pg.goto(BASE)
        await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
        await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2500)
        H = await pg.evaluate("document.documentElement.scrollHeight - innerHeight"); bad = []; n = 0
        a = [int(x) for x in sys.argv[1:4]] if len(sys.argv) > 3 else [0, H, 450]
        ys = list(range(a[0], min(a[1], H), a[2])) + [min(a[1], H)]
        if 'up' in sys.argv: ys += ys[::-1]
        for y in ys:
            await pg.evaluate(f"PPLenis.scrollTo({y},{{immediate:true,force:true}})"); await pg.wait_for_timeout(350)
            r = await pg.evaluate(JS); n += 1
            await pg.evaluate("document.querySelector('.chap').style.visibility='hidden'")
            x, t, w, h = r.pop('box'); im = Image.open(io.BytesIO(await pg.screenshot(clip={'x': x, 'y': t, 'width': w, 'height': h}))).convert('L')
            await pg.evaluate("document.querySelector('.chap').style.visibility=''")
            px = list(im.getdata()); dk = sum(v < 100 for v in px) / len(px); r['darkpx'] = round(dk, 2)
            want = True if dk > .8 else False if dk < .2 else None
            if want is None: r['mixed'] = True
            if want is not None and r['ondark'] != want: bad.append(r)
            if '-v' in sys.argv: print(' ', r)
        print(n, 'screens', len(bad), 'mismatches'); [print(' ', x) for x in bad]
        await b.close()
asyncio.run(main())
