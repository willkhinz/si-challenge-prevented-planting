"""Moving between the pages keeps the reader's place (Dec 4, when the site became six pages):
  - chapter page -> a nav link -> Back: same scroll position (the page restores it itself after load)
  - chapter page reloaded: same scroll position (kept per page for the tab's session; Chrome drops history state on reload)
  - overview -> its full-screen Dive deeper button -> Back: the opening plays again, then lands where the reader was
    (the overview has no nav bar since Dec 4)
  - overview reloaded: starts at the top (Will's ask)
Clicks go to the link's position with the mouse: Playwright's own click first "scrolls the element into view", which on a
sticky bar moves the page and would fake a lost place.

usage: python3 pageback.py
"""
from playwright.sync_api import sync_playwright

U = 'http://localhost:8780/'
bad = 0


def lift(pg):
    pg.wait_for_function("document.querySelector('.splash.ask')", timeout=9000); pg.keyboard.press('ArrowDown')
    pg.wait_for_function("!document.querySelector('.splash')", timeout=6000)


def report(ok, what):
    global bad
    bad += not ok
    print('ok ' if ok else 'BAD', what)


with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome')
    for vw, vh in ((1440, 900), (390, 844)):
        pg = b.new_page(viewport={'width': vw, 'height': vh}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:120]))
        at = lambda sel: (lambda bb: pg.mouse.click(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2))(pg.locator(sel).bounding_box())
        y = lambda: pg.evaluate('Math.round(scrollY)')
        go = lambda v: (pg.evaluate(f"PPLenis.scrollTo({v}, {{immediate: true, force: true}})"), pg.wait_for_timeout(1000))
        pg.goto(U + 'story.html', wait_until='load'); pg.wait_for_timeout(1500); go(3000)
        if vw < 700:
            at('.lnav .menu'); pg.wait_for_timeout(300)
        at('.lnav a[data-p=results]'); pg.wait_for_load_state('load'); pg.wait_for_timeout(1200)
        pg.go_back(); pg.wait_for_timeout(2500)
        report(pg.url.endswith('story.html') and abs(y() - 3000) <= 2, f'{vw} story 3000 -> Results -> Back: {pg.url.split("/")[-1]} at {y()}')
        pg.goto(U + 'results.html', wait_until='load'); pg.wait_for_timeout(1200); go(5000)
        pg.reload(wait_until='load'); pg.wait_for_timeout(1800)
        report(abs(y() - 5000) <= 2, f'{vw} results 5000 -> reload: {y()}')
        pg.goto(U + 'index.html', wait_until='commit'); lift(pg); pg.wait_for_timeout(800)
        pg.evaluate("PPLenis.scrollTo(document.getElementById('dive').getBoundingClientRect().top + scrollY, {immediate: true, force: true})"); pg.wait_for_timeout(1500)
        y0 = y(); at('#dive a'); pg.wait_for_load_state('load'); pg.wait_for_timeout(1200)
        went = pg.url.endswith('deeper.html')
        pg.go_back(); pg.wait_for_timeout(1200)
        played = pg.evaluate("!!document.querySelector('.splash')")
        if played:
            lift(pg)
        pg.wait_for_timeout(1500)
        report(went and played and abs(y() - y0) <= 2 and pg.evaluate("!document.querySelector('.lnav')"),
               f'{vw} overview {y0} -> Dive deeper (went: {went}) -> Back: opening played {played}, at {y()}, no nav bar')
        go(4000); pg.reload(wait_until='commit'); lift(pg); pg.wait_for_timeout(1500)
        report(y() == 0, f'{vw} overview 4000 -> reload: {y()} (top)')
        report(not errs, f'{vw} no script errors {errs[:2]}')
        pg.close()
    b.close()
print('ok' if not bad else f'{bad} problems')
