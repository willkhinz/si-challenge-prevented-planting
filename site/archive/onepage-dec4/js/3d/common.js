/* Shared pieces for the 3D scenes: Three.js import, atlas path parsing, the NISAR model, colour ramps. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
export { THREE };
const VER = new URL(import.meta.url).searchParams.get('v');

/* NISAR as modelled in Blender from NASA/JPL's drawings (scripts/50_nisar_model.py): real size in metres, y up, the bus
   at the origin, the instrument structure along +x, the solar wings along z and the 12 m reflector overhead. Each call
   gets its own copy; if the file can't load, the simple stand-in below is used instead. */
let satReq = null;
export function loadSatellite() {
  satReq ??= new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(new URL('../../assets/nisar.glb' + (VER ? '?v=' + VER : ''), import.meta.url).href).then(g => {
    g.scene.traverse(o => {
      if (o.isLine || o.isLineSegments) { o.material = new THREE.LineBasicMaterial({ color: 0xb4b9c2, transparent: true, opacity: .3, depthWrite: false }); o.renderOrder = 2; }
      else if (o.isMesh) {
        const m = o.material;
        ['map', 'normalMap'].forEach(k => { if (m[k]) m[k].anisotropy = 8; });
        if (/Reflector_Mesh/.test(m.name)) {   // gold-plated wire mesh: see-through, and warmer than the studio light makes it
          m.color.set(0xcf9532); m.metalness = .35; m.roughness = .45; m.transparent = true; m.opacity = .52; m.depthWrite = false; m.side = THREE.DoubleSide; o.renderOrder = 1; }
      }
    });
    return g.scene;
  }).catch(e => { console.warn('NISAR model: using the simple stand-in,', e); return buildSatellite(); });
  return satReq.then(m => m.clone());
}

/* soft studio reflections, so the gold blankets and aluminium read as metal */
export function studioEnv(renderer) {
  const pm = new THREE.PMREMGenerator(renderer), t = pm.fromScene(new RoomEnvironment(), .04).texture;
  pm.dispose(); return t;
}

export const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* the 3D further down the page (studio model, county map) sets up once the opening map has its first view in, so on a
   slow connection they don't fight over it; after 8 s at the latest, or as soon as the reader gets within two screens */
export function afterOpening(el) {
  return new Promise(res => {
    const H = document.documentElement; if (!H.classList.contains('has3d') || H.classList.contains('h3d-ready')) return res();
    document.addEventListener('pp:h3d-ready', res, { once: true }); setTimeout(res, 8000);
    if ('IntersectionObserver' in window) new IntersectionObserver((es, io) => { if (es[0].isIntersecting) { io.disconnect(); res(); } }, { rootMargin: '200% 0px' }).observe(el);
  });
}

export function webglOK() {
  try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'))); }
  catch (e) { return false; }
}

/* "M x,y L x,y ... Z M ..." (atlas.js) -> [[[x,y],...], ...] */
export function parsePath(d) {
  return d.split('M').filter(Boolean).map(seg => seg.replace(/Z/g, '').split('L').map(p => p.split(',').map(Number)));
}

/* ring list -> THREE.Shape[] (outer rings by winding; holes attached to the shape that contains them) */
export function ringsToShapes(rings, map) {
  const area = r => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += (r[j][0] + r[i][0]) * (r[j][1] - r[i][1]); return a / 2; };
  const pts = rings.map(r => r.map(map));
  if (!pts.length) return [];
  const s0 = Math.sign(area(pts[0])) || 1, shapes = [];
  pts.forEach(r => {
    if (r.length < 3) return;
    const v = r.map(([x, y]) => new THREE.Vector2(x, y));
    if (Math.sign(area(r)) === s0 || !shapes.length) shapes.push(new THREE.Shape(v));
    else shapes[shapes.length - 1].holes.push(new THREE.Path(v));
  });
  return shapes;
}

/* Fallback stand-in for NISAR (used only if the model file fails): gold bus, one solar wing, boom and a mesh reflector. */
export function buildSatellite() {
  const g = new THREE.Group();
  const gold = new THREE.MeshStandardMaterial({ color: 0xc8a24a, metalness: .85, roughness: .32 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x2a2a2e, metalness: .6, roughness: .5 });
  const panel = new THREE.MeshStandardMaterial({ color: 0x1b2f6b, metalness: .4, roughness: .35, emissive: 0x050a1a });
  const bus = new THREE.Mesh(new THREE.BoxGeometry(1.6, 1.6, 2.2), gold); g.add(bus);
  const feed = new THREE.Mesh(new THREE.BoxGeometry(1.2, .25, 1.4), dark); feed.position.set(0, -.92, 0); g.add(feed);
  // solar wing
  const yoke = new THREE.Mesh(new THREE.CylinderGeometry(.06, .06, 1.2, 8), dark); yoke.rotation.z = Math.PI / 2; yoke.position.set(1.4, 0, 0); g.add(yoke);
  for (let i = 0; i < 3; i++) {
    const p = new THREE.Mesh(new THREE.BoxGeometry(1.9, .06, 2.2), panel); p.position.set(3 + i * 2, 0, 0); g.add(p);
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(p.geometry), new THREE.LineBasicMaterial({ color: 0x6f86c6, transparent: true, opacity: .5 }));
    edge.position.copy(p.position); g.add(edge);
  }
  // boom to the reflector
  const boomPts = [new THREE.Vector3(-.8, .2, 0), new THREE.Vector3(-3, 2.4, 0), new THREE.Vector3(-6.2, 3.4, 0)];
  boomPts.slice(1).forEach((b, i) => {
    const a = boomPts[i], len = a.distanceTo(b);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(.08, .08, len, 8), dark);
    m.position.copy(a.clone().add(b).multiplyScalar(.5)); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize()); g.add(m);
  });
  // reflector: shallow dish, mesh look
  const dishGeo = new THREE.SphereGeometry(9, 48, 12, 0, Math.PI * 2, 0, .72);
  const dish = new THREE.Mesh(dishGeo, new THREE.MeshStandardMaterial({ color: 0xe7d6a3, metalness: .7, roughness: .45, transparent: true, opacity: .55, side: THREE.DoubleSide }));
  const ribs = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.SphereGeometry(9.02, 24, 6, 0, Math.PI * 2, 0, .72)), new THREE.LineBasicMaterial({ color: 0xf5e6b8, transparent: true, opacity: .55 }));
  const dishG = new THREE.Group(); dishG.add(dish, ribs);
  // the cap sits 6.75-9 units above the sphere centre, concave side down (towards the ground); tilt it to look sideways
  dishG.position.set(-6.2, 3.4 - 7.9, 0);

  g.add(dishG);
  g.userData.dish = dishG;
  return g;
}

export function lights(scene) {
  scene.add(new THREE.AmbientLight(0xffffff, .55));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(-300, 500, 260); scene.add(sun);
  const rim = new THREE.DirectionalLight(0x88aaff, .6); rim.position.set(300, 200, -400); scene.add(rim);
  return sun;
}

export function renderer(canvas, alpha = false) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: true, alpha, powerPreference: 'high-performance' });
  r.setPixelRatio(Math.min(devicePixelRatio, innerWidth < 700 ? 1.5 : 2));
  r.outputColorSpace = THREE.SRGBColorSpace;
  return r;
}

/* render only while the canvas is on screen and the tab is visible */
export function loop(el, frame) {
  let on = false, raf = 0;
  const tick = t => { raf = 0; if (!on || document.hidden) return; frame(t); raf = requestAnimationFrame(tick); };
  const start = () => { if (!raf) raf = requestAnimationFrame(tick); };
  const check = () => { const r = el.getBoundingClientRect(); on = r.bottom > -100 && r.top < innerHeight + 100 && r.width > 0; if (on) start(); };
  new IntersectionObserver(es => { on = es[0].isIntersecting; if (on) start(); }, { rootMargin: '100px' }).observe(el);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && on) start(); });
  addEventListener('scroll', check, { passive: true }); addEventListener('focus', check);
  requestAnimationFrame(check);
}
