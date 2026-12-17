/* Story, "How it works" (Dec 17). Its studio showed the NISAR model, which the opening already flies (Will: "no 3d model
   reuse ... every section needs to be entirely unique"), so this section now draws its own sentence instead: "In go 18 radar
   passes and 56,300 farm fields. In between sits a machine-learning model of 400 decision trees. Out comes one number per
   county." 56,300 points, one per field, lie on 18 stacked discs, one per pass; in turn they spiral down through a ring of
   400 small trees (each with four leaves, blue or purple: a nudge up or down) and meet in one point. It turns slowly; drag to
   turn it. A picture of the idea, not of the data: the points' places are made up, only the counts are the project's. */
import { webglOK, reduceMotion } from './common.js';
import { THREE, createStage, cl } from './stage.js';

const box = document.getElementById('sat3d');
if (box && webglOK()) {
  const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); init().catch(e => { console.warn('3D funnel off:', e); document.documentElement.classList.remove('has3ds'); }); } }, { rootMargin: '120% 0px' });
  io.observe(box.closest('section') || box);   // the box itself stays hidden (display: none) until the 3D is ready
}

const FIELDS = 56300, PASSES = 18, TREES = 400;
const TOP = 12, GAP = .2, R0 = 6.2, RING = 2.5, OUT = -2.6;       // the top disc's height, the gap between discs, their radius; the ring (at y 0); the point
let seed = 5; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const C = h => new THREE.Color(h);

async function init() {
  box.style.display = 'block';   // shown now, so the canvas has a size; the still picture stays until the first frame
  const S = createStage(box, { fov: 30, post: false, alpha: true, dprMax: 2 }), { scene, camera } = S;
  S.renderer.domElement.setAttribute('role', 'img');
  S.renderer.domElement.setAttribute('aria-label', box.dataset.label || '');
  S.renderer.domElement.removeAttribute('aria-hidden');
  const U = { uT: { value: 0 }, uPR: { value: S.dpr }, uH: { value: 600 } };
  /* light added onto a see-through canvas must carry at least as much alpha as colour (premultiplied): a pixel with colour
     but no alpha is invalid, and Safari's compositor (and Chrome's, at times) drops it, so the funnel vanished. With alpha
     = the brightest channel, the sums under additive blending stay valid too. */
  const LIT = 'vec4 lit(vec3 c){ return vec4(c, max(c.r, max(c.g, c.b))); }';

  /* the fields: one point each, on its pass's disc; in turn each spirals down through the ring to the point below */
  const pos = new Float32Array(FIELDS * 3), aA = new Float32Array(FIELDS * 4);
  for (let k = 0; k < FIELDS; k++) {
    const layer = k % PASSES, r = Math.sqrt(.04 + .96 * rnd());
    pos.set([layer, r, rnd() * Math.PI * 2], k * 3);
    aA.set([rnd(), .045 + rnd() * .03, rnd(), 0], k * 4);
  }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); pg.setAttribute('aA', new THREE.BufferAttribute(aA, 4));
  pg.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 20);
  const pts = new THREE.Points(pg, new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `attribute vec4 aA; uniform float uT, uPR, uH; varying float vP, vB, vL;
      void main(){
        float layer = position.x, r0 = position.y * ${R0.toFixed(2)}, a0 = position.z;
        float y0 = ${TOP.toFixed(2)} - layer * ${GAP.toFixed(2)};
        float c = fract(uT * aA.y + aA.x), p = smoothstep(.64, 1., c);         // a third of the time on the way down
        // down the funnel to the ring of trees (p to .78), then in to the point
        float q1 = clamp(p / .78, 0., 1.), q2 = clamp((p - .78) / .22, 0., 1.), ring = ${RING.toFixed(2)} * (.86 + .28 * aA.z);
        float y = mix(y0 * (1. - pow(max(q1, 1e-4), 1.35)), ${OUT.toFixed(2)}, q2);
        float r = mix(ring + (r0 - ring) * pow(max(1. - q1, 1e-4), 2.2), 0., pow(max(q2, 1e-4), .7));
        float a = a0 + uT * .05 + p * 7.5;
        vec4 mv = modelViewMatrix * vec4(cos(a) * r, y, sin(a) * r, 1.);
        vP = p; vL = layer / ${PASSES - 1}.;
        vB = mix(.32, .9, p) + 1.6 * exp(-abs(y) * 2.2) * step(.02, p);         // brightest crossing the ring
        gl_PointSize = (1.1 + 1.4 * p) * uPR * uH / 600. * 24. / -mv.z;
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `${LIT} varying float vP, vB, vL;
      void main(){ vec2 q = gl_PointCoord - .5; float d = dot(q, q) * 4.; if (d > 1.) discard;
        vec3 disc = mix(vec3(.55, .75, 1.), vec3(.34, .5, .8), vL), go = vec3(.39, .82, 1.);
        gl_FragColor = lit(mix(disc, go, vP) * vB * (1. - d) * .8); }`,
    transparent: true, blending: THREE.AdditiveBlending, premultipliedAlpha: true, depthWrite: false,
  }));
  pts.frustumCulled = false; scene.add(pts);

  /* each pass's disc has a faint rim, so the 18 layers read as layers */
  const lineGlow = (col, k) => new THREE.ShaderMaterial({ uniforms: { uC: { value: C(col).multiplyScalar(k) } },
    vertexShader: `attribute float aK; varying float vK; void main(){ vK = aK; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `${LIT} uniform vec3 uC; varying float vK; void main(){ gl_FragColor = lit(uC * vK); }`,
    transparent: true, blending: THREE.AdditiveBlending, premultipliedAlpha: true, depthWrite: false });
  { const rv = [], rk = [], n = 120;
    for (let l = 0; l < PASSES; l++) { const y = TOP - l * GAP, k = l === 0 ? 1 : .42 + .25 * (1 - l / PASSES);
      for (let i = 0; i < n; i++) { const a0 = i / n * Math.PI * 2, a1 = (i + 1) / n * Math.PI * 2; rv.push(Math.cos(a0) * R0, y, Math.sin(a0) * R0, Math.cos(a1) * R0, y, Math.sin(a1) * R0); rk.push(k, k); } }
    const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(rv, 3)); rg.setAttribute('aK', new THREE.Float32BufferAttribute(rk, 1));
    scene.add(new THREE.LineSegments(rg, lineGlow('#64d2ff', .34))); }

  /* the 400 trees: a two-tier ring of small binary trees (trunk, two branches, four twigs); they light up now and then */
  const tv = [], ti = [], lv = [], lc = [];
  const glyph = [[0, 0, 0, .11], [0, .11, -.045, .19], [0, .11, .045, .19], [-.045, .19, -.068, .26], [-.045, .19, -.022, .26], [.045, .19, .022, .26], [.045, .19, .068, .26]];
  const blue = C('#2997ff'), purple = C('#bf5af2');
  for (let i = 0; i < TREES; i++) {
    const tier = i % 2, a = (Math.floor(i / 2) / (TREES / 2)) * Math.PI * 2 + tier * Math.PI / TREES, y = tier ? .2 : -.2, s = 1.15;
    const cx = Math.cos(a) * RING, cz = Math.sin(a) * RING, tx = -Math.sin(a), tz = Math.cos(a);   // along the ring
    glyph.forEach(([x1, y1, x2, y2]) => { tv.push(cx + tx * x1 * s, y + y1 * s - .13, cz + tz * x1 * s, cx + tx * x2 * s, y + y2 * s - .13, cz + tz * x2 * s); ti.push(i / TREES, i / TREES); });
    [-.068, -.022, .022, .068].forEach((x, k) => { lv.push(cx + tx * x * s, y + .27 * s - .13, cz + tz * x * s); const c = (i * 7 + k * 3) % 5 < 3 ? blue : purple; lc.push(c.r, c.g, c.b); });
  }
  const tg = new THREE.BufferGeometry(); tg.setAttribute('position', new THREE.Float32BufferAttribute(tv, 3)); tg.setAttribute('aI', new THREE.Float32BufferAttribute(ti, 1));
  const twinkle = `float tw(float i){ return smoothstep(.93, 1., sin(uT * 1.3 + i * 977.3)) ; }`;
  const trees = new THREE.LineSegments(tg, new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `attribute float aI; uniform float uT; varying float vF; ${twinkle} void main(){ vF = tw(aI); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `${LIT} varying float vF; void main(){ gl_FragColor = lit(mix(vec3(.5, .52, .56), vec3(.55, .9, 1.2), vF) * (.5 + 1.2 * vF)); }`,
    transparent: true, blending: THREE.AdditiveBlending, premultipliedAlpha: true, depthWrite: false,
  }));
  scene.add(trees);
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(lv, 3)); lg.setAttribute('color', new THREE.Float32BufferAttribute(lc, 3));
  lg.setAttribute('aI', new THREE.Float32BufferAttribute(lv.map((_, j) => Math.floor(j / 12) / TREES).filter((_, j) => j % 3 === 0), 1));
  const leaves = new THREE.Points(lg, new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `attribute float aI; attribute vec3 color; uniform float uT, uPR, uH; varying vec3 vC; varying float vF; ${twinkle}
      void main(){ vC = color; vF = tw(aI); vec4 mv = modelViewMatrix * vec4(position, 1.); gl_PointSize = (2.2 + 2.2 * vF) * uPR * uH / 600. * 22. / -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `${LIT} varying vec3 vC; varying float vF; void main(){ vec2 q = gl_PointCoord - .5; float d = dot(q, q) * 4.; if (d > 1.) discard; gl_FragColor = lit(vC * (.55 + 1.4 * vF) * (1. - d * d)); }`,
    transparent: true, blending: THREE.AdditiveBlending, premultipliedAlpha: true, depthWrite: false,
  }));
  scene.add(leaves);

  /* the one point they all come to, glowing, and a faint thread from the ring down to it */
  const glow = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 2.2), new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; vec4 c = modelViewMatrix * vec4(0., 0., 0., 1.); c.xy += position.xy; gl_Position = projectionMatrix * c; }`,
    fragmentShader: `${LIT} uniform float uT; varying vec2 vUv; void main(){ float r = length(vUv - .5) * 2.; float b = exp(-r * r * 22.) * 2.2 + exp(-r * 4.5) * .35 * (.9 + .1 * sin(uT * 2.));
      gl_FragColor = lit(vec3(.62, .88, 1.) * b); }`,
    transparent: true, blending: THREE.AdditiveBlending, premultipliedAlpha: true, depthWrite: false,
  }));
  glow.position.y = OUT; scene.add(glow);
  const thg = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, -.2, 0), new THREE.Vector3(0, OUT, 0)]); thg.setAttribute('aK', new THREE.Float32BufferAttribute([1, 1], 1));
  const thread = new THREE.Line(thg, lineGlow('#64d2ff', .22));
  scene.add(thread);

  /* the four parts, named in the copy's own words */
  const lay = document.createElement('div'); lay.className = 'fn-labs'; lay.setAttribute('aria-hidden', 'true'); box.appendChild(lay);
  // [words, where on wide screens, side; where on phones (beside the stack there is no room: above it), side]
  const V = (x, y) => new THREE.Vector3(x, y, 0);
  const labs = [['18 radar passes', V(R0 + .3, TOP - 1.7), 'l', V(0, TOP + 1.1), 'c'], ['56,300 farm fields', V(-R0 - .3, TOP - 1.7), 'r', V(0, TOP + 2.2), 'c'],
    ['400 decision\ntrees', V(RING + .5, -.2), 'l', V(RING + .35, -.2), 'l'], ['One number per county', V(0, OUT - .75), 'c', V(0, OUT - .85), 'c']]
    .map(([t, p, k, pn, kn]) => { const e = document.createElement('span'); e.textContent = t; lay.appendChild(e); return { e, P: [p, k], N: [pn, kn] }; });
  const align = { l: 'left', r: 'right', c: 'center' };
  const size = () => { labs.forEach(L => { L.w = L.e.offsetWidth; L.h = L.e.offsetHeight; }); U.uH.value = S.H; U.uPR.value = S.dpr; };
  S.onSize = size; document.fonts && document.fonts.ready.then(size); size();

  /* turn: slowly by itself; drag (mouse, pen, or a sideways swipe) to turn it yourself */
  let heading = 0, drag = null, auto = !reduceMotion, spin = 0;
  const el = box;
  el.addEventListener('pointerdown', e => { auto = false; drag = { x: e.clientX, h: heading, id: e.pointerId }; if (e.pointerType !== 'touch') el.setPointerCapture(e.pointerId); el.classList.add('grab'); });
  el.addEventListener('pointermove', e => { if (drag && e.pointerId === drag.id) heading = drag.h + (e.clientX - drag.x) * .4; });
  const up = () => { drag = null; el.classList.remove('grab'); };
  el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);

  const tmp = new THREE.Vector3();
  let clock = reduceMotion ? 21.7 : 0;
  const frame = (t, dt) => {
    if (!reduceMotion) clock += dt;
    U.uT.value = clock;
    if (auto) spin += dt * 4;
    const asp = S.W / Math.max(1, S.H), nar = cl((1.15 - asp) / .6);
    const a = (heading + spin) * Math.PI / 180, e = (24 - 2 * nar) * Math.PI / 180, dist = 37 * (1 + 1.7 * nar);
    const tg = new THREE.Vector3(0, 5.6 + 12 * nar, 0);
    camera.position.set(Math.sin(a) * Math.cos(e) * dist, tg.y + Math.sin(e) * dist, Math.cos(a) * Math.cos(e) * dist);
    camera.lookAt(tg); camera.near = 1; camera.far = 160;
    // phones: the picture is pushed down, so the whole funnel sits under the headline
    const dy = S.H * .1 * nar, FH = S.H + 2 * dy;
    camera.fov = 2 * Math.atan(Math.tan(15 * Math.PI / 180) * FH / S.H) * 180 / Math.PI; camera.aspect = S.W / FH;
    camera.setViewOffset(S.W, FH, 0, 0, S.W, S.H); camera.updateProjectionMatrix();
  };
  const Y = new THREE.Vector3(0, 1, 0);
  const after = () => labs.forEach(L => {
    // the parts turn, the names don't: each label's point turns with the camera, so it keeps its side of the headline
    const [p, k] = S.W < 600 ? L.N : L.P;
    const v = tmp.copy(p).applyAxisAngle(Y, (heading + spin) * Math.PI / 180).project(camera);
    const x = (v.x + 1) / 2 * S.W, y = (1 - v.y) / 2 * S.H;
    L.e.style.textAlign = align[k];
    let left = k === 'l' ? x + 10 : k === 'r' ? x - 10 - L.w : x - L.w / 2;
    left = Math.min(Math.max(left, 12), S.W - L.w - 12);
    L.e.style.transform = `translate(${left.toFixed(1)}px,${(y - L.h / 2).toFixed(1)}px)`;
  });
  window.PPfunnel = { S };
  S.run(frame, { after, watch: box, onFirst: () => document.documentElement.classList.add('has3ds') });
}
