"""Build paper/review_packet.pdf: what the project PDF will say, for an outside reviewer to check before Will writes it.

Will, Dec 4: "give me the paper so I can have external review done". The paper's text is Will's to write (working
agreement, item 3), so this packet is not the paper: it puts the existing project notes in one document a reviewer
can read: the outline (structure, method, every number), the figures, and the fact sheet (each number with its source,
and the limitations). Nothing new is written here beyond the cover note.

Usage: python3 paper/make_review_packet.py      (system python3: markdown + Playwright)
"""
import datetime
import pathlib
import re

import markdown
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "paper"
def md(p):
    """Markdown to HTML; a table needs a blank line before it, which the notes don't always have."""
    lines, out = (ROOT / p).read_text().splitlines(), []
    for i, l in enumerate(lines):
        if l.startswith("|") and i and lines[i - 1].strip() and not lines[i - 1].startswith("|"):
            out.append("")
        out.append(l)
    return markdown.markdown("\n".join(out), extensions=["tables", "sane_lists"])

FIGS = [  # the outline's figure table: file(s), what it shows
    (["radar_dickey.jpg", "prob_dickey.png"], "Figure 1. What NISAR sees in Dickey County, ND (green = crops on Jul 22, blue = wet ground on May 23), and the model's chance each field was never planted (light to dark blue)."),
    (["site_signatures.png"], "Figure 2. The key idea: fields marked unplanted fall \"behind the neighbors\" (about +4 dB on May 23, −2 to −3 dB all summer)."),
    (["site_model.png"], "Figure 3. How the model works: 107 radar numbers → 400 trees → a chance per field → a county share."),
    (["site_county_check.png"], "Figure 4. 12 counties, each estimated by a model which never saw it, against FSA: r 0.90."),
    (["site_timing.png"], "Figure 5. Timing: ready by Jul 5, five weeks before FSA's first numbers."),
    (["site_97_counties.png"], "Figure 6. Scaling up to 97 counties: camera-made examples fail (r 0.21); learning from county totals works (r 0.77)."),
]
figs = "\n".join(
    '<figure>' + "".join(f'<img src="../site/assets/{f}" style="width:{48 if len(fs) > 1 else 100}%">' for f in fs)
    + f"<figcaption>{cap}</figcaption></figure>" for fs, cap in FIGS)

today = datetime.date.today().strftime("%B %-d, %Y")
html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Unsown: review packet</title>
<style>
@page{{size:Letter;margin:0.75in}}
body{{font:11pt/1.45 -apple-system,"Helvetica Neue",Arial,sans-serif;color:#1d1d1f}}
h1{{font-size:26pt;margin:0 0 6pt}} h2{{font-size:15pt;margin:18pt 0 6pt;break-after:avoid}} h3{{font-size:12pt;break-after:avoid}}
.cover{{break-after:page}} .note{{background:#f5f5f7;border-radius:10px;padding:12pt 14pt;margin:16pt 0}}
.part{{break-before:page}} .part>h1{{font-size:20pt;border-bottom:1px solid #d2d2d7;padding-bottom:6pt}}
table{{border-collapse:collapse;width:100%;font-size:9.5pt;margin:8pt 0}} th,td{{border-bottom:1px solid #d2d2d7;padding:4pt 6pt;text-align:left;vertical-align:top}}
code{{font-size:9pt;background:#f5f5f7;padding:0 3pt;border-radius:3px}} li{{margin:2pt 0}}
figure{{margin:0 0 18pt;break-inside:avoid;text-align:center}} figure img{{max-height:4.2in;object-fit:contain;margin:0 1%}}
figcaption{{font-size:10pt;color:#424245;text-align:left;margin-top:6pt}}
hr{{border:0;border-top:1px solid #d2d2d7;margin:14pt 0}}
</style></head><body>
<section class="cover">
<h1>Unsown: detecting prevented-planting cropland with NISAR L-band radar</h1>
<p>Presidential SI Challenge 2027 · High School Trailblazer Track · review packet, {today}</p>
<div class="note"><b>What this is.</b> The material the project PDF will be written from, for an outside reviewer to
check the science, the method and the numbers before the paper is written. It is <b>not the paper</b>: the student
writes the submitted PDF in his own words, as the competition requires.
<br><br><b>Inside.</b> (1) The paper outline: required sections, the method and every number, in note form.
(2) The six planned figures. (3) The fact sheet: each number with the result table it comes from, and the
limitations.
<br><br><b>What would help most.</b> Anything wrong or overstated; a method choice a judge would question; a missing
comparison or limitation; anything unclear to a reader who knows nothing about radar.
<br><br><b>How it was made.</b> The notes were compiled during the project with an AI assistant (Claude, Anthropic),
which the submission discloses; every number was checked against the project's result tables.</div>
</section>
<section class="part"><h1>1 · Paper outline</h1>{md("docs/PDF_OUTLINE.md")}</section>
<section class="part"><h1>2 · Figures</h1>{figs}</section>
<section class="part"><h1>3 · Fact sheet: every number and its source</h1>{md("docs/FACT_SHEET.md")}</section>
</body></html>"""
# the outline's own first heading repeats the part title; drop it
html = re.sub(r"(<h1>1 · Paper outline</h1>)<h1>[^<]*</h1>", r"\1", html)
html = re.sub(r"(<h1>3 · Fact sheet[^<]*</h1>)<h1>[^<]*</h1>", r"\1", html)
(OUT / "review_packet.html").write_text(html)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page()
    pg.goto((OUT / "review_packet.html").as_uri(), wait_until="load")
    pg.pdf(path=str(OUT / "review_packet.pdf"), format="Letter", print_background=True,
           display_header_footer=True, header_template="<span></span>",
           footer_template='<div style="font-size:8pt;color:#86868b;width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
           margin={"top": "0.75in", "bottom": "0.75in", "left": "0.75in", "right": "0.75in"})
    pg.close(); b.close()
print("wrote", OUT / "review_packet.pdf")
