"""Hover and keyboard-focus states: for every kind of link and button, its look at rest, on hover and with keyboard
focus, grouped so inconsistent ones stand out. Usage: states.py"""
import asyncio, collections, json
from playwright.async_api import async_playwright
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
LOOK = """el => { const s = getComputedStyle(el); return [s.color, s.textDecorationLine, s.backgroundColor, s.outlineStyle === 'none' ? 'none' : s.outlineStyle + ' ' + s.outlineColor + ' ' + s.outlineWidth, s.opacity, s.boxShadow === 'none' ? '' : 'shadow'].join(' | '); }"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome'); ctx = await b.new_context(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce'); pg = await ctx.new_page()
        await pg.goto('http://localhost:8780/index.html', wait_until='load'); await pg.wait_for_timeout(2500)
        n = await pg.evaluate("""(() => { const els = [...document.querySelectorAll('main a[href], footer a[href], main button, nav.chap a, .lnav a')].filter(e => e.offsetParent && e.getBoundingClientRect().width > 0);
          els.forEach((e, i) => e.dataset.st = i); return els.length; })()""")
        groups = collections.defaultdict(list)
        for i in range(n):
            loc = pg.locator(f'[data-st="{i}"]')
            kind = await loc.evaluate("e => e.tagName.toLowerCase() + (e.className ? '.' + [...e.classList].filter(c => !['on','sel','in'].includes(c)).join('.') : '') + (e.closest('sup') ? ' (footnote)' : e.closest('footer') ? ' (footer)' : e.closest('.copy,p,li') ? ' (in text)' : '')")
            try:
                await loc.scroll_into_view_if_needed(timeout=2000); await pg.mouse.move(0, 0); await pg.wait_for_timeout(60); rest = await loc.evaluate(LOOK)
                await loc.hover(timeout=2000, force=True); await pg.wait_for_timeout(260); hov = await loc.evaluate(LOOK)
                await pg.mouse.move(0, 0); await loc.evaluate('e => e.blur()'); await pg.keyboard.press('Shift'); await loc.focus(); await pg.evaluate("document.activeElement.matches(':focus-visible')") or await pg.keyboard.press('Tab')
                await pg.wait_for_timeout(120); foc = await loc.evaluate(LOOK) + (' [focus-visible]' if await loc.evaluate("e => e.matches(':focus-visible')") else ' [no focus-visible]')
                await loc.evaluate('e => e.blur()')
            except Exception as ex: rest = hov = foc = 'ERR ' + str(ex)[:60]
            groups[kind].append((rest == hov, rest == foc.split(' [')[0], (await loc.text_content() or '').strip()[:24]))
        for k, v in sorted(groups.items()):
            nh = sum(1 for h, f, t in v if h); nf = sum(1 for h, f, t in v if f)
            print(f'{k:<34} {len(v):>3}  no hover change: {nh:<3} no focus change: {nf:<3}', [t for h, f, t in v if h or f][:4])
        await b.close()
asyncio.run(main())
