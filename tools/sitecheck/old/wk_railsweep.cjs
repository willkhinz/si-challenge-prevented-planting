// railsweep.py in WebKit (Safari's engine): every half screen down the page at 1440x900, is the chapter rail in its dark
// style exactly where the pixels behind it are dark? Saves the strip behind the rail (rail hidden) to shots/wkrail/ and
// lets system python3 + PIL judge the pixels. Usage: node wk_railsweep.cjs
const { webkit } = require('/Users/whinz/Nasa_spaceapps/Final_Project_SARs/node_modules/playwright-core');
const fs = require('fs'), { execFileSync } = require('child_process');
process.chdir(__dirname); fs.mkdirSync('shots/wkrail', { recursive: true });
(async () => {
  const b = await webkit.launch(), pg = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await pg.goto('http://localhost:8780/index.html');
  await pg.waitForFunction("document.querySelector('.splash.ask')", null, { timeout: 12000 }); await pg.keyboard.press('ArrowDown');
  await pg.waitForFunction("!document.querySelector('.splash')", null, { timeout: 8000 }); await pg.waitForTimeout(2500);
  const H = await pg.evaluate('document.documentElement.scrollHeight - innerHeight'), rows = [];
  for (let y = 0; ; y = Math.min(H, y + 450)) {
    await pg.evaluate(`PPLenis.scrollTo(${y},{immediate:true,force:true})`); await pg.waitForTimeout(350);
    const r = await pg.evaluate("(()=>{const c=document.querySelector('.chap'), R=c.getBoundingClientRect(); const on=c.classList.contains('ondark'); c.style.visibility='hidden'; return {y:Math.round(scrollY), ondark:on, box:[R.left,R.top,R.width,R.height]}})()");
    const [x, t, w, h] = r.box, f = `shots/wkrail/${y}.png`;
    await pg.screenshot({ path: f, clip: { x, y: t, width: w, height: h } });
    await pg.evaluate("document.querySelector('.chap').style.visibility=''");
    rows.push({ y: r.y, ondark: r.ondark, f });
    if (y >= H) break;
  }
  await b.close();
  fs.writeFileSync('shots/wkrail.json', JSON.stringify(rows));
  process.stdout.write(execFileSync('python3', ['-c', `
import json
from PIL import Image
rows = json.load(open('shots/wkrail.json')); bad = []
for r in rows:
    px = list(Image.open(r['f']).convert('L').getdata()); dk = sum(v < 100 for v in px) / len(px)
    want = True if dk > .8 else False if dk < .2 else None
    if want is not None and want != r['ondark']: bad.append((r['y'], r['ondark'], round(dk, 2)))
print('webkit', len(rows), 'screens', len(bad), 'mismatches', bad)`]));
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
