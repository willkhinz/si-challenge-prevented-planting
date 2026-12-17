/* How it works opening: the NISAR model in a studio shot, in front of the page headline. Drag to turn it. */
import { THREE, buildSatellite, lights, renderer, loop, webglOK, reduceMotion } from './common.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const box = document.getElementById('sat3d');
if (box && webglOK()) { try { init(); } catch (e) { console.warn('3D satellite off:', e); } }

function init() {
  const canvas = box.querySelector('canvas'), R = renderer(canvas, true);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(34, 1, .1, 4000);
  lights(scene);
  const sat = buildSatellite(); sat.rotation.set(.95, .55, -.1); scene.add(sat);
  // studio shot: no Earth or stars, the page behind the canvas is the backdrop and the headline sits between them
  cam.position.set(3, 3, 27);
  const ctl = new OrbitControls(cam, canvas); ctl.target.set(-2, 3.2, 0); ctl.enableZoom = false; ctl.enablePan = false; ctl.enableDamping = true;
  ctl.autoRotate = !reduceMotion; ctl.autoRotateSpeed = .8; ctl.minPolarAngle = .6; ctl.maxPolarAngle = 1.9;
  ctl.addEventListener('start', () => { ctl.autoRotate = false; });
  const D0 = cam.position.distanceTo(ctl.target) * 1.45;   // far enough back that the headline behind stays readable
  const size = () => { const w = canvas.clientWidth, h = canvas.clientHeight; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    // back away on narrow screens so the whole satellite stays in frame
    const d = D0 * Math.pow(Math.max(1, 1.5 / cam.aspect), .9); cam.position.sub(ctl.target).setLength(d).add(ctl.target); };
  document.documentElement.classList.add('has3ds'); addEventListener('resize', size); size();
  loop(canvas, t => {
    if (canvas.clientWidth && Math.abs(canvas.width - Math.round(canvas.clientWidth * R.getPixelRatio())) > 2) size();
    if (!reduceMotion) sat.position.y = Math.sin(t / 1400) * .4;
    ctl.update(); R.render(scene, cam);
  });
}
