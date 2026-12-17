"""Does the chapter rail (shown above 1180 px) ever sit on top of text, a control or a chart? Walks the page a screen at a
time at the given widths (default 1200 and 1280) and lists every line of text (its glyph boxes) or control under the rail.
Things that run edge to edge on purpose are left out: the marquee, the crossing ribbons and the drifting words while they fly in."""
import asyncio, sys
from playwright.async_api import async_playwright
BASE = 'http://localhost:8780/index.html'
JS = """(()=>{const c=document.querySelector('.chap'); if(!c||getComputedStyle(c).display==='none') return null; const R=c.getBoundingClientRect(), hit=[];
  const over = r => r.width && r.height && r.right>R.left && r.left<R.right && r.bottom>R.top && r.top<R.bottom;
  const shown = e => { for (let n=e; n && n!==document.body; n=n.parentElement) { const s=getComputedStyle(n); if (s.visibility==='hidden'||+s.opacity===0||s.display==='none') return false; } return true; };
  // text: the lines' own boxes (a centred headline's box is full width, its letters are not)
  const tw=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), rg=document.createRange();
  for (let t; (t=tw.nextNode());) { if (!t.textContent.trim()) continue; const e=t.parentElement; if (!e || c.contains(e) || e.closest('.splash,.mq,.ribbons,.kin,script,style,.vh')) continue;
    rg.selectNodeContents(t); if ([...rg.getClientRects()].some(over) && shown(e)) hit.push('text in '+(e.tagName+'.'+e.className).slice(0,30)+' "'+t.textContent.trim().slice(0,28)+'"'); }
  // controls
  for (const e of document.querySelectorAll('a[href],button,select,input,summary,[tabindex="0"]')) { if (c.contains(e) || e.closest('.splash')) continue;
    if (over(e.getBoundingClientRect()) && shown(e)) hit.push('control '+(e.tagName+'.'+e.className).slice(0,40)); }
  return {y:Math.round(scrollY), hit:[...new Set(hit)].slice(0,6)}})()"""
async def main():
    widths = [int(w) for w in sys.argv[1:]] or [1200, 1280]
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        for W in widths:
            pg = await b.new_page(viewport={'width': W, 'height': 800})
            await pg.goto(BASE)
            await pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); await pg.keyboard.press('ArrowDown')
            await pg.wait_for_function("!document.querySelector('.splash')", timeout=6000); await pg.wait_for_timeout(2500)
            H = await pg.evaluate("document.documentElement.scrollHeight - innerHeight"); y = 0; bad = []
            while True:
                await pg.evaluate(f"PPLenis.scrollTo({y},{{immediate:true,force:true}})"); await pg.wait_for_timeout(300)
                r = await pg.evaluate(JS)
                if r and r['hit']: bad.append(r)
                if y >= H: break
                y = min(H, y + 400)
            print(W, len(bad), 'screens with something under the rail'); [print(' ', x) for x in bad[:25]]
            await pg.close()
        await b.close()
asyncio.run(main())
