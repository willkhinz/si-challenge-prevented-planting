// How the form controls look in WebKit (Safari's engine) next to Chrome: the Compare pickers, the county list's sort and
// state menus, the frames switch and the segmented buttons. Writes shots/ctl_<engine>_<size>_<n>.png. Usage: node wk_controls.cjs
const { chromium, webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
process.chdir(__dirname);
const SPOTS = [['#s0', 'compare pickers'], ['#sort', 'county list menus'], ['label.switch', 'frames switch'], ['#rt0', 'region tabs']];
async function run(name, launch, W, H) {
  const b = await launch(), ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: W < 900, hasTouch: W < 900, deviceScaleFactor: 2, reducedMotion: 'reduce' });
  const pg = await ctx.newPage(); await pg.goto('http://localhost:8780/index.html', { waitUntil: 'load' }); await pg.waitForTimeout(2500);
  await pg.evaluate("document.querySelector('details.clist').open = true");
  for (let i = 0; i < SPOTS.length; i++) {
    const [sel] = SPOTS[i], el = pg.locator(sel).first(); await el.scrollIntoViewIfNeeded(); await pg.waitForTimeout(400);
    const bb = await el.boundingBox(), x = Math.max(0, bb.x - 30), y = Math.max(0, bb.y - 24);
    await pg.screenshot({ path: `shots/ctl_${name}_${W}_${i}.png`, clip: { x, y, width: Math.min(W - x, W < 900 ? W : 760), height: 110 } });
  }
  await b.close();
}
(async () => { for (const [W, H] of [[1440, 900], [390, 844]]) { await run('chrome', () => chromium.launch({ channel: 'chrome' }), W, H); await run('webkit', () => webkit.launch(), W, H); } console.log('done'); })().catch(e => { console.error('FAIL', e.message); process.exit(1); });
