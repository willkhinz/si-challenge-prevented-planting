/* What every 3D scene on the site shares: the renderer set-up, a frame loop which pauses off screen, HTML labels, and two
   guards. Each scene builds its own picture, and no model or scene appears in two sections (Will, Dec 17: "no 3d model
   reuse, no visuals reuse"). From the opening (js/3d/intro.js): the half-float picture, 4x MSAA on laptops, Neutral tone
   mapping and Apple-blue bloom, and the loop which lowers its resolution when frames run long.
   Black squares on Apple GPUs come from NaN pixels, which the bloom spreads: a triangle with no facing direction (see
   fixNormals), and GLSL pow(x, y) with x = 0, so write pow(max(x, 1e-4), y). On a see-through canvas (opt.alpha) light must
   carry at least as much alpha as colour, or Safari drops it (js/3d/funnel.js, lit()). */
import { THREE } from './common.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
export { THREE };

export const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const VER = new URL(import.meta.url).searchParams.get('v');
export const asset = u => new URL('../../' + u + (VER ? '?v=' + VER : ''), import.meta.url).href;
export const mobileDevice = () => matchMedia('(max-width: 760px), (pointer: coarse)').matches;

/* monotone cubic through (xs, ys): smooth through every key without overshoot (Fritsch-Carlson) */
export function mono(xs, ys) {
  const n = xs.length, d = [], m = new Array(n);
  for (let i = 0; i < n - 1; i++) d.push((ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]));
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) { if (d[i] === 0) { m[i] = m[i + 1] = 0; continue; } const a = m[i] / d[i], b = m[i + 1] / d[i], h = a * a + b * b; if (h > 9) { const t = 3 / Math.sqrt(h); m[i] = t * a * d[i]; m[i + 1] = t * b * d[i]; } }
  return x => {
    if (x <= xs[0]) return ys[0]; if (x >= xs[n - 1]) return ys[n - 1];
    let i = 0; while (x > xs[i + 1]) i++;
    const h = xs[i + 1] - xs[i], t = (x - xs[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * m[i + 1];
  };
}

/* extruded outlines: a cap triangle with three corners in a line has normal (0,0,0); its lighting is NaN wherever rounding
   lets it cover a pixel. Every such triangle is part of a top or bottom face (geometry extruded 1 tall, y up), so it faces
   straight up or down. */
export function fixNormals(g, mid = .5) {   // mid: half the extruded height
  const N = g.attributes.normal, P = g.attributes.position;
  for (let i = 0; i < N.count; i++) if (!(Math.hypot(N.getX(i), N.getY(i), N.getZ(i)) > 1e-6)) N.setXYZ(i, 0, P.getY(i) > mid ? 1 : -1, 0);
  return g;
}

/* ---- the renderer, the bloom, and a frame loop which pauses off screen ---- */
// opt.post = false: no bloom, drawn straight to the screen with the browser's own antialiasing (for scenes lit like objects
// in a room rather than glowing in space)
export function createStage(box, opt = {}) {
  const mobile = opt.mobile ?? mobileDevice(), post = opt.post ?? true;
  const renderer = new THREE.WebGLRenderer({ antialias: !post, alpha: !!opt.alpha && !post, powerPreference: 'high-performance' });   // alpha: see-through (no bloom)
  const dprMax = opt.dprMax ?? (mobile ? 1.5 : 1.75);
  const S = { renderer, mobile, dpr: Math.min(devicePixelRatio || 1, dprMax), W: 1, H: 1 };
  renderer.setPixelRatio(S.dpr);
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = opt.exposure ?? 1;
  renderer.setClearColor(0x000000, opt.alpha && !post ? 0 : 1);
  if (opt.shadows) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false; }
  const cv = renderer.domElement; cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block'; cv.setAttribute('aria-hidden', 'true');
  box.appendChild(cv);
  const scene = S.scene = new THREE.Scene(), camera = S.camera = new THREE.PerspectiveCamera(opt.fov ?? 34, 1, .1, 30000);
  let composer = null;
  if (post) {
    const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: mobile ? 0 : 4 });
    composer = S.composer = new EffectComposer(renderer, rt);
    composer.addPass(new RenderPass(scene, camera));
    S.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), ...(opt.bloom ?? [.42, .32, 1.7]));
    composer.addPass(S.bloom); composer.addPass(new OutputPass());
  }
  S.draw = post ? () => composer.render() : () => renderer.render(scene, camera);
  S.size = () => {
    S.W = box.clientWidth || innerWidth; S.H = box.clientHeight || innerHeight;
    renderer.setSize(S.W, S.H, false); if (composer) { composer.setPixelRatio(S.dpr); composer.setSize(S.W, S.H); }
    camera.aspect = S.W / S.H; camera.updateProjectionMatrix(); if (S.onSize) S.onSize();
  };
  addEventListener('resize', S.size); S.size();
  /* textures go to the GPU as they arrive, so no later frame waits on an upload */
  const tl = new THREE.TextureLoader();
  S.tex = (u, { srgb = true, repeat = false } = {}) => tl.loadAsync(asset(u)).then(t => {
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy();
    t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.flipY = false;
    if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    renderer.initTexture(t); return t;
  });
  /* compile every material once with everything shown, so scrolling into a new part never waits for a shader */
  S.warm = async () => {
    const hidden = []; scene.traverse(o => { if (!o.visible) { hidden.push(o); o.visible = true; } });
    try { await renderer.compileAsync(scene, camera); } catch (e) { renderer.compile(scene, camera); }
    hidden.forEach(o => (o.visible = false));
  };
  /* the loop: frame(t, dt) sets the scene, then the picture is drawn; after(t) runs after the draw (labels, picking).
     Off screen it stops; frames slower than ~38 fps on average lower the resolution a step (to 0.75 at the least). */
  S.run = (frame, { after, watch = box, onFirst } = {}) => {
    let on = true, first = true, avg = 16, lastT = 0, lastDrop = 0, raf = 0;
    const loop = t => {
      raf = 0; if (!on) return;
      const dt = lastT ? Math.min(.1, (t - lastT) / 1000) : 1 / 60;
      if (lastT && t - lastT < 250) avg += (t - lastT - avg) * .06;
      lastT = t;
      if (avg > 26 && S.dpr > .75 && t - lastDrop > 1500) { S.dpr = Math.max(.75, +(S.dpr - .25).toFixed(2)); renderer.setPixelRatio(S.dpr); S.size(); lastDrop = t; avg = 18; }
      frame(t / 1000, dt);
      S.draw();
      if (after) after(t / 1000);
      if (first) { first = false; if (onFirst) onFirst(); }
      raf = requestAnimationFrame(loop);
    };
    new IntersectionObserver(es => { const was = on; on = es[0].isIntersecting; if (on && !was) { lastT = 0; if (!raf) raf = requestAnimationFrame(loop); } }, { rootMargin: '120px' }).observe(watch);
    raf = requestAnimationFrame(loop);
  };
  return S;
}

/* ---- HTML labels placed on 3D points after each frame ---- */
export function labelLayer(S, box) {
  const el = document.createElement('div'); el.className = 'st-labels'; el.setAttribute('aria-hidden', 'true'); box.appendChild(el);
  const list = [], tmp = new THREE.Vector3();
  const add = (text, pos, cls = '') => { const s = document.createElement('span'); s.textContent = text; if (cls) s.className = cls; el.appendChild(s); const L = { el: s, pos: pos.clone(), op: 1 }; list.push(L); return L; };
  const place = () => list.forEach(L => {
    if (L.op < .01) { L.el.style.opacity = 0; return; }
    tmp.copy(L.pos).project(S.camera);
    const vis = tmp.z < 1 && Math.abs(tmp.x) < 1.1 && Math.abs(tmp.y) < 1.1;
    L.el.style.opacity = vis ? L.op.toFixed(3) : 0;
    if (vis) L.el.style.transform = `translate(${((tmp.x + 1) / 2 * S.W).toFixed(1)}px,${((1 - tmp.y) / 2 * S.H).toFixed(1)}px) translate(-50%,-50%)`;
  });
  return { el, add, place, list };
}
