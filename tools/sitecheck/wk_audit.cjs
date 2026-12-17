// The glitch hunt from audit.py, run in WebKit (Safari's engine, 27.2) through the Node Playwright of the Space Apps
// project (read only). Usage: node wk_audit.cjs d|m
const { webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
const fs = require('fs'); process.chdir(__dirname);   // outputs stay in tools/sitecheck/
const CHECK = fs.readFileSync(__dirname + '/audit.py', 'utf8').match(/CHECK = r"""([\s\S]*?)"""/)[1];
const TAG = process.argv[2] || 'd', [W, H] = TAG === 'm' ? [390, 844] : [1440, 900];
(async () => {
  const b = await webkit.launch();
  const ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: TAG === 'm', hasTouch: TAG === 'm', deviceScaleFactor: 2 });
  const pg = await ctx.newPage(), errs = [];
  pg.on('pageerror', e => errs.push(String(e).slice(0, 200)));
  pg.on('console', m => m.type() === 'error' && errs.push('console: ' + m.text().slice(0, 160)));
  pg.on('requestfailed', r => !/World_Imagery/.test(r.url()) && errs.push('failed: ' + r.url().slice(-80) + ' ' + (r.failure() || {}).errorText));
  const PAGE = process.env.PAGE || 'index.html', OPENS = PAGE.startsWith('index');   // see pagecfg.py: only the overview plays the opening
  await pg.goto('http://localhost:8780/' + PAGE, { waitUntil: OPENS ? 'commit' : 'load' });
  if (OPENS) await pg.waitForFunction("document.querySelector('.splash.ask')", null, { timeout: 12000 });
  const env = await pg.evaluate("[document.documentElement.className, !!(document.createElement('canvas').getContext('webgl2'))]");
  if (OPENS) await pg.keyboard.press('ArrowDown');
  await pg.waitForFunction("!document.querySelector('.splash')", null, { timeout: 8000 });
  let y = 0, n = 0; const issues = []; let total = await pg.evaluate('document.documentElement.scrollHeight');
  fs.mkdirSync('shots', { recursive: true });
  while (y < total) {
    await pg.evaluate(`PPLenis.scrollTo(${y}, {duration: .6, force: true})`); await pg.waitForTimeout(2000);
    const r = await pg.evaluate(`(${CHECK})()`);
    if (r.hidden.length || r.wide.length || r.broken.length || r.docW > W) issues.push({ n, y, hidden: r.hidden, wide: r.wide, broken: r.broken, docW: r.docW });
    await pg.screenshot({ path: `shots/wk_${TAG}_${String(n).padStart(2, '0')}.png` }); n++;
    y += Math.round(H * .85); total = await pg.evaluate('document.documentElement.scrollHeight');
  }
  const after = await pg.evaluate("[document.documentElement.className, !!document.querySelector('.has3d'), !!document.querySelector('.has3ds')]");
  console.log(JSON.stringify({ engine: 'webkit ' + b.version(), env, after, screens: n, height: total, issues, errors: errs.slice(0, 14) }, null, 1));
  await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
