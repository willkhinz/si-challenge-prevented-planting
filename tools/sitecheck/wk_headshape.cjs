// headshape.py in WebKit (Safari's engine): every big headline's lines on a phone, flagging one-word lines.
// Usage: node wk_headshape.cjs [WxH]
const { webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
const fs = require('fs'); process.chdir(__dirname);
const JS = fs.readFileSync('headshape.py', 'utf8').match(/JS = r"""([\s\S]*?)"""/)[1];
const [W, H] = (process.argv[2] || '390x844').split('x').map(Number);
(async () => {
  const b = await webkit.launch(), ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  const pg = await ctx.newPage(); await pg.goto('http://localhost:8780/' + (process.env.PAGE || 'index.html'), { waitUntil: 'load' }); await pg.evaluate('document.fonts.ready'); await pg.waitForTimeout(2500);
  const heads = await pg.evaluate(`(${JS})()`); let bad = 0;
  heads.forEach(L => { const one = L.length > 1 && L.some(l => l.split(' ').length === 1); if (one) { bad++; console.log('!! ' + L.join(' / ')); } });
  console.log(`webkit ${W}x${H}: ${heads.length} headlines, ${bad} with a one-word line`); await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
