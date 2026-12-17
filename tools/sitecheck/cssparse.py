"""Does the browser keep every rule in site/css/site.css? A stray brace or typo makes Chrome drop the next rule without a
word (Dec 4: a leftover `}` from the removed chapter rail silently dropped `.sec{padding}`, so every section lost its
padding). Lists top-level rules in the file whose selector the browser's stylesheet doesn't have.
usage: python3 cssparse.py   (site served on 8780)"""
import asyncio, os, re
from playwright.async_api import async_playwright

os.chdir(os.path.dirname(os.path.abspath(__file__)))
CSS = open('../../site/css/site.css').read()


def text_rules(s):
    """Top-level selectors (and @-rule preludes) as written in the file, comments and strings blanked."""
    keep = lambda m: re.sub(r'[^\n]', ' ', m.group())                       # blank it, but keep the line breaks
    c = re.sub(r'/\*.*?\*/', keep, s, flags=re.S)                             # comments out (selectors read from here)
    s = re.sub(r'"(?:[^"\\]|\\.)*"', keep, c)                               # strings out too (braces counted here)
    out, d, start = [], 0, 0
    for i, ch in enumerate(s):
        if ch == '{':
            if d == 0:
                out.append(' '.join(c[start:i].split()))
            d += 1
        elif ch == '}':
            d -= 1
            if d == 0:
                start = i + 1
            if d < 0:
                out.append(f'STRAY }} at line {s.count(chr(10), 0, i) + 1}')
                d, start = 0, i + 1
    return out


JS = """() => { const sh = [...document.styleSheets].find(s => (s.href || '').includes('site.css'));
  return [...sh.cssRules].map(r => r.selectorText || (r.cssText.split('{')[0].trim())); }"""


async def main():
    norm = lambda t: re.sub(r'[\s"\']', '', t).lower()
    want = text_rules(CSS)
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        pg = await b.new_page()
        await pg.goto('http://localhost:8780/index.html', wait_until='domcontentloaded')
        have = {norm(x) for x in await pg.evaluate(JS)}
        await b.close()
    lost = [w for w in want if w.startswith('STRAY') or (not w.startswith('@') and norm(w) not in have)]
    print(f'{len(want)} top-level rules in the file, {len(have)} kept by Chrome')
    for w in lost:
        print('  dropped or rewritten:', w[:140])
    print('ok' if not lost else f'{len(lost)} to look at (Chrome may also just rewrite a selector, e.g. :is() or ::-webkit-)')

asyncio.run(main())
