/* Card 4 of simulate.html: a diagram of how the model is built (Will, Dec 16: "a clean diagram showing the links between the
   model's parts ... features, split thresholds, branches and leaf values, plus feature importance"; "keep it a visual only").
   Drawn flat and light, in WebGL with an orthographic camera that tilts a little when dragged, so the layers read as layers.

   LEFT AND MIDDLE: the real model, frozen. assets/sim/tree.js (window.PP_TREE, written by scripts/61_tree_diagram.py, which only
   READS data/processed/xgb_radar_v3.json): the share of the model's total gain of its top 8 of 107 inputs, the first 3 levels of
   tree 1 of 400 (input, threshold, yes and no branches) and, under them, the real leaf values of each deeper subtree. A thin
   line joins every input to the questions that use it. None of the page's sliders changes any of this, and the page does not
   run the model.
   RIGHT: the simple rule the page DOES run, which is a tree with one question (js/simcore.js). It is the only part that moves
   with the sliders: window.SimLast (simulate.js, at every redraw) gives the simulated area of card 3 and its settings.
   Nothing here feeds back into the page's numbers.
   Two layouts (Dec 17, for judges on phones): side by side on wide cards (900 x 560 units), and stacked on narrow ones
   (440 x 1340: the inputs as a list, the tree under them, the rule at the bottom), so a phone shows all of it at a
   readable size instead of half of it in a sideways-scrolling box. Text is drawn larger than before in both. */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const H = document.documentElement, sec = document.getElementById('sx-3d');
if (sec && H.classList.contains('has3dc')) {
  new IntersectionObserver((es, io) => { if (es[0].isIntersecting) { io.disconnect(); start().catch(e => { console.warn('model diagram:', e); sec.classList.add('no3d'); }); } },
    { rootMargin: '100% 0px' }).observe(sec);
} else if (sec) sec.classList.add('no3d');

const loadTree = () => window.PP_TREE ? Promise.resolve(window.PP_TREE) : new Promise((res, rej) => {
  const v = new URL(import.meta.url).searchParams.get('v'), s = document.createElement('script');
  s.src = 'assets/sim/tree.js' + (v ? '?v=' + v : ''); s.onload = () => res(window.PP_TREE); s.onerror = rej; document.head.appendChild(s);
});

async function start() {
  const P = await loadTree();
  const stage = sec.querySelector('.sx3d-stage'), canvas = sec.querySelector('.sx3d-c'), tip = sec.querySelector('.sx3d-tip');
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const SANS = getComputedStyle(document.body).fontFamily || 'system-ui, sans-serif', MONO = 'ui-monospace, "SF Mono", Menlo, monospace';
  const INK = '#f5f5f7', MUTE = '#98989d', QB = '#5ab0ff';   // dark, like the rest of the site (Dec 16)
  const tall = (sec.querySelector('.sx3d-scroll') || stage).clientWidth < 640;   // narrow card: stack the parts
  stage.classList.toggle('tall', tall);
  const DW = tall ? 440 : 900, DH = tall ? 1384 : 560, CY = tall ? -38 : 0;   // design size; CY: the middle of it
  const F = tall ? 1.24 : 1.1, FN = tall ? 1.12 : 1.05, FL = tall ? 1.08 : 1.1;   // text scale: labels, question boxes, the rule's answers

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); renderer.setClearColor(0x161617, 1);
  const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-DW / 2, DW / 2, DH / 2, -DH / 2, 1, 3000);
  cam.position.set(0, CY, 1200); cam.lookAt(0, CY, 0);
  scene.add(new THREE.AmbientLight(0xffffff, 2.45)); const key = new THREE.DirectionalLight(0xffffff, 1.1); key.position.set(-300, 420, 700); scene.add(key);

  /* draw on demand: a frame only when something changed or the camera is still gliding */
  let dirty = true, animUntil = 0, raf = 0, controls = null;
  const loop = now => { raf = 0; if (controls) controls.update(); if (dirty) { dirty = false; renderer.render(scene, cam); } if (now < animUntil || dirty) raf = requestAnimationFrame(loop); };
  const redraw = () => { dirty = true; if (!raf) raf = requestAnimationFrame(loop); };

  /* ---- text: a canvas per label, drawn at 3x so it stays crisp when the diagram is tilted ---- */
  const S = 3, font = p => `${p.italic ? 'italic ' : ''}${p.weight || 400} ${p.size}px ${p.mono ? MONO : SANS}`;
  function drawParts(ctx, parts, w, h, o) {
    const align = o.align || 'center', pad = o.pad || 0, lines = [];
    for (const p of parts) {
      ctx.font = font(p); let cur = '';
      for (const wd of p.t.split(' ')) { const t = cur ? cur + ' ' + wd : wd; if (ctx.measureText(t).width > w - 2 * pad && cur) { lines.push({ p, t: cur }); cur = wd; } else cur = t; }
      lines.push({ p, t: cur });
    }
    const lh = l => l.p.size * 1.28, total = lines.reduce((s, l) => s + lh(l), 0);
    let y = o.valign === 'top' ? pad : o.valign === 'bottom' ? h - pad - total : (h - total) / 2;
    ctx.textBaseline = 'top'; ctx.textAlign = align;
    for (const l of lines) {
      ctx.font = font(l.p); ctx.fillStyle = l.p.color || INK; if ('letterSpacing' in ctx) ctx.letterSpacing = l.p.ls || '0px';
      ctx.fillText(l.t, align === 'left' ? pad : align === 'right' ? w - pad : w / 2, y + (lh(l) - l.p.size) / 2); y += lh(l);
    }
  }
  function label(w, h, x, y, z, parts, o = {}) {
    const cv = document.createElement('canvas'); cv.width = Math.ceil(w * S); cv.height = Math.ceil(h * S);
    const ctx = cv.getContext('2d'), tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }));
    mesh.position.set(x, y, z); scene.add(mesh);
    const L = { mesh, set(ps) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height); ctx.scale(S, S); drawParts(ctx, ps, w, h, o); tex.needsUpdate = true; redraw(); } };
    L.set(parts); return L;
  }

  /* ---- shapes ---- */
  const rr = (w, h, r) => { const s = new THREE.Shape(), x = -w / 2, y = -h / 2; s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s; };
  const EDGE = 0x48484a, ACC = 0x64d2ff, PLATE = 0x2c2c2e, USED = 0x1d6fd0, UNUSED = 0x48484a, OTHER = 0x3a3a3c, hits = [];
  function plate(x, y, z, w, h, o = {}) {
    const depth = o.depth ?? 6, shape = rr(w, h, o.r ?? 8), mesh = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false }), new THREE.MeshLambertMaterial({ color: o.fill ?? PLATE }));
    mesh.position.set(x, y, z);
    const pts = shape.getPoints(6).map(p => new THREE.Vector3(p.x, p.y, depth + .15)), line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: o.edge ?? EDGE }));
    mesh.add(line); scene.add(mesh); mesh.userData = { line, front: z + depth + .4, w, h, ...(o.data || {}) };
    if (o.data) hits.push(mesh); return mesh;
  }
  const flat = (x, y, z, w, h, color) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ color })); m.scale.set(w, h, 1); m.position.set(x, y, z); scene.add(m); return m; };
  const polyline = (pts, color, op = 1) => { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color, transparent: true, opacity: op })); scene.add(l); return l; };
  const V = (x, y, z = 0) => new THREE.Vector3(x, y, z);

  /* ---- panels: the real model (frozen) and the rule this page runs (live) ---- */
  if (tall) {
    flat(0, 116, -30, 432, 1048, 0x1d1d1f); flat(0, -571, -30, 432, 310, 0x14202f);
    label(408, 20, 0, 624, -20, [{ t: 'THE REAL MODEL · saved file, frozen: no slider changes it', size: 10.5 * F, weight: 600, color: MUTE, ls: '.6px' }], { align: 'left' });
    label(408, 20, 0, -432, -20, [{ t: 'THE RULE THIS PAGE RUNS · live', size: 10.5 * F, weight: 600, color: QB, ls: '.6px' }], { align: 'left' });
  } else {
    flat(-100, 0, -30, 696, 552, 0x1d1d1f); flat(352, 0, -30, 196, 552, 0x14202f);
    label(460, 20, -208, 262, -20, [{ t: 'THE REAL MODEL · saved file, frozen: no slider changes it', size: 10.5 * F, weight: 600, color: MUTE, ls: '.8px' }], { align: 'left' });
    label(192, 30, 352, 256, -20, [{ t: 'THE RULE THIS PAGE RUNS · live', size: 10.5, weight: 600, color: QB, ls: '.3px' }], { align: 'center', valign: 'top' });
  }

  const split = s => { const i = s.lastIndexOf(', '); return i < 0 ? [s, ''] : [s.slice(0, i), s.slice(i + 2)]; };
  /* ---- inputs and their importance (left): bar length = share of the model's total gain ---- */
  // wide: name above its bar in a column on the left; tall: name on the left, bar to its right, one row each
  const used = new Set(P.nodes.map(n => n.f)), bars = {}, links = [], nodePlates = {};
  const barX0 = tall ? -6 : -434, BARK = tall ? 800 : 560, ROW = tall ? 44 : 46, ROW0 = tall ? 566 : 212, labX = tall ? -112 : -346, labW = tall ? 200 : 176;
  label(tall ? 408 : 290, 18, tall ? 0 : -289, tall ? 598 : 238, -20, [{ t: `INPUTS · TOP 8 OF ${P.inputs}, BY SHARE OF GAIN`, size: 9.5 * F, weight: 600, color: MUTE, ls: '.5px' }], { align: 'left' });
  const rows = P.importance.map(i => ({ ...i, key: i.f })).concat([{ f: null, key: 'other', name: `${P.other_n} other inputs`, share: P.other_share }]);
  rows.forEach((r, i) => {
    const y = ROW0 - i * ROW, w = Math.max(4, r.share * BARK), on = r.f && used.has(r.f), nUse = r.f ? P.nodes.filter(n => n.f === r.f).length : 0;
    const nm = r.f ? split(r.name) : [r.name, ''];
    label(labW, 36, labX, y - 6, -19, nm[1] ? [{ t: nm[0], size: 10.5 * F, color: MUTE }, { t: nm[1], size: 12 * F, weight: 600 }] : [{ t: nm[0], size: 12 * F, weight: 600 }], { align: 'left', valign: r.f ? 'bottom' : 'top' });
    if (!r.f) {   // the rest of the inputs: one line of text, not a bar (their 63% together would swamp the others)
      label(labW, 18, tall ? barX0 + 100 : labX, tall ? y - 14 : y - 26, -19, [{ t: `${(r.share * 100).toFixed(1)}% together`, size: 11 * F, mono: true, color: MUTE }], { align: 'left' });
      bars[r.key] = flat(-9999, 0, 24, 1, 1, OTHER); bars[r.key].userData = { f: null, key: 'other' }; return;
    }
    const by = tall ? y - 14 : y - 31;
    const b = flat(barX0 + w / 2, by, 24, w, tall ? 11 : 9, on ? USED : UNUSED);
    b.userData = { kind: 'bar', f: r.f, key: r.key, tip: `<b>${r.name}</b><br>${(r.share * 100).toFixed(1)}% of the model’s total gain${nUse ? `<br>asked about in ${nUse} of the 7 questions shown` : ''}` };
    bars[r.key] = b; hits.push(b);
    label(60, 18, barX0 + w + 34, by, -19, [{ t: (r.share * 100).toFixed(1) + '%', size: 12 * F, mono: true, color: MUTE }], { align: 'left' });
  });

  /* ---- tree 1: three levels of questions in full, then each deeper subtree as its real leaf values ---- */
  const NW = tall ? 100 : 120, NH = tall ? 90 : 72, X2 = tall ? [-162, -54, 54, 162] : [-183, -61, 61, 183];
  const YL = tall ? [92, -30, -152] : [180, 68, -44], YS = tall ? -276 : -152;
  label(tall ? 408 : 380, 18, 0, tall ? 160 : 238, -20, [{ t: `TREE 1 OF ${P.trees} · FIRST 3 LEVELS, THEN ITS LEAVES`, size: 9.5 * F, weight: 600, color: MUTE, ls: '.5px' }], { align: tall ? 'left' : 'center' });
  const pos = {};
  const lvl2 = P.nodes.filter(n => n.lvl === 2), lvl1 = P.nodes.filter(n => n.lvl === 1), root = P.nodes.find(n => n.lvl === 0);
  lvl2.forEach((n, k) => { pos[n.id] = [X2[k], YL[2]]; });
  lvl1.forEach(n => { pos[n.id] = [(pos[n.yes][0] + pos[n.no][0]) / 2, YL[1]]; });
  pos[root.id] = [(pos[root.yes][0] + pos[root.no][0]) / 2, YL[0]];
  const dbText = n => `${n.t < 0 ? '−' : ''}${Math.abs(n.t).toFixed(2)}${n.unit ? ' ' + n.unit : ''}`;
  P.nodes.forEach(n => {
    const [x, y] = pos[n.id], [fam, when] = split(n.name), nUse = P.nodes.filter(m => m.f === n.f).length;
    const pl = plate(x, y, 0, NW, NH, { data: { kind: 'node', f: n.f, id: n.id, tip: `<b>${n.name}</b><br>question: below ${dbText(n)}?<br>yes goes left, no goes right<br>gain ${Math.round(n.gain).toLocaleString('en-US')} · covers ${Math.round(n.cover).toLocaleString('en-US')} training fields<br>this input is asked about in ${nUse} of the 7 questions shown` } });
    nodePlates[n.id] = pl;
    label(NW - 6, NH - 4, x, y, pl.userData.front, [{ t: fam, size: 11 * FN, color: MUTE }, { t: when, size: 12 * FN, weight: 600 }, { t: `below ${dbText(n)}?`, size: 12 * FN, mono: true, weight: 600, color: QB }]);
  });
  const branch = (a, b, yes, topOff, botOff = NH / 2) => {
    const [ax, ay] = a, [bx, by] = b, my = (ay - botOff + by + topOff) / 2;
    polyline([V(ax, ay - botOff, 3), V(ax, my, 3), V(bx, my, 3), V(bx, by + topOff, 3)], 0x6e6e73);
    label(30, 16, ax + (bx < ax ? -17 : 17), my + 9, 4, [{ t: yes ? 'yes' : 'no', size: 9.5 * F, italic: true, color: MUTE }]);
  };
  P.nodes.filter(n => n.lvl < 2).forEach(n => { branch(pos[n.id], pos[n.yes], true, NH / 2); branch(pos[n.id], pos[n.no], false, NH / 2); });
  const SW = tall ? 46 : 54, SH = tall ? 56 : 60, kmax = .65, lv = k => k > 1 ? 'leaves' : 'leaf';
  P.stubs.forEach(s => {
    const [px, py] = pos[s.parent], x = px + (s.side === 'yes' ? -1 : 1) * (tall ? 26 : 30);
    branch([px, py], [x, YS], s.side === 'yes', SH / 2);
    const nl = s.leaves.length, vals = s.leaves.map(v => v.toFixed(2).replace('-', '−')).join(', ');
    const pl = plate(x, YS, 0, SW, SH, { r: 6, fill: 0x232325, data: { kind: 'stub', tip: `<b>${nl} ${lv(nl)}</b>, ${s.splits} more question${s.splits === 1 ? '' : 's'} below<br>leaf values: ${vals}<br>up raises the field’s chance, down lowers it` } });
    const z = pl.userData.front, bw = Math.min(9, (SW - 10) / nl - 2), gap = (SW - 8) / nl;
    flat(x, YS, z, SW - 10, .8, 0x48484a);
    s.leaves.forEach((v, i) => { const h = Math.max(1.2, Math.abs(v) / kmax * (SH / 2 - 6)); flat(x - (SW - 8) / 2 + gap * (i + .5), YS + Math.sign(v || 1) * h / 2, z + .2, bw, h, v >= 0 ? 0xbf5af2 : 0x2997ff); });
    label(SW + 6, 16, x, YS - SH / 2 - 11, 4, [{ t: `${nl} ${lv(nl)}`, size: 9.5 * (tall ? 1.05 : F), color: MUTE }]);
  });
  label(tall ? 412 : 600, tall ? 76 : 48, tall ? 0 : -100, tall ? -374 : -238, -20, [{ t: `A field’s chance = logistic( starting score + its leaf value in tree 1 + … + its leaf value in tree ${P.trees} ). Starting chance ${(P.base * 100).toFixed(1)}%. Each small chart is one subtree’s real leaf values: violet bars raise the chance, blue ones lower it.`, size: 10.5 * F, color: MUTE }], { align: 'left', valign: 'top' });

  /* ---- links: every input to the questions that use it (drawn behind the boxes) ---- */
  if (!tall) P.nodes.forEach(n => {
    const bar = bars[n.f] || bars.other, bx = bar.position.x + bar.scale.x / 2, by = bar.position.y, [nx, ny] = pos[n.id], lx = nx - NW / 2;
    const c = new THREE.CubicBezierCurve3(V(bx + 66, by, 24), V(bx + 140, by, 8), V(lx - 70, ny, -8), V(lx, ny, 2));
    links.push({ line: polyline(c.getPoints(36), 0x5a6b85, .3), f: n.f, id: n.id });
  });

  /* ---- the rule this page runs: one question, two answers; live ---- */
  const rule = {};
  function ruleTree(key, RX, y0, parts0, title) {
    const sp = plate(RX, y0, 12, 164, 62, { edge: 0x2f5f99, data: { kind: 'rule', tip: title } });
    const ly = y0 - 96, T = { split: label(158, 58, RX, y0, sp.userData.front, parts0) };
    const mk = (x, name) => {
      const pl = plate(x, ly, 12, 84, 52, { edge: 0x2f5f99, data: { kind: 'leaf', tip: '' } }), z = pl.userData.front;
      const lab = label(80, 36, x, ly + 6, z, [{ t: name, size: 11 * FL, weight: 600 }]);
      flat(x, ly - 17, z, 68, 6, 0x3a3a3c); const violet = flat(x, ly - 17, z + .2, 1, 6, 0xbf5af2); violet.userData.x0 = x - 34;
      return { pl, lab, violet, x };
    };
    T.yes = mk(RX - 46, 'Flagged'); T.no = mk(RX + 46, 'Not flagged');
    for (const [leaf, yes] of [[T.yes, true], [T.no, false]]) {
      const my = (y0 - 31 + ly + 26) / 2; polyline([V(RX, y0 - 31, 15), V(RX, my, 15), V(leaf.x, my, 15), V(leaf.x, ly + 26, 15)], 0x4f86c6);
      label(30, 16, RX + (yes ? -30 : 30), my + 9, 16, [{ t: yes ? 'yes' : 'no', size: 9.5 * F, italic: true, color: QB }]);
    }
    rule[key] = T;
  }
  const qLine = t => ({ t, size: 12.5 * FN, weight: 600, mono: true, color: QB });
  const R = tall ? { nb: [-110, -516], ab: [110, -516], one: [0, -460], note: [0, -680, 412, 44] } : { nb: [352, 160], ab: [352, -32], one: [352, 232], note: [352, -218, 180, 60] };
  ruleTree('nb', R.nb[0], R.nb[1], [{ t: 'Echo vs its area’s median', size: 11 * F }, qLine('below −3 dB?')], '<b>The neighbor rule: one question</b><br>is the field’s July echo more than T below the median of its own area?');
  ruleTree('ab', R.ab[0], R.ab[1], [{ t: 'Echo vs the year’s median, offset', size: 10 * F }, qLine('below −3 dB?')], '<b>The fixed-level rule: one question</b><br>is the field’s July echo, plus this area’s offset, more than T below the year’s median for normal fields?');
  label(tall ? 408 : 180, 18, R.one[0], R.one[1], -20, [{ t: 'one question, two answers', size: 10 * F, color: MUTE }], { valign: 'top', align: tall ? 'left' : 'center' });
  const rnote = label(R.note[2], R.note[3], R.note[0], R.note[1], -20, [{ t: ' ', size: 10 * F, color: MUTE }], { valign: 'top', align: tall ? 'left' : 'center' });

  const sub = sec.querySelector('#sx3-t');
  function apply(d) {
    if (!d) return;
    const n = d.hv.length, T = d.T, ql = `below −${T} dB?`;
    let nbF = 0, nbHit = 0, abF = 0, abHit = 0, un = 0;
    for (let i = 0; i < n; i++) {
      if (d.isU[i]) un++;
      if (d.hv[i] - d.m < -T) { nbF++; if (d.isU[i]) nbHit++; }
      if (d.hv[i] + d.off < -T) { abF++; if (d.isU[i]) abHit++; }
    }
    const off = `${d.off >= 0 ? '+' : '−'}${Math.abs(d.off).toFixed(1)} dB`;
    rule.nb.split.set([{ t: 'Echo vs its area’s median', size: 11 * F }, qLine(ql)]);
    rule.ab.split.set([{ t: `Echo vs the year’s median, offset ${off}`, size: 10 * F }, qLine(ql)]);
    const leaf = (L, name, cnt, hit) => {
      L.lab.set([{ t: name, size: 11 * FL, weight: 600 }, { t: `${cnt} of ${n}`, size: 11 * FL, mono: true, color: MUTE }]);
      L.violet.scale.x = Math.max(.001, 68 * (cnt ? hit / cnt : 0)); L.violet.position.x = L.violet.userData.x0 + L.violet.scale.x / 2;
      L.pl.userData.tip = `<b>${name}</b>: ${cnt} of ${n} fields<br>${hit} truly unplanted (violet), ${cnt - hit} planted`;
    };
    leaf(rule.nb.yes, 'Flagged', nbF, nbHit); leaf(rule.nb.no, 'Not flagged', n - nbF, un - nbHit);
    leaf(rule.ab.yes, 'Flagged', abF, abHit); leaf(rule.ab.no, 'Not flagged', n - abF, un - abHit);
    rnote.set([{ t: `The boxes count the one area of card 3 (${n} fields, ${un} truly unplanted). The charts above average ${d.r} simulated areas.`, size: 10 * F, color: MUTE }]);
    if (sub) sub.innerHTML = `The rule in the blue panel is the one tree that moves. For the simulated area in card 3 (<b>${n} fields</b> from ${d.pool}, ${un} truly unplanted) its question, “is the echo more than <b>${T} dB</b> below the area’s median?”, sends <b>${nbF}</b> fields to “flagged”: ${nbHit} were unplanted and ${nbF - nbHit} were false alarms, and ${un - nbHit} unplanted fields were missed.`;
    redraw();
  }

  /* ---- hover: light up an input and the questions that use it, and say what a part is ---- */
  function light(f) {
    for (const l of links) { const on = f && l.f === f; l.line.material.color.setHex(on ? ACC : 0x5a6b85); l.line.material.opacity = f ? (on ? 1 : .1) : .3; }
    for (const id in nodePlates) { const pl = nodePlates[id], on = f && pl.userData.f === f; pl.userData.line.material.color.setHex(on ? ACC : EDGE); pl.material.color.setHex(on ? 0x1b3a5e : PLATE); }
    for (const k in bars) { const b = bars[k]; b.material.color.setHex(f && b.userData.f === f ? ACC : (b.userData.f && used.has(b.userData.f)) ? USED : b.userData.f ? UNUSED : OTHER); }
    redraw();
  }
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  let hov = null;
  function pick(e) {
    const r = canvas.getBoundingClientRect(); ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, cam);
    const h = ray.intersectObjects(hits, false)[0], o = h ? h.object : null;
    if (o !== hov) { hov = o; light(o && o.userData.f || null); }
    if (o && o.userData.tip) {
      tip.innerHTML = o.userData.tip; tip.style.opacity = 1;
      const sr = stage.getBoundingClientRect(), x = Math.min(Math.max(e.clientX - sr.left, 120), sr.width - 120), y = e.clientY - sr.top;
      tip.style.left = x + 'px'; tip.style.top = (y < 110 ? y + 20 : y - 12) + 'px'; tip.style.transform = y < 110 ? 'translate(-50%,0)' : 'translate(-50%,-100%)';
    } else tip.style.opacity = 0;
  }
  canvas.addEventListener('pointermove', pick); canvas.addEventListener('pointerdown', pick);
  canvas.addEventListener('pointerleave', () => { hov = null; light(null); tip.style.opacity = 0; });

  /* ---- camera: a flat view that tilts a little when dragged (mouse only; on a touch screen the diagram scrolls sideways) ---- */
  if (fine) {
    controls = new OrbitControls(cam, canvas); controls.target.set(0, CY, 0); controls.enableZoom = false; controls.enablePan = false; controls.enableDamping = true; controls.dampingFactor = .12;
    controls.minAzimuthAngle = -.5; controls.maxAzimuthAngle = .5; controls.minPolarAngle = 1.2; controls.maxPolarAngle = 1.95; controls.rotateSpeed = .6;
    controls.addEventListener('change', () => { animUntil = performance.now() + 900; redraw(); });
  }
  const fit = () => {
    const W = Math.max(300, stage.clientWidth), Hh = Math.max(200, stage.clientHeight); renderer.setSize(W, Hh, false);
    const k = Math.max(DW / W, DH / Hh) * 1.015; cam.left = -W * k / 2; cam.right = W * k / 2; cam.top = Hh * k / 2; cam.bottom = -Hh * k / 2; cam.updateProjectionMatrix(); redraw();
  };
  new ResizeObserver(fit).observe(stage);
  window.addEventListener('sim:cell', () => apply(window.SimLast));
  apply(window.SimLast); fit(); redraw();
}
