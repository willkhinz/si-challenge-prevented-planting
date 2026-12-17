/* Story, "The problem in three numbers" (Dec 17; Will: "every section needs to be entirely unique"). The drawing's squares
   (one square = 100,000 acres) become 196 tiles which turn over like the letters of a departure board: one by one to purple
   for 2019's 19.6 million unplanted acres as you scroll; then all but 3.48 million turn back for 2026, North Dakota's
   618,767 in blue; then the tiles give way to the 2026 season as a track from March to October, NISAR's 18 passes standing
   on it, every 12 days, up to Aug 12, when FSA put out its first county numbers. It follows the same three steps as the
   drawing (story.js sends them), which stays for browsers without WebGL. Numbers from the page and assets/data.js. */
import { webglOK, reduceMotion } from './common.js';
import { THREE, createStage, cl, mono } from './stage.js';

const sec = document.getElementById('numbers');
if (sec && webglOK()) {
  const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); init().catch(e => { console.warn('3D numbers off:', e); sec.classList.remove('on3d'); }); } }, { rootMargin: '150% 0px' });
  io.observe(sec);
}

const N = 196, COLS = 14, ND = 6.18767, US = 34.8;               // tiles: 2019's 19.6M acres; 2026's 3.48M, North Dakota's 618,767
const easeIO = x => (x = cl(x), x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const MS = Date.UTC(2026, 2, 1), ME = Date.UTC(2026, 10, 1), TL = 18;   // the season's track: Mar 1 to Nov 1, 18 units long
const xOf = d => (Date.parse(d) - MS) / (ME - MS) * TL - TL / 2;

async function init() {
  const stage = sec.querySelector('.scn-stage');
  const box = document.createElement('div'); box.className = 'st3d'; box.setAttribute('aria-hidden', 'true'); stage.prepend(box);
  const S = createStage(box, { fov: 30, bloom: [.55, .4, .8] }), { scene, camera } = S;
  const U = { uT: { value: 0 }, uFill: { value: 0 }, uMode: { value: 0 }, uOpG: { value: 1 }, uOpC: { value: 0 } };
  const sun = new THREE.Vector3(-.4, .85, .35).normalize();

  /* ---- the tiles: thin plates; each turns over (about its own x axis) when its turn comes. Grey on top, the colour under ---- */
  const g = new THREE.InstancedBufferGeometry(), bx = new THREE.BoxGeometry(.82, .08, .82, 1, 1, 1);
  g.index = bx.index; g.setAttribute('position', bx.attributes.position); g.setAttribute('normal', bx.attributes.normal); g.setAttribute('uv', bx.attributes.uv);
  const at = new Float32Array(N * 3); for (let k = 0; k < N; k++) at.set([(k % COLS) - (COLS - 1) / 2, (COLS - 1) / 2 - Math.floor(k / COLS), k], k * 3);   // the first row nearest
  g.setAttribute('aK', new THREE.InstancedBufferAttribute(at, 3)); g.instanceCount = N;
  const tiles = new THREE.Mesh(g, new THREE.ShaderMaterial({
    uniforms: { ...U, uSun: { value: sun } }, transparent: true,
    vertexShader: `attribute vec3 aK; uniform float uFill, uMode; varying vec3 vN, vL; varying float vK, vUp;
      float ease(float x){ x = clamp(x, 0., 1.); return x < .5 ? 4. * x * x * x : 1. - pow(max(-2. * x + 2., 1e-6), 3.) / 2.; }
      void main(){
        float k = aK.z;
        // 2019: tile k turns as the count passes it; 2026: tiles past 34.8 turn back
        float on19 = ease((uFill - k) / 6.), keep = step(k, 34.);
        float flip = mix(on19, keep, uMode);
        float a = flip * 3.14159;
        vec3 p = position; vL = position;
        float c = cos(a), s = sin(a); p.yz = mat2(c, s, -s, c) * p.yz;
        vec3 n = normal; n.yz = mat2(c, s, -s, c) * n.yz; vN = n;
        p.y += sin(a) * .45;                                       // lifts a little as it turns
        vK = k; vUp = normal.y;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p + vec3(aK.x * 1.02, 0., aK.y * 1.02), 1.); }`,
    fragmentShader: `uniform float uMode, uOpG; uniform vec3 uSun; varying vec3 vN, vL; varying float vK, vUp;
      void main(){
        vec3 grey = vec3(.075, .075, .085), purple = vec3(.52, .16, .9), blue = vec3(.02, .42, 1.);
        // the coloured side (under at first); in 2026 North Dakota's tiles blue (6.19 of them: the 7th part blue), the 35th
        // only 0.8 coloured
        float u = vL.x / .82 + .5;
        vec3 col = purple;
        col = mix(col, blue, uMode * (step(vK, 5.5) + step(5.5, vK) * step(vK, 6.5) * step(u, .188)));
        col = mix(col, grey, uMode * step(33.5, vK) * step(vK, 34.5) * step(.8, u));
        vec3 c = vUp < -.5 ? col * 1.25 : vUp > .5 ? grey : grey * .7;
        float d = .55 + .45 * max(dot(normalize(vN), uSun), 0.);
        float e = step(.39, max(abs(vL.x), abs(vL.z)));             // a fine bright edge
        gl_FragColor = vec4(c * d + e * .05, uOpG); }`,
  }));
  tiles.frustumCulled = false; scene.add(tiles);

  /* ---- the season: a track from March to October, the 18 passes standing on it, Aug 12 ---- */
  const cal = new THREE.Group(); cal.position.set(0, 0, 0); scene.add(cal);
  const passes = (window.PP_DATA && PP_DATA.passes) || [];
  const lm = o => new THREE.ShaderMaterial({ uniforms: { uOp: U.uOpC, uC: { value: new THREE.Color(o.c) }, uA: { value: o.a ?? 1 } }, transparent: true, depthWrite: false, blending: o.add ? THREE.AdditiveBlending : THREE.NormalBlending,
    vertexShader: `void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform vec3 uC; uniform float uA, uOp; void main(){ gl_FragColor = vec4(uC, uA * uOp); }` });
  const line = (pts, m) => { const q = new THREE.BufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); const l = new THREE.LineSegments(q, m); l.frustumCulled = false; cal.add(l); return l; };
  const tick = [-TL / 2, 0, 0, TL / 2, 0, 0];
  ['03', '04', '05', '06', '07', '08', '09', '10', '11'].forEach(m => { const x = xOf(`2026-${m}-01`); tick.push(x, 0, 0, x, 0, .35); });
  line(tick, lm({ c: '#86868b', a: .9 }));
  // the passes: thin columns of light, each rising when the sweep reaches its date
  const pg = new THREE.InstancedBufferGeometry(), cyl = new THREE.CylinderGeometry(.035, .035, 1, 10, 1, true); cyl.translate(0, .5, 0);
  pg.index = cyl.index; pg.setAttribute('position', cyl.attributes.position); pg.setAttribute('normal', cyl.attributes.normal);
  pg.setAttribute('aX', new THREE.InstancedBufferAttribute(new Float32Array(passes.map(xOf)), 1)); pg.instanceCount = passes.length;
  const sweep = { value: -TL / 2 - 1 };
  const posts = new THREE.Mesh(pg, new THREE.ShaderMaterial({ uniforms: { uOp: U.uOpC, uSweep: sweep }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute float aX; uniform float uSweep; varying float vY, vOn;
      void main(){ vOn = smoothstep(aX - .1, aX + .5, uSweep); vY = position.y; vec3 p = position; p.y *= 1.6 * vOn; p.x += aX; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `uniform float uOp; varying float vY, vOn; void main(){ gl_FragColor = vec4(vec3(.1, .55, 1.) * (1.4 - vY) * vOn * uOp, 1.); }` }));
  posts.frustumCulled = false; cal.add(posts);
  // the sweep: the season so far, a bright line along the track
  const sw = new THREE.Mesh(new THREE.PlaneGeometry(1, .06), new THREE.ShaderMaterial({ uniforms: { uOp: U.uOpC }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform float uOp; varying vec2 vUv; void main(){ gl_FragColor = vec4(vec3(.35, .7, 1.) * (.4 + .8 * vUv.x) * uOp, 1.); }` }));
  sw.rotation.x = -Math.PI / 2; sw.position.y = .005; cal.add(sw);
  // Aug 12: a tall white slab
  const fx = xOf('2026-08-12');
  const slabM = new THREE.ShaderMaterial({ uniforms: { uOp: U.uOpC, uH: { value: 0 } }, transparent: true,
    vertexShader: `uniform float uH; varying vec3 vN; varying float vY; void main(){ vN = normal; vY = position.y + .5; vec3 p = position; p.y = (p.y + .5) * uH; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `uniform float uOp; varying vec3 vN; varying float vY; void main(){ float d = .6 + .4 * max(dot(normalize(vN), normalize(vec3(-.4, .5, .8))), 0.); gl_FragColor = vec4(vec3(.96) * d * (.75 + .5 * vY), uOp); }` });
  const slab = new THREE.Mesh(new THREE.BoxGeometry(.16, 1, .5), slabM); slab.position.x = fx; cal.add(slab);

  /* ---- words, from the drawing ---- */
  const lay = document.createElement('div'); lay.className = 'rd-labs'; box.appendChild(lay);
  const labs = [];
  const lab = (html, p, cls, show) => { const e = document.createElement('div'); e.className = 'rd-l ' + cls; e.innerHTML = html; lay.appendChild(e); labs.push({ e, p, op: 0, show }); };
  lab('2019: 19.6 million acres unplanted', () => new THREE.Vector3(-COLS / 2 - .2, 0, COLS / 2 + .9), 'l note', i => i === 0 ? 1 : 0);
  lab('2026: 3.48 million acres · North Dakota in blue', () => new THREE.Vector3(-COLS / 2 - .2, 0, COLS / 2 + .9), 'l note', i => i === 1 ? 1 : 0);
  lab('Each square: 100,000 acres', () => new THREE.Vector3(COLS / 2 + .2, 0, COLS / 2 + .9), 'r gnd', i => i < 2 ? 1 : 0);
  ['Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct'].forEach((m, k) => lab(m, () => new THREE.Vector3(xOf(`2026-${String(k + 3).padStart(2, '0')}-15`), 0, .75), 'c gnd', i => i === 2 ? 1 : 0));
  lab(`<span class="b">NISAR passed over ${passes.length} times, every 12 days</span>`, () => new THREE.Vector3(xOf(passes[0] || '2026-03-12') - .1, 2.05, 0), 'l note', i => i === 2 ? 1 : 0);
  lab('<b class="big">Aug 12</b><span>FSA\'s first 2026 county numbers</span>', () => new THREE.Vector3(fx - .25, slabM.uniforms.uH.value * .82, 0), 'r', i => i === 2 ? 1 : 0);

  /* ---- the camera: over the tiles, then down to the season's track ---- */
  const K = [[0, 0, .4, 33, -14, 50, 30], [0, 0, 1.6, 30, 6, 54, 30], [1.2, 1.1, 0, 17.5, -20, 13, 34]], ks = [0, 1, 2];
  const F = [0, 1, 2, 3, 4, 5, 6].map(j => mono(ks, K.map(k => k[j])));
  let want = 0, have = -1, cur = 0, lp = 0, clock = 0, t2 = -1;
  const update = (t, i, l) => { cur = i; lp = l; want = i + (reduceMotion ? 0 : easeIO((l - .5) / .5) * (i < 2 ? 1 : 0)); };
  sec.dispatchEvent(new CustomEvent('pp:3d', { detail: update }));
  const tgt = new THREE.Vector3(), tmp = new THREE.Vector3();
  const frame = (t, dt) => {
    clock += dt;
    have = have < 0 ? want : have + (want - have) * (reduceMotion ? 1 : 1 - Math.exp(-dt * 4));
    // step 1 fills with scroll; step 2 turns the tiles back; step 3 shows the season
    const fill = cur === 0 ? (reduceMotion ? N : N * easeIO(lp * 1.3 + .05) + 6) : N + 6;
    U.uFill.value = fill;
    U.uMode.value += ((cur >= 1 ? 1 : 0) - U.uMode.value) * (reduceMotion ? 1 : 1 - Math.exp(-dt * 2.2));
    const cOn = cur === 2 ? 1 : 0;
    U.uOpC.value += (cOn - U.uOpC.value) * (reduceMotion ? 1 : 1 - Math.exp(-dt * 3));
    U.uOpG.value += ((cur === 2 ? 0 : 1) - U.uOpG.value) * (reduceMotion ? 1 : 1 - Math.exp(-dt * 3));
    tiles.visible = U.uOpG.value > .01; cal.visible = U.uOpC.value > .01;
    if (cur === 2) { if (t2 < 0) t2 = clock; } else t2 = -1;
    const age = t2 < 0 ? 0 : reduceMotion ? 99 : clock - t2;
    sweep.value = -TL / 2 + Math.min(1, age / 4.2) * TL;
    sw.scale.x = Math.max(.001, sweep.value + TL / 2); sw.position.x = -TL / 2 + sw.scale.x / 2;
    slabM.uniforms.uH.value = 3.2 * easeIO((sweep.value - fx) / 1.6);
    const c = cl(have, 0, 2), asp = S.W / Math.max(1, S.H), nar = cl((1.1 - asp) / .6), wide = S.W >= 834;
    tgt.set(F[0](c), F[1](c), F[2](c));
    const dist = F[3](c) * (1 + .9 * nar), az = (F[4](c) + (reduceMotion ? 0 : Math.sin(clock * .1) * 2)) * Math.PI / 180, el = F[5](c) * Math.PI / 180;
    camera.position.set(tgt.x + Math.sin(az) * Math.cos(el) * dist, tgt.y + Math.sin(el) * dist, tgt.z + Math.cos(az) * Math.cos(el) * dist);
    camera.lookAt(tgt);
    const cx = wide ? .63 : .5, cy = wide ? .5 : .3, FW = S.W * (1 + 2 * Math.abs(cx - .5)), FH = S.H * (1 + 2 * Math.abs(cy - .5));
    camera.fov = 2 * Math.atan(Math.tan(F[6](c) * Math.PI / 360) * FH / S.H) * 180 / Math.PI;
    camera.aspect = FW / FH; camera.setViewOffset(FW, FH, cx > .5 ? 0 : FW - S.W, cy < .5 ? FH - S.H : 0, S.W, S.H);
    camera.near = .2; camera.far = 200; camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  };
  const size = () => labs.forEach(L => { L.w = L.e.offsetWidth; L.h = L.e.offsetHeight; });
  S.onSize = size; document.fonts && document.fonts.ready.then(size); size();
  const after = () => labs.forEach(L => {
    const w = L.show(cur); L.op += (w - L.op) * (reduceMotion ? 1 : .12);
    tmp.copy(L.p()).project(camera); const vis = tmp.z < 1 && Math.abs(tmp.x) < .97 && Math.abs(tmp.y) < .95;
    L.e.style.opacity = vis ? L.op.toFixed(3) : 0; if (!vis || L.op < .01) return;
    const x = (tmp.x + 1) / 2 * S.W, y = (1 - tmp.y) / 2 * S.H, k = L.e.classList;
    let left = k.contains('l') ? x + 10 : k.contains('r') ? x - 10 - L.w : x - L.w / 2;
    left = Math.min(Math.max(left, 10), S.W - L.w - 10);
    L.e.style.transform = `translate(${left.toFixed(1)}px,${(y - L.h / 2).toFixed(1)}px)`;
  });
  window.PPnums = { S, U };
  await S.warm();
  S.run(frame, { after, watch: sec, onFirst: () => sec.classList.add('on3d') });
}
