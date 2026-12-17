"""Step 51: the link-preview card (site/assets/share.jpg, 1200x630) that chat apps and social sites show when the page
is shared, and the home-screen icon iPhones and iPads use (site/assets/icon-180.png: the Unsown mark on white). Lays the Cycles render of NISAR from step 50 (models/renders/space.png) next to the opening headline, in the
site's own font, and photographs it with a headless Chrome. Run with a Python that has Playwright (the system python3
here): python3 scripts/51_share_card.py
"""
import asyncio
import base64
import pathlib

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAT = base64.b64encode((ROOT / "models/renders/space.png").read_bytes()).decode()
MARK = ('<svg viewBox="0 0 24 24" width="34" height="34"><g fill="#f5f5f7">' +
        "".join(f'<rect x="{x}" y="{y}" width="6" height="6" rx="1.6"/>' for x, y in
                [(1, 1), (9, 1), (17, 1), (1, 9), (17, 9), (1, 17), (9, 17), (17, 17)]) +
        '</g><rect x="9.7" y="9.7" width="4.6" height="4.6" rx="1.2" fill="none" stroke="#2997ff" stroke-width="1.3"/></svg>')
HTML = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,500;14..32,600;14..32,700&display=block" rel="stylesheet">
<style>
html,body{{margin:0;width:1200px;height:630px;background:#000;overflow:hidden;font-family:Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased}}
.sat{{position:absolute;right:-318px;top:-12px;height:654px}}
.glow{{position:absolute;right:-10px;top:40px;width:560px;height:560px;border-radius:50%;background:radial-gradient(closest-side,rgba(41,151,255,.13),transparent)}}
.txt{{position:absolute;left:84px;top:0;bottom:0;width:630px;display:flex;flex-direction:column;justify-content:center;color:#f5f5f7}}
.brand{{display:flex;align-items:center;gap:14px;font-size:30px;font-weight:600;letter-spacing:-.01em;margin-bottom:56px}}
h1{{font-size:64px;line-height:1.04;font-weight:600;letter-spacing:-.035em;margin:0 0 26px}}
p{{font-size:24px;line-height:1.36;max-width:580px;text-wrap:balance;color:#a1a1a6;margin:0;font-weight:500;letter-spacing:-.01em}}
p b{{color:#f5f5f7;font-weight:600;white-space:nowrap}}
</style></head><body>
<div class="glow"></div><img class="sat" src="data:image/png;base64,{SAT}">
<div class="txt"><div class="brand">{MARK}Unsown</div>
<h1>Seeing the fields that<br>never got planted.</h1>
<p>Radar from the new NISAR satellite shows how much of each county's farmland went unplanted <b>by early July</b>, five weeks before the official count.</p></div>
</body></html>"""


def icon(size=180, k=4):
    """The Unsown mark (3x3 fields, the middle one empty with a blue outline), drawn 4x larger and scaled down for smooth edges."""
    from PIL import Image, ImageDraw
    S = size * k; im = Image.new("RGB", (S, S), "white"); d = ImageDraw.Draw(im)
    u = S * .62 / 24; o = (S - 24 * u) / 2                 # the 24-unit mark fills 62% of the icon, centred
    box = lambda x, y, w: [o + x * u, o + y * u, o + (x + w) * u, o + (y + w) * u]
    for x, y in [(1, 1), (9, 1), (17, 1), (1, 9), (17, 9), (1, 17), (9, 17), (17, 17)]:
        d.rounded_rectangle(box(x, y, 6), radius=1.6 * u, fill="#1d1d1f")
    d.rounded_rectangle(box(9.7, 9.7, 4.6), radius=1.2 * u, outline="#0071e3", width=round(1.3 * u))
    out = ROOT / "site/assets/icon-180.png"; im.resize((size, size), Image.LANCZOS).save(out, optimize=True)
    print("wrote", out.relative_to(ROOT), out.stat().st_size // 1024, "KB")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        await pg.set_content(HTML, wait_until="networkidle")
        await pg.evaluate("document.fonts.ready")
        out = ROOT / "site/assets/share.jpg"
        await pg.screenshot(path=str(out), type="jpeg", quality=88)
        await b.close()
    print("wrote", out.relative_to(ROOT), out.stat().st_size // 1024, "KB")

icon()
asyncio.run(main())
