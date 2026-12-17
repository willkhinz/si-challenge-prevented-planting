// backnav.py in WebKit (Safari's engine, which often restores a page from its back/forward cache instead of loading it):
// leave the page from Results by a link, come back with Back; the reader should be where they were, with smooth
// scrolling and the maps working. Usage: node wk_backnav.cjs d|m
const { webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
const M = process.argv[2] === 'm', W = M ? 390 : 1440, H = M ? 844 : 900;
const STATE = "(()=>({y:Math.round(scrollY), type:performance.getEntriesByType('navigation')[0].type, persisted:window.__persisted||false, splash:!!document.querySelector('.splash'), html:document.documentElement.className}))()";
(async () => {
  const b = await webkit.launch(), ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: M, hasTouch: M });
  await ctx.addInitScript("addEventListener('pageshow', e => { window.__persisted = e.persisted; })");
  const pg = await ctx.newPage(), errs = []; pg.on('pageerror', e => errs.push(String(e)));
  const lift = async () => { await pg.waitForFunction("document.querySelector('.splash.ask')", null, { timeout: 12000 }); await pg.keyboard.press('ArrowDown');
    await pg.waitForFunction("!document.querySelector('.splash')", null, { timeout: 8000 }); };
  await pg.goto('http://localhost:8780/index.html'); await lift(); await pg.waitForTimeout(2000);
  await pg.evaluate("PPLenis.scrollTo(document.getElementById('results').getBoundingClientRect().top+scrollY,{immediate:true,force:true})"); await pg.waitForTimeout(1500);
  const before = await pg.evaluate(STATE);
  await pg.goto('http://localhost:8780/deck.html'); await pg.waitForTimeout(800); await pg.goBack(); await pg.waitForTimeout(600);
  if (await pg.evaluate("!!document.querySelector('.splash')")) await lift();
  await pg.waitForTimeout(1500); const after = await pg.evaluate(STATE);
  const y0 = after.y; if (M) await pg.keyboard.press('PageDown'); else { await pg.mouse.move(W / 2, H / 2); await pg.mouse.wheel(0, 600); }   // mobile WebKit has no wheel
  await pg.waitForTimeout(1500);
  console.log('webkit', M ? 'm' : 'd', '| before', before.y, '| after', after.y, after.type, after.persisted ? 'restored-from-cache' : 'reloaded', '| splash', after.splash, '| scroll moved', (await pg.evaluate('scrollY')) - y0, '| errors', errs.slice(0, 3));
  await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
