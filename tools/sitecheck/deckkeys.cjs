// The slide deck's controls in Chrome and in WebKit (Safari's engine): arrows, Home/End, N (cue notes), O (overview),
// picking a slide in the overview, Escape, the buttons at both ends, and opening on a slide from its link (#9).
// Usage: node deckkeys.cjs
const { chromium, webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
process.chdir(__dirname);
const URL = 'http://localhost:8780/deck.html';
async function run(name, launch) {
  const b = await launch(), pg = await b.newPage({ viewport: { width: 1440, height: 900 } }), errs = [], res = {};
  pg.on('pageerror', e => errs.push(String(e).slice(0, 120)));
  const at = () => pg.evaluate("[location.hash, [...document.querySelectorAll('.slide')].findIndex(s => s.classList.contains('on')) + 1]");
  await pg.goto(URL, { waitUntil: 'load' }); await pg.waitForTimeout(600);
  for (let i = 0; i < 3; i++) await pg.keyboard.press('ArrowRight');
  res.right3 = await at(); await pg.keyboard.press('ArrowLeft'); res.left = await at();
  await pg.keyboard.press('End'); res.end = await at(); res.nextDisabledAtEnd = await pg.evaluate("document.getElementById('nx').disabled");
  await pg.keyboard.press('Home'); res.home = await at(); res.prevDisabledAtStart = await pg.evaluate("document.getElementById('pv').disabled");
  await pg.keyboard.press('n'); res.notesOn = await pg.evaluate("[document.getElementById('notes').classList.contains('on'), document.getElementById('notest').textContent.slice(0, 30)]");
  await pg.keyboard.press('n'); res.notesOff = !(await pg.evaluate("document.getElementById('notes').classList.contains('on')"));
  await pg.keyboard.press('o'); await pg.waitForTimeout(400);
  res.overview = await pg.evaluate("[document.body.classList.contains('ov'), [...document.querySelectorAll('.slide')].filter(s => s.getBoundingClientRect().width > 50).length]");
  await pg.locator('.slide').nth(4).click(); await pg.waitForTimeout(300); res.pickedFromOverview = [await pg.evaluate("document.body.classList.contains('ov')"), ...(await at())];
  await pg.keyboard.press('o'); await pg.keyboard.press('Escape'); res.escapeClosesOverview = !(await pg.evaluate("document.body.classList.contains('ov')"));
  await pg.goto(URL + '#9', { waitUntil: 'load' }); await pg.waitForTimeout(400); res.openOn9 = await at();
  console.log(name, JSON.stringify(res), 'errors:', JSON.stringify(errs)); await b.close();
}
(async () => { await run('chrome', () => chromium.launch({ channel: 'chrome' })); await run('webkit', () => webkit.launch()); })().catch(e => { console.error('FAIL', e.message); process.exit(1); });
