/* Results: every county as a 3D prism. Height = share of corn and soybean acres not planted, either as farmers
   reported to FSA or as the radar estimated without seeing that report. Toggle between them and between 2026
   (NISAR, 97 counties) and 2019 (Sentinel-1, 39 counties); drag to turn, hover for numbers. */
import { THREE, parsePath, ringsToShapes, lights, renderer, loop, webglOK, reduceMotion } from './common.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const box = document.getElementById('c3d');
if (box && webglOK() && window.PP_ATLAS) { try { init(); } catch (e) { console.warn('3D counties off:', e); } }

function init() {
  const A = window.PP_ATLAS, CX = A.w / 2, CZ = A.h / 2, RINGS = A.counties.map(c => parsePath(c.d));
  const MAX = { n26: .16, s19: .7 }, HMAX = 190;
  const canvas = box.querySelector('canvas'), R = renderer(canvas);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x000000); scene.fog = new THREE.Fog(0x000000, 1500, 3200);
  const cam = new THREE.PerspectiveCamera(36, 1, 1, 6000);
  lights(scene);

  const parts = [];
  A.counties.forEach((c, id) => {
    const shapes = ringsToShapes(parsePath(c.d), ([x, y]) => [x - CX, -(y - CZ)]);
    if (!shapes.length) return;
    const g = new THREE.ExtrudeGeometry(shapes, { depth: 1, bevelEnabled: false, curveSegments: 1 });
    g.rotateX(-Math.PI / 2); g.deleteAttribute('uv');
    const n = g.attributes.position.count, a = c.n26, b = c.s19;
    const H = [a ? a.fsa / MAX.n26 : 0, a ? a.nisar / MAX.n26 : 0, b ? b.fsa / MAX.s19 : 0, b ? b.radar / MAX.s19 : 0];
    g.setAttribute('aH', new THREE.Float32BufferAttribute(Array.from({ length: n }, () => H).flat(), 4));
    g.setAttribute('aT', new THREE.Float32BufferAttribute(Array.from({ length: n }, () => [a ? 1 : 0, b ? 1 : 0]).flat(), 2));
    g.setAttribute('aId', new THREE.Float32BufferAttribute(new Array(n).fill(id), 1));
    parts.push(g);
  });
  const U = { uMix: { value: 0 }, uYear: { value: 0 }, uScale: { value: HMAX }, uHover: { value: -1 }, uL: { value: new THREE.Vector3(-.45, .8, .4).normalize() }, uGrow: { value: 0 } };
  const mat = new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `attribute vec4 aH; attribute vec2 aT; attribute float aId; uniform float uMix, uYear, uScale, uHover, uGrow;
      varying vec3 vN; varying float vH; varying float vT; varying float vHov; varying float vTop;
      void main(){ float h26 = mix(aH.x, aH.y, uMix), h19 = mix(aH.z, aH.w, uMix);
        float t = mix(aT.x, aT.y, uYear); float hn = mix(h26*aT.x, h19*aT.y, uYear);
        vec3 p = position; vTop = p.y; p.y = p.y * (1.5 + hn*uScale*uGrow) * (t > .01 ? 1. : .4);
        vH = clamp(hn,0.,1.); vT = t; vHov = abs(aId-uHover) < .5 ? 1. : 0.;
        vN = normalize(normalMatrix*normal); gl_Position = projectionMatrix*modelViewMatrix*vec4(p,1.); }`,
    fragmentShader: `uniform vec3 uL; varying vec3 vN; varying float vH; varying float vT; varying float vHov; varying float vTop;
      void main(){ vec3 l = normalize((viewMatrix*vec4(uL,0.)).xyz); float d = max(dot(normalize(vN),l),0.);
        vec3 lo = vec3(.11,.23,.42), mid = vec3(.04,.52,1.), hi = vec3(.55,.86,1.);
        vec3 c = vH < .5 ? mix(lo, mid, vH*2.) : mix(mid, hi, (vH-.5)*2.);
        c = mix(vec3(.13,.13,.15), c, vT); c = mix(c, vec3(1.,.22,.37), vHov);
        c *= (.45 + .6*d) * mix(.7, 1., step(.99, vTop));
        gl_FragColor = vec4(c, 1.); }`
  });
  const mesh = new THREE.Mesh(mergeGeometries(parts), mat); scene.add(mesh);
  // state outlines on the ground
  const v = []; A.states.forEach(s => parsePath(s.d).forEach(r => r.forEach((p, i) => { const q = r[(i + 1) % r.length]; v.push(p[0] - CX, 0, p[1] - CZ, q[0] - CX, 0, q[1] - CZ); })));
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  scene.add(new THREE.LineSegments(sg, new THREE.LineBasicMaterial({ color: 0x8e8e93 })));
  const grid = new THREE.GridHelper(4000, 80, 0x1c1c1e, 0x121214); grid.position.y = -.5; scene.add(grid);

  cam.position.set(300, 470, 640);
  const ctl = new OrbitControls(cam, canvas);
  ctl.target.set(-20, 40, 30); ctl.enableZoom = false; ctl.enablePan = false; ctl.enableDamping = true;
  ctl.minPolarAngle = .25; ctl.maxPolarAngle = 1.25; ctl.autoRotate = !reduceMotion; ctl.autoRotateSpeed = .35;
  ctl.addEventListener('start', () => { ctl.autoRotate = false; });
  ctl.update();

  /* controls */
  let mix = 0, year = 0;
  const tip = box.querySelector('.tip'), sum = document.getElementById('c3d-sum');
  const btn = (id, f) => document.getElementById(id).addEventListener('click', f);
  const press = (on, off) => { document.getElementById(on).setAttribute('aria-pressed', 'true'); document.getElementById(off).setAttribute('aria-pressed', 'false'); };
  btn('c3-f', () => { mix = 0; press('c3-f', 'c3-e'); summary(); }); btn('c3-e', () => { mix = 1; press('c3-e', 'c3-f'); summary(); });
  btn('c3-26', () => { year = 0; press('c3-26', 'c3-19'); summary(); }); btn('c3-19', () => { year = 1; press('c3-19', 'c3-26'); summary(); });
  const pct = x => (x * 100).toFixed(1) + '%';
  const summary = () => {
    const k = year ? 's19' : 'n26', e = year ? 'radar' : 'nisar', C = A.counties.filter(c => c[k]);
    const top = [...C].sort((a, b) => (mix ? b[k][e] - a[k][e] : b[k].fsa - a[k].fsa))[0];
    document.getElementById('c3-est').textContent = year ? 'Sentinel-1 estimate' : 'NISAR estimate';
    sum.textContent = `${C.length} counties, ${year ? '2019' : '2026'}. Showing ${mix ? (year ? 'the Sentinel-1' : 'the NISAR') + ' estimate' : 'what farmers reported to FSA'}. Tallest: ${top.name} County, ${top.st} (${pct(mix ? top[k][e] : top[k].fsa)}).`;
  };
  summary();

  /* hover */
  const ray = new THREE.Raycaster(), m = new THREE.Vector2(); let hov = -1, px = 0, py = 0;
  const ids = mesh.geometry.attributes.aId;
  canvas.addEventListener('pointermove', e => { const r = canvas.getBoundingClientRect(); px = e.clientX - r.left; py = e.clientY - r.top; m.set(px / r.width * 2 - 1, -(py / r.height) * 2 + 1); hov = -2; });
  canvas.addEventListener('pointerleave', () => { hov = -1; U.uHover.value = -1; tip.style.opacity = 0; });
  const pick = () => {
    // raycast against the flat footprint (heights are drawn in the shader), close enough for hovering
    ray.setFromCamera(m, cam);
    const hit = ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), new THREE.Vector3());
    let id = -1;
    if (hit) { const x = hit.x + CX, y = hit.z + CZ; id = RINGS.findIndex(rs => rs.some(r => inside(x, y, r))); }
    U.uHover.value = id;
    if (id < 0) { tip.style.opacity = 0; return; }
    const c = A.counties[id], k = year ? 's19' : 'n26', d = c[k], e = year ? 'radar' : 'nisar';
    tip.innerHTML = d ? `<b>${c.name} County, ${c.st}</b><br>FSA ${pct(d.fsa)} · ${year ? 'Sentinel-1' : 'NISAR'} ${pct(d[e])}` : `<b>${c.name} County, ${c.st}</b><br>not in this test`;
    tip.style.left = px + 'px'; tip.style.top = py + 'px'; tip.style.opacity = 1;
  };
  const inside = (x, y, r) => { let o = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) o = !o; } return o; };

  const L0 = cam.position.distanceTo(ctl.target);
  const size = () => { const w = canvas.clientWidth, h = canvas.clientHeight; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    const fit = Math.pow(Math.max(1, 1.5 / cam.aspect), .8), d = cam.position.clone().sub(ctl.target).normalize();
    cam.position.copy(ctl.target).addScaledVector(d, L0 * fit); };
  document.documentElement.classList.add('has3dc');
  addEventListener('resize', size); size();
  let grown = reduceMotion ? 1 : 0;
  loop(canvas, () => {
    grown = Math.min(1, grown + .012); U.uGrow.value = 1 - Math.pow(1 - grown, 3);
    U.uMix.value += (mix - U.uMix.value) * (reduceMotion ? 1 : .08);
    U.uYear.value += (year - U.uYear.value) * (reduceMotion ? 1 : .08);
    if (canvas.clientWidth && Math.abs(canvas.width - Math.round(canvas.clientWidth * R.getPixelRatio())) > 2) size();
    if (hov === -2) { pick(); hov = 0; }
    ctl.update(); R.render(scene, cam);
  });
}
