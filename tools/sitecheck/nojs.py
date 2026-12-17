"""The page with JavaScript off (school filters, reader tools): every piece of the story must still be readable.
Flags text inside the main story that is invisible or zero-size, and checks the opening splash is not left covering the page."""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, H = (390, 844) if TAG == 'm' else (1440, 900)
JS = r"""() => {
  const vis = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .05) return false; } return true; };
  const hidden = [];
  document.querySelectorAll('main h1,main h2,main h3,main p,main li,main img,main figure,main dd,footer p').forEach(el => {
    if (el.closest('[aria-hidden=true],.splash,.h3d,.c3d-sec,.sat3d,noscript,.tabpanel[hidden],.vh,#mdl-walk,#mdl-asks')) return;   // the model chapter's drawn parts: a still figure stands in
    const r = el.getBoundingClientRect(); if (!vis(el) || r.width < 2 || r.height < 2) hidden.push((el.tagName + '.' + el.className).slice(0, 30) + ': ' + (el.textContent || el.alt || '').trim().slice(0, 50));
  });
  const sp = document.querySelector('.splash'), spr = sp && sp.getBoundingClientRect();
  return {cls: document.documentElement.className, splashCovers: !!(sp && vis(sp) && spr.height > 100), height: document.documentElement.scrollHeight, hidden: hidden.slice(0, 20), nHidden: hidden.length};
}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); ctx = await b.new_context(viewport={'width': W, 'height': H}, java_script_enabled=False)
        pg = await ctx.new_page(); await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(1500)
        print(json.dumps(await pg.evaluate(JS), indent=1)); await pg.screenshot(path=f'shots/nojs_{TAG}.png')
        await b.close()
asyncio.run(main())
