/* Results: every county raised to scale, as a scale model on a table (Dec 17; Will: "all sections need to be unique ... no
   3d model reuse, no visuals reuse"). The opening flies over the night Earth; this is a studio piece instead. North Dakota,
   South Dakota and Minnesota are cut like a puzzle map, one graphite piece per county with a seam between them, standing on
   a black floor under one warm key light (so every column throws a real shadow) and a cool light from behind. Each tested
   county's piece rises, as tall as its share of corn and soybean acres not planted: as farmers reported to FSA, or as the
   radar estimated without seeing that report (then a white outline marks what FSA reported). Toggle between them and between
   2026 (NISAR, 97 counties) and 2019 (Sentinel-1, 39 counties); drag to turn; point at (or tap) any county for its numbers.
   One finger on a phone still scrolls the page. Heights are not to scale.
   Data: assets/c3d/counties.json (step 67; the numbers are the page's own, from assets/map/counties.geojson, step 49). */
import { webglOK, reduceMotion, afterOpening, ringsToShapes } from './common.js';
import { THREE, createStage, labelLayer, fixNormals, cl, asset } from './stage.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const box = document.getElementById('c3d');
if (box && webglOK()) afterOpening(box).then(init).catch(e => { console.warn('3D counties off:', e); document.documentElement.classList.remove('has3dc'); });
else document.documentElement.classList.remove('has3dc');   // <head> marks the page for 3D up front; it can't run here

const SLAB = 16, HM = 250, GONE = -40;              // km: the slab's thickness; the height at full colour; where a column not shown waits (under the floor)
const MAX = { 26: .16, 19: .7 };                    // full colour at these shares
const RA = new THREE.Color('#1c3a6b'), RB = new THREE.Color('#0a84ff'), RC = new THREE.Color('#8cdcff');   // dim -> bright
const ramp = (t, o) => t < .5 ? o.copy(RA).lerp(RB, t * 2) : o.copy(RB).lerp(RC, Math.min(1, t * 2 - 1));
const lerp = (a, b, t) => a + (b - a) * t;

async function init() {
  const D = await fetch(asset('assets/c3d/counties.json')).then(r => r.json());
  document.documentElement.classList.add('has3dc');
  const wrap = box.querySelector('.c3m');
  const S = createStage(wrap, { fov: 30, post: false, shadows: true, exposure: 1.08 }), { scene, camera, renderer } = S;
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; pm.dispose();
  const C = D.counties, N = C.length;

  /* the pieces: a graphite slab per county (each cut a shade apart, like real pieces), and for every tested county a column
     standing in it, whose top the frame loop moves */
  const toShapes = c => ringsToShapes(c.rings.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push([r[i], -r[i + 1]]); return o; }), q => q);
  const hash = s => { let h = 2166136261; for (const ch of s) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return (h >>> 0) / 4294967295; };
  const graphite = new THREE.Color('#1d1d20'), tmp = new THREE.Color();
  const baseGs = [], colGs = [], tested = [];
  C.forEach((c, id) => {
    const shapes = toShapes(c); if (!shapes.length) return;
    const b = new THREE.ExtrudeGeometry(shapes, { depth: SLAB, bevelEnabled: false, curveSegments: 1 }); b.rotateX(-Math.PI / 2); b.deleteAttribute('uv');
    fixNormals(b, SLAB / 2);
    const n = b.attributes.position.count, col = new Float32Array(n * 3), k = .86 + .28 * hash(c.fips);
    tmp.copy(graphite).multiplyScalar(k); for (let i = 0; i < n; i++) col.set([tmp.r, tmp.g, tmp.b], i * 3);
    b.setAttribute('color', new THREE.BufferAttribute(col, 3)); b.setAttribute('aCid', new THREE.BufferAttribute(new Float32Array(n).fill(id), 1));
    baseGs.push(b);
    if (!(c.t26 || c.t19)) return;
    const g = new THREE.ExtrudeGeometry(shapes, { depth: 1, bevelEnabled: false, curveSegments: 1 }); g.rotateX(-Math.PI / 2); g.deleteAttribute('uv'); fixNormals(g);
    const m = g.attributes.position.count, top = new Float32Array(m);
    for (let i = 0; i < m; i++) top[i] = g.attributes.position.getY(i) > .5 ? 1 : 0;
    g.setAttribute('aTop', new THREE.BufferAttribute(top, 1)); g.setAttribute('aCid', new THREE.BufferAttribute(new Float32Array(m).fill(id), 1));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(m * 3), 3));
    colGs.push(g); tested.push(id);
  });
  const baseG = mergeGeometries(baseGs), colG = mergeGeometries(colGs);
  const glow = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n totalEmissiveRadiance += vColor.rgb * .07;'); };
  const baseM = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .66, metalness: 0, envMapIntensity: .16 });
  const colM = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .36, metalness: 0, envMapIntensity: .4 }); colM.onBeforeCompile = glow;
  const base = new THREE.Mesh(baseG, baseM), cols = new THREE.Mesh(colG, colM);
  [base, cols].forEach(o => { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; scene.add(o); });

  /* the outline of every column's top (a bright machined edge) and, while the estimate shows, FSA's share as a white outline */
  const segs = [];
  tested.forEach(id => C[id].rings.forEach(r => { const m = r.length / 2; for (let i = 0; i < m; i++) { const j = (i + 1) % m; segs.push(r[i * 2], r[i * 2 + 1], r[j * 2], r[j * 2 + 1], id); } }));
  const nSeg = segs.length / 5, segId = new Uint16Array(nSeg);
  const outline = (op) => {
    const p = new Float32Array(nSeg * 6);
    for (let s = 0; s < nSeg; s++) { p.set([segs[s * 5], 0, segs[s * 5 + 1], segs[s * 5 + 2], 0, segs[s * 5 + 3]], s * 6); segId[s] = segs[s * 5 + 4]; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    const l = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0xf5f5f7, transparent: true, opacity: op, depthWrite: false }));
    l.frustumCulled = false; l.renderOrder = 2; scene.add(l); return l;
  };
  const edges = outline(.26), lids = outline(0);
  { const p = []; C.forEach(c => c.rings.forEach(r => { const m = r.length / 2; for (let i = 0; i < m; i++) { const j = (i + 1) % m; p.push(r[i * 2], SLAB + .04, r[i * 2 + 1], r[j * 2], SLAB + .04, r[j * 2 + 1]); } }));
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    const l = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0xf5f5f7, transparent: true, opacity: .09, depthWrite: false })); l.renderOrder = 2; scene.add(l); }

  /* where the three states meet, drawn on the slab; the floor, lit in a pool that fades to black */
  const bp = [];
  D.borders.forEach(f => { for (let i = 0; i + 3 < f.length; i += 2) bp.push(f[i], SLAB + .08, f[i + 1], f[i + 2], SLAB + .08, f[i + 3]); });
  const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.Float32BufferAttribute(bp, 3));
  const borders = new THREE.LineSegments(bg, new THREE.LineBasicMaterial({ color: 0xf5f5f7, transparent: true, opacity: .42, depthWrite: false }));
  borders.renderOrder = 2; scene.add(borders);
  const xs = C.flatMap(c => c.rings.flatMap(r => r.filter((_, i) => i % 2 === 0))), zs = C.flatMap(c => c.rings.flatMap(r => r.filter((_, i) => i % 2 === 1)));
  const MX = (Math.min(...xs) + Math.max(...xs)) / 2, MZ = (Math.min(...zs) + Math.max(...zs)) / 2;
  const fc = document.createElement('canvas'); fc.width = fc.height = 512;
  const fx = fc.getContext('2d'), gr = fx.createRadialGradient(256, 256, 0, 256, 256, 256);
  gr.addColorStop(0, '#fff'); gr.addColorStop(.36, '#8c8c8c'); gr.addColorStop(.62, '#262626'); gr.addColorStop(.84, '#000'); gr.addColorStop(1, '#000');
  fx.fillStyle = gr; fx.fillRect(0, 0, 512, 512);
  const ft = new THREE.CanvasTexture(fc); ft.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(new THREE.CircleGeometry(1900, 120), new THREE.MeshLambertMaterial({ color: 0x2c2c30, map: ft }));   // no sheen: it fades to true black
  floor.rotation.x = -Math.PI / 2; floor.position.set(MX, -.05, MZ); floor.receiveShadow = true; scene.add(floor);

  /* light: a warm key high in the west-northwest with soft shadows, a cool light low from the east-southeast, a dim sky fill */
  const TX = (D.tested_box[0] + D.tested_box[1]) / 2, TZ = (D.tested_box[2] + D.tested_box[3]) / 2;
  const aim = new THREE.Vector3(lerp(MX, TX, .4), SLAB + 30, lerp(MZ, TZ, .4)), aimT = new THREE.Vector3(TX, SLAB + 40, TZ), target = aim.clone();
  const key = new THREE.DirectionalLight(0xfff0e0, 2.7); key.position.copy(target).addScaledVector(new THREE.Vector3(-.62, .58, -.52).normalize(), 3000);
  key.target.position.copy(target); key.castShadow = true; key.shadow.mapSize.set(S.mobile ? 1024 : 2048, S.mobile ? 1024 : 2048);
  Object.assign(key.shadow.camera, { left: -980, right: 980, top: 980, bottom: -980, near: 800, far: 5400 }); key.shadow.camera.updateProjectionMatrix();
  key.shadow.bias = -.0006; key.shadow.normalBias = .8;
  const rim = new THREE.DirectionalLight(0x64d2ff, 1.25); rim.position.copy(target).addScaledVector(new THREE.Vector3(.62, .32, .72).normalize(), 3000); rim.target.position.copy(target);
  scene.add(key, key.target, rim, rim.target, new THREE.HemisphereLight(0xbfcde8, 0x050506, .26));

  /* labels for the three states */
  const labels = labelLayer(S, wrap);
  const off = { 'North Dakota': [0, -60], 'South Dakota': [-40, -10], Minnesota: [150, 40] };
  Object.entries(D.labels).forEach(([n, [x, z]]) => labels.add(n, new THREE.Vector3(x + off[n][0], SLAB + 2, z + off[n][1]), 'k'));

  /* the moving parts: each tested county's height and colour for the view shown (A: 0 FSA, 1 estimate; Y: 0 2026, 1 2019;
     G: how far the columns have risen), written into the column vertices, their outlines and the FSA outlines */
  const topY = new Float32Array(N), lidY = new Float32Array(N), on = new Uint8Array(N), cTop = C.map(() => new THREE.Color()), cBot = C.map(() => new THREE.Color());
  const cp = colG.attributes.position.array, cc = colG.attributes.color.array, cid = colG.attributes.aCid.array, ctop = colG.attributes.aTop.array;
  const ep = edges.geometry.attributes.position.array, lp = lids.geometry.attributes.position.array;
  let hi = -1;
  const write = (A, Y, G) => {
    tested.forEach(id => {
      const c = C[id], inT = lerp(c.t26, c.t19, Y);
      const v = lerp(lerp(c.f26, c.e26, A) / MAX[26], lerp(c.f19, c.e19, A) / MAX[19], Y), vF = lerp(c.f26 / MAX[26], c.f19 / MAX[19], Y);
      const h = x => G * (1 + HM * Math.min(1.6, Math.max(0, x)));
      // a column stands on its slab (never inside it: its walls would flicker against the slab's); one not in the view waits under the floor
      on[id] = inT > .02 ? 1 : 0;
      topY[id] = on[id] ? SLAB + inT * (.35 + h(v)) : GONE; lidY[id] = on[id] ? SLAB + inT * (.35 + h(vF)) + .08 : GONE;
      ramp(Math.min(1, Math.max(0, v)), cTop[id]); cBot[id].copy(cTop[id]).multiplyScalar(.3);
      if (id === hi) { cTop[id].lerp(tmp.setRGB(1, 1, 1), .45); cBot[id].lerp(tmp.setRGB(.6, .6, .6), .3); }
    });
    for (let i = 0, n = cid.length; i < n; i++) {
      const id = cid[i], t = ctop[i] > .5;
      cp[i * 3 + 1] = t ? topY[id] : on[id] ? SLAB : GONE - .5;
      const k = t ? cTop[id] : cBot[id]; cc[i * 3] = k.r; cc[i * 3 + 1] = k.g; cc[i * 3 + 2] = k.b;
    }
    for (let s = 0; s < nSeg; s++) { const id = segId[s]; ep[s * 6 + 1] = ep[s * 6 + 4] = topY[id] + .06; lp[s * 6 + 1] = lp[s * 6 + 4] = lidY[id]; }
    colG.attributes.position.needsUpdate = colG.attributes.color.needsUpdate = true;
    edges.geometry.attributes.position.needsUpdate = lids.geometry.attributes.position.needsUpdate = true;
    renderer.shadowMap.needsUpdate = true;
  };

  /* picking: the county under the pointer, drawn by id into one pixel (every county, tested or not) */
  const pickRT = new THREE.WebGLRenderTarget(1, 1), pickBuf = new Uint8Array(4), pickScene = new THREE.Scene();
  const pickM = new THREE.ShaderMaterial({
    vertexShader: `attribute float aCid; varying float vId; void main(){ vId = aCid + 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `varying float vId; void main(){ gl_FragColor = vec4(mod(vId, 256.) / 255., floor(vId / 256.) / 255., 0., 1.); }`,
  });
  [baseG, colG].forEach(g => { const m = new THREE.Mesh(g, pickM); m.frustumCulled = false; pickScene.add(m); });
  const pickAt = (x, y) => {
    camera.setViewOffset(S.W, S.H, x, y, 1, 1);
    renderer.setRenderTarget(pickRT); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(pickScene, camera);
    renderer.readRenderTargetPixels(pickRT, 0, 0, 1, 1, pickBuf); renderer.setRenderTarget(null); renderer.setClearColor(0x000000, 1);
    camera.clearViewOffset();
    return pickBuf[0] + pickBuf[1] * 256 - 1;
  };

  /* controls (the same buttons and summary as before) */
  let mix = 0, year = 0;
  const tip = box.querySelector('.tip'), sum = document.getElementById('c3d-sum');
  const btn = (id, f) => document.getElementById(id).addEventListener('click', f);
  const press = (on, off) => { document.getElementById(on).setAttribute('aria-pressed', 'true'); document.getElementById(off).setAttribute('aria-pressed', 'false'); };
  btn('c3-f', () => { mix = 0; press('c3-f', 'c3-e'); summary(); }); btn('c3-e', () => { mix = 1; press('c3-e', 'c3-f'); summary(); });
  btn('c3-26', () => { year = 0; press('c3-26', 'c3-19'); summary(); }); btn('c3-19', () => { year = 1; press('c3-19', 'c3-26'); summary(); });
  const pct = x => (x * 100).toFixed(1) + '%';
  const summary = () => {
    const t = year ? 't19' : 't26', f = year ? 'f19' : 'f26', e = year ? 'e19' : 'e26', CC = C.filter(c => c[t]);
    const top = [...CC].sort((a, b) => (mix ? b[e] - a[e] : b[f] - a[f]))[0];
    document.getElementById('c3-est').textContent = year ? 'Sentinel-1 estimate' : 'NISAR estimate';
    sum.textContent = `${CC.length} counties, ${year ? '2019' : '2026'}. Showing ${mix ? (year ? 'the Sentinel-1' : 'the NISAR') + ' estimate, with what farmers reported as white outlines' : 'what farmers reported to FSA'}. Tallest: ${top.name} County, ${top.st} (${pct(mix ? top[e] : top[f])}).`;
  };
  summary();

  /* hover (mouse) and tap (touch): the county under the pointer, with its numbers */
  let px = -1, py = -1, tap = false;
  const show = (x, y) => {
    const id = pickAt(x, y), c = C[id];
    hi = c && (c.t26 || c.t19) ? id : -1;
    if (!c) { tip.style.opacity = 0; return; }
    const t = year ? c.t19 : c.t26;
    tip.innerHTML = t ? `<b>${c.name} County, ${c.st}</b><br>FSA ${pct(year ? c.f19 : c.f26)} · ${year ? 'Sentinel-1' : 'NISAR'} ${pct(year ? c.e19 : c.e26)}` : `<b>${c.name} County, ${c.st}</b><br>not in this test`;
    tip.style.left = x + 'px'; tip.style.top = y + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip);
  };
  const xy = e => { const r = wrap.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };

  /* drag to turn (mouse and pen): heading with x, height angle with y. Touch keeps scrolling the page; a tap shows a county */
  let heading = -16, elev = 34, drag = null, auto = !reduceMotion;
  wrap.addEventListener('pointerdown', e => { if (e.pointerType === 'touch') return; auto = false; drag = { x: e.clientX, y: e.clientY, h: heading, el: elev }; wrap.setPointerCapture(e.pointerId); wrap.classList.add('grab'); });
  wrap.addEventListener('pointermove', e => {
    if (drag) { heading = drag.h - (e.clientX - drag.x) * .35; elev = cl(drag.el + (e.clientY - drag.y) * .25, 16, 72); tip.style.opacity = 0; return; }
    if (e.pointerType !== 'touch') [px, py] = xy(e);
  });
  const up = () => { drag = null; wrap.classList.remove('grab'); };
  wrap.addEventListener('pointerup', up); wrap.addEventListener('pointercancel', up);
  wrap.addEventListener('pointerleave', () => { if (!drag) { px = -1; tip.style.opacity = 0; hi = -1; } });
  wrap.addEventListener('click', e => { if (matchMedia('(hover: none)').matches) { [px, py] = xy(e); tap = true; } });

  /* frame: the columns rise once on screen, glide between views; the model turns slowly, like a turntable, until touched */
  let grow = false, gLin = reduceMotion ? 1 : 0, A = 0, Y = 0, last = '';
  new IntersectionObserver(es => { if (es[0].isIntersecting) grow = true; }, { threshold: .25 }).observe(wrap);
  const frame = (t, dt) => {
    const k = reduceMotion ? 1 : 1 - Math.exp(-dt * 5);
    if (grow && gLin < 1) gLin = Math.min(1, gLin + dt * .8);
    const G = 1 - Math.pow(1 - gLin, 3);
    A += (mix - A) * k; Y += (year - Y) * k; if (Math.abs(mix - A) < .002) A = mix; if (Math.abs(year - Y) < .002) Y = year;
    const sig = `${G.toFixed(4)} ${A.toFixed(4)} ${Y.toFixed(4)} ${hi}`;
    if (sig !== last) { write(A, Y, G); last = sig; }
    lids.material.opacity = .9 * cl((A - .35) / .65);
    if (auto) heading += dt * 2.6;
    // wide screens frame the whole model; narrow ones (phones) close in on the tested counties
    const asp = S.W / Math.max(1, S.H), half = Math.atan(Math.tan(camera.fov * Math.PI / 360) * asp), nar = cl((1.25 - asp) / .65);
    const fitW = lerp(lerp(1100, 1560, cl((asp - 1.25) / .8)), 620, nar), dist = fitW / 2 / Math.tan(half) * 1.08;
    target.lerpVectors(aim, aimT, nar);
    const a = heading * Math.PI / 180, e = elev * Math.PI / 180;
    camera.position.set(target.x - Math.sin(a) * Math.cos(e) * dist, target.y + Math.sin(e) * dist, target.z + Math.cos(a) * Math.cos(e) * dist);
    camera.up.set(0, 1, 0); camera.lookAt(target); camera.near = dist * .08; camera.far = dist * 6; camera.updateProjectionMatrix();
  };
  window.PPc3d = { S, THREE, C, topY, lidY, edges, lids, base, cols, get state() { return { A, Y, hi, heading, elev }; } };   // for checking the scene from the console
  write(0, 0, reduceMotion ? 1 : 0);
  await S.warm();
  S.run(frame, { after: () => { labels.place(); if (px >= 0 && (tap || !drag)) { show(px, py); tap = false; } } });
}
