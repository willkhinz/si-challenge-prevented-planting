/* Every Dickey County field in 3D (Will, Dec 4: "one part where it's like a fully immersive 3D graph ... of the model").
   Data: assets/model3d.js (window.PP_MODEL3D, written by scripts/54_model_assets.py): each field's leaf echo vs its
   neighbors on May 23 (x) and Jul 22 (z), the chance from the model which never saw Dickey County (p), the camera label
   (l: 1 unplanted, 0 planted, -1 none) and acres; the walk-through field's path through tree 1.
   Scroll drives four scenes: the fields flat on the floor; tree 1's cuts closing in on the walk-through field; the dots
   rising to the model's chance; the camera's unplanted list lighting up. Then the reader can drag it round. */
import * as THREE from 'three';

const H = document.documentElement, sec = document.getElementById('m3d');
const VER = new URL(import.meta.url).searchParams.get('v');
const webgl = () => { try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'))); } catch (e) { return false; } };

if (sec && H.classList.contains('has3d')) {
  if (!webgl()) H.classList.remove('has3d');
  else new IntersectionObserver((es, io) => { if (es[0].isIntersecting) { io.disconnect(); start().catch(e => { console.warn('3D model view:', e); H.classList.remove('has3d'); }); } },
    { rootMargin: '150% 0px' }).observe(sec);
}

const load = () => window.PP_MODEL3D ? Promise.resolve(window.PP_MODEL3D) : new Promise((res, rej) => {
  const s = document.createElement('script'); s.src = 'assets/model3d.js' + (VER ? '?v=' + VER : ''); s.onload = () => res(window.PP_MODEL3D); s.onerror = rej; document.head.appendChild(s);
});
const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ramp = (p, a, b) => cl((p - a) / (b - a));
const ease = t => t * t * (3 - 2 * t);

async function start() {
  const D = await load(), N = D.n, XS = D.xs || 10;   // x, z stored in 1/XS dB
  let lastKey = '';   // what the last drawn frame showed; '' = draw the next frame whatever happens
  let boxes = [], boxFor = null;   // the caption and colour key on screen, which labels keep clear of (px within the picture)
  const stick = sec.querySelector('.m3d-stick'), canvas = sec.querySelector('.m3d-c'), labBox = sec.querySelector('.m3d-lab');
  const caps = [...sec.querySelectorAll('.h3d-cap')], keys = [...sec.querySelectorAll('.m3d-key span')], tip = sec.querySelector('.m3d-tip');
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;

  /* ---- space: 1 dB = S units; the floor spans the middle 98% of fields (outliers sit on its edge) */
  const S = 6, HGT = 44, X0 = -6, X1 = 9.5, Z0 = -7, Z1 = 6.5;
  const wx = db => cl(db, X0, X1) * S, wz = db => -cl(db, Z0, Z1) * S;        // Jul 22 "stronger" runs away from the reader
  const CX = (X0 + X1) / 2 * S, CZ = -(Z0 + Z1) / 2 * S, DX = wx(1.2), DZ = wz(-.3);   // floor middle; the cloud's middle

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' });
  renderer.setClearColor(0x000000, 1);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(36, 1, 1, 3000);

  /* ---- the fields: one point each, risen and coloured in the shader */
  const pos = new Float32Array(N * 3), aP = new Float32Array(N), aL = new Float32Array(N), aS = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    pos[i * 3] = wx(D.x[i] / XS); pos[i * 3 + 2] = wz(D.z[i] / XS);
    aP[i] = D.p[i] / 1000; aL[i] = D.l[i]; aS[i] = .55 + .42 * Math.sqrt(Math.min(640, D.a[i]) / 80);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aP', new THREE.BufferAttribute(aP, 1));
  g.setAttribute('aL', new THREE.BufferAttribute(aL, 1)); g.setAttribute('aS', new THREE.BufferAttribute(aS, 1));
  const U = { uRise: { value: 0 }, uRamp: { value: 0 }, uLab: { value: 0 }, uScale: { value: 1 }, uH: { value: HGT },
    uBox: { value: new THREE.Vector4(-1e4, 1e4, -1e4, 1e4) }, uBoxOn: { value: 0 }, uHi: { value: -1 }, uEx: { value: -1 } };
  const pts = new THREE.Points(g, new THREE.ShaderMaterial({
    uniforms: U, transparent: true, depthWrite: false,
    vertexShader: `
      attribute float aP; attribute float aL; attribute float aS;
      uniform float uRise, uRamp, uLab, uScale, uH, uBoxOn, uHi, uEx; uniform vec4 uBox;
      varying vec3 vC; varying float vA;
      vec3 rampC(float p) { vec3 a = vec3(.11,.227,.42), b = vec3(.039,.518,1.), c = vec3(.549,.863,1.);
        return p < .5 ? mix(a, b, p * 2.) : mix(b, c, (p - .5) * 2.); }
      void main() {
        float r = clamp((uRise - (1. - aP) * .45) / .55, 0., 1.); r = r * r * (3. - 2. * r);   // likeliest first
        vec3 p = position; p.y = aP * uH * r + .15;
        vec3 c = mix(vec3(.62, .62, .65), rampC(aP), uRamp);
        vec3 lab = aL > .5 ? vec3(.392, .824, 1.) : (aL < -.5 ? vec3(.30, .30, .33) : vec3(.24, .24, .27));
        c = mix(c, lab, uLab);
        float a = mix(.8, aL > .5 ? 1. : .5, uLab);
        bool inBox = position.x >= uBox.x && position.x <= uBox.y && position.z >= uBox.z && position.z <= uBox.w;
        a *= mix(1., inBox ? 1. : .16, uBoxOn);
        float id = float(gl_VertexID); bool hi = id == uHi || id == uEx;   // the pointed dot; the walk-through field
        float big = hi ? 2.4 : 1.;
        if (hi) { c = vec3(1.); a = 1.; }
        vC = c; vA = a;
        vec4 mv = modelViewMatrix * vec4(p, 1.);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = max(1.5, aS * big * uScale / -mv.z);
      }`,
    fragmentShader: `
      varying vec3 vC; varying float vA;
      void main() { vec2 d = gl_PointCoord - .5; float r = length(d); if (r > .5) discard;
        gl_FragColor = vec4(vC, vA * smoothstep(.5, .36, r)); }`,
  }));
  pts.renderOrder = 3; scene.add(pts);

  /* ---- floor: a grid every 2 dB, the neighbors' lines (0 dB) dashed */
  const lines = (segs, color, opacity, dashed) => {
    const gg = new THREE.BufferGeometry().setFromPoints(segs.flat().map(([x, y, z]) => new THREE.Vector3(x, y, z)));
    const m = dashed ? new THREE.LineDashedMaterial({ color, transparent: true, opacity, dashSize: 1.6, gapSize: 1.2, depthWrite: false })
                     : new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthWrite: false });
    const l = new THREE.LineSegments(gg, m); if (dashed) l.computeLineDistances(); scene.add(l); return l;
  };
  const grid = [];
  for (let v = -6; v <= 9; v += 2) grid.push([[wx(v), 0, wz(Z0)], [wx(v), 0, wz(Z1)]]);
  for (let v = -6; v <= 6; v += 2) grid.push([[wx(X0), 0, wz(v)], [wx(X1), 0, wz(v)]]);
  const gridL = lines(grid, 0xffffff, .07);
  const zeroL = lines([[[wx(0), .05, wz(Z0)], [wx(0), .05, wz(Z1)]], [[wx(X0), .05, wz(0)], [wx(X1), .05, wz(0)]]], 0xffffff, .38, true);
  const yAxis = lines([[[wx(X0), 0, wz(Z0)], [wx(X0), HGT, wz(Z0)]], ...[.5, 1].map(f => [[wx(X0), HGT * f, wz(Z0)], [wx(X0) + 2.4, HGT * f, wz(Z0)]])], 0xffffff, 0);

  /* ---- tree 1's cuts for the walk-through field: a wall per question about these two clues, inside the part of the
     floor the earlier answers left (axis-aligned, as a decision tree's splits are) */
  const ex = D.ex, exP = new THREE.Vector3(pos[ex.i * 3], 0, pos[ex.i * 3 + 2]);
  let reg = { x0: wx(X0), x1: wx(X1), z0: wz(Z1), z1: wz(Z0) };   // world bounds (z0 < z1)
  const walls = [];
  ex.steps.forEach(st => {
    if (!st.f) return;
    const r = { ...reg }, wallH = 26;
    let geo, w;
    if (st.f === 'x') { const x = wx(st.t); w = r.z1 - r.z0; geo = new THREE.PlaneGeometry(w, wallH); geo.rotateY(Math.PI / 2); geo.translate(x, wallH / 2, (r.z0 + r.z1) / 2);
      if (st.a === 'yes') reg.x1 = x; else reg.x0 = x; }
    else { const z = wz(st.t); w = r.x1 - r.x0; geo = new THREE.PlaneGeometry(w, wallH); geo.translate((r.x0 + r.x1) / 2, wallH / 2, z);
      if (st.a === 'yes') reg.z0 = z; else reg.z1 = z; }        // "below t dB" on Jul 22 = nearer the reader (larger world z)
    const fill = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0x2997ff, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: 0x64d2ff, transparent: true, opacity: 0, depthWrite: false }));
    geo.computeBoundingSphere(); fill.renderOrder = edge.renderOrder = 4; scene.add(fill, edge); walls.push({ fill, edge, st, on: 0, mid: geo.boundingSphere.center.clone().setY(wallH + 2.5) });
  });
  const box = new THREE.Mesh(new THREE.PlaneGeometry(reg.x1 - reg.x0, reg.z1 - reg.z0).rotateX(-Math.PI / 2).translate((reg.x0 + reg.x1) / 2, .02, (reg.z0 + reg.z1) / 2),
    new THREE.MeshBasicMaterial({ color: 0x2997ff, transparent: true, opacity: 0, depthWrite: false }));
  scene.add(box);
  const RC = new THREE.Vector3((reg.x0 + reg.x1) / 2, 0, (reg.z0 + reg.z1) / 2);

  /* ---- labels (HTML, placed on the projected points each frame) */
  const L = []; let curWall = -1;
  // txt can be [laptop, phone]; dy moves the label off its point (px, + is down)
  const label = (txt, at, cls, show, dy = 0) => { const e = document.createElement('span'); if (cls) e.className = cls; labBox.appendChild(e);
    L.push({ e, at, show, dy, txt: [].concat(txt), o: -1, w: 0 }); };
  const setTexts = () => L.forEach(l => { const t = W < 600 && l.txt[1] ? l.txt[1] : l.txt[0]; if (l.e.textContent !== t) l.e.textContent = t; l.w = 0; });
  const floorOn = p => (1 - .85 * ramp(p, .22, .26) * (1 - ramp(p, .46, .5))) * (1 - .55 * ramp(p, .5, .6));
  label(['May 23: stronger leaf echo than neighbors', 'May 23: stronger echo'], new THREE.Vector3(wx(X1) + 2, 0, wz(0)), 't', floorOn);
  label('weaker', new THREE.Vector3(wx(X0) - 2, 0, wz(0)), '', floorOn);
  label(['Jul 22: stronger than neighbors', 'Jul 22: stronger echo'], new THREE.Vector3(wx(0), 0, wz(Z1) - 2), 't', floorOn);
  label(['weaker (less crop)', 'weaker'], new THREE.Vector3(wx(0), 0, wz(Z0) + 2.5), '', floorOn);
  label('same as the neighbors', new THREE.Vector3(wx(0) + 1, 0, wz(0) + 1), '', p => .8 * (1 - ramp(p, .2, .26)));
  [-4, 4, 8].forEach(v => label((v > 0 ? '+' : '−') + Math.abs(v) + ' dB', new THREE.Vector3(wx(v), 0, wz(Z0) + 2.5), '', p => .8 * floorOn(p)));
  label('Chance never planted', new THREE.Vector3(wx(X0), HGT + 3.5, wz(Z0)), 't', p => ramp(p, .52, .6));
  label('100%', new THREE.Vector3(wx(X0) + 5, HGT, wz(Z0)), '', p => ramp(p, .52, .6));
  label('50%', new THREE.Vector3(wx(X0) + 4.5, HGT / 2, wz(Z0)), '', p => ramp(p, .52, .6));
  walls.forEach((w, k) => label(`${k + 1} · ${w.st.f === 'x' ? 'May 23' : 'Jul 22'} below ${w.st.t > 0 ? '+' : '−'}${Math.abs(w.st.t).toFixed(1)} dB? ${w.st.a === 'yes' ? 'Yes' : 'No'}`,
    w.mid, 't', () => (k === curWall ? w.on : 0)));
  label('the field from the walk-through', exP.clone().setY(2), 't', p => ramp(p, .3, .34) * (1 - ramp(p, .46, .5)), 22);

  /* ---- camera path: [progress, position offset from target, target]; drag adds a turn */
  const K = [
    [0, [0, 168, 58], [DX, 0, DZ]],
    [.18, [-14, 150, 76], [DX, 0, DZ]],
    [.3, [26, 118, 92], [RC.x - 8, 0, RC.z - 8]],
    [.43, [44, 96, 96], [RC.x - 4, 0, RC.z - 6]],
    [.56, [104, 74, 120], [CX, 12, CZ]],
    [.72, [128, 56, 66], [CX, 14, CZ]],
    [.88, [-76, 62, 128], [CX, 14, CZ]],
    [1, [-112, 58, 92], [CX, 14, CZ]],
  ];
  const lerp = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  // offsets go between keys round the target (turn, height angle, distance), so a swing to the other side never cuts
  // through the cloud and comes in close
  const sph = ([x, y, z]) => [Math.atan2(x, z), Math.atan2(y, Math.hypot(x, z)), Math.hypot(x, y, z)];
  const KS = K.map(k => sph(k[1]));
  const camAt = p => { let i = 0; while (i < K.length - 2 && p > K[i + 1][0]) i++; const [p0, , t0] = K[i], [p1, , t1] = K[i + 1], t = ease(ramp(p, p0, p1));
    const [a0, e0, r0] = KS[i], [a1, e1, r1] = KS[i + 1]; let da = a1 - a0; da -= Math.round(da / (2 * Math.PI)) * 2 * Math.PI;
    const a = a0 + da * t, e = e0 + (e1 - e0) * t, r = r0 + (r1 - r0) * t;
    return { o: [Math.sin(a) * Math.cos(e) * r, Math.sin(e) * r, Math.cos(a) * Math.cos(e) * r], t: lerp(t0, t1, t) }; };

  /* ---- size */
  let W = 1, Hh = 1, fit = 1;
  const size = () => { W = stick.clientWidth; Hh = stick.clientHeight; renderer.setPixelRatio(Math.min(devicePixelRatio || 1, W < 760 ? 1.75 : 2)); renderer.setSize(W, Hh, false);
    // the picture sits right of the captions on laptops (further right and a little up on short, wide screens), above them on phones
    const wide = W >= 834 ? ramp(W / Hh, 1.6, 2) : 0;
    cam.aspect = W / Hh; cam.setViewOffset(W, Hh, W >= 834 ? -W * (.13 + .06 * wide) : 0, W < 834 ? Hh * .13 : Hh * .07 * wide, W, Hh); cam.updateProjectionMatrix(); fit = Math.pow(Math.max(1, 1.35 / cam.aspect), .85);
    U.uScale.value = Hh * renderer.getPixelRatio() / (2 * Math.tan(cam.fov * Math.PI / 360)); setTexts(); lastKey = ''; boxFor = null; };
  addEventListener('resize', size); size();
  canvas.addEventListener('webglcontextrestored', () => { lastKey = ''; });   // three.js rebuilds; draw again

  /* ---- drag to turn (mouse and pen; touch keeps scrolling the page) */
  let yaw = 0, pitch = 0, tyaw = 0, tpitch = 0, drag = null, auto = 0;
  canvas.addEventListener('pointerdown', e => { if (e.pointerType === 'touch') return; drag = { x: e.clientX, y: e.clientY, yaw: tyaw, pitch: tpitch }; canvas.setPointerCapture(e.pointerId); canvas.classList.add('grab');
    hideTip(); });   // the dot would turn away from its tip
  canvas.addEventListener('pointermove', e => { if (drag) { tyaw = drag.yaw - (e.clientX - drag.x) * .006; tpitch = cl(drag.pitch + (e.clientY - drag.y) * .004, -.35, .5); } else if (e.pointerType !== 'touch') pick(e); });
  const up = () => { drag = null; canvas.classList.remove('grab'); };
  canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerleave', () => { if (!drag) hideTip(); });
  canvas.addEventListener('click', e => { if (!fine) pick(e); });

  /* ---- pointing at a dot: nearest projected field within 14 px. The tip sits on its dot and follows it while the
     picture moves (scroll, the slow turn at the end); it closes once the reader has scrolled on into another part */
  const v = new THREE.Vector3(), LBL = { 1: 'On the camera’s unplanted list', 0: 'On the camera’s planted list', '-1': 'The camera couldn’t call it' };
  let riseNow = 0, tipI = -1, tipP = 0;
  const onScreen = i => { const rr = ease(cl((riseNow - (1 - aP[i]) * .45) / .55));   // where field i is drawn now, in px (null: behind the camera)
    v.set(pos[i * 3], aP[i] * HGT * rr, pos[i * 3 + 2]).project(cam); return v.z > 1 ? null : [(v.x + 1) / 2 * W, (1 - v.y) / 2 * Hh]; };
  function hideTip() { tipI = -1; tip.style.opacity = 0; }
  function placeTip() {
    if (tipI < 0) return;
    const at = onScreen(tipI);
    if (!at || at[0] < 0 || at[0] > W || at[1] < 0 || at[1] > Hh) return hideTip();
    tip.style.left = at[0].toFixed(1) + 'px'; tip.style.top = (at[1] - 4).toFixed(1) + 'px'; window.PPkeep && PPkeep(tip);
  }
  function pick(e) {
    const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top; let best = -1, bd = 196;
    for (let i = 0; i < N; i++) { const at = onScreen(i); if (!at) continue;
      const d = (at[0] - mx) ** 2 + (at[1] - my) ** 2; if (d < bd) { bd = d; best = i; } }
    if (best < 0) return hideTip();
    if (best !== tipI) tip.innerHTML = `<b>${D.a[best]} acres · ${pct(D.p[best])} chance never planted</b><br>May 23 ${fmt(D.x[best])} · Jul 22 ${fmt(D.z[best])} vs neighbors<br>${LBL[D.l[best]]}`;   // three short lines: fits a 360 px phone
    tipI = best; tipP = prog(); tip.style.opacity = 1; placeTip();
  }
  const pct = q => q < 1 ? 'under 0.1%' : (q / 10).toFixed(q < 10 ? 1 : 0) + '%';   // q in thousandths; 0 is a rounded small chance, not a certainty
  const fmt = t => { const r = Math.round(t / XS * 10) / 10; return (r > 0 ? '+' : r < 0 ? '−' : '') + Math.abs(r).toFixed(1) + ' dB'; };

  const rel = e => { let x = 0, y = 0; for (let n = e; n && n !== stick; n = n.offsetParent) { x += n.offsetLeft; y += n.offsetTop; } return [x, y]; };
  const boxOf = el => { let b = null;   // layout box (reveal animations don't move it) of what el shows, padded 10 px
    for (const c of el.classList.contains('h3d-cap') ? el.children : [el]) { if (!c.offsetWidth) continue; const [x, y] = rel(c);
      b = b ? [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + c.offsetWidth), Math.max(b[3], y + c.offsetHeight)] : [x, y, x + c.offsetWidth, y + c.offsetHeight]; }
    return b && [b[0] - 10, b[1] - 10, b[2] + 10, b[3] + 10]; };

  /* ---- each frame */
  const prog = () => { const r = sec.getBoundingClientRect(); return cl(-r.top / Math.max(1, r.height - innerHeight)); };
  const tgt = new THREE.Vector3();
  // one loop at a time (the observer's first report used to start a second one when the page opened on this section)
  let on = true, lastT = 0, running = false;
  const go = () => { if (!running) { running = true; requestAnimationFrame(tick); } };
  new IntersectionObserver(es => { on = es[0].isIntersecting; lastT = 0; if (on) go(); }, { rootMargin: '50px' }).observe(sec);
  function tick(time) {
    if (!on) { running = false; return; }
    const p = prog(), dt = Math.min(.05, (time - (lastT || time)) / 1000); lastT = time;
    // scenes
    riseNow = U.uRise.value = ramp(p, .46, .66);
    U.uRamp.value = ramp(p, .5, .62);
    U.uLab.value = ramp(p, .74, .8);
    curWall = -1;
    walls.forEach((w, k) => { const a = ramp(p, .24 + k * .045, .27 + k * .045) * (1 - ramp(p, .45, .5)); w.on = a; w.fill.material.opacity = .13 * a; w.edge.material.opacity = .8 * a; if (a > .3) curWall = k; });
    const bx = ramp(p, .41, .44) * (1 - ramp(p, .46, .5));
    U.uBoxOn.value = bx; box.material.opacity = .16 * bx;
    if (bx > 0) U.uBox.value.set(reg.x0, reg.x1, reg.z0, reg.z1);
    if (tipI >= 0 && Math.abs(p - tipP) > .04) hideTip();
    U.uHi.value = tipI; U.uEx.value = p > .26 && p < .5 && !drag ? ex.i : -1;   // the pointed dot; the walk-through field during the cuts
    yAxis.material.opacity = .45 * ramp(p, .52, .6);
    gridL.material.opacity = .07 * (1 - .4 * ramp(p, .5, .6));
    // camera: the path, the reader's turn (eased by time), and a slow turn of its own at the end
    const k = 1 - Math.exp(-dt * 6); yaw += (tyaw - yaw) * k; pitch += (tpitch - pitch) * k;
    if (p > .9 && !drag) auto += dt * .08 * ramp(p, .9, .95); else auto *= Math.exp(-dt * .6);
    // tall screens step back a little more while the cuts are up, so the cloud's far side stays in the picture
    const back = cam.aspect < .8 ? 1 + .16 * ramp(p, .2, .28) * (1 - ramp(p, .44, .52)) : 1;
    const c = camAt(p), o = new THREE.Vector3(...c.o).multiplyScalar(fit * back), ang = yaw + auto;
    o.applyAxisAngle(new THREE.Vector3(0, 1, 0), ang);
    const flat = Math.hypot(o.x, o.z), el = Math.atan2(o.y, flat) - pitch * ramp(p, .5, .6), len = o.length();
    o.set(o.x / flat * Math.cos(el) * len, Math.sin(el) * len, o.z / flat * Math.cos(el) * len);
    tgt.set(...c.t); cam.position.copy(tgt).add(o); cam.lookAt(tgt);
    // draw only when something moved: a reader resting on a scene costs no GPU time
    const key = [p.toFixed(5), yaw.toFixed(4), pitch.toFixed(4), auto.toFixed(4), U.uHi.value, U.uEx.value].join('|');
    if (key === lastKey) { requestAnimationFrame(tick); return; }
    lastKey = key;
    renderer.render(scene, cam); placeTip();
    // captions and key first, so the labels can keep clear of the ones showing
    let capOn = null;
    caps.forEach(cp => { const [a, b] = cp.dataset.r.split(',').map(Number), on = p >= a && p < b; cp.classList.toggle('on', on); if (on) capOn = cp; });
    const k0 = p > .5 && p < .74, k1 = p >= .74; keys[0].classList.toggle('on', k0); keys[1].classList.toggle('on', k1);
    const shown = [capOn, k0 && keys[0], k1 && keys[1]].filter(Boolean), sig = shown.map(e => caps.indexOf(e) + ':' + keys.indexOf(e)).join();
    if (sig !== boxFor) { boxFor = sig; boxes = shown.map(boxOf).filter(Boolean); }
    // labels follow their points; one that would land on a caption or the key steps aside (hidden)
    L.forEach(l => { const a = cl(l.show(p)); v.copy(l.at).project(cam);
      let vis = a > .01 && v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1;
      if (vis) { if (!l.w) l.w = l.e.offsetWidth;   // kept 12 px inside the picture's edges
        const x = cl((v.x + 1) / 2 * W, l.w / 2 + 12, W - l.w / 2 - 12), y = (1 - v.y) / 2 * Hh + l.dy;
        if (boxes.some(b => x + l.w / 2 > b[0] && x - l.w / 2 < b[2] && y + 9 > b[1] && y - 9 < b[3])) vis = false;
        else l.e.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-50%)`; }
      const o2 = vis ? a : 0; if (Math.abs(o2 - l.o) > .01) { l.o = o2; l.e.style.opacity = o2.toFixed(2); } });
    requestAnimationFrame(tick);
  }
  go();
}
