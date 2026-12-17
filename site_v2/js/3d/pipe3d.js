/* Story, the five steps from radar to a county estimate (Dec 17; Will: "every section needs to be entirely unique"). The
   sticky picture beside the steps becomes one 3D view which changes with the step in view, each step its own set piece,
   built from the project's own data (assets/pipe, step 68):
     1  a pass is a long strip, drawn as the blocks of its file; only the blocks over the 12 test counties light up and lift
     2  one 10 x 10 km square of the grid (in Barnes County) on all 18 passes, real radar, sliding into one aligned stack
     3  the 20 m pixels of 2.4 km of that square as columns, as tall as their May 23 leaf echo; they settle into one flat
        value per field (the mean inside each outline)
     4  every field of the square as a stem from a glass plane, the typical field of the square: up when its May 23 leaf echo
        was stronger, down when weaker
     5  the 12 counties as cards on a carousel; one at a time is turned dark (hidden from training), the others feed the model,
        which estimates it (the step's caption names it)
   The step pictures (SVG and images) stay for browsers without WebGL, and on phones. */
import { webglOK, reduceMotion, ringsToShapes } from './common.js';
import { THREE, createStage, cl, asset } from './stage.js';

const stick = document.querySelector('#pipeline .vis-stick');
if (stick && webglOK() && getComputedStyle(stick.parentElement).display !== 'none') {
  const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); init().catch(e => { console.warn('3D pipeline off:', e); document.documentElement.classList.remove('pipe3d'); }); } }, { rootMargin: '120% 0px' });
  io.observe(stick.closest('section'));
}

const easeIO = x => (x = cl(x), x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2), easeO = x => 1 - Math.pow(1 - cl(x), 3);
const C = h => new THREE.Color(h);
const BLUE = C('#0a84ff'), LBLUE = C('#64d2ff'), PURPLE = C('#bf5af2'), DIM = C('#2c2c2e');
const dec = (s, T) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); };
let seed = 3; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

/* a shader material which fades with its set piece (uOp) */
const fadeMat = (o) => new THREE.ShaderMaterial({ transparent: true, depthWrite: o.depthWrite ?? true, side: o.side ?? THREE.FrontSide, blending: o.blending ?? THREE.NormalBlending,
  uniforms: { uOp: { value: 0 }, ...(o.uniforms || {}) }, vertexShader: o.vs, fragmentShader: o.fs });
const lineMat = (col, a) => fadeMat({ depthWrite: false, uniforms: { uC: { value: C(col) }, uA: { value: a } },
  vs: `void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
  fs: `uniform vec3 uC; uniform float uA, uOp; void main(){ gl_FragColor = vec4(uC, uA * uOp); }` });
const segs = (pts, mat) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); return new THREE.LineSegments(g, mat); };
const ringSegs = (rings, f, y, out = []) => { rings.forEach(r => { const n = r.length / 2; for (let i = 0; i < n; i++) { const j = (i + 1) % n, [ax, az] = f(r[i * 2], r[i * 2 + 1]), [bx, bz] = f(r[j * 2], r[j * 2 + 1]); out.push(ax, y, az, bx, y, bz); } }); return out; };
const inPoly = (x, z, r) => { let c = false; for (let i = 0, n = r.length / 2, j = n - 1; i < n; j = i++) { const xi = r[i * 2], zi = r[i * 2 + 1], xj = r[j * 2], zj = r[j * 2 + 1]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; };

async function init() {
  const D = await fetch(asset('assets/pipe/pipe.json')).then(r => r.json());
  const box = document.createElement('div'); box.className = 'pipe3d'; box.setAttribute('aria-hidden', 'true'); stick.prepend(box);
  const S = createStage(box, { fov: 32, bloom: [.5, .45, .82] }), { scene, camera } = S;
  const passTex = await S.tex('assets/pipe/passes.webp', { srgb: false });
  const sun = new THREE.Vector3(-.45, .8, .4).normalize();
  const P = [];                                                   // the five set pieces: { g, mats, cam, enter(t), frame(t, age) }
  const mats = list => list.forEach(m => m.uniforms && m.uniforms.uOp && P[P.length - 1].mats.push(m));
  const piece = cam => { const g = new THREE.Group(); g.visible = false; scene.add(g); P.push({ g, mats: [], cam, labels: [] }); return P[P.length - 1]; };

  /* ---------------- 1: the strip of one pass, as the blocks of its file ---------------- */
  { const p = piece([0, 0, 0, 15.5, 18, 46]);
    const fx = D.frame.filter((_, i) => i % 2 === 0), fz = D.frame.filter((_, i) => i % 2 === 1);
    const cx = (Math.min(...fx) + Math.max(...fx)) / 2, cz = (Math.min(...fz) + Math.max(...fz)) / 2, k = 1 / 48;
    const f = (x, z) => [(x - cx) * k, (z - cz) * k];
    const grey = lineMat('#8e8e93', .22), twelveL = lineMat('#64d2ff', .9);
    p.g.add(segs(ringSegs(D.dak, f, .12), grey));
    p.g.add(segs(ringSegs(D.twelve.flatMap(c => c.rings), f, .13), twelveL));
    // the strip: the frame's width, carried on along the track (heading ~346 degrees) both ways, cut into blocks
    const hd = -14 * Math.PI / 180, ux = Math.sin(hd), uz = -Math.cos(hd), vx = -uz, vz = ux;   // along track (north-ish), across
    const w = 250 * k, len = 1500 * k, nb = [14, 84], bw = w / nb[0], bl = len / nb[1], pos = [], lit = [];
    for (let j = 0; j < nb[1]; j++) for (let i = 0; i < nb[0]; i++) {
      const a = (j + .5) * bl - len / 2, b = (i + .5) * bw - w / 2, x = ux * a + vx * b, z = uz * a + vz * b;
      const kx = x / k + cx, kz = z / k + cz;
      pos.push(x, z, a / len + .5, D.twelve.some(c => c.rings.some(r => inPoly(kx, kz, r))) ? 1 : 0);
    }
    const n = pos.length / 4, bg = new THREE.InstancedBufferGeometry(), base = new THREE.BoxGeometry(1, 1, 1);
    bg.index = base.index; bg.setAttribute('position', base.attributes.position); bg.setAttribute('normal', base.attributes.normal);
    bg.setAttribute('aB', new THREE.InstancedBufferAttribute(new Float32Array(pos), 4)); bg.instanceCount = n;
    const bm = fadeMat({ uniforms: { uS: { value: new THREE.Vector3(bw * .86, .05, bl * .86) }, uRot: { value: hd }, uScan: { value: 0 }, uLift: { value: 0 }, uSun: { value: sun } },
      vs: `attribute vec4 aB; uniform vec3 uS; uniform float uRot, uScan, uLift; varying float vLit, vOn; varying vec3 vN;
        void main(){
          float on = smoothstep(aB.z - .04, aB.z, uScan); vOn = on; vLit = aB.w;
          vec3 q = position * uS; q.y *= 1. + aB.w * uLift * 3.; float c = cos(uRot), s = sin(uRot);
          q.xz = mat2(c, s, -s, c) * q.xz;
          vec3 w = vec3(aB.x, .06 + aB.w * uLift * .45 + (1. - on) * -.4, aB.y) + q; vN = normalize(vec3(normal.x, normal.y * 3., normal.z));
          gl_Position = projectionMatrix * modelViewMatrix * vec4(w, 1.); }`,
      fs: `uniform float uOp, uLift; uniform vec3 uSun; varying float vLit, vOn; varying vec3 vN;
        void main(){ float d = .55 + .45 * max(dot(normalize(vN), uSun), 0.);
          vec3 c = mix(vec3(.16, .17, .19), vec3(.04, .52, 1.) * 1.6, vLit * uLift);
          gl_FragColor = vec4(c * d, uOp * vOn * mix(.55, 1., vLit)); }` });
    const blocks = new THREE.Mesh(bg, bm); blocks.frustumCulled = false; p.g.add(blocks);
    mats([grey, twelveL, bm]);
    const all = D.twelve.flatMap(c => c.rings.flat()), mid = f(all.filter((_, i) => i % 2 === 0).reduce((a, b) => a + b) / (all.length / 2), all.filter((_, i) => i % 2 === 1).reduce((a, b) => a + b) / (all.length / 2));
    const lp1 = new THREE.Vector3(ux * len * .3 + vx * w * .62, .15, uz * len * .3 + vz * w * .62), lp2 = new THREE.Vector3(mid[0] + vx * w * .3, .7, mid[1] + vz * w * .3);
    p.labels = [['A pass: a long strip, about 7 GB', () => lp1, 'l'], ['Kept: only the blocks over 12 counties', () => lp2, 'l', () => bm.uniforms.uLift.value]];
    p.frame = (t, age) => { bm.uniforms.uScan.value = reduceMotion ? 1.1 : cl(age / 1.6) * 1.1; bm.uniforms.uLift.value = reduceMotion ? 1 : easeO((age - 1.3) / 1.1); };
  }

  /* ---------------- 2: the square on all 18 passes, sliding into one stack ---------------- */
  { const p = piece([0, 1.6, 0, 15, -28, 30]);
    const size = 6, gap = .21, n = 18, g = new THREE.InstancedBufferGeometry(), pl = new THREE.PlaneGeometry(size, size); pl.rotateX(-Math.PI / 2);
    g.index = pl.index; g.setAttribute('position', pl.attributes.position); g.setAttribute('uv', pl.attributes.uv);
    const off = new Float32Array(n * 4); for (let k = 0; k < n; k++) off.set([(rnd() - .5) * 3.2, (rnd() - .5) * 3.2, (rnd() - .5) * .6, k], k * 4);
    g.setAttribute('aO', new THREE.InstancedBufferAttribute(off, 4)); g.instanceCount = n;
    const sm = fadeMat({ side: THREE.DoubleSide, depthWrite: false, uniforms: { tP: { value: passTex }, uAl: { value: 0 }, uGap: { value: gap }, uN: { value: n } },
      vs: `attribute vec4 aO; uniform float uAl, uGap, uN; varying vec2 vUv; varying float vK;
        void main(){ vUv = uv; vK = aO.w; float k = aO.w, m = 1. - uAl;
          float a = aO.z * m; vec3 q = position; q.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * q.xz;
          vec3 w = q + vec3(aO.x * m, k * uGap * (1. + 1.6 * m), aO.y * m);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(w, 1.); }`,
      fs: `uniform sampler2D tP; uniform float uOp, uAl, uN; varying vec2 vUv; varying float vK;
        void main(){ vec2 t = vec2(mod(vK, 6.), floor(vK / 6.)); vec2 uv = (t + vec2(vUv.x, 1. - vUv.y)) / vec2(6., 3.);
          float g = texture2D(tP, vec2(uv.x, uv.y)).r;
          vec3 c = mix(vec3(.02, .05, .1), vec3(.78, .88, 1.), g * g * 1.3);
          float e = max(step(vUv.x, .006) + step(.994, vUv.x) + step(vUv.y, .006) + step(.994, vUv.y), 0.);
          float top = smoothstep(uN - 1.5, uN - 1., vK);
          float grid = (1. - smoothstep(.0, .012, abs(fract(vUv.x * 10.) - .5) - .488)) + (1. - smoothstep(.0, .012, abs(fract(vUv.y * 10.) - .5) - .488));
          c += vec3(.5, .75, 1.) * min(grid, 1.) * .22 * top * uAl;
          c = mix(c, vec3(.75, .85, 1.), min(e, 1.) * .8);
          gl_FragColor = vec4(c, uOp * mix(.88, 1., top)); }` });
    const sheets = new THREE.Mesh(g, sm); sheets.frustumCulled = false; p.g.add(sheets); mats([sm]);
    const dates = D.tile.dates.map(d => new Date(d + 'T00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }));
    p.labels = [[dates[0], () => new THREE.Vector3(size / 2 + .15, 0, size / 2), 'l'], [dates[n - 1], () => new THREE.Vector3(size / 2 + .15, (n - 1) * gap * (1 + 1.6 * (1 - sm.uniforms.uAl.value)), size / 2), 'l'],
      [`10 × 10 km of ${D.tile.county} County`, () => new THREE.Vector3(-size / 2, (n - 1) * gap * (1 + 1.6 * (1 - sm.uniforms.uAl.value)) + .25, -size / 2), 'r']];
    p.frame = (t, age) => { sm.uniforms.uAl.value = reduceMotion ? 1 : easeIO((age - .5) / 2.2); };
  }

  /* ---------------- 3: 20 m pixels settling into one value per field ---------------- */
  { const p = piece([0, .2, 0, 11.5, 24, 40]);
    const W = D.pix.w, v = dec(D.pix.v, Uint8Array), fi = dec(D.pix.f, Uint16Array), cell = 7.2 / W, inst = [];
    for (let r = 0; r < W; r++) for (let c = 0; c < W; c++) { const i = r * W + c, f = fi[i]; inst.push((c - W / 2 + .5) * cell, (r - W / 2 + .5) * cell, v[i] / 255, f ? D.pix.means[f - 1] / 255 : -1, f === D.pix.centre ? 1 : 0); }
    const g = new THREE.InstancedBufferGeometry(), bx = new THREE.BoxGeometry(1, 1, 1); bx.translate(0, .5, 0);
    g.index = bx.index; g.setAttribute('position', bx.attributes.position); g.setAttribute('normal', bx.attributes.normal);
    const a5 = new Float32Array(inst), A = new Float32Array(W * W * 4), Bc = new Float32Array(W * W);
    for (let i = 0; i < W * W; i++) { A.set([a5[i * 5], a5[i * 5 + 1], a5[i * 5 + 2], a5[i * 5 + 3]], i * 4); Bc[i] = a5[i * 5 + 4]; }
    g.setAttribute('aP', new THREE.InstancedBufferAttribute(A, 4)); g.setAttribute('aC', new THREE.InstancedBufferAttribute(Bc, 1)); g.instanceCount = W * W;
    const cm = fadeMat({ uniforms: { uSet: { value: 0 }, uCell: { value: cell * .9 }, uSun: { value: sun } },
      vs: `attribute vec4 aP; attribute float aC; uniform float uSet, uCell; varying vec3 vN; varying float vV, vF, vC, vT;
        void main(){ float field = step(0., aP.w), v = mix(aP.z, field > .5 ? aP.w : .02, uSet);
          vF = field; vC = aC; vV = v; vT = position.y;
          vec3 w = vec3(aP.x + position.x * uCell, position.y * (.02 + v * v * .95), aP.y + position.z * uCell); vN = normal;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(w, 1.); }`,
      fs: `uniform float uOp, uSet; uniform vec3 uSun; varying vec3 vN; varying float vV, vF, vC, vT;
        void main(){ float d = .5 + .5 * max(dot(normalize(vN), uSun), 0.) + .25 * vT;
          vec3 lo = vec3(.035, .07, .13), mi = vec3(.13, .3, .55), hi = vec3(.75, .87, 1.);
          vec3 c = vV < .5 ? mix(lo, mi, vV * 2.) : mix(mi, hi, vV * 2. - 1.);
          c = mix(c, vec3(.06) , (1. - vF) * uSet * .8);
          c = mix(c, vec3(.04, .52, 1.) * 1.5, vC * uSet);
          gl_FragColor = vec4(c * d, uOp); }` });
    const cols = new THREE.Mesh(g, cm); cols.frustumCulled = false; p.g.add(cols); mats([cm]);
    // outlines of the fields (where neighbouring pixels belong to different fields), drawn on top once they've settled
    const ol = [], hAt = f => .02 + Math.pow(D.pix.means[f - 1] / 255, 2) * .95 + .004;
    for (let r = 0; r < W; r++) for (let c = 0; c < W; c++) { const f = fi[r * W + c];
      if (c + 1 < W && fi[r * W + c + 1] !== f) { const x = (c + 1 - W / 2) * cell, z0 = (r - W / 2) * cell; [f, fi[r * W + c + 1]].forEach(q => q && ol.push(x, hAt(q), z0, x, hAt(q), z0 + cell)); }
      if (r + 1 < W && fi[(r + 1) * W + c] !== f) { const z = (r + 1 - W / 2) * cell, x0 = (c - W / 2) * cell; [f, fi[(r + 1) * W + c]].forEach(q => q && ol.push(x0, hAt(q), z, x0 + cell, hAt(q), z)); } }
    const olm = lineMat('#f5f5f7', .55); const outl = segs(ol, olm); p.g.add(outl); mats([olm]);
    p.labels = [['20 m pixels, each its own echo', () => new THREE.Vector3(-3.7, .6, -3.6), 'r', () => 1 - 2 * cm.uniforms.uSet.value], ['one value per field', () => new THREE.Vector3(-3.7, .6, -3.6), 'r', () => 2 * cm.uniforms.uSet.value - 1]];
    p.frame = (t, age) => { const s = reduceMotion ? 1 : easeIO((age - .9) / 1.8); cm.uniforms.uSet.value = s; olm.uniforms.uA.value = .55 * cl((s - .7) / .3); };
  }

  /* ---------------- 4: every field of the square against the typical field ---------------- */
  { const p = piece([0, .2, 0, 13.5, 30, 30]);
    const W = D.nbr.w, fi = dec(D.nbr.f, Uint16Array), rel = D.nbr.rel, size = 7, cell = size / W, nf = rel.length;
    const sx = new Float64Array(nf + 1), sz = new Float64Array(nf + 1), sn = new Float64Array(nf + 1);
    for (let r = 0; r < W; r++) for (let c = 0; c < W; c++) { const f = fi[r * W + c]; if (f) { sx[f] += c; sz[f] += r; sn[f]++; } }
    // the plane: the square, each cell tinted by its field's difference, field edges faint; the glass "typical field"
    const data = new Uint8Array(W * W * 4);
    for (let i = 0; i < W * W; i++) { const f = fi[i]; if (!f) { data.set([10, 10, 12, 255], i * 4); continue; } const d = cl(rel[f - 1] / 60, -1, 1), col = d > 0 ? PURPLE : BLUE;
      data.set([col.r * 255 * Math.abs(d) * .55 + 24, col.g * 255 * Math.abs(d) * .55 + 24, col.b * 255 * Math.abs(d) * .55 + 28, 255], i * 4); }
    const dt = new THREE.DataTexture(data, W, W); dt.needsUpdate = true; dt.magFilter = THREE.NearestFilter; dt.colorSpace = THREE.SRGBColorSpace;
    const plm = fadeMat({ uniforms: { tD: { value: dt } }, side: THREE.DoubleSide,
      vs: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
      fs: `uniform sampler2D tD; uniform float uOp; varying vec2 vUv; void main(){ vec3 c = texture2D(tD, vec2(vUv.x, 1. - vUv.y)).rgb;
        float e = step(vUv.x, .004) + step(.996, vUv.x) + step(vUv.y, .004) + step(.996, vUv.y); c = mix(c, vec3(.9), min(e, 1.) * .7);
        gl_FragColor = vec4(c, uOp * .92); }` });
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(size, size), plm); plane.rotation.x = -Math.PI / 2; p.g.add(plane); mats([plm]);
    // the stems: one per field, from the plane to its difference (0.12 units a dB), with a bead on the end
    const sp = [], sc = [], beads = [], bc = [], kk = .12;
    for (let f = 1; f <= nf; f++) { if (!sn[f]) continue; const x = (sx[f] / sn[f] - W / 2 + .5) * cell, z = (sz[f] / sn[f] - W / 2 + .5) * cell, h = rel[f - 1] / 10 * kk, ce = f === D.nbr.centre;
      const col = (h > 0 ? PURPLE : BLUE).clone().multiplyScalar(ce ? 1.8 : .55 + .45 * cl(Math.abs(rel[f - 1]) / 50));
      sp.push(x, .004, z, x, h, z); sc.push(col.r, col.g, col.b, col.r, col.g, col.b); beads.push(x, h, z); bc.push(ce ? 1.6 : col.r, ce ? 1.6 : col.g, ce ? 1.6 : col.b); }
    const stemM = fadeMat({ depthWrite: false, vs: `attribute vec3 color; varying vec3 vC; uniform float uGrow; void main(){ vC = color; vec3 q = position; q.y *= uGrow; gl_Position = projectionMatrix * modelViewMatrix * vec4(q, 1.); }`,
      fs: `uniform float uOp; varying vec3 vC; void main(){ gl_FragColor = vec4(vC, uOp * .85); }`, uniforms: { uGrow: { value: 0 } } });
    const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(sp, 3)); sg.setAttribute('color', new THREE.Float32BufferAttribute(sc, 3));
    p.g.add(new THREE.LineSegments(sg, stemM));
    const beadM = fadeMat({ depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uGrow: stemM.uniforms.uGrow, uPR: { value: S.dpr }, uH: { value: 600 } },
      vs: `attribute vec3 color; varying vec3 vC; uniform float uGrow, uPR, uH; void main(){ vC = color; vec3 q = position; q.y *= uGrow; vec4 mv = modelViewMatrix * vec4(q, 1.);
        gl_PointSize = (length(color) > 2. ? 9. : 4.5) * uPR * uH / 700. * 12. / -mv.z; gl_Position = projectionMatrix * mv; }`,
      fs: `uniform float uOp; varying vec3 vC; void main(){ vec2 q = gl_PointCoord - .5; float d = dot(q, q) * 4.; if (d > 1.) discard; gl_FragColor = vec4(vC * (1. - d * .6) * uOp, 1.); }` });
    const bgm = new THREE.BufferGeometry(); bgm.setAttribute('position', new THREE.Float32BufferAttribute(beads, 3)); bgm.setAttribute('color', new THREE.Float32BufferAttribute(bc, 3));
    const pts = new THREE.Points(bgm, beadM); pts.frustumCulled = false; p.g.add(pts); mats([stemM, beadM]);
    p.onSize = () => { beadM.uniforms.uH.value = S.H; beadM.uniforms.uPR.value = S.dpr; };
    const ce = D.nbr.centre, cx = (sx[ce] / sn[ce] - W / 2 + .5) * cell, cz = (sz[ce] / sn[ce] - W / 2 + .5) * cell, ch = rel[ce - 1] / 10 * kk;
    p.labels = [[`this field: ${(rel[ce - 1] / 10 > 0 ? '+' : '')}${(rel[ce - 1] / 10).toFixed(1)} dB`, () => new THREE.Vector3(cx, ch * stemM.uniforms.uGrow.value + .12, cz), 'l'],
      ['the typical field of the square', () => new THREE.Vector3(-size / 2, 0, -size / 2), 'r']];
    p.frame = (t, age) => { stemM.uniforms.uGrow.value = reduceMotion ? 1 : easeO((age - .5) / 1.4); };
  }

  /* ---------------- 5: the 12 counties as cards; one hidden at a time ---------------- */
  { const p = piece([0, .5, 0, 13, 0, 14]);
    const R = 4.3, N = D.twelve.length, cards = [], cardMats = [];
    const ring = new THREE.Group(); p.g.add(ring);
    D.twelve.forEach((c, k) => {
      const xs = c.rings.flatMap(r => r.filter((_, i) => i % 2 === 0)), zs = c.rings.flatMap(r => r.filter((_, i) => i % 2 === 1));
      const mx = (Math.min(...xs) + Math.max(...xs)) / 2, mz = (Math.min(...zs) + Math.max(...zs)) / 2, sc = 1.25 / Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs));
      const shapes = ringsToShapes(c.rings.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push([(r[i] - mx) * sc, -(r[i + 1] - mz) * sc]); return o; }), q => q);
      const card = new THREE.Group(), a = k / N * Math.PI * 2;
      card.position.set(Math.sin(a) * R, 0, Math.cos(a) * R); card.rotation.y = a;
      const back = fadeMat({ uniforms: { uHid: { value: 0 } }, side: THREE.DoubleSide, depthWrite: false,
        vs: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
        fs: `uniform float uOp, uHid; varying vec2 vUv; void main(){ vec2 q = abs(vUv - .5) * 2.; float e = smoothstep(.93, .97, max(q.x, q.y));
          vec3 c = mix(vec3(.11, .11, .12), vec3(.05), uHid) + vec3(.35, .45, .6) * e * (1. - uHid * .6);
          gl_FragColor = vec4(c, uOp * .9); }` });
      const plate = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.9), back); card.add(plate);
      const sil = fadeMat({ uniforms: { uHid: back.uniforms.uHid }, side: THREE.DoubleSide,
        vs: `void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
        fs: `uniform float uOp, uHid; void main(){ gl_FragColor = vec4(mix(vec3(.04, .52, 1.) * 1.25, vec3(.13, .13, .15), uHid), uOp); }` });
      const g = new THREE.ShapeGeometry(shapes); const m = new THREE.Mesh(g, sil); m.position.set(0, .08, .01); card.add(m);
      ring.add(card); cards.push({ card, back, c }); cardMats.push(back, sil);
    });
    mats(cardMats);
    // threads from every card to the model in the middle, and from the model to the hidden card
    const th = [], thk = [];
    D.twelve.forEach((_, k) => { const a = k / N * Math.PI * 2; th.push(Math.sin(a) * R * .9, .08, Math.cos(a) * R * .9, 0, .08, 0); thk.push(k, k); });
    const tg = new THREE.BufferGeometry(); tg.setAttribute('position', new THREE.Float32BufferAttribute(th, 3)); tg.setAttribute('aK', new THREE.Float32BufferAttribute(thk, 1));
    const thm = fadeMat({ depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uHid: { value: 0 }, uT: { value: 0 } },
      vs: `attribute float aK; uniform float uHid; varying float vH, vS; void main(){ vH = 1. - step(.5, abs(aK - uHid)); vS = length(position.xz); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
      fs: `uniform float uOp, uT; varying float vH, vS; void main(){ float pulse = .5 + .5 * sin(vS * 3. + uT * (vH > .5 ? 5. : -4.));
        vec3 c = vH > .5 ? vec3(.75, .4, .95) * (.6 + .8 * pulse) : vec3(.04, .52, 1.) * (.35 + .5 * pulse); gl_FragColor = vec4(c * uOp, 1.); }` });
    p.g.add(new THREE.LineSegments(tg, thm));
    const core = fadeMat({ depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uT: thm.uniforms.uT },
      vs: `varying vec2 vUv; void main(){ vUv = uv; vec4 c = modelViewMatrix * vec4(0., .08, 0., 1.); c.xy += position.xy; gl_Position = projectionMatrix * c; }`,
      fs: `uniform float uOp, uT; varying vec2 vUv; void main(){ float r = length(vUv - .5) * 2.; float b = exp(-r * r * 18.) * 1.8 + exp(-r * 4.) * .3; gl_FragColor = vec4(vec3(.62, .86, 1.) * b * uOp, 1.); }` });
    p.g.add(new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1.4), core)); mats([thm, core]);
    const cap = document.querySelector('.loco-cap');
    let hid = 0;
    p.labels = [['Hidden', () => { const c = cards[hid].card; return c.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 1.25, 0)); }, 'c'],
      ['the model, trained on the other 11', () => new THREE.Vector3(0, -.32, 0), 'c']];
    p.frame = (t, age, dt) => {
      // the page's caption says which county is hidden ("Hidden: Dickey County, ND"); the cards follow it
      const m = cap && cap.textContent.match(/Hidden: (.+?) County/); const k = m ? D.twelve.findIndex(c => c.name === m[1]) : -1;
      if (k >= 0) hid = k;
      cards.forEach((c, j) => { const h = c.back.uniforms.uHid; h.value += ((j === hid ? 1 : 0) - h.value) * (reduceMotion ? 1 : 1 - Math.exp(-dt * 8)); c.card.position.y = -.35 * h.value; });
      thm.uniforms.uHid.value = hid; thm.uniforms.uT.value = t;
      if (!reduceMotion) ring.rotation.y += dt * .12;   // the carousel turns slowly; the label follows the hidden card
    };
  }

  /* ---- labels for each set piece (they fade with it) ---- */
  const lay = document.createElement('div'); lay.className = 'pp-labs'; box.appendChild(lay);
  // each label: [words, where (a function, as some parts move), which side of the point, how visible (optional)]
  P.forEach(p => { p.labels = p.labels.map(([t, pos, side, op]) => { const e = document.createElement('span'); e.className = side; e.textContent = t; lay.appendChild(e); return { e, pos, side, op }; }); });
  const size = () => { P.forEach(p => { p.labels.forEach(L => { L.w = L.e.offsetWidth; L.h = L.e.offsetHeight; }); p.onSize && p.onSize(); }); };
  S.onSize = size; document.fonts && document.fonts.ready.then(size); size();

  /* ---- which step is in view: the same rule as the page's own pictures (the middle band of the screen) ---- */
  let cur = 0, prev = -1, tSwitch = 0, clock = 0;
  const steps = [...document.querySelectorAll('#pipeline .step')];
  const sio = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) cur = +e.target.dataset.i; }), { rootMargin: '-45% 0px -45% 0px' });
  steps.forEach(s => sio.observe(s));
  const camK = { t: new THREE.Vector3(), d: 15, az: 0, el: 30 }, from = { t: new THREE.Vector3(), d: 15, az: 0, el: 30 };
  let camMix = 1, first = true;
  const ages = P.map(() => -1), fade = P.map(() => 0);
  const tmp = new THREE.Vector3();

  const frame = (t, dt) => {
    clock += dt;
    if (cur !== prev) {          // a new step: its piece starts over, the camera glides to it
      ages[cur] = 0; from.t.copy(camK.t); from.d = camK.d; from.az = camK.az; from.el = camK.el; camMix = first ? 1 : 0; first = false; prev = cur;
    }
    P.forEach((p, k) => {
      const want = k === cur ? 1 : 0; fade[k] += (want - fade[k]) * (reduceMotion ? 1 : 1 - Math.exp(-dt * (want ? 3.2 : 5)));
      if (fade[k] < .003 && !want) { fade[k] = 0; p.g.visible = false; return; }
      p.g.visible = true; p.mats.forEach(m => (m.uniforms.uOp.value = fade[k]));
      if (ages[k] >= 0) ages[k] += dt;
      p.frame(clock, Math.max(0, ages[k]), dt);
      p.g.scale.setScalar(.94 + .06 * fade[k]);
    });
    camMix = Math.min(1, camMix + dt / (reduceMotion ? .001 : 1.5)); const e = easeIO(camMix), c = P[cur].cam;
    const drift = reduceMotion ? 0 : Math.sin(clock * .12) * 4;
    tmp.set(c[0], c[1], c[2]); camK.t.lerpVectors(from.t, tmp, e); camK.d = from.d + (c[3] - from.d) * e;
    let daz = c[4] + drift - from.az; camK.az = from.az + daz * e; camK.el = from.el + (c[5] - from.el) * e;
    const asp = S.W / Math.max(1, S.H), dist = camK.d * Math.max(1, Math.pow(1.05 / asp, .9));
    const a = camK.az * Math.PI / 180, el = camK.el * Math.PI / 180;
    camera.position.set(camK.t.x + Math.sin(a) * Math.cos(el) * dist, camK.t.y + Math.sin(el) * dist, camK.t.z + Math.cos(a) * Math.cos(el) * dist);
    camera.lookAt(camK.t); camera.near = .1; camera.far = 200; camera.updateProjectionMatrix();
  };
  const after = () => P.forEach((p, k) => p.labels.forEach(L => {
    const op = fade[k] * (L.op ? cl(L.op()) : 1);
    if (op < .01) { L.e.style.opacity = 0; return; }
    const v = tmp.copy(L.pos()); p.g.localToWorld(v); v.project(camera);
    if (v.z > 1 || Math.abs(v.x) > 1.1 || Math.abs(v.y) > 1.1) { L.e.style.opacity = 0; return; }
    const x = (v.x + 1) / 2 * S.W, y = (1 - v.y) / 2 * S.H;
    let left = L.side === 'l' ? x + 10 : L.side === 'r' ? x - 10 - L.w : x - L.w / 2;
    left = Math.min(Math.max(left, 8), S.W - L.w - 8);
    L.e.style.opacity = op.toFixed(3); L.e.style.transform = `translate(${left.toFixed(1)}px,${(y - L.h / 2).toFixed(1)}px)`;
  }));
  window.PPpipe = { S, P, get cur() { return cur; } };
  await S.warm();
  S.run(frame, { after, watch: stick, onFirst: () => document.documentElement.classList.add('pipe3d') });
}
