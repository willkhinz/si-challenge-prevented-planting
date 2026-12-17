"""Accessibility pass over the built story (reduced motion, so every element sits in its final state).
Checks heading order, image alt, names of buttons/links/controls, duplicate ids, focusables inside aria-hidden, and
WCAG text contrast against the nearest solid background. Usage: a11y.py [d|m]"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from pagecfg import URL, PAGE, arrive
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
TAG = sys.argv[1] if len(sys.argv) > 1 else 'd'
W, H = (390, 844) if TAG == 'm' else (1440, 900)
JS = r"""() => {
  const out = {lang: document.documentElement.lang, headings: [], skips: [], h1: 0, noalt: [], unnamed: [], unlabelled: [], dupIds: [], hiddenFocus: [], contrast: []};
  const name = el => (el.getAttribute('aria-label') || (el.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => document.getElementById(i)?.textContent || '').join(' ') || el.textContent || el.title || [...el.querySelectorAll('img[alt]')].map(i => i.alt).join(' ')).trim();
  const shown = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return false; } return true; };
  let last = 0;
  document.querySelectorAll('h1,h2,h3,h4,h5,h6').forEach(h => { if (!shown(h)) return; const l = +h.tagName[1]; out.headings.push(l + ' ' + h.textContent.trim().slice(0, 50)); if (l === 1) out.h1++; if (last && l > last + 1) out.skips.push(`h${last} -> h${l}: ` + h.textContent.trim().slice(0, 50)); last = l; });
  document.querySelectorAll('img').forEach(i => { if (!i.hasAttribute('alt')) out.noalt.push(i.getAttribute('src')); });
  document.querySelectorAll('a[href],button,[role=button],summary').forEach(el => { if (shown(el) && !name(el)) out.unnamed.push(el.outerHTML.slice(0, 120)); });
  document.querySelectorAll('input:not([type=hidden]),select,textarea').forEach(el => { const ok = el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || (el.id && document.querySelector(`label[for="${el.id}"]`)) || el.closest('label'); if (!ok) out.unlabelled.push(el.outerHTML.slice(0, 120)); });
  const seen = {}; document.querySelectorAll('[id]').forEach(e => { seen[e.id] = (seen[e.id] || 0) + 1; }); out.dupIds = Object.keys(seen).filter(k => seen[k] > 1);
  document.querySelectorAll('[aria-hidden=true]').forEach(h => h.querySelectorAll('a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])').forEach(f => { if (shown(f)) out.hiddenFocus.push(f.outerHTML.slice(0, 100)); }));
  // contrast
  const rgb = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const bgOf = el => { for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.backgroundImage !== 'none' && !/gradient/.test(s.backgroundImage)) return null; for (const pe of [s, getComputedStyle(e, '::before')]) { const c = rgb(pe.backgroundColor); if (c && c[3] > .9 && (pe === s || (pe.content !== 'none' && pe.position === 'absolute' && parseFloat(pe.height) >= e.getBoundingClientRect().height * .8))) return c; } if (/gradient/.test(s.backgroundImage)) return null; } return [255, 255, 255, 1]; };
  const done = new Set();
  document.querySelectorAll('main *, footer *, nav *').forEach(el => {
    if (!shown(el) || el.closest('canvas,svg,.splash,[aria-hidden=true],.maplibregl-ctrl,.ribbons,.bigmq')) return;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1); if (!own) return;
    const s = getComputedStyle(el); if (+s.opacity < .99) return;
    let a = 1; for (let e = el.parentElement; e; e = e.parentElement) a *= +getComputedStyle(e).opacity; if (a < .99) return;
    const fg = rgb(s.color), bg = bgOf(el); if (!fg || !bg) return;
    const f = [0, 1, 2].map(i => fg[i] * fg[3] + bg[i] * (1 - fg[3]));
    const L1 = lum(f), L2 = lum(bg), r = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
    const px = parseFloat(s.fontSize), big = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700), need = big ? 3 : 4.5;
    if (r < need) { const k = s.color + '|' + bg.join(',') + '|' + px; if (done.has(k)) return; done.add(k);
      out.contrast.push(`${r.toFixed(2)} < ${need} ${px}px ${s.color} on rgb(${bg.slice(0,3)}) : ${el.tagName.toLowerCase()}.${(el.className || '').toString().slice(0, 24)} "${el.textContent.trim().slice(0, 40)}"`); }
  });
  out.headings = out.headings.length; return out;
}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        ctx = await b.new_context(viewport={'width': W, 'height': H}, reduced_motion='reduce', is_mobile=TAG == 'm', has_touch=TAG == 'm')
        pg = await ctx.new_page(); await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(2500)
        print(json.dumps(await pg.evaluate(JS), indent=1))
        try: await asyncio.wait_for(b.close(), 10)
        except Exception: pass
asyncio.run(main())
