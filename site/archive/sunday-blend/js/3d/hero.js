/* Overview opening: a scroll-driven flight from orbit to the fields.
   NISAR crosses the three-state map and images frame 033A025, the camera dives to the 20 x 20 km Dickey County
   window (real NISAR composite), then each corn/soy field rises by the model's probability that it was never
   planted (assets/terrain.json from scripts/48_terrain_assets.py). Falls back to the static hero if WebGL,
   the module CDN or motion is unavailable. */
import { THREE, parsePath, ringsToShapes, rampRYG, buildSatellite, lights, renderer, loop, webglOK, reduceMotion } from './common.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const sec = document.getElementById('h3d');
if (sec && webglOK() && !reduceMotion && window.PP_ATLAS) init().catch(e => console.warn('3D hero off:', e));

async function init() {
  const A = window.PP_ATLAS, T = await (await fetch('assets/terrain.json', { cache: 'no-cache' })).json();
  const tex = await new THREE.TextureLoader().loadAsync('assets/terrain_radar.jpg');
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const CX = A.w / 2, CZ = A.h / 2, W = (x, y) => [x - CX, y - CZ];              // atlas -> world x,z
  const canvas = document.getElementById('h3dc'), R = renderer(canvas);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x000000); scene.fog = new THREE.Fog(0x000000, 900, 3000);
  const cam = new THREE.PerspectiveCamera(42, 1, .05, 6000);
  lights(scene);

  /* ground grid + stars */
  const grid = new THREE.GridHelper(5000, 100, 0x1c1c1e, 0x111113); grid.position.y = -.3; scene.add(grid);
  const sp = new Float32Array(1800 * 3);
  for (let i = 0; i < 1800; i++) { const a = Math.random() * Math.PI * 2, e = Math.random() * .9 + .05, r = 3500; sp.set([Math.cos(a) * Math.cos(e) * r, Math.sin(e) * r, Math.sin(a) * Math.cos(e) * r], i * 3); }
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xffffff, size: 2.2, sizeAttenuation: false, fog: false, transparent: true, opacity: .8 })));

  /* county map: shapes in the XY plane with y = -z, rotated flat */
  const flat = geo => { geo.rotateX(-Math.PI / 2); return geo; };
  const toShape = ([x, y]) => { const [wx, wz] = W(x, y); return [wx, -wz]; };
  const shapesOf = d => ringsToShapes(parsePath(d), toShape);
  const tinted = (cs, col) => { const g = mergeGeometries(cs.map(c => new THREE.ShapeGeometry(shapesOf(c.d)))); return flat(g); };
  const base = new THREE.Mesh(tinted(A.counties), new THREE.MeshBasicMaterial({ color: 0x303137 }));
  // flat layers sit a hair apart; polygon offset (plus the moving near plane below) keeps them from z-fighting
  const lift = (m, k) => Object.assign(m, { polygonOffset: true, polygonOffsetFactor: -k, polygonOffsetUnits: -2 * k });
  const tested = new THREE.Mesh(tinted(A.counties.filter(c => c.n26)), lift(new THREE.MeshBasicMaterial({ color: 0x2e4067 }), 1)); tested.position.y = .02;
  const twelve = A.counties.filter(c => c.n26 && c.n26.frame === '033A025');
  const hiMat = lift(new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: 0, depthWrite: false }), 2);
  const hi = new THREE.Mesh(tinted(twelve), hiMat); hi.position.y = .04;
  scene.add(base, tested, hi);
  const lineGeo = (ds, y) => { const v = []; ds.forEach(d => parsePath(d).forEach(r => r.forEach((p, i) => { const q = r[(i + 1) % r.length], [ax, az] = W(...p), [bx, bz] = W(...q); v.push(ax, y, az, bx, y, bz); }))); const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); return g; };
  const countyLines = new THREE.LineSegments(lineGeo(A.counties.map(c => c.d), .06), new THREE.LineBasicMaterial({ color: 0x6b6b74, transparent: true, opacity: 1 }));
  const stateLines = new THREE.LineSegments(lineGeo(A.states.map(s => s.d), .08), new THREE.LineBasicMaterial({ color: 0xe5e5ea }));
  const fr = A.frames.find(f => f.id === '033A025');
  const frameLines = new THREE.LineSegments(lineGeo(A.frames.filter(f => f.id !== '033A025').map(f => f.d), .07), new THREE.LineBasicMaterial({ color: 0x5a5a60, transparent: true, opacity: .9 }));
  const frameMat = new THREE.LineBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: .9 });
  const frameLine = new THREE.LineSegments(lineGeo([fr.d], .1), frameMat);
  scene.add(countyLines, stateLines, frameLines, frameLine);

  /* frame geometry: centre and long axis (the satellite's ground track) */
  const fp = parsePath(fr.d).flat().map(p => W(...p));
  const fc = fp.reduce((a, p) => [a[0] + p[0] / fp.length, a[1] + p[1] / fp.length], [0, 0]);
  let sxx = 0, szz = 0, sxz = 0; fp.forEach(([x, z]) => { const dx = x - fc[0], dz = z - fc[1]; sxx += dx * dx; szz += dz * dz; sxz += dx * dz; });
  const ang = .5 * Math.atan2(2 * sxz, sxx - szz), dir = new THREE.Vector2(Math.cos(ang), Math.sin(ang));
  if (dir.y > 0) dir.multiplyScalar(-1);                                           // ascending: fly north (towards -z)
  const nrm = new THREE.Vector2(-dir.y, dir.x);
  const along = fp.map(([x, z]) => (x - fc[0]) * dir.x + (z - fc[1]) * dir.y), aMin = Math.min(...along), aMax = Math.max(...along);
  const across = fp.map(([x, z]) => (x - fc[0]) * nrm.x + (z - fc[1]) * nrm.y), half = (Math.max(...across) - Math.min(...across)) / 2;

  /* frame fill that lights up behind the satellite (imaged area) */
  const fillMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uPos: { value: -1e4 }, uC: { value: new THREE.Vector2(...fc) }, uD: { value: dir }, uOn: { value: 1 } },
    vertexShader: 'varying vec2 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.); vW = w.xz; gl_Position = projectionMatrix*viewMatrix*w; }',
    fragmentShader: 'uniform float uPos; uniform vec2 uC; uniform vec2 uD; uniform float uOn; varying vec2 vW; void main(){ float a = dot(vW-uC,uD); float lit = smoothstep(uPos+4.,uPos-30.,a); float edge = exp(-abs(a-uPos)*.25); gl_FragColor = vec4(vec3(.04,.52,1.), uOn*(lit*.16+edge*.45)); }'
  });
  const fill = new THREE.Mesh(flat(new THREE.ShapeGeometry(shapesOf(fr.d))), fillMat); fill.position.y = .09; scene.add(fill);

  /* satellite, radar beam */
  const sat = buildSatellite(); sat.scale.setScalar(3); scene.add(sat);
  const ALT = 170;
  const beamGeo = new THREE.BufferGeometry(); beamGeo.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(9), 3));
  const beamMat = new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: .14, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
  const beam = new THREE.Mesh(beamGeo, beamMat); scene.add(beam);

  /* the Dickey window: radar texture on a quad at the atlas corners */
  const Cn = T.atlas_corners.map(([x, y]) => W(x, y));
  const tg = new THREE.BufferGeometry();
  tg.setAttribute('position', new THREE.Float32BufferAttribute(Cn.flatMap(([x, z]) => [x, .16, z]), 3));
  tg.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 1, 1, 1, 0, 0, 0], 2));
  tg.setIndex([0, 3, 1, 1, 3, 2]);
  const tileMat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0, fog: false, side: THREE.DoubleSide });
  const tile = new THREE.Mesh(tg, tileMat); scene.add(tile);
  const tc = Cn.reduce((a, p) => [a[0] + p[0] / 4, a[1] + p[1] / 4], [0, 0]);
  const loc = (u, v) => { const [c0, c1, , c3] = Cn; return [c0[0] + u / T.w_km * (c1[0] - c0[0]) + v / T.h_km * (c3[0] - c0[0]), c0[1] + u / T.w_km * (c1[1] - c0[1]) + v / T.h_km * (c3[1] - c0[1])]; };

  /* fields: extruded prisms, height and colour from the model's probability */
  const parts = [];
  T.fields.forEach(f => {
    const rings = f.r.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push([r[i], r[i + 1]]); return o; });
    const shapes = ringsToShapes(rings, ([u, v]) => { const [x, z] = loc(u, v); return [x, -z]; });
    if (!shapes.length) return;
    const g = flat(new THREE.ExtrudeGeometry(shapes, { depth: 1, bevelEnabled: false, curveSegments: 1 }));
    const n = g.attributes.position.count, c = rampRYG(f.p / T.pmax_color);
    g.setAttribute('aCol', new THREE.Float32BufferAttribute(Array.from({ length: n }, () => [c.r, c.g, c.b]).flat(), 3));
    g.setAttribute('aP', new THREE.Float32BufferAttribute(new Array(n).fill(f.p), 1));
    g.deleteAttribute('uv'); parts.push(g);
  });
  const fieldMat = new THREE.ShaderMaterial({
    transparent: true,
    uniforms: { uRise: { value: 0 }, uLift: { value: 2.4 }, uShow: { value: 0 }, uL: { value: new THREE.Vector3(-.5, .8, .35).normalize() } },
    vertexShader: `attribute vec3 aCol; attribute float aP; uniform float uRise, uLift; varying vec3 vC; varying vec3 vN; varying float vTop;
      void main(){ float k = clamp((uRise - (1. - min(aP/.6,1.))*.55)/.45, 0., 1.); k = k*k*(3.-2.*k);
        vec3 p = position; float h = .03 + uLift*aP*k; vTop = p.y; p.y = .17 + p.y*h;
        vC = aCol; vN = normalize(normalMatrix*normal); gl_Position = projectionMatrix*modelViewMatrix*vec4(p,1.); }`,
    fragmentShader: `uniform float uShow; uniform vec3 uL; varying vec3 vC; varying vec3 vN; varying float vTop;
      void main(){ vec3 l = normalize((viewMatrix*vec4(uL,0.)).xyz); float d = max(dot(normalize(vN),l),0.);
        vec3 c = vC*(.5+.55*d) * mix(.72, 1., step(.99,vTop)); gl_FragColor = vec4(c, uShow); }`
  });
  const fields = new THREE.Mesh(mergeGeometries(parts), fieldMat); fields.frustumCulled = false; scene.add(fields);

  /* camera keyframes: target, distance, polar (from vertical), azimuth */
  const V = (x, z) => new THREE.Vector3(x, 0, z);
  const K = [
    { p: 0, t: V(0, 40), d: 1150, po: 62, az: -18 },
    { p: .24, t: V(...fc), d: 420, po: 44, az: -8 },
    { p: .46, t: V(...tc), d: 30, po: 26, az: 4 },
    { p: .68, t: V(...tc), d: 25, po: 54, az: 22 },
    { p: 1, t: V(...tc), d: 23, po: 60, az: 118 }
  ];
  const ease = x => x * x * (3 - 2 * x);
  const camAt = p => {
    let i = 0; while (i < K.length - 2 && p > K[i + 1].p) i++;
    const a = K[i], b = K[i + 1], u = ease(Math.min(1, Math.max(0, (p - a.p) / (b.p - a.p))));
    const t = a.t.clone().lerp(b.t, u), d = Math.exp(Math.log(a.d) + (Math.log(b.d) - Math.log(a.d)) * u);
    return { t, d, po: a.po + (b.po - a.po) * u, az: a.az + (b.az - a.az) * u };
  };
  const ramp = (p, a, b) => Math.min(1, Math.max(0, (p - a) / (b - a)));

  /* captions */
  const caps = [...sec.querySelectorAll('.h3d-cap')], legend = sec.querySelector('.h3d-legend'), hint = sec.querySelector('.h3d-hint');
  const show = p => caps.forEach(c => { const [a, b] = c.dataset.r.split(',').map(Number); c.classList.toggle('on', p >= a && p < b); });

  /* pointer sway */
  let mx = 0, my = 0, sx = 0, sy = 0;
  addEventListener('pointermove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; }, { passive: true });

  /* the scene opens as an inset card under the title, then grows to fill the screen */
  const stick = sec.querySelector('.h3d-stick'), c0 = sec.querySelector('.c0');
  let fit = 1, W0 = 1, H0 = 1, wt = 0, ws = 0, lastOff = -1, lastE = -1;   // fit: pull the camera back on tall, narrow screens
  const size = () => { const w = canvas.clientWidth, h = canvas.clientHeight; W0 = w; H0 = h; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    fit = Math.pow(Math.max(1, 1.25 / cam.aspect), .85); scene.fog.near = 1300 * fit; scene.fog.far = 3600 * fit;
    wt = Math.min(h * .72, c0.offsetTop + c0.offsetHeight + Math.max(24, h * .04)); ws = Math.min(24, Math.max(10, innerWidth * .017)); lastE = lastOff = -1; };
  const frame = p => {
    const e = ease(ramp(p, 0, .06));
    if (Math.abs(e - lastE) > 1e-4) { lastE = e; stick.style.setProperty('--wt', (wt * (1 - e)).toFixed(1) + 'px'); stick.style.setProperty('--ws', (ws * (1 - e)).toFixed(1) + 'px'); stick.style.setProperty('--wr', (28 * (1 - e)).toFixed(1) + 'px'); c0.classList.toggle('over', e > .98); }
    stick.style.setProperty('--scrim', ramp(p, .07, .12).toFixed(3));
    const off = Math.round(wt * (1 - e) / 2);           // keep the map centred in the visible part of the card
    if (off !== lastOff) { lastOff = off; if (off > 0) cam.setViewOffset(W0, H0, 0, -off, W0, H0); else cam.clearViewOffset(); }
  };
  addEventListener('resize', size);
  document.documentElement.classList.add('has3d'); size();

  const prog = () => { const r = sec.getBoundingClientRect(); return Math.min(1, Math.max(0, -r.top / (r.height - innerHeight))); };
  loop(canvas, time => {
    if (canvas.clientWidth && Math.abs(canvas.width - Math.round(canvas.clientWidth * R.getPixelRatio())) > 2) size();
    const p = prog(), s = time / 1000; frame(p);
    sx += (mx - sx) * .05; sy += (my - sy) * .05;
    const c = camAt(p); c.d *= fit;
    // near plane scales with distance: depth precision stays fine enough to separate layers .02 apart
    const nr = Math.max(.05, c.d * .03); if (Math.abs(nr - cam.near) > 1e-3) { cam.near = nr; cam.updateProjectionMatrix(); } const po = THREE.MathUtils.degToRad(Math.max(14, c.po - (fit - 1) * 14) + sy * 5), az = THREE.MathUtils.degToRad(c.az + sx * 8);
    cam.position.set(c.t.x + c.d * Math.sin(po) * Math.sin(az), c.d * Math.cos(po), c.t.z + c.d * Math.sin(po) * Math.cos(az));
    cam.lookAt(c.t);
    // satellite pass along the frame, repeating
    const span = aMax - aMin + 160, a = aMin - 80 + ((s * 26) % span), gx = fc[0] + dir.x * a, gz = fc[1] + dir.y * a;
    const satOn = 1 - ramp(p, .3, .4);
    sat.visible = satOn > 0.01; beam.visible = sat.visible;
    sat.position.set(gx, ALT, gz); sat.rotation.y = -Math.atan2(dir.y, dir.x); sat.rotation.x = .25;
    const pos = beamGeo.attributes.position; pos.setXYZ(0, gx, ALT - 3, gz); pos.setXYZ(1, gx + nrm.x * half, .2, gz + nrm.y * half); pos.setXYZ(2, gx - nrm.x * half, .2, gz - nrm.y * half); pos.needsUpdate = true;
    beamMat.opacity = .16 * satOn;
    fillMat.uniforms.uPos.value = a; fillMat.uniforms.uOn.value = satOn;
    hiMat.opacity = .5 * ramp(p, .12, .26) * (1 - ramp(p, .3, .38)); hi.visible = hiMat.opacity > .005;
    tileMat.opacity = ramp(p, .26, .38) * (1 - .55 * ramp(p, .56, .68));
    countyLines.material.opacity = 1 - ramp(p, .38, .46);
    fieldMat.uniforms.uShow.value = ramp(p, .54, .62);
    fieldMat.uniforms.uRise.value = ramp(p, .56, .74);
    legend.classList.toggle('on', p > .56);
    hint.style.opacity = 1 - ramp(p, 0, .04);
    show(p);
    R.render(scene, cam);
  });
}
