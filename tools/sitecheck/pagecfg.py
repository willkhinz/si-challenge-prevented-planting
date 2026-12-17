"""Which page of the site a check opens (Dec 4: the site became six pages, then seven with deeper.html).

    PAGE=results.html python3 audit.py d        (default: index.html, the overview)
    python3 each.py audit.py d                 (the same check on every page, see each.py)

Only the overview plays the opening (U-N-S-O-W-N); a check lifts it there as a reader would and simply waits for the
page anywhere else.
"""
import os

PAGES = ["index.html", "deeper.html", "story.html", "model.html", "results.html", "counties.html", "simulate.html", "beyond.html", "specs.html"]
PAGE = os.environ.get("PAGE", "index.html")
BASE = os.environ.get("SITE_BASE", "http://localhost:8780/")
URL = BASE + PAGE
OPENS = PAGE.split("#")[0] in ("index.html", "")
LIFT_ASK = "document.querySelector('.splash.ask')"
LIFTED = "!document.querySelector('.splash')"


async def arrive(pg, settle=800, ask_timeout=9000):
    """Open PAGE; on the overview wait for the opening to ask, scroll it away, wait until it is gone."""
    await pg.goto(URL, wait_until="commit" if OPENS else "load")
    if OPENS:
        await pg.wait_for_function(LIFT_ASK, timeout=ask_timeout)
        await pg.keyboard.press("ArrowDown")
        await pg.wait_for_function(LIFTED, timeout=6000)
    await pg.wait_for_timeout(settle)


def arrive_sync(pg, settle=800, ask_timeout=9000):
    pg.goto(URL, wait_until="commit" if OPENS else "load")
    if OPENS:
        pg.wait_for_function(LIFT_ASK, timeout=ask_timeout)
        pg.keyboard.press("ArrowDown")
        pg.wait_for_function(LIFTED, timeout=6000)
    pg.wait_for_timeout(settle)
