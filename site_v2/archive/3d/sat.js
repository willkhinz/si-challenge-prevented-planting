/* How it works opening: the NISAR model (built in Blender at real size, scripts/50_nisar_model.py) in a studio shot behind
   the headline: the reflector above it, the spacecraft below. It turns slowly; drag to turn it yourself. */
import { THREE, loadSatellite, studioEnv, renderer, loop, webglOK, reduceMotion, afterOpening } from './common.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const box = document.getElementById('sat3d');
// set up after the opening map (see afterOpening); until then the studio's still picture shows
if (box && webglOK()) afterOpening(box).then(init).catch(e => { console.warn('3D satellite off:', e); document.documentElement.classList.remove('has3ds'); });

async function init() {
  const canvas = box.querySelector('canvas'), R = renderer(canvas, true);
  R.toneMapping = THREE.NeutralToneMapping; R.toneMappingExposure = 1.05;
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(24, 1, .1, 800);   // long lens: less perspective, so near wings don't balloon
  scene.environment = studioEnv(R);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xd8d4cc, .5));
  const key = new THREE.DirectionalLight(0xfff6ea, 2.2); key.position.set(-30, 40, 30); scene.add(key);
  const rim = new THREE.DirectionalLight(0xdfe8ff, .9); rim.position.set(30, 10, -40); scene.add(rim);
  const sat = await loadSatellite(); scene.add(sat);
  // compile shaders and upload textures now, in the background, rather than on the first frame it is on screen
  sat.traverse(c => { const m = c.material; if (m) ['map', 'normalMap'].forEach(k => m[k] && R.initTexture(m[k])); });
  await R.compileAsync(scene, cam);
  document.documentElement.classList.add('has3ds');

  // frame the whole observatory: its bounding box centre, seen from the front quarter, a little above
  const bb = new THREE.Box3().setFromObject(sat), ctr = bb.getCenter(new THREE.Vector3()), size = bb.getSize(new THREE.Vector3());
  const ctl = new OrbitControls(cam, canvas); ctl.target.copy(ctr); ctl.enableZoom = false; ctl.enablePan = false; ctl.enableDamping = true;
  ctl.autoRotate = !reduceMotion; ctl.autoRotateSpeed = .55; ctl.minPolarAngle = .55; ctl.maxPolarAngle = 2.05;
  ctl.addEventListener('start', () => { ctl.autoRotate = false; });
  const dir = new THREE.Vector3(-1, .72, 1.15).normalize();
  const size2 = () => { const w = canvas.clientWidth, h = canvas.clientHeight; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    // fit the height on wide screens and the width on narrow ones, from wherever the camera has been turned to
    const half = Math.max(size.y * .55, Math.max(size.x, size.z) * .5 / Math.min(1.6, cam.aspect)), d = 1.16 * half / Math.tan(THREE.MathUtils.degToRad(12)) + size.z * .3;
    const cur = cam.position.lengthSq() ? cam.position.clone().sub(ctl.target).normalize() : dir;
    cam.position.copy(ctl.target).addScaledVector(cur, d); };
  addEventListener('resize', size2); size2();
  const y0 = sat.position.y;
  loop(canvas, t => {
    if (canvas.clientWidth && Math.abs(canvas.width - Math.round(canvas.clientWidth * R.getPixelRatio())) > 2) size2();
    if (!reduceMotion) sat.position.y = y0 + Math.sin(t / 1600) * .18;
    ctl.update(); R.render(scene, cam);
  });
}
