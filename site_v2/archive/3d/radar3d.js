/* Story, "Why radar" (Dec 17): the drawing of three satellites over a wet field, made a 3D scene of its own (Will: "every
   section needs to be entirely unique"). A slice of farmland floats in the dark like a museum cutaway: soil layers on its
   cut faces, rows of young corn either side of a soaked field with standing water, a storm cloud raining on it. The
   satellites stay out of the picture; what comes down from them is shown instead, as the cards say: the camera's light
   (Sentinel-2) stops on the top of the cloud; Sentinel-1's short waves (5.6 cm, drawn as close wave crests) come through the
   cloud and bounce off the tops of the leaves; NISAR's long waves (24 cm, crests 4.3 times further apart) reach down past the
   leaves to the stems and soil. It follows the same four steps as the drawing (story.js sends them), which stays as it was
   for browsers without WebGL. An illustration of the page's text, not to scale. */
import { webglOK, reduceMotion } from './common.js';
import { THREE, createStage, cl, mono } from './stage.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const sec = document.getElementById('why-radar');
if (sec && webglOK()) {
  const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); init().catch(e => { console.warn('3D radar scene off:', e); sec.classList.remove('on3d'); }); } }, { rootMargin: '150% 0px' });
  io.observe(sec);
}

const BX = 30, BZ = 7, BD = 6, WET = 9, CLB = 13, CLT = 18;     // the block (x ±30, z ±7, 6 deep), the soaked field (x ±9), the cloud's base and top
const easeO = x => 1 - Math.pow(1 - cl(x), 3);
let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;   // the same field on every visit
const lin = h => new THREE.Color(h);                               // hex (sRGB) -> the working colour space

/* a young corn plant (~1.9 tall): a tapered stalk and eight leaves which rise, then droop */
function cornGeometry() {
  const parts = [];
  const st = new THREE.CylinderGeometry(.016, .032, 1.9, 6, 1, true); st.translate(0, .95, 0); st.deleteAttribute('uv'); parts.push(st);
  for (let k = 0; k < 8; k++) {
    const h = .32 + k * .2, len = .62 + .5 * Math.sin(Math.PI * (k + 1) / 9), droop = .55 + .25 * (k % 2), N = 7, pos = [], idx = [];
    for (let i = 0; i <= N; i++) {
      const u = i / N, w = .07 * Math.sin(Math.PI * Math.min(1, u * 1.1 + .1)) + .005;
      const x = u * len, y = h + u * len * .62 - droop * u * u * len, tw = u * .5;   // out, up, then down; a slight twist
      pos.push(x, y - w * Math.sin(tw), -w * Math.cos(tw), x, y + w * Math.sin(tw), w * Math.cos(tw));
    }
    for (let i = 0; i < N; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
    g.computeVertexNormals(); g.rotateY(k * 2.4 + (k % 2) * Math.PI); parts.push(g);
  }
  return mergeGeometries(parts);
}

async function init() {
  const stage = sec.querySelector('.scn-stage');
  const box = document.createElement('div'); box.className = 'st3d'; box.setAttribute('aria-hidden', 'true'); stage.prepend(box);
  const S = createStage(box, { fov: 34, bloom: [.62, .5, .74], dprMax: 1.6 }), { scene, camera, renderer } = S, M = S.mobile;
  camera.far = 400;

  /* a dark storm sky for the water to reflect */
  { const es = new THREE.Scene();
    es.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide,
      vertexShader: `varying vec3 vD; void main(){ vD = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
      fragmentShader: `varying vec3 vD; void main(){ float h = normalize(vD).y; gl_FragColor = vec4(mix(vec3(.003, .004, .006), vec3(.11, .13, .17), smoothstep(-.05, .7, h)), 1.); }` })));
    const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(es, 0).texture; pm.dispose(); }
  scene.add(new THREE.HemisphereLight(0x61738f, 0x0b0806, 1.1));
  const sky = new THREE.DirectionalLight(0xaebed6, .75); sky.position.set(-10, 30, 16); scene.add(sky);
  const fill = new THREE.DirectionalLight(0xb9a892, .6); fill.position.set(6, 5, 40); scene.add(fill);   // a low light from the front, so the cut faces read

  /* ---- the ground: furrowed soil either side, the soaked field with standing water in the middle ---- */
  const puddles = [];
  for (let k = 0; k < 16; k++) puddles.push({ x: (rnd() * 2 - 1) * (WET - 1.6), z: (rnd() * 2 - 1) * (BZ - 1.4), r: .8 + rnd() * 1.9, e: .45 + rnd() * .5, a: rnd() * Math.PI });
  const blobs = (g, X, Z, sx, sz, grow, style) => puddles.forEach((p, k) => {
    g.save(); g.translate(X(p.x), Z(p.z)); g.rotate(p.a); g.fillStyle = style;
    for (let j = 0; j < 5; j++) { const o = ((k * 7 + j * 3) % 5 - 2) * .28 * p.r; g.beginPath(); g.ellipse(o * sx, o * .4 * sz, (p.r * (1 - j * .12) + grow) * sx, (p.r * p.e * (1 - j * .1) + grow) * sz, 0, 0, Math.PI * 2); g.fill(); }
    g.restore();
  });
  const TW = 2048, TH = 512, X = x => (x + BX) / (2 * BX) * TW, Z = z => (z + BZ) / (2 * BZ) * TH, sx = TW / (2 * BX), sz = TH / (2 * BZ);
  const top = document.createElement('canvas'); top.width = TW; top.height = TH; const g = top.getContext('2d');
  const rgh = document.createElement('canvas'); rgh.width = TW; rgh.height = TH; const r = rgh.getContext('2d');
  g.fillStyle = '#3a2a1f'; g.fillRect(0, 0, TW, TH); r.fillStyle = '#f0f0f0'; r.fillRect(0, 0, TW, TH);
  for (let z = -7; z <= 7; z += 2) { g.fillStyle = 'rgba(0,0,0,.34)'; g.fillRect(0, Z(z) - 9, TW, 18); }              // furrows between the rows
  for (let z = -6; z <= 6; z += 2) { g.fillStyle = 'rgba(120,96,70,.16)'; g.fillRect(0, Z(z) - 5, TW, 10); }         // the ridges the rows stand on
  for (let k = 0; k < 14000; k++) { const v = rnd(); g.fillStyle = v < .5 ? `rgba(0,0,0,${.05 + rnd() * .08})` : `rgba(150,120,90,${.04 + rnd() * .06})`; g.fillRect(rnd() * TW, rnd() * TH, 2 + rnd() * 3, 2 + rnd() * 3); }
  g.fillStyle = '#1f1610'; g.fillRect(X(-WET), 0, X(WET) - X(-WET), TH);                                               // the soaked field: dark, glossy
  r.fillStyle = '#7a7a7a'; r.fillRect(X(-WET), 0, X(WET) - X(-WET), TH);
  for (let k = 0; k < 5000; k++) { g.fillStyle = `rgba(0,0,0,${.06 + rnd() * .1})`; g.fillRect(X(-WET) + rnd() * (X(WET) - X(-WET)), rnd() * TH, 2 + rnd() * 4, 2 + rnd() * 4); }
  blobs(g, X, Z, sx, sz, .35, 'rgba(20,16,12,.55)'); blobs(g, X, Z, sx, sz, 0, '#0d131b');                            // wet rims, then the water
  blobs(r, X, Z, sx, sz, .3, '#3a3a3a'); blobs(r, X, Z, sx, sz, 0, '#0c0c0c');
  const tx = c => { const t = new THREE.CanvasTexture(c); t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t; };
  const topT = tx(top); topT.colorSpace = THREE.SRGBColorSpace; const rghT = tx(rgh);

  /* the cut faces: dark topsoil with roots under the rows, then subsoil; under the soaked field, the soil is waterlogged */
  const layers = (w, units, wet) => {
    const c = document.createElement('canvas'); c.width = w; c.height = 256; const q = c.getContext('2d'), U = w / units, D = 256 / BD;
    const gr = q.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, '#33231a'); gr.addColorStop(.06, '#33231a'); gr.addColorStop(.075, '#4a3524'); gr.addColorStop(.42, '#553e28'); gr.addColorStop(.46, '#62492f'); gr.addColorStop(.8, '#3d2d1d'); gr.addColorStop(1, '#0d0906');
    q.fillStyle = gr; q.fillRect(0, 0, w, 256);
    for (let k = 0; k < w * 6; k++) { q.fillStyle = rnd() < .5 ? `rgba(0,0,0,${.08 + rnd() * .12})` : `rgba(170,140,100,${.05 + rnd() * .08})`; q.fillRect(rnd() * w, rnd() * 256, 1 + rnd() * 3, 1 + rnd() * 2); }
    for (let k = 0; k < w / 6; k++) { q.fillStyle = `rgba(110,96,80,${.25 + rnd() * .3})`; q.beginPath(); q.ellipse(rnd() * w, D * (2.6 + rnd() * 3.2), 1 + rnd() * 3, 1 + rnd() * 2, 0, 0, 7); q.fill(); }   // stones
    if (wet) { const a = (units / 2 - WET) * U, b = (units / 2 + WET) * U, wg = q.createLinearGradient(0, 0, 0, D * 2.6);
      wg.addColorStop(0, 'rgba(8,12,18,.9)'); wg.addColorStop(.6, 'rgba(14,22,34,.75)'); wg.addColorStop(1, 'rgba(14,22,34,0)');
      q.fillStyle = wg; q.fillRect(a, 0, b - a, D * 2.6);
      q.fillStyle = 'rgba(100,150,210,.22)'; q.fillRect(a, D * 1.55, b - a, 2); }                                       // where the water stands in the soil
    q.strokeStyle = 'rgba(190,170,130,.22)'; q.lineWidth = 1;                                                            // roots under the planted rows
    for (let x = .5; x < units; x += .9) { if (wet && Math.abs(x - units / 2) < WET + .3) continue;
      for (let j = 0; j < 3; j++) { q.beginPath(); let px = x * U, py = D * .28; q.moveTo(px, py); for (let s = 0; s < 6; s++) { px += (rnd() - .5) * 6; py += D * (.12 + rnd() * .12); q.lineTo(px, py); } q.stroke(); } }
    const t = tx(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  };
  const soil = t => new THREE.MeshStandardMaterial({ map: t, roughness: .96, metalness: 0, envMapIntensity: .2 });
  const front = layers(2048, 2 * BX, true), side = layers(512, 2 * BZ, false);
  const block = new THREE.Mesh(new THREE.BoxGeometry(2 * BX, BD, 2 * BZ), [soil(side), soil(side),
    new THREE.MeshStandardMaterial({ map: topT, roughnessMap: rghT, roughness: 1, metalness: 0, envMapIntensity: 1.1 }),
    new THREE.MeshBasicMaterial({ color: 0x000000 }), soil(front), soil(front)]);
  block.position.y = -BD / 2; scene.add(block);

  /* rain rings on the standing water */
  const mk = document.createElement('canvas'); mk.width = 512; mk.height = 400; const m = mk.getContext('2d');
  m.fillStyle = '#000'; m.fillRect(0, 0, 512, 400);
  blobs(m, x => (x + WET) / (2 * WET) * 512, z => (z + BZ) / (2 * BZ) * 400, 512 / (2 * WET), 400 / (2 * BZ), -.1, '#fff');
  const U = { uT: { value: 0 } };
  const ripples = new THREE.Mesh(new THREE.PlaneGeometry(2 * WET, 2 * BZ), new THREE.ShaderMaterial({
    uniforms: { ...U, tM: { value: tx(mk) } },
    vertexShader: `varying vec2 vUv, vP; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.); vP = w.xz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D tM; uniform float uT; varying vec2 vUv, vP;
      float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      void main(){
        float m = texture2D(tM, vUv).r; if (m < .02) discard;
        vec2 cell = floor(vP / .7); float acc = 0.;
        for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
          vec2 c = cell + vec2(float(i), float(j)); float k = h(c);
          vec2 o = (vec2(h(c + 3.1), h(c + 7.7)) - .5) * .45, d = vP - ((c + .5) * .7 + o);
          float ph = fract(uT * (.5 + .45 * k) + k * 9.), r = ph * .42;
          acc += smoothstep(.022, 0., abs(length(d) - r)) * (1. - ph) * (1. - ph);
        }
        gl_FragColor = vec4(vec3(.5, .6, .72) * acc * m * .42, 1.); }`,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  ripples.rotation.x = -Math.PI / 2; ripples.position.y = .015; ripples.renderOrder = 1; scene.add(ripples);

  /* ---- the corn: rows either side, swaying a little in the wind ---- */
  const spots = [];
  for (const [a, b] of [[-BX + .6, -WET - .5], [WET + .5, BX - .6]]) for (let z = -6; z <= 6; z += 2) for (let x = a; x <= b; x += .9) spots.push([x + (rnd() - .5) * .25, z + (rnd() - .5) * .2]);
  const cornM = new THREE.MeshStandardMaterial({ roughness: .6, metalness: 0, side: THREE.DoubleSide, envMapIntensity: .5 });
  cornM.onBeforeCompile = sh => { sh.uniforms.uT = U.uT;
    sh.vertexShader = 'uniform float uT;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      float ph_ = instanceMatrix[3].x * .6 + instanceMatrix[3].z * 1.3;
      transformed.x += sin(uT * 1.4 + ph_) * .05 * transformed.y * transformed.y; transformed.z += cos(uT * 1.1 + ph_) * .02 * transformed.y * transformed.y;`); };
  const corn = new THREE.InstancedMesh(cornGeometry(), cornM, spots.length), o = new THREE.Object3D(), cc = new THREE.Color();
  spots.forEach(([x, z], k) => { o.position.set(x, 0, z); o.rotation.set((rnd() - .5) * .08, rnd() * 6.28, (rnd() - .5) * .08); o.scale.setScalar(.85 + rnd() * .3); o.updateMatrix(); corn.setMatrixAt(k, o.matrix);
    corn.setColorAt(k, cc.copy(lin('#3f8a46')).lerp(lin('#6aa84f'), rnd() * .6).multiplyScalar(.85 + rnd() * .3)); });
  scene.add(corn);

  /* ---- the storm cloud: soft puffs, dark underneath, paler on top, drifting east ---- */
  const pc = document.createElement('canvas'); pc.width = pc.height = 128; const p2 = pc.getContext('2d');
  for (let k = 0; k < 9; k++) { const x = 64 + (rnd() - .5) * 44, y = 64 + (rnd() - .5) * 34, rr = 22 + rnd() * 26, gr = p2.createRadialGradient(x, y, 0, x, y, rr);
    gr.addColorStop(0, `rgba(${200 + rnd() * 55 | 0},255,255,.55)`); gr.addColorStop(1, 'rgba(255,255,255,0)'); p2.fillStyle = gr; p2.fillRect(0, 0, 128, 128); }
  const NP = M ? 170 : 260, pf = new Float32Array(NP * 4), ps = new Float32Array(NP), base = [];
  for (let k = 0; k < NP; k++) {
    const under = k < NP * .4, x = (rnd() * 2 - 1) * 35, z = (rnd() * 2 - 1) * 8.2;
    const y = under ? CLB + .9 + rnd() * 1.1 : CLB + 1.6 + rnd() * (CLT - CLB - 1.6) * (.6 + .4 * Math.cos(x / 35 * 1.5));
    base.push([x, y, z, (under ? 4.2 : 3.2) + rnd() * 3.4, rnd()]);
  }
  const cg = new THREE.InstancedBufferGeometry(), qg = new THREE.PlaneGeometry(1, 1);
  cg.index = qg.index; cg.setAttribute('position', qg.attributes.position); cg.setAttribute('uv', qg.attributes.uv);
  cg.setAttribute('aPuff', new THREE.InstancedBufferAttribute(pf, 4)); cg.setAttribute('aSeed', new THREE.InstancedBufferAttribute(ps, 1)); cg.instanceCount = NP;
  const CU = { uT: U.uT, tP: { value: tx(pc) }, uHit0: { value: 0 }, uB1: { value: 0 }, uB2: { value: 0 } };
  const cloud = new THREE.Mesh(cg, new THREE.ShaderMaterial({
    uniforms: CU,
    vertexShader: `attribute vec4 aPuff; attribute float aSeed; uniform float uT; varying vec2 vUv; varying float vH, vS, vX; varying vec3 vW;
      void main(){
        vec3 c = aPuff.xyz; c.x = mod(c.x + uT * .32 + 36., 72.) - 36.;
        vec3 R = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), Up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
        float a = aSeed * 6.2832 + uT * .02; vec2 p = mat2(cos(a), -sin(a), sin(a), cos(a)) * position.xy;
        vec3 w = c + (R * p.x + Up * p.y) * aPuff.w;
        vUv = uv; vW = w; vX = c.x; vS = aSeed; vH = clamp((w.y - ${CLB.toFixed(1)}) / ${(CLT - CLB).toFixed(1)}, 0., 1.);
        gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }`,
    fragmentShader: `uniform sampler2D tP; uniform float uHit0, uB1, uB2; varying vec2 vUv; varying float vH, vS, vX; varying vec3 vW;
      void main(){
        vec4 t = texture2D(tP, vUv); float a = t.a * smoothstep(35.5, 29., abs(vX));
        vec3 c = mix(vec3(.028, .033, .044), vec3(.2, .225, .27), pow(max(vH, 1e-4), 1.25)) * (.82 + .3 * vS);
        c += vec3(1., .96, .9) * uHit0 * smoothstep(7.5, 0., length(vW.xz)) * smoothstep(.35, 1., vH) * 1.1;   // the camera's light on the top
        c += vec3(.37, .6, .84) * uB1 * smoothstep(2.6, 0., length(vW.xz - vec2(${(-18).toFixed(1)} - (vW.y - 2.1) * .3, (vW.y - 2.1) * -.25))) * .5;
        c += vec3(.16, .59, 1.) * uB2 * smoothstep(3.2, 0., length(vW.xz - vec2(18. + (vW.y) * .32, vW.y * -.25))) * .55;
        gl_FragColor = vec4(c, a * .92); }`,
    transparent: true, depthWrite: false,
  }));
  cloud.frustumCulled = false; cloud.renderOrder = 3; scene.add(cloud);
  const order = base.map((_, k) => k), dep = new Float32Array(NP), v3 = new THREE.Vector3();
  const sortPuffs = t => {     // back to front, every frame (they drift and the camera moves)
    base.forEach((b, k) => { const x = ((b[0] + t * .32 + 36) % 72 + 72) % 72 - 36; v3.set(x, b[1], b[2]).applyMatrix4(camera.matrixWorldInverse); dep[k] = v3.z; });
    order.sort((a, b) => dep[a] - dep[b]);
    order.forEach((k, j) => { const b = base[k]; pf.set([b[0], b[1], b[2], b[3]], j * 4); ps[j] = b[4]; });
    cg.attributes.aPuff.needsUpdate = cg.attributes.aSeed.needsUpdate = true;
  };

  /* ---- rain ---- */
  const NR = M ? 700 : 1500, rp = new Float32Array(NR * 6), rs = new Float32Array(NR * 8);
  for (let k = 0; k < NR; k++) { const x = (rnd() * 2 - 1) * (BX - .4), z = (rnd() * 2 - 1) * (BZ - .3), ph = rnd(), sp = .8 + rnd() * .35;
    for (let e = 0; e < 2; e++) { rp.set([x, e, z], (k * 2 + e) * 3); rs.set([ph, sp, rnd(), 0], (k * 2 + e) * 4); } }
  const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.BufferAttribute(rp, 3)); rg.setAttribute('aS', new THREE.BufferAttribute(rs, 4));
  const rain = new THREE.LineSegments(rg, new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `attribute vec4 aS; uniform float uT; varying float vA;
      void main(){
        float f = fract(aS.x + uT * aS.y), top = ${(CLB - .3).toFixed(1)}, y = top - f * top + position.y * (.5 + .3 * aS.z);
        vec3 p = vec3(position.x + (y - top) * -.12, y, position.z);
        vA = (1. - position.y * .85) * smoothstep(0., .4, y) * smoothstep(top, top - 1.5, y);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `varying float vA; void main(){ gl_FragColor = vec4(vec3(.62, .71, .82), vA * .3); }`,
    transparent: true, depthWrite: false,
  }));
  rain.frustumCulled = false; rain.renderOrder = 2; scene.add(rain);

  /* ---- what comes down from the satellites ---- */
  const UPV = new THREE.Vector3(0, 1, 0);
  const beam = (p0, p1, rad, col, lam, bands) => {
    const L = p0.distanceTo(p1), u = { uCol: { value: lin(col) }, uL: { value: L }, uFront: { value: 0 }, uLam: { value: lam }, uSpd: { value: 3.2 }, uT: U.uT,
      uI: { value: 1 }, uBands: { value: bands }, uDir: { value: 1 }, uCB: { value: CLB }, uCT: { value: CLT } };
    const mat = (dir, w) => new THREE.ShaderMaterial({
      uniforms: { ...u, uDir: { value: dir }, uFront: { value: 0 }, uI: { value: dir > 0 ? 1 : .42 } },
      vertexShader: `uniform float uL; varying float vS; varying vec3 vN, vW;
        void main(){ vS = (.5 - position.y) * uL; vN = normalize(mat3(modelMatrix) * normal); vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `uniform vec3 uCol; uniform float uL, uFront, uLam, uSpd, uT, uI, uBands, uDir, uCB, uCT; varying float vS; varying vec3 vN, vW;
        void main(){
          float s = uDir > 0. ? vS : uL - vS; if (s > uFront) discard;
          vec3 V = normalize(cameraPosition - vW), n = normalize(vN + vec3(1e-5));
          float edge = pow(max(abs(dot(n, V)), 1e-4), 1.7);   // never 0 to a fractional power: Apple GPUs return NaN
          float crest = uBands * pow(max(.5 + .5 * cos(6.28318 * (s - uT * uSpd) / uLam), 1e-4), 8.);
          float head = smoothstep(uFront - 2.4, uFront, s) * (1. - step(uL - .05, uFront));
          float cloud = smoothstep(uCB - .5, uCB + 1., vW.y) * smoothstep(uCT + 1., uCT - .5, vW.y);
          float b = (.14 + crest * .95 + head * 1.6) * edge * smoothstep(0., 6., uDir > 0. ? s : uL - s) * (1. - .5 * cloud);
          gl_FragColor = vec4(uCol * b * uI, 1.); }`,
      transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    });
    const make = (dir, w) => { const mm = new THREE.Mesh(new THREE.CylinderGeometry(rad * w, rad * w * 1.1, 1, 32, 1, true), mat(dir, w));
      mm.position.copy(p0).add(p1).multiplyScalar(.5); mm.quaternion.setFromUnitVectors(UPV, p0.clone().sub(p1).normalize()); mm.scale.y = L; mm.renderOrder = 4; mm.frustumCulled = false; scene.add(mm); return mm; };
    return { L, down: make(1, 1), back: bands ? make(-1, 1.5) : null, p0, p1, t0: -1, on: false };
  };
  const B = [
    beam(new THREE.Vector3(0, 44, -3), new THREE.Vector3(0, CLT - .7, 0), 1.5, '#fff6ea', 3.2, .22),                 // Sentinel-2: light, stopped by the cloud
    beam(new THREE.Vector3(-30, 44, -10), new THREE.Vector3(-18, 2.1, 0), .72, '#5e9ad6', .42, 1),                    // Sentinel-1: 5.6 cm
    beam(new THREE.Vector3(31, 44, -10), new THREE.Vector3(18, .04, 0), 1.0, '#2997ff', .42 * 24 / 5.6, 1),           // NISAR: 24 cm
  ];
  /* where they land: rings spreading on the cloud top, on the leaf tops, on the soil */
  const ringM = (col, cnt) => new THREE.ShaderMaterial({
    uniforms: { uCol: { value: lin(col) }, uT: U.uT, uI: { value: 0 }, uN: { value: cnt } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform vec3 uCol; uniform float uT, uI, uN; varying vec2 vUv;
      void main(){ vec2 p = vUv * 2. - 1.; float r = length(p); if (r > 1.) discard; float acc = 0.;
        for (int k = 0; k < 3; k++) { float ph = fract(uT * .5 + float(k) / 3.); acc += smoothstep(.045, 0., abs(r - ph)) * (1. - ph) * (1. - ph); }
        gl_FragColor = vec4(uCol * (acc * uN + smoothstep(.5, 0., r) * .9) * uI, 1.); }`,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
  });
  const ring = (p, size, col, cnt) => { const mm = new THREE.Mesh(new THREE.PlaneGeometry(size, size), ringM(col, cnt)); mm.rotation.x = -Math.PI / 2; mm.position.copy(p); mm.renderOrder = 5; scene.add(mm); return mm; };
  const R0 = ring(new THREE.Vector3(0, CLT - .4, 0), 9, '#fff6ea', .5), R1 = ring(new THREE.Vector3(-18, 2.12, 0), 4.6, '#5e9ad6', 1), R2 = ring(new THREE.Vector3(18, .05, 0), 5.4, '#2997ff', 1);
  const L1 = new THREE.PointLight(0x5e9ad6, 0, 9, 1.6); L1.position.set(-18, 2.8, 0);
  const L2 = new THREE.PointLight(0x2997ff, 0, 8, 1.4); L2.position.set(18, .7, 0); scene.add(L1, L2);

  /* ---- words, from the drawing: the satellites, what happens to each look, and the three fields ---- */
  const lay = document.createElement('div'); lay.className = 'rd-labs'; box.appendChild(lay);
  const credit = document.createElement('p'); credit.className = 'st-credit'; credit.textContent = 'An illustration, not to scale'; box.appendChild(credit);
  const labs = [];
  const lab = (html, p, cls, show) => { const e = document.createElement('div'); e.className = 'rd-l ' + cls; e.innerHTML = html; lay.appendChild(e); labs.push({ e, p, op: 0, show }); };
  const along = (b, y) => b.p0.clone().lerp(b.p1, (b.p0.y - y) / (b.p0.y - b.p1.y));
  lab('<b>Sentinel-2</b><span>camera</span>', along(B[0], CLT + 3.6), 'l', i => i >= 1 ? (i === 1 ? 1 : .45) : 0);
  lab('Blocked by clouds', new THREE.Vector3(2.4, CLT + 1.4, 0), 'l note', i => i === 1 ? 1 : 0);
  lab('<b>Sentinel-1</b><span>short-wave radar · 5.6 cm</span>', along(B[1], 8.2), 'r', i => i >= 2 ? (i === 2 ? 1 : .45) : 0);
  lab('Bounces off the leaf tops', new THREE.Vector3(-15.6, 2.9, 0), 'l note', i => i === 2 ? 1 : 0);
  lab('<b>NISAR</b><span>long-wave radar · 24 cm</span><span class="b">every 12 days</span>', along(B[2], 7.6), 'l', i => i >= 3 ? 1 : 0);
  lab('Reaches the stems and soil', new THREE.Vector3(15.4, .8, 0), 'r note', i => i === 3 ? 1 : 0);
  [['Planted', -19.5], ['Too wet to plant', 0], ['Planted', 19.5]].forEach(([s, x]) => lab(s, new THREE.Vector3(x, -1.25, BZ + .05), 'c gnd', i => i === 0 ? 1 : .7));

  /* ---- the camera, one key per step (target, distance, heading, height angle, lens), eased between them as the cards
     scroll; narrow screens stand further back ---- */
  const K = [
    [0, 6, 0, 63, 0, 9, 34], [0, 14.5, 0, 39, -12, 21, 34], [-18.5, 4.6, 0, 24, -34, 9, 36], [18.5, 3, 0, 22, 30, 5, 38],
  ];
  const ks = [0, 1, 2, 3], F = [0, 1, 2, 3, 4, 5, 6].map(j => mono(ks, K.map(k => k[j])));
  const tgt = new THREE.Vector3(), cur = { c: 0, i: 0 };
  let want = 0, have = reduceMotion ? 0 : -1, seen = 0;
  const update = (t, i, lp) => {
    want = i + (reduceMotion ? 0 : easeO((lp - .42) / .58) * (i < 3 ? 1 : 0));
    cur.i = i; if (i > seen) seen = i;
  };
  sec.dispatchEvent(new CustomEvent('pp:3d', { detail: update }));

  let clock = reduceMotion ? 7.3 : 0;
  const frame = (t, dt) => {
    if (!reduceMotion) clock += dt;
    U.uT.value = clock;
    have = have < 0 ? want : have + (want - have) * (1 - Math.exp(-dt * 4));
    const c = cl(have, 0, 3), asp = S.W / Math.max(1, S.H), nar = cl((1.1 - asp) / .6), wide = S.W >= 834;
    const drift = reduceMotion ? 0 : Math.sin(clock * .11) * 1.6;
    tgt.set(F[0](c), F[1](c), F[2](c));
    const dist = F[3](c) * (1 + .75 * nar), az = (F[4](c) + drift) * Math.PI / 180, el = F[5](c) * Math.PI / 180;
    camera.position.set(tgt.x + Math.sin(az) * Math.cos(el) * dist, tgt.y + Math.sin(el) * dist, tgt.z + Math.cos(az) * Math.cos(el) * dist);
    camera.lookAt(tgt);
    // the picture's centre: right of the cards on wide screens, above them on phones
    const cx = wide ? .63 : .5, cy = wide ? .5 : .3, FW = S.W * (1 + 2 * Math.abs(cx - .5)), FH = S.H * (1 + 2 * Math.abs(cy - .5));
    camera.fov = 2 * Math.atan(Math.tan(F[6](c) * Math.PI / 360) * FH / S.H * (1 + .25 * nar)) * 180 / Math.PI;
    camera.aspect = FW / FH; camera.setViewOffset(FW, FH, cx > .5 ? 0 : FW - S.W, cy < .5 ? FH - S.H : 0, S.W, S.H);
    camera.near = .2; camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    // the looks: each comes down once its step is reached, then its echo goes back up; the step's own look is brightest
    B.forEach((b, k) => {
      const on = seen >= k + 1;
      if (on && b.t0 < 0) b.t0 = reduceMotion ? -99 : clock;
      const age = b.t0 < -50 ? 99 : on ? clock - b.t0 : -1, em = cur.i === k + 1 ? 1 : .42;
      b.down.material.uniforms.uFront.value = on ? easeO(age / 1.15) * b.L : 0; b.down.material.uniforms.uI.value = em;
      if (b.back) { b.back.material.uniforms.uFront.value = on ? easeO((age - 1.05) / 1.3) * b.L : 0; b.back.material.uniforms.uI.value = .4 * em; }
      const hit = on ? cl((age - .95) / .35) * em : 0;
      [R0, R1, R2][k].material.uniforms.uI.value = hit;
      if (k === 0) CU.uHit0.value = hit; if (k === 1) { CU.uB1.value = on ? em : 0; L1.intensity = hit * 26; } if (k === 2) { CU.uB2.value = on ? em : 0; L2.intensity = hit * 30; }
    });
    sortPuffs(clock);
  };
  const tmp = new THREE.Vector3();
  // labels sit beside their point (l: to the right, r: to the left, c: centred) and are kept inside the picture
  const size = () => labs.forEach(L => { L.w = L.e.offsetWidth; L.h = L.e.offsetHeight; });
  S.onSize = size; document.fonts && document.fonts.ready.then(size); size();
  const after = () => labs.forEach(L => {
    const w = L.show(cur.i); L.op += (w - L.op) * (reduceMotion ? 1 : .12);
    tmp.copy(L.p).project(camera); const vis = tmp.z < 1 && Math.abs(tmp.x) < .97 && Math.abs(tmp.y) < .92;
    L.e.style.opacity = vis ? L.op.toFixed(3) : 0;
    if (!vis || L.op < .01) return;
    const x = (tmp.x + 1) / 2 * S.W, y = (1 - tmp.y) / 2 * S.H, k = L.e.classList;
    let left = k.contains('l') ? x + 14 : k.contains('r') ? x - 14 - L.w : x - L.w / 2;
    left = Math.min(Math.max(left, 10), S.W - L.w - 10);
    L.e.style.transform = `translate(${left.toFixed(1)}px,${(y - L.h / 2).toFixed(1)}px)`;
  });
  window.PPradar = { S, B, get have() { return have; } };
  await S.warm();
  S.run(frame, { after, watch: sec, onFirst: () => sec.classList.add('on3d') });   // the drawing gives way once the first frame is in
}
