// Step 86: the Arbiter Hacks demo video's footage (then step 87 assembles it): drives the live Arbiter site like a visitor and records Chrome's screencast (real time, about
// 30 fps, 1920x1080 from a 1440x810 window at 4/3 pixel ratio). Writes frames/f#####.jpg, frames.json (timestamp, file) and
// markers.json (when each scene starts, same clock). A drawn cursor shows clicks and drags; it exists only in this browser.
//   node scripts/86_demo_record.mjs [base]        frames go to data/interim/arbiter_video/ (not in git)
import { createRequire } from 'module';
import fs from 'fs';
const require = createRequire(import.meta.url);
const pw = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright');
const BASE = process.argv[2] || 'https://unsown-arbiter.hinzwilliam52.workers.dev/';
const DIR = new URL('../data/interim/arbiter_video/', import.meta.url).pathname;
fs.mkdirSync(DIR, { recursive: true });
fs.rmSync(DIR + 'frames', { recursive: true, force: true }); fs.mkdirSync(DIR + 'frames');

const b = await pw.chromium.launch({ channel: 'chrome', args: ['--force-device-scale-factor=1.3333333'] });   // true 1920x1080 frames (the context's 4/3 alone gives 1440x810)
const ctx = await b.newContext({ viewport: { width: 1440, height: 810 }, deviceScaleFactor: 4 / 3 });
await ctx.addInitScript(() => {
  addEventListener('DOMContentLoaded', () => {
    const c = document.createElement('div'); c.id = '__cur';
    c.style.cssText = 'position:fixed;left:0;top:0;width:26px;height:26px;z-index:2147483647;pointer-events:none;transform:translate(-80px,-80px);filter:drop-shadow(0 2px 4px rgba(0,0,0,.5))';
    c.innerHTML = '<svg viewBox="0 0 24 24" width="26" height="26"><path d="M5 2.5l13.5 9.2-6.2 1.2 3.6 7.1-2.7 1.3-3.5-7.2L5 18.6z" fill="#fff" stroke="#1d1d1f" stroke-width="1.3" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(c);
    addEventListener('mousemove', e => { c.style.transform = `translate(${e.clientX - 5}px,${e.clientY - 3}px)`; }, true);
    window.__curAt = [-80, -80];
  });
});
const pg = await ctx.newPage();
const cdp = await ctx.newCDPSession(pg);
const meta = [], marks = [];
let n = 0;
cdp.on('Page.screencastFrame', async ({ data, metadata, sessionId }) => {
  const f = `f${String(n++).padStart(5, '0')}.jpg`;
  fs.writeFileSync(DIR + 'frames/' + f, Buffer.from(data, 'base64'));
  meta.push([metadata.timestamp, f]);
  cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});
const cast = () => cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 2 }).catch(() => {});   // it keeps running across page loads
const mark = name => { marks.push({ name, t: Date.now() / 1000 }); console.log('mark', name, n, 'frames'); };
const wait = ms => pg.waitForTimeout(ms);
let cur = [720, 900];
const move = async (x, y, ms = 900) => { const steps = Math.max(8, Math.round(ms / 16)); await pg.mouse.move(x, y, { steps }); cur = [x, y]; };
const glide = (y, s, linear = false) => pg.evaluate(([y, s, linear]) => new Promise(res => {
  const L = window.PPLenis; if (!L) { scrollTo({ top: y, behavior: 'smooth' }); return setTimeout(res, s * 1000); }
  L.scrollTo(y, { duration: s, force: true, ...(linear ? { easing: t => t } : {}), onComplete: () => res() }); setTimeout(res, s * 1000 + 600); }), [y, s, linear]);
const topOf = (sel, off = 0) => pg.evaluate(([sel, off]) => { const e = document.querySelector(sel); return e ? Math.round(e.getBoundingClientRect().top + scrollY - off) : 0; }, [sel, off]);
const centerOf = sel => pg.evaluate(sel => { const r = document.querySelector(sel).getBoundingClientRect(); return [Math.round(r.x + r.width / 2), Math.round(r.y + r.height / 2)]; }, sel);
const go = async url => { await pg.goto(BASE + url, { waitUntil: 'load' }); await cast(); };

// ---------- 1. the landing page: the opening, then the 3D flight in ----------
await cast();
await pg.goto(BASE, { waitUntil: 'commit' });
await cast();
mark('landing');
await pg.waitForFunction(() => document.querySelector('.splash.ask'), null, { timeout: 20000 });
await wait(1300);
await pg.mouse.move(720, 500); await pg.mouse.wheel(0, 420);            // a reader scrolls the curtain away
await pg.waitForFunction(() => !document.querySelector('.splash'), null, { timeout: 8000 });
await wait(3600);
mark('flyover');
const flyEnd = await pg.evaluate(() => { const h = document.getElementById('h3d'); return h.offsetTop + h.offsetHeight - innerHeight; });
await glide(flyEnd, 27, true);
await wait(1200);

// ---------- 2. the live demo ----------
mark('back');
await glide(0, 2.6);
await wait(1200);
const [bx, by] = await centerOf('.h3d-cap.c0 .ab-go .btn');
await move(bx, by, 1100); await wait(450);
await pg.mouse.down(); await wait(90); await pg.mouse.up();
await pg.waitForURL(/simulate\.html/); await pg.waitForLoadState('load'); await cast();
mark('demo');
await wait(2600);
const thumb = async () => pg.evaluate(() => { const i = document.getElementById('i-T'), r = i.getBoundingClientRect(), f = (+i.value - +i.min) / (+i.max - +i.min);
  return [r.x + 10 + f * (r.width - 20), r.y + r.height / 2, r.x + 10, r.width - 20, +i.min, +i.max]; });
let [tx, ty, x0, w, mn, mx] = await thumb();
await move(tx, ty, 1100); await wait(300);
await pg.mouse.down();
await pg.mouse.move(x0 + (5 - mn) / (mx - mn) * w, ty, { steps: 70 }); await wait(250);
await pg.mouse.up(); await wait(2800);
[tx, ty] = await thumb();
await pg.mouse.down();
await pg.mouse.move(x0 + (2 - mn) / (mx - mn) * w, ty, { steps: 90 }); await wait(250);
await pg.mouse.up(); await wait(2800);
const [fx, fy] = await centerOf('[data-pre="flood"]');
await move(fx, fy, 1000); await wait(300); await pg.mouse.down(); await wait(80); await pg.mouse.up();
await wait(3400);
const [dx, dy] = await centerOf('[data-pre="dickey"]');
await move(dx, dy, 900); await wait(300); await pg.mouse.down(); await wait(80); await pg.mouse.up();
await wait(3000);
await glide(await topOf('#sx-sweep', 70), 3.2);
await wait(3400);

// ---------- 3. every county ----------
mark('counties');
await go('counties.html?c=38081');
await wait(1500);
await glide(await topOf('#cx-fmap', 64), 3.2);
await wait(1500);
const [mx2, my2] = await centerOf('#cx-fmap');
await move(mx2 + 120, my2 - 40, 1600); await wait(2400);
await glide(await topOf('#cx-fmap', -260), 2.4);
await wait(3600);

// ---------- 4. how it's built ----------
mark('built');
await go('built.html');
await wait(2200);
await glide(await topOf('#hb-data', 40), 3.0);
await wait(3800);
mark('stack');
const st = await pg.evaluate(() => { const s = document.getElementById('hb-steps'); return [s.offsetTop, s.offsetTop + s.offsetHeight - innerHeight]; });
await glide(st[0], 2.0);
await glide(st[1], 26, true);
await wait(1500);
mark('check');
await glide(await topOf('.hb-loco-w', 90), 2.6);
await wait(7200);
mark('tools');
await glide(await topOf('#hb-tools', 30), 2.4);
await wait(3600);
mark('next');
await glide(await topOf('.hb-ahead', 70), 2.6);
await wait(5200);
mark('end');
await cdp.send('Page.stopScreencast');
await wait(400);
fs.writeFileSync(DIR + 'frames.json', JSON.stringify(meta));
fs.writeFileSync(DIR + 'markers.json', JSON.stringify(marks, null, 1));
console.log('frames', meta.length, 'over', (meta[meta.length - 1][0] - meta[0][0]).toFixed(1), 's');
await b.close();
