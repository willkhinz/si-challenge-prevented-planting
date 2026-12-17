/* Overview opening (site_v2, Dec 16): the black of the U-N-S-O-W-N splash carries on into space. NISAR hangs in sunlight at
   the edge of night (its dawn-dusk orbit), the sun just above Earth's rim. Scroll and the camera pulls back while the radar
   beam sweeps north over the 12 counties and paints the real NISAR picture of them through the clouds; then it dives through
   the cloud deck into the 20 x 20 km Dickey County window, where every corn and soybean field rises by the model's chance that
   it was never planted; last, the 12 counties stand by the model's estimate, with FSA's count over Dickey.

   Data: assets/intro/scene.json, radar_frame.webp, noise.webp (step 65); assets/terrain_radar.jpg, assets/terrain.json
   (step 48); the NISAR model (step 50). One flat frame of kilometres (x east, z south) centred on the window, bent onto a
   6,371 km Earth. The clouds are drawn (illustration), and from afar the satellite is shown far larger than its 12 m.
   Without WebGL or with reduced motion the page keeps its static sections (.fb3d). */
import { THREE, loadSatellite, ringsToShapes, webglOK, reduceMotion } from './common.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const sec = document.getElementById('h3d');
const H = document.documentElement;

const VER = new URL(import.meta.url).searchParams.get('v');
const asset = u => new URL('../../' + u + (VER ? '?v=' + VER : ''), import.meta.url).href;
const R = 6371, ALT = 747, D2R = Math.PI / 180;
const EC = new THREE.Vector3(0, -R, 0);                                   // Earth's centre
const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ramp = (p, a, b) => cl((p - a) / (b - a));
const ease = x => x * x * (3 - 2 * x);
const lerp = (a, b, t) => a + (b - a) * t;

/* a point of the flat km frame on the sphere, h km up */
function onSphere(x, z, h = 0, o = new THREE.Vector3()) {
  const s = Math.hypot(x, z), th = s / R, k = s > 1e-9 ? Math.sin(th) / s * (R + h) : (R + h) / R;
  return o.set(x * k, Math.cos(th) * (R + h) - R, z * k);
}
const upAt = (v, o = new THREE.Vector3()) => o.copy(v).sub(EC).normalize();

/* monotone cubic through (ps, vs): smooth through every key without overshoot (Fritsch-Carlson) */
function mono(ps, vs) {
  const n = ps.length, d = [], m = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) d.push((vs[i + 1] - vs[i]) / (ps[i + 1] - ps[i]));
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) { m[i] = m[i + 1] = 0; continue; }
    const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
    if (s > 9) { const t = 3 / Math.sqrt(s); m[i] = t * a * d[i]; m[i + 1] = t * b * d[i]; }
  }
  return p => {
    if (p <= ps[0]) return vs[0]; if (p >= ps[n - 1]) return vs[n - 1];
    let i = 0; while (p > ps[i + 1]) i++;
    const h = ps[i + 1] - ps[i], t = (p - ps[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * vs[i] + (t3 - 2 * t2 + t) * h * m[i] + (-2 * t3 + 3 * t2) * vs[i + 1] + (t3 - t2) * h * m[i + 1];
  };
}

/* the legend's ramp (same stops as the maps: 0, 15, 30, 45, 60%+) */
const RAMP = ['#1d3b5c', '#1d64b8', '#0a84ff', '#3ea8ff', '#64d2ff'].map(h => new THREE.Color(h));
function rampColor(p, o = new THREE.Color()) {
  const x = cl(p / .6) * 4, i = Math.min(3, Math.floor(x));
  return o.copy(RAMP[i]).lerp(RAMP[i + 1], x - i);
}

const GLSL_NOISE_CLOUD = /* glsl */`
uniform sampler2D tN;
float cloud(vec2 p, float lod) {      // lod: 0 close up (all the detail) .. 1 from far away (only the big shapes)
  vec2 q = p + (texture2D(tN, p * (1. / 1900.) + vec2(.31, .72)).ra - .5) * 170.;
  float big = texture2D(tN, q * (1. / 4300.) + vec2(.17, .53)).r;
  float mid = texture2D(tN, q * (1. / 1250.) + vec2(.61, .07)).r;
  float cel = texture2D(tN, q * (1. / 290.) + vec2(.29, .83)).g;
  float ce2 = texture2D(tN, q * (1. / 83.) + vec2(.11, .37)).b;
  float fin = texture2D(tN, q * (1. / 23.) + .5).a;
  float s = big * .6 + mid * .4 + (cel - .42) * .34 * (1. - .35 * lod) + (ce2 - .45) * .16 * (1. - lod) + (fin - .5) * .07 * (1. - lod);
  return smoothstep(mix(.5, .45, lod), mix(.6, .68, lod), s);
}
float cloudLo(vec2 p, float lod) {    // the big shapes only: enough to tell which side of a cloud faces the sun
  vec2 q = p + (texture2D(tN, p * (1. / 1900.) + vec2(.31, .72)).ra - .5) * 170.;
  float s = texture2D(tN, q * (1. / 4300.) + vec2(.17, .53)).r * .6 + texture2D(tN, q * (1. / 1250.) + vec2(.61, .07)).r * .4
    + (texture2D(tN, q * (1. / 290.) + vec2(.29, .83)).g - .42) * .34 * (1. - .35 * lod);
  return smoothstep(mix(.5, .45, lod), mix(.6, .68, lod), s);
}`;

async function init() {
  const mobile = matchMedia('(max-width: 760px), (pointer: coarse)').matches;
  const box = document.getElementById('h3dm'), labelBox = sec.querySelector('.h3d-labels');
  const [S, T] = await Promise.all([fetch(asset('assets/intro/scene.json')).then(r => r.json()), fetch(asset('assets/terrain.json')).then(r => r.json())]);
  H.classList.add('has3d');

  /* ---- renderer, camera, post ---- */
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
  const dprMax = mobile ? 1.5 : 1.75;
  let dpr = Math.min(devicePixelRatio || 1, dprMax);
  renderer.setPixelRatio(dpr);
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
  renderer.setClearColor(0x000000, 1);
  box.appendChild(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(36, 1, .01, 20000);
  const scene = new THREE.Scene();
  const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: mobile ? 0 : 4 });
  const composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), .42, .32, 1.7);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  const maxAniso = renderer.capabilities.getMaxAnisotropy();

  /* ---- light and geometry of the pass ---- */
  const SUN_AZ = 282 * D2R, SUN_EL = -12 * D2R;                          // at the window: low in the west-northwest, below the horizon
  const SUN = new THREE.Vector3(Math.cos(SUN_EL) * Math.sin(SUN_AZ), Math.sin(SUN_EL), -Math.cos(SUN_EL) * Math.cos(SUN_AZ)).normalize();
  const HEAD = 346 * D2R;                                                    // ascending (northbound) ground track, NNW
  const dT = new THREE.Vector2(Math.sin(HEAD), -Math.cos(HEAD)), lft = new THREE.Vector2(dT.y, -dT.x);   // NISAR looks left: west
  const F = S.counties.reduce((a, c) => a.add(new THREE.Vector2(c.c[0], c.c[1])), new THREE.Vector2()).multiplyScalar(1 / S.counties.length);
  const NEAR = 425, FAR = 678;                                               // swath edges from the track (33-47 deg incidence)
  const G0 = F.clone().sub(lft.clone().multiplyScalar((NEAR + FAR) / 2));   // the track point abeam of the 12 counties
  const trackAt = a => G0.clone().add(dT.clone().multiplyScalar(a));

  /* ---- uniforms shared by the shaders ---- */
  const U = {
    uSun: { value: SUN }, uC: { value: EC }, uR: { value: R }, uT: { value: 0 },
    tN: { value: null }, tF: { value: null }, tW: { value: null }, tM: { value: null },
    uFB: { value: new THREE.Vector4(...S.frame_box) }, uWB: { value: new THREE.Vector4(...S.win) }, uMB: { value: new THREE.Vector4(...S.mid_box) },
    uG0: { value: G0 }, uDT: { value: dT },
    uScan: { value: -400 }, uPaint: { value: 0 }, uAll: { value: 0 }, uFocus: { value: 0 }, uCloud: { value: 1 }, uLine: { value: 0 }, uDim: { value: 1 },
  };
  const tl = new THREE.TextureLoader();
  const tex = (u, srgb, rep) => tl.loadAsync(asset(u)).then(t => {
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = maxAniso; t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter; t.flipY = false;
    if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    return t;
  });
  const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1); blank.needsUpdate = true;
  U.tF.value = U.tW.value = U.tM.value = blank;
  // each picture goes to the GPU as soon as it arrives, so no frame later has to stop for an upload
  const up = t => { renderer.initTexture(t); return t; };
  const noiseP = tex('assets/intro/noise.webp', false, true).then(t => (U.tN.value = up(t)));
  tex('assets/intro/radar_frame.webp', true).then(t => (U.tF.value = up(t)));
  tex('assets/intro/radar_mid.webp', true).then(t => (U.tM.value = up(t)));
  const winP = tex('assets/terrain_radar.jpg', true).then(t => (U.tW.value = up(t)));

  /* ---- sky: black, with the sun ---- */
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), new THREE.ShaderMaterial({
    uniforms: { uSun: U.uSun },
    vertexShader: `varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.); gl_Position = p.xyww; }`,
    fragmentShader: `uniform vec3 uSun; varying vec3 vD;
      void main(){ float c = max(dot(normalize(vD), uSun), 0.);
        // the glow is drawn here, round, and the disc kept only a little over the bloom threshold:
        // a very bright disc fills the bloom's square blur kernels and shows up as a white square
        vec3 col = vec3(1., .93, .82) * (smoothstep(.99995, .99999, c) * 2.3 + pow(c, 9000.) * 1.1 + pow(c, 900.) * .2 + pow(c, 90.) * .035 + pow(c, 12.) * .008);
        gl_FragColor = vec4(col, 1.); }`,
    side: THREE.BackSide, depthWrite: false, depthTest: false,
  }));
  sky.renderOrder = -10; sky.frustumCulled = false; scene.add(sky);

  /* ---- Earth: a disc of rings, finest at the window, bent onto the sphere out to beyond the horizon ---- */
  {
    const rads = [0]; for (let r = .35; r < 7200; r *= 1.055) rads.push(r);
    const seg = mobile ? 256 : 384, nv = (rads.length) * seg;
    const pos = new Float32Array(nv * 3), loc = new Float32Array(nv * 2), v = new THREE.Vector3(), idx = [];
    rads.forEach((r, i) => { for (let j = 0; j < seg; j++) {
      const a = j / seg * Math.PI * 2, x = r * Math.cos(a), z = r * Math.sin(a), k = i * seg + j;
      onSphere(x, z, 0, v); pos.set([v.x, v.y, v.z], k * 3); loc.set([x, z], k * 2);
      if (i > 0) { const j2 = (j + 1) % seg, a0 = (i - 1) * seg + j, a1 = (i - 1) * seg + j2, b0 = i * seg + j, b1 = i * seg + j2; idx.push(a0, a1, b0, a1, b1, b0); /* counter-clockwise seen from above: the faces look up */ }
    } });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('local', new THREE.BufferAttribute(loc, 2)); g.setIndex(idx);
    g.boundingSphere = new THREE.Sphere(EC.clone(), R + 10);
    const earth = new THREE.Mesh(g, new THREE.ShaderMaterial({
      uniforms: U,
      vertexShader: `attribute vec2 local; varying vec2 vL; varying vec3 vW;
        void main(){ vL = local; vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `precision highp float;
        uniform vec3 uSun, uC; uniform float uR, uT;
        uniform sampler2D tF, tW, tM; uniform vec4 uFB, uWB, uMB; uniform vec2 uG0, uDT;
        uniform float uScan, uPaint, uAll, uFocus, uCloud, uLine, uDim;
        varying vec2 vL; varying vec3 vW;
        ${GLSL_NOISE_CLOUD}
        void main(){
          vec3 N = normalize(vW - uC), V = normalize(vW - cameraPosition);
          float se = dot(N, uSun);
          float day = smoothstep(-.04, .06, se), twi = smoothstep(-.32, -.01, se);
          vec2 p = vL;
          float lod = smoothstep(180., 1600., length(vW - cameraPosition));
          vec3 sh = uSun - N * se; vec2 sd = normalize(vec2(sh.x, sh.z) + 1e-6);
          float d = cloud(p, lod), d2 = cloudLo(p + sd * mix(6., 40., lod), lod);
          float lit = clamp(.55 + (d - d2) * 2.4, 0., 1.);
          vec3 cloudC = vec3(.028, .04, .07) * (.7 + .6 * lit)
            + mix(vec3(.045, .075, .16), vec3(.8, .56, .36), pow(twi, 6.)) * twi * (.5 + .9 * lit)
            + vec3(1.2, 1.1, .96) * day * (.3 + 1. * lit);
          float g = mix(texture2D(tN, p * (1. / 2.7)).a, .5, lod);
          vec3 ground = vec3(.004, .006, .009) * (.6 + .8 * g) + vec3(.07, .068, .05) * day * (.5 + .7 * g) * (1. - .75 * d2);
          float dc = d * uCloud; cloudC *= uDim;
          vec3 col = mix(ground, cloudC, dc);
          /* radar: the frame picture, the 20 m window inside it; painted behind the scan line */
          // sampled outside any branch: mipmaps need the neighbouring pixels to take the same path
          vec2 uf = (p - uFB.xz) / (uFB.yw - uFB.xz), uw = (p - uWB.xz) / (uWB.yw - uWB.xz), um = (p - uMB.xz) / (uMB.yw - uMB.xz);
          vec4 rF = texture2D(tF, clamp(uf, 0., 1.)), rM = texture2D(tM, clamp(um, 0., 1.)); vec3 rW = texture2D(tW, clamp(uw, 0., 1.)).rgb;
          float inF = step(0., uf.x) * step(uf.x, 1.) * step(0., uf.y) * step(uf.y, 1.);
          float inW = step(0., uw.x) * step(uw.x, 1.) * step(0., uw.y) * step(uw.y, 1.);
          vec2 em = min(um, 1. - um) * (uMB.yw - uMB.xz); float inM = smoothstep(0., 4., min(em.x, em.y));
          vec4 rf = mix(mix(rF * inF, rM, inM), vec4(rW, 1.), inW);
          float a = dot(p - uG0, uDT);
          float rev = max(uAll, 1. - smoothstep(uScan - 4., uScan, a));
          float m = rf.a * rev * uPaint;
          vec3 rc = pow(rf.rgb, vec3(1.12)) * 1.02;
          col = mix(col, rc + cloudC * dc * .08, m);
          col += vec3(.5, .78, 1.) * rf.a * uLine * exp(-pow((a - uScan) / .9, 2.)) * 5.;
          /* close up, everything but the window falls into the dark */
          float fd = length(max(abs(p) - 10., 0.));
          col *= 1. - uFocus * (smoothstep(.2, 3.5, fd) * .8 + smoothstep(6., 26., fd) * .18);
          /* air: thicker towards the rim, warm towards the sun, and over the distance when the camera is low */
          float mu = clamp(dot(N, -V), 0., 1.), air = pow(1. - mu, 5.);
          float hc = length(cameraPosition - uC) - uR;
          air = max(air, (1. - exp(-length(vW - cameraPosition) / 420.)) * smoothstep(320., 70., hc) * .85);
          float toS = pow(max(dot(V, uSun), 0.), 6.);
          vec3 haze = mix(vec3(.03, .065, .17), vec3(1., .7, .46), toS * smoothstep(-.3, .02, se)) * (.3 + 1.5 * twi);
          col = mix(col, haze, air * .92 * (1. - uFocus * .8));
          gl_FragColor = vec4(col, 1.);
        }`,
    }));
    earth.frustumCulled = false;
    scene.add(earth);
  }

  /* ---- the air at the rim (glow above the horizon) ---- */
  const atmo = new THREE.Mesh(new THREE.SphereGeometry(R + 110, 160, 80), new THREE.ShaderMaterial({
    uniforms: { uSun: U.uSun, uC: U.uC, uR: U.uR },
    vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `precision highp float; uniform vec3 uSun, uC; uniform float uR; varying vec3 vW;
      void main(){
        vec3 V = normalize(vW - cameraPosition), oc = cameraPosition - uC;
        float t = max(-dot(oc, V), 0.); vec3 cp = oc + V * t; float h = length(cp) - uR;
        float dens = exp(-max(h, 0.) / 16.) * step(-2., h);
        vec3 n = normalize(cp); float lit = smoothstep(-.42, .12, dot(n, uSun));
        float toS = pow(max(dot(V, uSun), 0.), 10.);
        vec3 c = mix(vec3(.09, .24, .78), vec3(1., .66, .36), toS * lit) * (.08 + 1.9 * lit * lit);
        gl_FragColor = vec4(c * dens, 1.); }`,
    side: THREE.BackSide, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  atmo.position.copy(EC); atmo.renderOrder = 5; scene.add(atmo);

  /* ---- outlines on the ground: state borders, the 12 counties ---- */
  const lineMat = (color, op) => new THREE.ShaderMaterial({
    uniforms: { uOp: { value: 0 }, uCol: { value: new THREE.Color(color) } },
    vertexShader: `void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform float uOp; uniform vec3 uCol; void main(){ gl_FragColor = vec4(uCol, uOp); }`,
    transparent: true, depthTest: false, depthWrite: false,
  });
  const polyLines = (list, closed, mat) => {
    const pts = [], v = new THREE.Vector3(), w = new THREE.Vector3();
    list.forEach(f => {
      const n = f.length / 2, lim = closed ? n : n - 1;
      for (let i = 0; i < lim; i++) { const j = (i + 1) % n;
        // long edges are split so they follow the curve of the Earth
        const ax = f[i * 2], az = f[i * 2 + 1], bx = f[j * 2], bz = f[j * 2 + 1], k = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / 8));
        for (let s = 0; s < k; s++) { onSphere(lerp(ax, bx, s / k), lerp(az, bz, s / k), .4, v); onSphere(lerp(ax, bx, (s + 1) / k), lerp(az, bz, (s + 1) / k), .4, w); pts.push(v.x, v.y, v.z, w.x, w.y, w.z); }
      }
    });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    const l = new THREE.LineSegments(g, mat); l.frustumCulled = false; l.renderOrder = 1; scene.add(l); return l;
  };
  const stateL = polyLines(S.states, false, lineMat(0xf5f5f7));
  const ctyL = polyLines(S.counties.filter(c => c.name !== 'Dickey').flatMap(c => c.rings), true, lineMat(0xf5f5f7));
  const dicL = polyLines(S.counties.find(c => c.name === 'Dickey').rings, true, lineMat(0x2997ff));

  /* ---- labels (HTML, placed on the ground each frame) ---- */
  const labels = [];
  const addLabel = (text, x, z, cls = '') => { const el = document.createElement('span'); el.textContent = text; if (cls) el.className = cls; labelBox.appendChild(el); const l = { el, pos: onSphere(x, z, .5), op: 0 }; labels.push(l); return l; };
  const lND = addLabel('North Dakota', S.labels['North Dakota'][0], S.labels['North Dakota'][1] - 40);
  const lSD = addLabel('South Dakota', S.labels['South Dakota'][0], S.labels['South Dakota'][1] - 30);
  const lMN = addLabel('Minnesota', S.labels['Minnesota'][0], S.labels['Minnesota'][1]);
  const lDK = addLabel('Dickey County', 0, -14, 'k');

  /* ---- NISAR ---- */
  const sat = new THREE.Group(), satIn = new THREE.Group(); sat.add(satIn); scene.add(sat);
  const apexLocal = new THREE.Vector3(0, 14, 2);
  const satP = loadSatellite().then(m => {
    satIn.add(m);
    m.traverse(o => { if (o.isMesh && /Reflector_Mesh/.test(o.material.name)) { o.geometry.computeBoundingBox(); o.geometry.boundingBox.getCenter(apexLocal); } });
  });
  const sunL = new THREE.DirectionalLight(0xfff0dc, 3.4); scene.add(sunL, sunL.target);
  const fillL = new THREE.HemisphereLight(0x000000, 0x1b2a4a, .9); scene.add(fillL);
  {   // reflections for the metal: black space above, the dark Earth below with its bright rim, the sun
    const w = 256, h = 128, data = new Float32Array(w * h * 4);
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const th = (j + .5) / h * Math.PI, ph = (i + .5) / w * Math.PI * 2, d = new THREE.Vector3(-Math.sin(th) * Math.cos(ph), Math.cos(th), Math.sin(th) * Math.sin(ph));
      const below = cl((-d.y - .42) * 6), rim = Math.exp(-Math.pow((-d.y - .45) / .05, 2)), s = Math.max(0, d.dot(SUN));
      const k = (j * w + i) * 4, warm = Math.pow(s, 4);
      data[k] = .012 * below + rim * (.08 + .9 * warm) + Math.pow(s, 1200) * 400;
      data[k + 1] = .02 * below + rim * (.16 + .55 * warm) + Math.pow(s, 1200) * 360;
      data[k + 2] = .045 * below + rim * (.45 + .25 * warm) + Math.pow(s, 1200) * 300;
      data[k + 3] = 1;
    }
    const eq = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.FloatType); eq.mapping = THREE.EquirectangularReflectionMapping; eq.needsUpdate = true;
    const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromEquirectangular(eq).texture; scene.environmentIntensity = 1; pm.dispose();
  }

  /* ---- the radar beam: a thin fan from the reflector to the strip being imaged ---- */
  const beamG = new THREE.BufferGeometry();
  beamG.setAttribute('position', new THREE.BufferAttribute(new Float32Array(12 * 3), 3));
  beamG.setAttribute('t', new THREE.BufferAttribute(new Float32Array([0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1]), 1));
  beamG.setAttribute('u', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1]), 1));
  const beamM = new THREE.ShaderMaterial({
    uniforms: { uOp: { value: 0 }, uT: U.uT },
    vertexShader: `attribute float t; attribute float u; varying float vt; varying float vu; void main(){ vt = t; vu = u; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform float uOp, uT; varying float vt; varying float vu;
      void main(){ float pulse = .55 + .45 * smoothstep(.6, 1., sin(vt * 90. - uT * 7.));
        float edge = .35 + .65 * smoothstep(0., .25, min(vu, 1. - vu) + .25);
        gl_FragColor = vec4(vec3(.26, .55, 1.) * (.02 + .3 * vt * vt) * pulse * edge * uOp, 1.); }`,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
  });
  const beam = new THREE.Mesh(beamG, beamM); beam.frustumCulled = false; beam.renderOrder = 8; scene.add(beam);
  const edgeG = new THREE.BufferGeometry(); edgeG.setAttribute('position', new THREE.BufferAttribute(new Float32Array(4 * 3), 3));
  const edgeM = new THREE.LineBasicMaterial({ color: new THREE.Color(.5, .85, 2.2), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false });
  const edges = new THREE.LineSegments(edgeG, edgeM); edges.frustumCulled = false; edges.renderOrder = 9; scene.add(edges);

  /* ---- passing through the cloud deck on the way down: a veil just in front of the camera ---- */
  const veil = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    uniforms: { uOp: { value: 0 }, tN: U.tN, uOff: { value: new THREE.Vector2() } },
    vertexShader: `varying vec2 vU; void main(){ vU = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
    fragmentShader: `uniform float uOp; uniform sampler2D tN; uniform vec2 uOff; varying vec2 vU;
      void main(){ vec2 q = vU * vec2(1.6, 1.) * .55 + uOff;
        float d = texture2D(tN, q).r * .6 + texture2D(tN, q * 2.7 + .3).g * .4;
        float a = smoothstep(.3, .75, d + uOp * .9 - .45) * uOp;
        gl_FragColor = vec4(vec3(.05, .07, .12) + d * vec3(.09, .1, .14), a); }`,
    transparent: true, depthTest: false, depthWrite: false,
  }));
  veil.frustumCulled = false; veil.renderOrder = 20; scene.add(veil);

  /* ---- the window: the 20 m radar picture as a lit surface (so the fields can cast shadows on it) and the fields ---- */
  const [wx0, wx1, wz0, wz1] = S.win;
  const winMap = await winP.then(t => { const c = t.clone(); c.flipY = true; c.needsUpdate = true; renderer.initTexture(c); return c; });
  const winM = new THREE.MeshStandardMaterial({ map: winMap, emissiveMap: winMap, emissive: 0xffffff, emissiveIntensity: 1, roughness: .95, metalness: 0, transparent: true, opacity: 0 });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(wx1 - wx0, wz1 - wz0).rotateX(-Math.PI / 2), winM);
  ground.position.set((wx0 + wx1) / 2, .002, (wz0 + wz1) / 2); ground.receiveShadow = true; ground.visible = false; scene.add(ground);

  /* Triangulating an outline with three corners in a line leaves a sliver with no facing direction (normal 0,0,0).
     After the camera's rounding such a sliver can cover a pixel now and then; its lighting is then NaN and the bloom
     spreads that one pixel into a black square that flickers (Will saw them, Dec 16). Every such triangle is part of a top
     or bottom face (the prisms are 1 tall here, before rising), so it faces straight up or down. */
  const fixNormals = g => {
    const N = g.attributes.normal, P = g.attributes.position;
    for (let i = 0; i < N.count; i++) if (!(Math.hypot(N.getX(i), N.getY(i), N.getZ(i)) > 1e-6)) N.setXYZ(i, 0, P.getY(i) > .5 ? 1 : -1, 0);
  };
  const FU = { uRise: { value: 0 }, uH: { value: 2.6 }, uGlow: { value: .5 }, uHi: { value: -1 } };
  const fieldVS = (sh, withColor) => {
    Object.assign(sh.uniforms, FU);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
      attribute float aP; attribute float aTop; attribute float aId; uniform float uRise; uniform float uH; uniform float uHi; ${withColor ? 'varying float vP; varying float vHi;' : ''}
      float fieldH(float p){ float k = clamp((uRise - .55 * (1. - min(1., p / .6))) / .45, 0., 1.); k = k * k * (3. - 2. * k); return .006 + uH * p * k; }`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
      transformed.y = .003 + aTop * fieldH(aP); ${withColor ? 'vP = aP; vHi = step(abs(aId - uHi), .5);' : ''}`);
  };
  const fieldM = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .38, metalness: .04, emissive: 0xffffff });
  fieldM.onBeforeCompile = sh => {
    fieldVS(sh, true);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      uniform float uGlow; varying float vP; varying float vHi;`).replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      totalEmissiveRadiance = vColor.rgb * uGlow * (.3 + .5 * smoothstep(.35, .95, vP)) + vec3(.55, .8, 1.) * vHi * .9;`);
  };
  const fieldD = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
  fieldD.onBeforeCompile = sh => fieldVS(sh, false);
  let fields; const fieldP = [];
  {
    const geos = [], c = new THREE.Color();
    T.fields.forEach(f => {
      const rings = f.r.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push([wx0 + r[i], -(wz0 + r[i + 1])]); return o; });
      const shapes = ringsToShapes(rings, q => q); if (!shapes.length) return;
      const g = new THREE.ExtrudeGeometry(shapes, { depth: 1, bevelEnabled: false, curveSegments: 1 });
      const P = g.attributes.position, n = P.count, top = new Float32Array(n), pa = new Float32Array(n).fill(f.p), col = new Float32Array(n * 3);
      rampColor(f.p, c);
      for (let i = 0; i < n; i++) { top[i] = P.getZ(i) > .5 ? 1 : 0; col.set([c.r, c.g, c.b], i * 3); }
      g.setAttribute('aTop', new THREE.BufferAttribute(top, 1)); g.setAttribute('aP', new THREE.BufferAttribute(pa, 1)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
      g.setAttribute('aId', new THREE.BufferAttribute(new Float32Array(n).fill(geos.length), 1)); fieldP.push(f.p);
      g.rotateX(-Math.PI / 2); g.deleteAttribute('uv'); fixNormals(g);
      geos.push(g);
    });
    fields = new THREE.Mesh(mergeGeometries(geos), fieldM);
    fields.customDepthMaterial = fieldD; fields.castShadow = true; fields.receiveShadow = true; fields.visible = false; fields.frustumCulled = false;
    scene.add(fields);
  }
  const pickRT = new THREE.WebGLRenderTarget(1, 1), pickBuf = new Uint8Array(4), pickScene = new THREE.Scene();
  pickScene.add(new THREE.Mesh(fields.geometry, new THREE.ShaderMaterial({
    uniforms: FU,
    vertexShader: `attribute float aP; attribute float aTop; attribute float aId; uniform float uRise; uniform float uH; varying float vId;
      float fieldH(float p){ float k = clamp((uRise - .55 * (1. - min(1., p / .6))) / .45, 0., 1.); k = k * k * (3. - 2. * k); return .006 + uH * p * k; }
      void main(){ vec3 t = position; t.y = .003 + aTop * fieldH(aP); vId = aId + 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(t, 1.); }`,
    fragmentShader: `varying float vId; void main(){ gl_FragColor = vec4(mod(vId, 256.) / 255., floor(vId / 256.) / 255., 0., 1.); }`,
  })));
  pickScene.children[0].frustumCulled = false;
  const tip = document.createElement('div'); tip.className = 'h3d-tip'; tip.setAttribute('aria-hidden', 'true'); sec.querySelector('.h3d-stick').appendChild(tip);
  const canHover = matchMedia('(hover: hover) and (pointer: fine)').matches;
  let px = -1, py = -1, pickOn = false;
  addEventListener('pointermove', e => { px = e.clientX; py = e.clientY; }, { passive: true });
  addEventListener('pointerleave', () => { px = -1; }, { passive: true });
  const pick = () => {
    const r = box.getBoundingClientRect(), x = px - r.left, y = py - r.top;
    if (!pickOn || px < 0 || x < 0 || y < 0 || x >= W || y >= Hh || document.elementFromPoint(px, py)?.closest('a,button,.h3d-cap.on p,.h3d-cap.on h2')) { FU.uHi.value = -1; tip.classList.remove('on'); return; }
    camera.setViewOffset(W, Hh, x, y, 1, 1);
    renderer.setRenderTarget(pickRT); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(pickScene, camera);
    renderer.readRenderTargetPixels(pickRT, 0, 0, 1, 1, pickBuf); renderer.setRenderTarget(null); renderer.setClearColor(0x000000, 1);
    camera.clearViewOffset();
    const id = pickBuf[0] + pickBuf[1] * 256 - 1;
    FU.uHi.value = id;
    if (id >= 0 && id < fieldP.length) {
      tip.innerHTML = `<b>${Math.round(fieldP[id] * 100)}%</b> chance this field was never planted`;
      tip.style.transform = `translate(${x + 16}px,${y - 12}px)`; tip.classList.add('on'); if (window.PPkeep) PPkeep(tip);
    } else tip.classList.remove('on');
  };
  const keyL = new THREE.DirectionalLight(0xfff1e2, 0);
  keyL.position.set(-26, 22, -9); keyL.target.position.set(0, 0, 0);
  keyL.castShadow = true; keyL.shadow.mapSize.set(mobile ? 1024 : 2048, mobile ? 1024 : 2048);
  Object.assign(keyL.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15, near: 1, far: 90 }); keyL.shadow.camera.updateProjectionMatrix();
  keyL.shadow.bias = -.0004; keyL.shadow.normalBias = .02;
  scene.add(keyL, keyL.target);
  const ambL = new THREE.AmbientLight(0x8aa4d6, 0); scene.add(ambL);

  /* ---- the 12 counties, standing by the model's estimate; FSA's share over Dickey as an outline ---- */
  const KH = 520;                                                            // km of height per 100%: 8.4% -> ~44 km
  const ctyG = new THREE.Group(); ctyG.visible = false; scene.add(ctyG);
  const ctyMats = [];
  S.counties.forEach(cn => {
    const shapes = ringsToShapes(cn.rings.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push([r[i], -r[i + 1]]); return o; }), q => q);
    const g = new THREE.ExtrudeGeometry(shapes, { depth: 1, bevelEnabled: false, curveSegments: 1 }); g.rotateX(-Math.PI / 2); fixNormals(g);
    const dk = cn.name === 'Dickey';
    const m = new THREE.MeshStandardMaterial({ color: dk ? 0x2997ff : 0x6f87ad, emissive: dk ? 0x0a84ff : 0x22324c, emissiveIntensity: dk ? .9 : .5, roughness: .35, metalness: .1, transparent: true, opacity: 0, depthWrite: true });
    const uHy = { value: .001 };
    m.onBeforeCompile = sh => {   // stand on the curved ground: bend the flat prism onto the sphere, then raise it
      sh.uniforms.uHy = uHy;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uHy;').replace('#include <begin_vertex>', `#include <begin_vertex>
        float s_ = length(transformed.xz), th_ = s_ / 6371.; vec2 dr_ = s_ > 1e-6 ? transformed.xz / s_ : vec2(0.);
        float rr_ = 6371. + .05 + transformed.y * uHy;
        transformed = vec3(dr_.x * sin(th_) * rr_, cos(th_) * rr_ - 6371., dr_.y * sin(th_) * rr_);`);
    };
    const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.userData = { h: cn.est * KH, dk, uHy }; mesh.renderOrder = 3;
    ctyMats.push(m); ctyG.add(mesh);
    if (dk) {
      const pts = []; cn.rings[0].forEach((v, i) => { if (i % 2 === 0) pts.push(onSphere(v, cn.rings[0][i + 1], .05)); });
      const lid = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: new THREE.Color(1.6, 1.6, 1.7), transparent: true, opacity: 0, depthTest: false }));
      lid.userData = { h: cn.fsa * KH }; lid.renderOrder = 9; ctyG.add(lid); ctyG.userData.lid = lid; ctyG.userData.dk = mesh;
    }
  });
  // callouts: a dot on a corner of Dickey's prism (and of the FSA outline straight above it), a short line, the number
  const lModel = addLabel('Model: 8.4%', 0, 0, 'v co'), lFsa = addLabel('FSA: 12.8%', 0, 0, 'v co f');
  lModel.co = lFsa.co = true;
  const dkRing = S.counties.find(c => c.name === 'Dickey').rings[0];
  const dkCorners = []; for (let i = 0; i < dkRing.length; i += 2) dkCorners.push([dkRing[i], dkRing[i + 1]]);

  /* ---- the camera's path: keys of (target, distance, bearing and height angle of the camera from the target, field of view) ---- */
  const satPos = new THREE.Vector3(), satUp = new THREE.Vector3();
  const place = (a, o) => { const g = trackAt(a); onSphere(g.x, g.y, ALT, o); return o; };
  const satAlong = p => p < .14 ? lerp(-300, -168, ease(p / .14)) : p < .30 ? lerp(-168, 168, ease(ramp(p, .14, .30))) : lerp(168, 330, ease(ramp(p, .30, .40)));
  const vF = onSphere(F.x, F.y, 0), v0 = new THREE.Vector3(), vM = vF;
  const west = () => new THREE.Vector3(lft.x, 0, lft.y);
  const follow = h => { const g = F.clone().addScaledVector(dT, cl(curA, -170, 170) * .55).addScaledVector(lft, -90); return onSphere(g.x, g.y, h); };   // keeps the satellite in view during the pass
  let curA = 0, wide = true;
  const KEYS = [
    // p     target (fn)                                                                   dist    az    el   fov
    [0,    () => satPos.clone().addScaledVector(west(), wide ? .024 : .002).addScaledVector(satUp, wide ? .021 : .026),  .07,   168,  19,  32],
    [.07,  () => satPos.clone().addScaledVector(west(), wide ? .018 : .0).addScaledVector(satUp, wide ? .024 : .03),   .092,  142,  22,  33],
    [.12,  () => satPos.clone(),                                                             260,   112,  30,  34],
    [.17,  () => follow(90),                                                                 1400,  94,   46,  36],
    [.30,  () => follow(40),                                                                 1250,  102,  50,  36],
    [.37,  () => vF.clone(),                                                                 560,   160,  60,  34],
    [.46,  () => v0.clone(),                                                                 70,    192,  66,  34],
    [.54,  () => v0.clone(),                                                                 31,    202,  72,  34],
    [.62,  () => v0.clone(),                                                                 30,    214,  58,  34],
    [.79,  () => v0.clone().add(new THREE.Vector3(0, .6, 0)),                                32,    250,  34,  34],
    [.87,  () => vM.clone(),                                                                 380,   226,  40,  34],
    [1,    () => vM.clone(),                                                                 335,   210,  36,  34],
  ];
  const KP = KEYS.map(k => k[0]);
  const fD = mono(KP, KEYS.map(k => Math.log(k[2]))), fAz = mono(KP, KEYS.map(k => k[3])), fEl = mono(KP, KEYS.map(k => k[4])), fFov = mono(KP, KEYS.map(k => k[5]));
  const eye = new THREE.Vector3(), tgt = new THREE.Vector3(), tmp = new THREE.Vector3(), E = new THREE.Vector3(), Nn = new THREE.Vector3(), Up = new THREE.Vector3();
  const wTargets = (p, out) => {   // the target: blend of the two keys around p (smoothly), each evaluated now
    let i = 0; while (i < KEYS.length - 2 && p > KEYS[i + 1][0]) i++;
    const a = KEYS[i], b = KEYS[i + 1], u = ease(cl((p - a[0]) / (b[0] - a[0])));
    return out.copy(a[1]()).lerp(b[1](), u);
  };

  /* ---- sizes ---- */
  let W = 1, Hh = 1;
  const size = () => {
    W = box.clientWidth || innerWidth; Hh = box.clientHeight || innerHeight;
    renderer.setSize(W, Hh, false); composer.setPixelRatio(dpr); composer.setSize(W, Hh);
    camera.aspect = W / Hh; wide = W / Hh > 1.1;
  };
  addEventListener('resize', size); size();

  /* ---- captions, legend, hint ---- */
  const caps = [...sec.querySelectorAll('.h3d-cap')], legend = sec.querySelector('.h3d-legend'), hint = sec.querySelector('.h3d-hint'), stick = sec.querySelector('.h3d-stick');
  const show = p => caps.forEach(c => { const [a, b] = c.dataset.r.split(',').map(Number); c.classList.toggle('on', p >= a && p < b); });
  let mx = 0, my = 0, sx = 0, sy = 0;
  addEventListener('pointermove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; }, { passive: true });
  const prog = () => { const r = sec.getBoundingClientRect(); return cl(-r.top / Math.max(1, r.height - innerHeight)); };

  /* ---- one frame ---- */
  let shadowsDone = false, lastScrim = '';
  const satScale = new THREE.Vector3();
  function frame(time) {
    const p = window.PPintro && PPintro.force != null ? PPintro.force : prog(), s = time / 1000;
    U.uT.value = s;
    // where NISAR is, and its pose: flying along the track, the reflector's face turned to the strip it images
    const a = satAlong(p); curA = a;
    place(a, satPos); upAt(satPos, satUp);
    const fwd = new THREE.Vector3(dT.x, 0, dT.y), lf = new THREE.Vector3(lft.x, 0, lft.y);
    fwd.addScaledVector(satUp, -fwd.dot(satUp)).normalize(); lf.addScaledVector(satUp, -lf.dot(satUp)).normalize();
    const bore = satUp.clone().multiplyScalar(-Math.cos(36 * D2R)).addScaledVector(lf, Math.sin(36 * D2R)).normalize();
    const yAx = bore.clone().negate(), zAx = new THREE.Vector3().crossVectors(fwd, yAx).normalize(), xAx = new THREE.Vector3().crossVectors(yAx, zAx);
    sat.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(xAx, yAx, zAx));
    sat.position.copy(satPos);

    // camera
    const kp = 1 - Math.exp(-1 / 60 * 3); sx += (mx - sx) * kp; sy += (my - sy) * kp;
    wTargets(p, tgt);
    const d = Math.exp(fD(p)), az = (fAz(p) + sx * 4 + Math.sin(s * .21) * .8) * D2R, el = (fEl(p) - sy * 3 + Math.sin(s * .17) * .5) * D2R;
    upAt(tgt, Up); E.set(0, 0, -1).cross(Up).normalize(); Nn.crossVectors(Up, E);
    eye.copy(tgt).addScaledVector(E, Math.sin(az) * Math.cos(el) * d).addScaledVector(Nn, Math.cos(az) * Math.cos(el) * d).addScaledVector(Up, Math.sin(el) * d);
    camera.position.copy(eye); upAt(eye, camera.up); camera.lookAt(tgt);
    // field of view: keep the horizontal view on tall screens
    const asp = W / Hh, f0 = fFov(p) * D2R;
    camera.fov = (asp < 1.25 ? 2 * Math.atan(Math.min(Math.tan(f0 / 2) * 1.25 / asp, Math.tan(38 * D2R))) : f0) / D2R;
    // the satellite's size: true size close up, larger (so it stays visible) as the camera backs away
    const dSat = eye.distanceTo(satPos), k = Math.max(1, Math.pow(dSat / .07, .93));
    satIn.scale.setScalar(.001 * k);
    sat.visible = p < .37;
    // clip planes from what is near
    const hCam = eye.distanceTo(EC) - R;
    const nearObj = Math.min(sat.visible ? Math.max(.002, dSat - .016 * k) : 1e9, Math.max(.01, hCam - (p > .5 ? 2.8 : .5)), p > .8 ? Math.max(.5, eye.distanceTo(vM) - 150) : 1e9);
    camera.near = cl(nearObj * .35, .0015, 40); camera.far = Math.sqrt(Math.max(hCam, 1) * (2 * R + hCam)) + 9000;
    camera.updateProjectionMatrix();
    sky.position.copy(eye); sky.scale.setScalar(camera.far * .5);

    // lights
    sunL.position.copy(satPos).addScaledVector(SUN, 50); sunL.target.position.copy(satPos);
    sunL.intensity = 3.4 * (1 - ramp(p, .33, .4)); fillL.intensity = .9 * (1 - ramp(p, .33, .4));
    // the pass: the beam and the painting
    U.uPaint.value = ramp(p, .125, .15);
    U.uScan.value = a + 0;
    U.uLine.value = ramp(p, .125, .15) * (1 - ramp(p, .29, .32));
    U.uAll.value = ramp(p, .3, .34);
    const beamOp = ramp(p, .05, .12) * (1 - ramp(p, .29, .32));   // gone with the satellite, not left hanging over the painted counties
    beam.visible = edges.visible = beamOp > .001 && sat.visible;
    if (beam.visible) {
      sat.updateMatrixWorld(true); const apex = satIn.localToWorld(apexLocal.clone());
      const g = trackAt(a), P = beamG.attributes.position, hw = 5, q = new THREE.Vector3();
      const pt = (dist, side) => onSphere(g.x + lft.x * dist + dT.x * side * hw, g.y + lft.y * dist + dT.y * side * hw, .3, q).clone();
      const nl = pt(NEAR, -1), nr = pt(NEAR, 1), fl = pt(FAR, -1), fr = pt(FAR, 1);
      [apex, nl, fl, apex, nr, fr, apex, nl, nr, apex, fl, fr].forEach((v, i) => P.setXYZ(i, v.x, v.y, v.z));
      P.needsUpdate = true; beamM.uniforms.uOp.value = beamOp;
      const nm = pt(NEAR, 0), fm = pt(FAR, 0), EP = edgeG.attributes.position;
      [apex, nm, apex, fm].forEach((v, i) => EP.setXYZ(i, v.x, v.y, v.z)); EP.needsUpdate = true; edgeM.opacity = .55 * beamOp;
    }
    // clouds: thinning and a veil while the camera drops through the deck towards the window
    const thru = Math.exp(-Math.pow((hCam - 7) / 4.5, 2)) * ramp(p, .4, .5) * (1 - ramp(p, .53, .56));
    veil.material.uniforms.uOp.value = thru * .85; veil.material.uniforms.uOff.value.set(s * .004, -p * 4);
    veil.visible = thru > .01;
    U.uCloud.value = 1 - .9 * ramp(p, .43, .5);
    U.uDim.value = 1 - .65 * ramp(p, .35, .43) + .45 * ramp(p, .82, .9);   // the clouds step back while the radar picture is the subject
    U.uFocus.value = ramp(p, .44, .5) * (1 - ramp(p, .81, .88));

    // outlines and labels
    stateL.material.uniforms.uOp.value = .34 * ramp(p, .13, .2) * (1 - ramp(p, .38, .44));
    ctyL.material.uniforms.uOp.value = .42 * ramp(p, .2, .27) * (1 - ramp(p, .4, .46)) + .3 * ramp(p, .84, .9);
    dicL.material.uniforms.uOp.value = .95 * ramp(p, .2, .27) * (1 - ramp(p, .5, .56)) + .8 * ramp(p, .84, .9);
    lND.op = lSD.op = lMN.op = ramp(p, .16, .21) * (1 - ramp(p, .36, .41));
    lDK.op = ramp(p, .33, .38) * (1 - ramp(p, .5, .55));

    // the window and the fields
    const near3 = p > .4;
    ground.visible = near3 && p < .9; winM.opacity = ramp(p, .44, .5) * (1 - ramp(p, .84, .89));
    winM.emissiveIntensity = lerp(1., .34, ramp(p, .56, .68));
    fields.visible = p > .555 && p < .9;
    FU.uRise.value = ramp(p, .57, .76);
    keyL.intensity = 1.3 * ramp(p, .54, .62) * (1 - ramp(p, .84, .9)); ambL.intensity = .22 * ramp(p, .54, .62);
    if (fields.visible && keyL.intensity > 0) { renderer.shadowMap.needsUpdate = true; }

    // the 12 counties
    ctyG.visible = p > .82;
    if (ctyG.visible) {
      const u = ease(ramp(p, .85, .95));
      ctyG.children.forEach(o => {
        if (o.isMesh) { o.userData.uHy.value = Math.max(.001, o.userData.h * u); o.material.opacity = (o.userData.dk ? .92 : .62) * ramp(p, .83, .87); }
        else { o.position.y = o.userData.h * u; o.material.opacity = .9 * ramp(p, .93, .97); }
      });
    }
    lModel.op = ctyG.visible ? ramp(p, .9, .95) : 0; lFsa.op = ctyG.visible ? ramp(p, .94, .97) : 0;

    // captions, legend, hint, scrim
    show(p);
    legend.classList.toggle('on', p > .565 && p < .82);
    hint.style.opacity = (1 - ramp(p, 0, .03)).toFixed(3);
    const scrim = ramp(p, .1, .14).toFixed(3); if (scrim !== lastScrim) { lastScrim = scrim; stick.style.setProperty('--scrim', scrim); }

    composer.render();
    pickOn = canHover && fields.visible && FU.uRise.value > .5 && p < .82;
    if (pickOn || FU.uHi.value >= 0) pick();

    // labels after the render (matrices are current)
    if (lModel.op > .01) {   // the callouts hang off the corner of Dickey's top furthest right on screen (left if there's no room)
      const topH = ctyG.userData.dk.userData.uHy.value + .05, lidY = ctyG.userData.lid.position.y;
      let iR = 0, iL = 0, xR = -9, xL = 9;
      dkCorners.forEach(([x, z], i) => { onSphere(x, z, topH, tmp).project(camera); if (tmp.x > xR) { xR = tmp.x; iR = i; } if (tmp.x < xL) { xL = tmp.x; iL = i; } });
      if (!lModel.w) lModel.w = Math.max(lModel.el.offsetWidth, lFsa.el.offsetWidth);
      const flip = (xR + 1) / 2 * W + lModel.w > W - 14, [x, z] = dkCorners[flip ? iL : iR];
      onSphere(x, z, topH, lModel.pos); onSphere(x, z, .05, lFsa.pos); lFsa.pos.y += lidY;
      lModel.flip = lFsa.flip = flip;
    }
    labels.forEach(l => {
      if (l.op < .01) { l.el.style.opacity = 0; return; }
      tmp.copy(l.pos).project(camera);
      const vis = tmp.z < 1 && Math.abs(tmp.x) < 1.1 && Math.abs(tmp.y) < 1.1;
      l.el.style.opacity = vis ? l.op.toFixed(3) : 0;
      if (l.co && l.el.classList.contains('l') !== !!l.flip) l.el.classList.toggle('l', !!l.flip);
      const ax = l.co ? (l.flip ? '-100%' : '0') : '-50%';
      if (vis) l.el.style.transform = `translate(${((tmp.x + 1) / 2 * W).toFixed(1)}px,${((1 - tmp.y) / 2 * Hh).toFixed(1)}px) translate(${ax},-50%)`;
    });
  }

  window.PPintro = { U, FU, renderer, scene, camera, composer, prog, frame };   // for checking the scene from the console
  /* ---- run while on screen ---- */
  await Promise.all([noiseP, satP]);
  // compile every material once, with everything shown, so scrolling into a new part never waits for a shader
  {
    const hidden = []; scene.traverse(o => { if (!o.visible) { hidden.push(o); o.visible = true; } });
    renderer.shadowMap.needsUpdate = true;
    try { await renderer.compileAsync(scene, camera); } catch (e) { renderer.compile(scene, camera); }
    hidden.forEach(o => (o.visible = false));
  }
  let on = true, first = true;
  let avg = 16, lastT = 0, lastDrop = 0;
  const loop = t => {
    if (!on) return;
    const dt = t - lastT; lastT = t;
    if (dt > 0 && dt < 250) avg += (dt - avg) * .06;
    if (avg > 26 && dpr > .75 && t - lastDrop > 1500) { dpr = Math.max(.75, +(dpr - .25).toFixed(2)); renderer.setPixelRatio(dpr); size(); lastDrop = t; avg = 18; }
    frame(t);
    if (first) { first = false; H.classList.add('h3d-ready'); document.dispatchEvent(new Event('pp:h3d-ready')); }
    requestAnimationFrame(loop);
  };
  new IntersectionObserver(es => { const was = on; on = es[0].isIntersecting; if (on && !was) requestAnimationFrame(loop); }, { rootMargin: '120px' }).observe(sec);
  requestAnimationFrame(loop);
}

if (sec && webglOK() && !reduceMotion) init().catch(e => { console.warn('3D opening off:', e); H.classList.remove('has3d'); });
else H.classList.remove('has3d');
