/* Overview opening: a scroll-driven flight from orbit to the fields, on a real map (MapLibre GL + Esri satellite imagery).
   NISAR crosses the three states and images frame 033A025 (the Three.js model flies inside the map as a custom layer),
   the camera dives to the 20 x 20 km Dickey County window, where the real NISAR composite is pinned to its true corners,
   then each corn/soy field rises by the model's probability that it was never planted (assets/terrain.json, placed in
   longitude/latitude from assets/map/dickey.json). Falls back to the static hero if WebGL, the map or motion is unavailable. */
import { THREE, loadSatellite, studioEnv, lights, webglOK, reduceMotion } from './common.js';
import { makeMap, baseStyle, fetchJSON, probExpr, quadLngLat, threeLayer } from './mapkit.js';

const sec = document.getElementById('h3d');
if (sec && webglOK() && !reduceMotion) init().catch(e => { console.warn('3D hero off:', e); document.documentElement.classList.remove('has3d'); });
else document.documentElement.classList.remove('has3d');   // <head> marks the page for 3D up front; it can't run here

async function init() {
  const [cty, frames, states, T, W] = await Promise.all(['assets/map/counties.geojson', 'assets/map/frames.geojson', 'assets/map/states.geojson', 'assets/terrain.json', 'assets/map/dickey.json'].map(fetchJSON));
  const FR = '033A025', frame = frames.features.find(f => f.properties.frame === FR);

  /* the imaged frame: centre and long axis (the satellite's ground track), in local metres (x east, z south) */
  const ring = frame.geometry.type === 'Polygon' ? frame.geometry.coordinates[0] : frame.geometry.coordinates.flatMap(p => p[0]);
  const lng0 = ring.reduce((a, p) => a + p[0], 0) / ring.length, lat0 = ring.reduce((a, p) => a + p[1], 0) / ring.length;
  const kx = 111320 * Math.cos(lat0 * Math.PI / 180), kz = 110540;
  const loc = ring.map(([x, y]) => [(x - lng0) * kx, -(y - lat0) * kz]);
  let sxx = 0, szz = 0, sxz = 0; loc.forEach(([x, z]) => { sxx += x * x; szz += z * z; sxz += x * z; });
  const ang = .5 * Math.atan2(2 * sxz, sxx - szz); let dir = [Math.cos(ang), Math.sin(ang)];
  if (dir[1] > 0) dir = [-dir[0], -dir[1]];                                    // ascending pass: fly north (towards -z)
  const nrm = [-dir[1], dir[0]];
  const along = loc.map(([x, z]) => x * dir[0] + z * dir[1]), aMin = Math.min(...along), aMax = Math.max(...along);
  const across = loc.map(([x, z]) => x * nrm[0] + z * nrm[1]), half = (Math.max(...across) - Math.min(...across)) / 2;

  /* fields: terrain.json rings (km from the window's top left) placed between the window's lon/lat corners */
  const C = W.corners, uv = (x, y) => quadLngLat(C, x / T.w_km, y / T.h_km);
  const area = r => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += (r[j][0] + r[i][0]) * (r[j][1] - r[i][1]); return a; };
  const fields = { type: 'FeatureCollection', features: T.fields.map(f => {
    const rings = f.r.map(r => { const o = []; for (let i = 0; i < r.length; i += 2) o.push(uv(r[i], r[i + 1])); o.push(o[0]); return o; });
    const polys = [], s0 = Math.sign(area(rings[0]));
    rings.forEach(r => { if (Math.sign(area(r)) === s0 || !polys.length) polys.push([r]); else polys[polys.length - 1].push(r); });
    return { type: 'Feature', properties: { p: f.p }, geometry: { type: 'MultiPolygon', coordinates: polys } };
  }) };
  const mid = quadLngLat(C, .5, .5);

  /* camera keyframes: centre, zoom, pitch, bearing */
  const K = [
    { p: 0, c: [-96.9, 45.75], z: 5.25, pt: 56, b: 14 },
    { p: .24, c: [lng0, lat0], z: 7.05, pt: 46, b: 6 },
    { p: .46, c: mid, z: 11.25, pt: 24, b: -4 },
    { p: .68, c: mid, z: 11.45, pt: 56, b: -26 },
    { p: 1, c: mid, z: 11.6, pt: 62, b: -122 },
  ];
  const ease = x => x * x * (3 - 2 * x), ramp = (p, a, b) => Math.min(1, Math.max(0, (p - a) / (b - a)));
  const camAt = p => {
    let i = 0; while (i < K.length - 2 && p > K[i + 1].p) i++;
    const a = K[i], b = K[i + 1], u = ease(Math.min(1, Math.max(0, (p - a.p) / (b.p - a.p))));
    // fly the centre in Mercator space and the zoom linearly, so the dive keeps a steady speed
    const my = l => Math.log(Math.tan(Math.PI / 4 + l * Math.PI / 360)), iy = y => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180 / Math.PI;
    const uc = 1 - Math.pow(1 - u, 2.4);                                        // the centre arrives before the zoom does, so the target stays in view
    return { c: [a.c[0] + (b.c[0] - a.c[0]) * uc, iy(my(a.c[1]) + (my(b.c[1]) - my(a.c[1])) * uc)], z: a.z + (b.z - a.z) * u, pt: a.pt + (b.pt - a.pt) * u, b: a.b + (b.b - a.b) * u };
  };

  /* the map */
  document.documentElement.classList.add('has3d');
  const box = document.getElementById('h3dm'), k0 = K[0];
  const map = await makeMap({ container: box, style: baseStyle({ dim: .9 }), interactive: false, center: k0.c, zoom: k0.z, pitch: k0.pt, bearing: k0.b,
    pixelRatio: Math.min(devicePixelRatio || 1, innerWidth < 760 ? 1.5 : 2) });
  map.addSource('cty', { type: 'geojson', data: cty });
  map.addSource('frames', { type: 'geojson', data: frames });
  map.addSource('states', { type: 'geojson', data: states });
  map.addSource('fields', { type: 'geojson', data: fields });
  map.addLayer({ id: 'tested', type: 'fill', source: 'cty', filter: ['==', ['get', 't26'], 1], paint: { 'fill-color': '#0a84ff', 'fill-opacity': .2 } });
  map.addLayer({ id: 'twelve', type: 'fill', source: 'cty', filter: ['==', ['get', 'frame'], FR], paint: { 'fill-color': '#0a84ff', 'fill-opacity': 0 } });
  map.addLayer({ id: 'cty-line', type: 'line', source: 'cty', paint: { 'line-color': 'rgba(255,255,255,.32)', 'line-width': .6 } });
  map.addLayer({ id: 'frames-line', type: 'line', source: 'frames', filter: ['!=', ['get', 'frame'], FR], paint: { 'line-color': 'rgba(255,255,255,.55)', 'line-width': 1, 'line-dasharray': [2, 2] } });
  map.addLayer({ id: 'frame-line', type: 'line', source: 'frames', filter: ['==', ['get', 'frame'], FR], paint: { 'line-color': '#0a84ff', 'line-width': 2.2 } });
  map.addLayer({ id: 'states-line', type: 'line', source: 'states', paint: { 'line-color': '#f5f5f7', 'line-width': 1.4, 'line-opacity': .9 } });
  map.addLayer({ id: 'fields', type: 'fill-extrusion', source: 'fields', paint: { 'fill-extrusion-color': probExpr('p', T.pmax_color), 'fill-extrusion-opacity': 0, 'fill-extrusion-height': 30, 'fill-extrusion-vertical-gradient': true } });

  /* NISAR and its beam, flying inside the map */
  const ALT = 240000, SC = 3900;
  const sat = new THREE.Group(); sat.scale.setScalar(SC);
  // the model (784 kB) waits for the first view's satellite imagery (see `ready` below), so on a slow connection the map
  // comes first. Turned so the reflector reaches out to the side of the track; its shaders compile before it shows (warm)
  let asked = false; const getSat = () => { if (asked) return; asked = true; loadSatellite().then(m => { m.rotation.y = -.72; sat.add(m); lay.warm(m); }); };
  const beamGeo = new THREE.BufferGeometry(); beamGeo.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(9), 3));
  const beamMat = new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: .16, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
  const beam = new THREE.Mesh(beamGeo, beamMat);
  const swathMat = new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: .2, side: THREE.DoubleSide, depthWrite: false });
  const swath = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), swathMat);   // the strip imaged so far on this pass
  const lay = threeLayer(THREE, 'nisar', [lng0, lat0], (scene, r) => { lights(scene); scene.environment = studioEnv(r); scene.add(sat, beam, swath); });
  map.addLayer(lay);
  // the real NISAR composite (463 kB, shown a third of the way in) is added once the first view is in, under the fields
  const addRadar = () => { if (map.getSource('radar')) return; map.addSource('radar', { type: 'image', url: 'assets/terrain_radar.jpg', coordinates: C });
    map.addLayer({ id: 'radar', type: 'raster', source: 'radar', paint: { 'raster-opacity': 0, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, 'fields'); };
  // ready: the satellite imagery for the first view is in - every tile it asked for, or (as the camera's slight sway keeps
  // asking for more) at least 6 and then a second without a new one; 6 s at the latest. Not MapLibre's 'load', which waits
  // for every overlay. The opening's scroll hint waits for this (a little: see the splash in site.js), then the rest loads
  let tiles = 0, lastTile = 0, done = false;
  const ready = () => { if (done) return; done = true; map.off('sourcedata', onTile); clearInterval(settle);
    document.documentElement.classList.add('h3d-ready'); document.dispatchEvent(new Event('pp:h3d-ready')); addRadar(); getSat(); };
  const onTile = e => { if (e.sourceId !== 'img' || !e.tile) return; tiles++; lastTile = performance.now(); if (map.isSourceLoaded('img')) ready(); };
  const settle = setInterval(() => { if (tiles >= 6 && performance.now() - lastTile > 1000) ready(); }, 250);
  map.on('sourcedata', onTile); setTimeout(ready, 6000);

  /* captions */
  const caps = [...sec.querySelectorAll('.h3d-cap')], legend = sec.querySelector('.h3d-legend'), hint = sec.querySelector('.h3d-hint');
  const show = p => caps.forEach(c => { const [a, b] = c.dataset.r.split(',').map(Number); c.classList.toggle('on', p >= a && p < b); });

  /* pointer sway */
  let mx = 0, my = 0, sx = 0, sy = 0;
  addEventListener('pointermove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; }, { passive: true });

  /* the scene opens as an edge-to-edge band under the title, then grows up to fill the screen */
  const stick = sec.querySelector('.h3d-stick'), c0 = sec.querySelector('.c0');
  let wt = 0, lastE = -1, fit = 0;
  const size = () => { const h = innerHeight; wt = Math.min(h * .72, c0.offsetTop + c0.offsetHeight + Math.max(24, h * .04)); lastE = -1;
    const asp = box.clientWidth / Math.max(1, box.clientHeight); fit = Math.log2(Math.pow(Math.max(1, 1.25 / asp), .85)); };
  addEventListener('resize', size); size();
  const prog = () => { const r = sec.getBoundingClientRect(); return Math.min(1, Math.max(0, -r.top / (r.height - innerHeight))); };
  const paint = new Map(), setP = (layer, prop, v) => { if (!map.getLayer(layer)) return; const k = layer + prop, o = paint.get(k); if (o !== undefined && Math.abs(o - v) < .004) return; paint.set(k, v); map.setPaintProperty(layer, prop, v); };

  let on = true, last = -1, lastT = 0, lastCam = '', lastScrim = '', lastHint = '';
  new IntersectionObserver(es => { on = es[0].isIntersecting; lastT = 0; if (on) requestAnimationFrame(tick); }, { rootMargin: '100px' }).observe(sec);
  function tick(time) {
    if (!on) return;
    const p = prog(), s = time / 1000, dt = Math.min(.05, (time - (lastT || time)) / 1000); lastT = time;
    // opening card
    const e = ease(ramp(p, 0, .06));
    if (Math.abs(e - lastE) > 1e-4) { lastE = e; stick.style.setProperty('--wt', (wt * (1 - e)).toFixed(1) + 'px'); c0.classList.toggle('over', e > .98);
 }
    const scrim = ramp(p, .07, .12).toFixed(3); if (scrim !== lastScrim) { lastScrim = scrim; stick.style.setProperty('--scrim', scrim); }
    // camera
    const kp = 1 - Math.exp(-dt * 3.1); sx += (mx - sx) * kp; sy += (my - sy) * kp;   // pointer parallax, eased by time (same at 60 and 120 Hz)
    const c = camAt(p), cam = { center: c.c, zoom: c.z - fit, pitch: Math.min(80, Math.max(0, c.pt + sy * 5)), bearing: c.b + sx * 8, padding: { top: Math.round(wt * (1 - e)), bottom: 0, left: 0, right: 0 } };
    const key = [cam.center[0].toFixed(6), cam.center[1].toFixed(6), cam.zoom.toFixed(4), cam.pitch.toFixed(3), cam.bearing.toFixed(3), cam.padding.top].join();
    if (key !== lastCam) { lastCam = key; map.jumpTo(cam); }       // the map redraws only when the camera really moves
    // satellite pass along the frame, repeating
    const satOn = 1 - ramp(p, .3, .4);
    lay.visible = satOn > .01;
    if (lay.visible) {
      const span = aMax - aMin + 220000, a = aMin - 110000 + ((s * 36000) % span), gx = dir[0] * a, gz = dir[1] * a;
      sat.position.set(gx, ALT, gz); sat.rotation.set(.25, -Math.atan2(dir[1], dir[0]), 0, 'YXZ');
      const P = beamGeo.attributes.position; P.setXYZ(0, gx, ALT - 8000, gz); P.setXYZ(1, gx + nrm[0] * half, 300, gz + nrm[1] * half); P.setXYZ(2, gx - nrm[0] * half, 300, gz - nrm[1] * half); P.needsUpdate = true;
      const a0 = Math.max(aMin, Math.min(aMax, a)), len = Math.max(1, a0 - aMin);   // the imaged strip, from where the pass entered the frame to the beam
      swath.scale.set(len, 1, half * 2); swath.position.set(dir[0] * (aMin + len / 2), 250, dir[1] * (aMin + len / 2)); swath.rotation.y = -Math.atan2(dir[1], dir[0]);
      beamMat.opacity = .18 * satOn; swathMat.opacity = .22 * satOn * (a > aMin ? 1 : 0);
      map.triggerRepaint();
    }
    // layers
    setP('twelve', 'fill-opacity', .5 * ramp(p, .12, .26) * (1 - ramp(p, .3, .38)));
    setP('tested', 'fill-opacity', .2 * (1 - ramp(p, .3, .42)));
    setP('radar', 'raster-opacity', ramp(p, .26, .38) * (1 - .5 * ramp(p, .56, .68)));
    setP('cty-line', 'line-opacity', 1 - ramp(p, .38, .46));
    setP('frames-line', 'line-opacity', 1 - ramp(p, .3, .42));
    setP('frame-line', 'line-opacity', 1 - .7 * ramp(p, .42, .5));
    setP('fields', 'fill-extrusion-opacity', .95 * ramp(p, .54, .62));
    // fields rise, likeliest first (height in metres)
    const rise = ramp(p, .56, .74);
    if (Math.abs(rise - last) > .003) { last = rise;
      map.setPaintProperty('fields', 'fill-extrusion-height', ['+', 30, ['*', 2400, ['get', 'p'], ['max', 0, ['min', 1, ['/', ['-', rise, ['*', .55, ['-', 1, ['min', 1, ['/', ['get', 'p'], .6]]]]], .45]]]]]); }
    legend.classList.toggle('on', p > .56);
    const ho = (1 - ramp(p, 0, .04)).toFixed(3); if (ho !== lastHint) { lastHint = ho; hint.style.opacity = ho; }
    show(p);
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}
