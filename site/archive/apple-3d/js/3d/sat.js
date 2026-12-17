/* How it works opening: the NISAR model above the curve of the Earth. Drag to turn it. */
import { THREE, buildSatellite, lights, renderer, loop, webglOK, reduceMotion } from './common.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const box = document.getElementById('sat3d');
if (box && webglOK()) { try { init(); } catch (e) { console.warn('3D satellite off:', e); } }

function init() {
  const canvas = box.querySelector('canvas'), R = renderer(canvas, true);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(34, 1, .1, 4000);
  lights(scene);
  const sat = buildSatellite(); sat.rotation.set(.95, .55, -.1); scene.add(sat);
  // the Earth's limb below, with a thin atmosphere glow
  const earth = new THREE.Mesh(new THREE.SphereGeometry(260, 96, 64), new THREE.ShaderMaterial({
    uniforms: {}, vertexShader: 'varying vec3 vN; varying vec3 vV; void main(){ vec4 w = modelViewMatrix*vec4(position,1.); vN = normalize(normalMatrix*normal); vV = normalize(-w.xyz); gl_Position = projectionMatrix*w; }',
    fragmentShader: 'varying vec3 vN; varying vec3 vV; void main(){ float f = pow(1.-max(dot(vN,vV),0.), 3.); vec3 c = mix(vec3(.02,.05,.11), vec3(.25,.55,1.), f); gl_FragColor = vec4(c, 1.); }'
  }));
  earth.position.set(0, -284, -60); scene.add(earth);
  const sp = new Float32Array(900 * 3); for (let i = 0; i < 900; i++) sp.set([(Math.random() - .5) * 1600, Math.random() * 700 - 120, -400 - Math.random() * 600], i * 3);
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xffffff, size: 1.6, sizeAttenuation: false, transparent: true, opacity: .7 })));
  cam.position.set(3, 3, 27);
  const ctl = new OrbitControls(cam, canvas); ctl.target.set(-2, 1, 0); ctl.enableZoom = false; ctl.enablePan = false; ctl.enableDamping = true;
  ctl.autoRotate = !reduceMotion; ctl.autoRotateSpeed = .8; ctl.minPolarAngle = .6; ctl.maxPolarAngle = 1.9;
  ctl.addEventListener('start', () => { ctl.autoRotate = false; });
  const size = () => { const w = canvas.clientWidth, h = canvas.clientHeight; R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); };
  document.documentElement.classList.add('has3ds'); addEventListener('resize', size); size();
  loop(canvas, t => {
    if (canvas.clientWidth && Math.abs(canvas.width - Math.round(canvas.clientWidth * R.getPixelRatio())) > 2) size();
    if (!reduceMotion) sat.position.y = Math.sin(t / 1400) * .4;
    ctl.update(); R.render(scene, cam);
  });
}
