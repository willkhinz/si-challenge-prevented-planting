"""Every interactive control, driven the way a phone user (tap, drag) and a keyboard user (Tab, arrows, Enter) would,
checking that each one changes what it says it changes and that nothing throws. Usage: controls.py [d|m]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
TAG = sys.argv[1] if len(sys.argv) > 1 else 'm'
W, H = (390, 844) if TAG == 'm' else (1440, 900)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'])
        ctx = await b.new_context(viewport={'width': W, 'height': H}, is_mobile=TAG == 'm', has_touch=TAG == 'm', device_scale_factor=2)
        pg = await ctx.new_page(); errs, res = [], {}
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text[:150]))
        # the maps, the county list, number tables and the Compare tool are on results.html; the flood-year tabs on beyond.html
        await pg.goto(URL.replace(PAGE, 'results.html'), wait_until='load'); await pg.wait_for_timeout(1500)
        # top nav: phones open the page list from the chevron, Escape closes it; laptops show the links
        if TAG == 'm':
            await pg.tap('.lnav .menu'); await pg.wait_for_timeout(250)
            res['nav menu'] = [await pg.get_attribute('.lnav .menu', 'aria-expanded'), await pg.is_visible('.lnav nav a[data-p=model]')]
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250); res['nav menu closes'] = await pg.get_attribute('.lnav .menu', 'aria-expanded') == 'false'
        else:
            res['nav links'] = await pg.is_visible('.lnav nav a[data-p=model]') and await pg.get_attribute('.lnav a[data-p=results]', 'aria-current') == 'page'
        go = lambda sel: pg.evaluate(f"PPLenis.scrollTo(document.querySelector('{sel}').getBoundingClientRect().top + scrollY - innerHeight * .3, {{immediate: true, force: true}})")
        tap = (lambda sel: pg.tap(sel)) if TAG == 'm' else (lambda sel: pg.click(sel))
        attr = lambda sel, a: pg.get_attribute(sel, a)
        # 3D county prisms: height and year switches
        await go('#c3-e'); await pg.wait_for_timeout(1500)
        await tap('#c3-e'); res['c3 estimate'] = [await attr('#c3-e', 'aria-pressed'), await attr('#c3-f', 'aria-pressed')] == ['true', 'false']
        await tap('#c3-19'); res['c3 2019'] = await attr('#c3-19', 'aria-pressed') == 'true'
        await tap('#c3-26'); await tap('#c3-f'); res['c3 back'] = [await attr('#c3-26', 'aria-pressed'), await attr('#c3-f', 'aria-pressed')] == ['true', 'true']
        # 2D county map: year, comparison knob (drag + arrows), frames switch, county row, sort, state filter
        await go('#m19'); await pg.wait_for_timeout(800)
        await tap('#m19'); res['map 2019'] = await attr('#m19', 'aria-pressed') == 'true'; await tap('#m26')
        k = await pg.locator('#knob').bounding_box(); v0 = await attr('#knob', 'aria-valuenow')
        cx, cy = k['x'] + k['width'] / 2, k['y'] + k['height'] / 2
        if TAG == 'm':
            cdp = await ctx.new_cdp_session(pg)
            for typ, x in (('touchStart', cx), ('touchMove', cx - 60), ('touchMove', cx - 120), ('touchEnd', cx - 120)):
                await cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': [] if typ == 'touchEnd' else [{'x': x, 'y': cy}]}); await pg.wait_for_timeout(60)
        else:
            await pg.mouse.move(cx, cy); await pg.mouse.down(); await pg.mouse.move(cx - 120, cy, steps=6); await pg.mouse.up()
        v1 = await attr('#knob', 'aria-valuenow'); res['knob drag'] = f'{v0} -> {v1}'
        await pg.focus('#knob'); await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowRight'); v2 = await attr('#knob', 'aria-valuenow'); res['knob arrows'] = f'{v1} -> {v2}'
        await pg.evaluate("document.getElementById('frames').scrollIntoView({block: 'center'})"); await pg.wait_for_timeout(300)
        await tap('label.switch'); res['frames switch'] = await pg.is_checked('#frames')
        await pg.evaluate("document.querySelector('details.clist').open = true"); await pg.wait_for_timeout(300)
        first = lambda: pg.evaluate("document.querySelector('#tb tr[data-i]')?.textContent.trim().slice(0, 24)")
        f0 = await first(); await pg.select_option('#sort', 'name'); f1 = await first(); res['sort by name'] = f'{f0} -> {f1}'; await pg.select_option('#sort', 'fsa')
        await pg.select_option('#stf', 'MN'); res['state filter MN'] = await pg.evaluate("(() => { const v = [...document.querySelectorAll('#tb tr[data-i]')].filter(r => r.offsetParent); return v.length + ' rows, all MN: ' + v.every(r => /MN/.test(r.cells[0].textContent + (r.cells[1] ? r.cells[1].textContent : ''))); })()")
        await pg.select_option('#stf', index=0)
        await pg.evaluate("document.querySelector('#tb tr[data-i]').scrollIntoView({block: 'center'})"); await pg.wait_for_timeout(300)
        await tap('#tb tr[data-i]'); res['county row tap'] = await pg.evaluate("document.querySelector('#tb tr[data-i]').getAttribute('aria-selected') || document.querySelector('#tb tr.on, #tb tr.sel, #tb tr[aria-current]') ? 'marked' : 'no mark'")
        # numbers tables
        for sel in [f'details.nums >> nth={i}' for i in range(min(3, await pg.locator('details.nums').count()))]:
            loc = pg.locator(sel); await loc.scroll_into_view_if_needed(); s = loc.locator('summary'); bb = await s.bounding_box()
            await (s.tap() if TAG == 'm' else s.click()); res['open ' + sel[-5:]] = [await loc.evaluate('d => d.open'), round(bb['height'])]
        # compare pickers
        await go('#s0'); f0 = await pg.evaluate("document.querySelector('#compare .cmp-in, #compare table, #compare')?.textContent.length")
        await pg.select_option('#s0', index=3); await pg.wait_for_timeout(300)
        res['compare picker'] = await pg.evaluate("document.querySelector('#s0').selectedIndex") == 3 and await pg.evaluate("document.querySelector('#compare').textContent.length") != f0
        # flood-year tabs: tap and arrow keys
        await pg.goto(URL.replace(PAGE, 'beyond.html'), wait_until='load'); await pg.wait_for_timeout(1500)
        await go('#rt1'); await tap('#rt1'); res['tab tap'] = [await attr('#rt1', 'aria-selected'), await pg.evaluate("[document.getElementById('rg0').hidden, document.getElementById('rg1').hidden]")]
        await pg.focus('#rt1'); await pg.keyboard.press('ArrowRight'); res['tab arrow'] = [await attr('#rt2', 'aria-selected'), await pg.evaluate("document.activeElement.id")]
        await pg.screenshot(path=f'shots/controls_{TAG}.png')
        print(json.dumps({'size': TAG, 'results': res, 'errors': errs[:8]}, indent=1))
        await b.close()
asyncio.run(main())
