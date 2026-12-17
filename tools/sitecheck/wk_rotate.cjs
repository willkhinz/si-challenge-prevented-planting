// rotate.py in WebKit (Safari's engine), which has no place-keeping of its own: turning a phone mid-page at each stop,
// 390x844 -> 844x390 -> 390x844. The thing on the reading line (30% down) must still be on screen in landscape, and
// turning back must land on the same spot. Usage: node wk_rotate.cjs
const { webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
const STOPS = ['h3d:.5', 'h3d:3', 'problem:.6', 'how:.3', 'how:1.5', 'steps:.8', 'results:.3', 'c3d:0', 'compare:.5', 'specs:1', 'end'];
const PICK = `(()=>{const y=innerHeight*.3; let best=null, bh=1e9;
  for (const fx of [.5,.3,.7,.15,.85]) for (const e of document.elementsFromPoint(innerWidth*fx, y)) { if (!e.closest('main section')) continue;
    const h=e.getBoundingClientRect().height; if (h>0 && h<=innerHeight && h<bh) { best=e; bh=h; } break; }
  if (!best) return null; best.dataset.rot='k'+Math.random().toString(36).slice(2,7); return best.dataset.rot})()`;
const STATE = k => `(()=>{const e=${JSON.stringify(k)}&&document.querySelector('[data-rot="${k}"]'), r=e&&e.getBoundingClientRect();
  return {y:Math.round(scrollY), wide:document.documentElement.scrollWidth>innerWidth, kept: e&&r.height ? (r.bottom>0&&r.top<innerHeight) : null}})()`;
(async () => {
  const b = await webkit.launch(), ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  const pg = await ctx.newPage(), errs = []; pg.on('pageerror', e => errs.push(String(e)));
  await pg.goto('http://localhost:8780/index.html');
  await pg.waitForFunction("document.querySelector('.splash.ask')", null, { timeout: 12000 }); await pg.keyboard.press('ArrowDown');
  await pg.waitForFunction("!document.querySelector('.splash')", null, { timeout: 8000 }); await pg.waitForTimeout(2000);
  const bad = [];
  for (const stop of STOPS) {
    await pg.setViewportSize({ width: 390, height: 844 }); await pg.waitForTimeout(800); await pg.keyboard.press('Shift');
    const [sid, f] = stop.split(':');
    await pg.evaluate(stop === 'end' ? 'PPLenis.scrollTo(document.documentElement.scrollHeight,{immediate:true,force:true})'
      : `(()=>{const s=document.getElementById('${sid}')||document.querySelector('.${sid}'); PPLenis.scrollTo(s.getBoundingClientRect().top+scrollY+${f}*innerHeight,{immediate:true,force:true})})()`);
    await pg.waitForTimeout(1500);
    const k = await pg.evaluate(PICK), a = await pg.evaluate(STATE(k));
    await pg.setViewportSize({ width: 844, height: 390 }); await pg.waitForTimeout(1500); const l = await pg.evaluate(STATE(k));
    await pg.setViewportSize({ width: 390, height: 844 }); await pg.waitForTimeout(1500); const c = await pg.evaluate(STATE(k));
    console.log(stop.padEnd(12), 'portrait', a.y, '| land', l.y, l.kept, '| back', c.y, c.kept);
    if (l.kept === false || c.kept === false || l.wide || c.wide || Math.abs(c.y - a.y) > 4) bad.push(stop);
  }
  console.log('webkit: lost place or too wide at', bad, '| errors', errs.slice(0, 3)); await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
