// Arbiter Hacks copy (site_arbiter, Worker unsown-arbiter): the smoke test run before submitting, Dec 17.
// node smoke.mjs <base> <engine: chromium|webkit> <d|m> [pages...]
// Each page: open it (lift the opening on the landing page like a reader), scroll down a screen at a time to just before the
// closing full-screen button (scrolling through that opens the next page), then report console errors, page errors, failed
// or erroring requests, broken images, anything wider than the screen, and how far it scrolled.
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const pw = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright');
const [base, eng = 'chromium', size = 'd', ...rest] = process.argv.slice(2);
const PAGES = rest.length ? rest : ['index.html', 'deeper.html', 'story.html', 'model.html', 'results.html', 'counties.html', 'simulate.html', 'beyond.html', 'built.html', 'specs.html'];
const VP = size === 'd' ? { width: 1440, height: 900 } : { width: 390, height: 844 };
const b = await pw[eng].launch(eng === 'chromium' ? { channel: 'chrome' } : {});
let bad = 0;
for (const page of PAGES) {
  const ctx = await b.newContext({ viewport: VP, deviceScaleFactor: size === 'm' ? 2 : 1, ...(size === 'm' && eng === 'chromium' ? { isMobile: true, hasTouch: true } : {}) });
  const pg = await ctx.newPage();
  const errs = [], fails = [];
  pg.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 160)); });
  pg.on('pageerror', e => errs.push('pageerror: ' + String(e).slice(0, 160)));
  pg.on('requestfailed', r => { const f = r.failure()?.errorText || ''; if (!/cancel|abort/i.test(f)) fails.push(r.url().replace(base, '').slice(0, 80) + ' ' + f); });
  pg.on('response', r => { if (r.status() >= 400 && r.url().startsWith(base)) fails.push(r.status() + ' ' + r.url().replace(base, '').slice(0, 80)); });
  const t0 = Date.now();
  await pg.goto(base + page, { waitUntil: page === 'index.html' ? 'commit' : 'load', timeout: 60000 });
  if (page === 'index.html') {
    await pg.waitForFunction(() => document.querySelector('.splash.ask') || !document.querySelector('.splash'), null, { timeout: 15000 });
    await pg.keyboard.press('ArrowDown');
    await pg.waitForFunction(() => !document.querySelector('.splash'), null, { timeout: 8000 });
  }
  await pg.waitForTimeout(800);
  const url0 = pg.url();
  const stopAt = await pg.evaluate(() => { const n = document.querySelector('.nextp, .dive, #dive'); const H = document.documentElement.scrollHeight;
    return n ? Math.max(0, n.getBoundingClientRect().top + scrollY - innerHeight * 1.1) : H - innerHeight * 2; });
  let y = 0, wide = 0, steps = 0;
  while (y < stopAt) {
    y = Math.min(stopAt, y + Math.round(VP.height * 0.85));
    await pg.evaluate(y => window.PPLenis ? PPLenis.scrollTo(y, { immediate: true, force: true }) : scrollTo(0, y), y);
    await pg.waitForTimeout(260); steps++;
    const w = await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    wide = Math.max(wide, w);
  }
  await pg.waitForTimeout(900);
  const imgs = await pg.evaluate(() => [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.getAttribute('src') && !i.closest('[hidden]')).map(i => i.getAttribute('src').slice(0, 60)));
  const moved = pg.url() !== url0;
  const ok = !errs.length && !fails.length && !imgs.length && wide <= 1 && !moved;
  if (!ok) bad++;
  console.log(`${ok ? 'OK ' : 'BAD'} ${eng} ${size} ${page.padEnd(14)} ${steps} screens, ${((Date.now() - t0) / 1000).toFixed(1)} s` +
    (errs.length ? ` | errors: ${JSON.stringify(errs.slice(0, 3))}` : '') + (fails.length ? ` | requests: ${JSON.stringify(fails.slice(0, 4))}` : '') +
    (imgs.length ? ` | broken images: ${JSON.stringify(imgs.slice(0, 3))}` : '') + (wide > 1 ? ` | ${wide}px wider than the screen` : '') + (moved ? ` | left the page: ${pg.url()}` : ''));
  await ctx.close();
}
await b.close();
console.log(`${eng} ${size}: ${PAGES.length - bad} of ${PAGES.length} pages clean`);
