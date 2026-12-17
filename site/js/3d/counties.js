/* Results: every county as a 3D prism on a real map (MapLibre GL fill-extrusions over Esri satellite imagery). Height =
   share of corn and soybean acres not planted, either as farmers reported to FSA or as the radar estimated without seeing
   that report. Toggle between them and between 2026 (NISAR, 97 counties) and 2019 (Sentinel-1, 39 counties); drag to
   turn, point at (or tap) a county for its numbers. One finger on a phone still scrolls the page. */
import { webglOK, reduceMotion, afterOpening } from './common.js';
import { makeMap, baseStyle, fetchJSON } from './mapkit.js';

const box = document.getElementById('c3d');
// set up after the opening map (see afterOpening), so their satellite tiles don't compete on a slow connection
if (box && webglOK()) afterOpening(box).then(init).catch(e => { console.warn('3D counties off:', e); document.documentElement.classList.remove('has3dc'); });
else document.documentElement.classList.remove('has3dc');   // <head> marks the page for 3D up front; it can't run here

async function init() {
  const [cty, states] = await Promise.all(['assets/map/counties.geojson', 'assets/map/states.geojson'].map(fetchJSON));
  const MAX = { 26: .16, 19: .7 }, HM = 260000;                       // full colour at these shares; tallest prisms ~260 km (not to scale)
  document.documentElement.classList.add('has3dc');
  const wrap = box.querySelector('.c3m');
  const map = await makeMap({ container: wrap, style: baseStyle({ dim: .5, sat: -.4 }), interactive: false, center: [-97.6, 45.9], zoom: 5.2, pitch: 52, bearing: -18,
    pixelRatio: Math.min(devicePixelRatio || 1, innerWidth < 760 ? 1.5 : 2) });
  map.addSource('cty', { type: 'geojson', data: cty, promoteId: 'fips' });
  map.addSource('states', { type: 'geojson', data: states });

  // a = 0 FSA .. 1 estimate, y = 0 for 2026 .. 1 for 2019; both animate, so heights and colours glide between views
  const val = (a, y) => ['+', ['*', 1 - y, ['/', ['+', ['*', 1 - a, ['get', 'f26']], ['*', a, ['get', 'e26']]], MAX[26]]],
                              ['*', y, ['/', ['+', ['*', 1 - a, ['get', 'f19']], ['*', a, ['get', 'e19']]], MAX[19]]]];
  const inTest = y => ['+', ['*', 1 - y, ['get', 't26']], ['*', y, ['get', 't19']]];
  const height = (a, y, g) => ['*', g, inTest(y), ['+', 2500, ['*', HM, ['min', 1.6, val(a, y)]]]];   // counties outside this year's test sink flat
  const color = (a, y) => ['case', ['boolean', ['feature-state', 'hover'], false], '#ffffff',
    ['<', inTest(y), .5], '#2c2c2e',
    ['interpolate', ['linear'], val(a, y), 0, '#1c3a6b', .5, '#0a84ff', 1, '#8cdcff']];
  map.addLayer({ id: 'cty-line', type: 'line', source: 'cty', paint: { 'line-color': 'rgba(255,255,255,.22)', 'line-width': .6 } });
  map.addLayer({ id: 'ext', type: 'fill-extrusion', source: 'cty', filter: ['any', ['==', ['get', 't26'], 1], ['==', ['get', 't19'], 1]], paint: { 'fill-extrusion-color': color(0, 0), 'fill-extrusion-height': height(0, 0, 0), 'fill-extrusion-opacity': .92, 'fill-extrusion-vertical-gradient': true } });
  map.addLayer({ id: 'states-line', type: 'line', source: 'states', paint: { 'line-color': '#f5f5f7', 'line-width': 1.2, 'line-opacity': .7 } });

  /* controls */
  let mix = 0, year = 0, A = 0, Y = 0, G = reduceMotion ? 1 : 0, dirty = true;
  const tip = box.querySelector('.tip'), sum = document.getElementById('c3d-sum');
  const btn = (id, f) => document.getElementById(id).addEventListener('click', f);
  const press = (on, off) => { document.getElementById(on).setAttribute('aria-pressed', 'true'); document.getElementById(off).setAttribute('aria-pressed', 'false'); };
  btn('c3-f', () => { mix = 0; press('c3-f', 'c3-e'); summary(); }); btn('c3-e', () => { mix = 1; press('c3-e', 'c3-f'); summary(); });
  btn('c3-26', () => { year = 0; press('c3-26', 'c3-19'); summary(); }); btn('c3-19', () => { year = 1; press('c3-19', 'c3-26'); summary(); });
  const pct = x => (x * 100).toFixed(1) + '%', F = cty.features.map(f => f.properties);
  const summary = () => {
    const t = year ? 't19' : 't26', f = year ? 'f19' : 'f26', e = year ? 'e19' : 'e26', C = F.filter(c => c[t]);
    const top = [...C].sort((a, b) => (mix ? b[e] - a[e] : b[f] - a[f]))[0];
    document.getElementById('c3-est').textContent = year ? 'Sentinel-1 estimate' : 'NISAR estimate';
    sum.textContent = `${C.length} counties, ${year ? '2019' : '2026'}. Showing ${mix ? (year ? 'the Sentinel-1' : 'the NISAR') + ' estimate' : 'what farmers reported to FSA'}. Tallest: ${top.name} County, ${top.st} (${pct(mix ? top[e] : top[f])}).`;
    dirty = true;
  };
  summary();

  /* hover (mouse) and tap (touch): the county under the pointer, with its numbers */
  let hov = null;
  const pick = (x, y) => {
    const f = map.queryRenderedFeatures([x, y], { layers: ['ext'] })[0], id = f ? f.properties.fips : null;
    if (id !== hov) { if (hov) map.setFeatureState({ source: 'cty', id: hov }, { hover: false }); if (id) map.setFeatureState({ source: 'cty', id }, { hover: true }); hov = id; }
    if (!f) { tip.style.opacity = 0; return; }
    const c = f.properties, t = year ? c.t19 : c.t26;
    tip.innerHTML = t ? `<b>${c.name} County, ${c.st}</b><br>FSA ${pct(year ? c.f19 : c.f26)} · ${year ? 'Sentinel-1' : 'NISAR'} ${pct(year ? c.e19 : c.e26)}` : `<b>${c.name} County, ${c.st}</b><br>not in this test`;
    tip.style.left = x + 'px'; tip.style.top = y + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip);
  };
  const xy = e => { const r = wrap.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };

  /* drag to turn (mouse and pen): bearing with x, tilt with y. Touch keeps scrolling the page; a tap shows a county. */
  let drag = null, auto = !reduceMotion;
  wrap.addEventListener('pointerdown', e => { if (e.pointerType === 'touch') return; auto = false; drag = { x: e.clientX, y: e.clientY, b: map.getBearing(), p: map.getPitch() }; wrap.setPointerCapture(e.pointerId); wrap.classList.add('grab'); });
  wrap.addEventListener('pointermove', e => {
    if (drag) { map.jumpTo({ bearing: drag.b - (e.clientX - drag.x) * .35, pitch: Math.min(75, Math.max(20, drag.p - (e.clientY - drag.y) * .25)) }); tip.style.opacity = 0; return; }
    if (e.pointerType !== 'touch') pick(...xy(e));
  });
  const up = () => { drag = null; wrap.classList.remove('grab'); };
  wrap.addEventListener('pointerup', up); wrap.addEventListener('pointercancel', up);
  wrap.addEventListener('pointerleave', () => { if (!drag) { tip.style.opacity = 0; if (hov) map.setFeatureState({ source: 'cty', id: hov }, { hover: false }); hov = null; } });
  wrap.addEventListener('click', e => { if (matchMedia('(hover: none)').matches) pick(...xy(e)); });

  /* fit the three states on narrow screens */
  const fit = () => { const asp = wrap.clientWidth / Math.max(1, wrap.clientHeight); map.setZoom(5.2 - Math.log2(Math.pow(Math.max(1, 1.6 / asp), .85))); };
  addEventListener('resize', fit); fit();

  /* animate: prisms grow in once the map is on screen, glide between views, and the map turns slowly until touched */
  let on = false, grow = false, lastT = 0;
  new IntersectionObserver(es => { on = es[0].isIntersecting; if (on) { grow = true; requestAnimationFrame(tick); } }, { threshold: .25 }).observe(wrap);
  function tick(t) {
    if (!on) return;
    const dt = Math.min(50, t - (lastT || t)) / 1000; lastT = t;
    const k = reduceMotion ? 1 : 1 - Math.exp(-dt * 5);   // ≈ .08 per frame at 60 Hz, the same speed at 120 Hz
    if (grow && G < 1) { G = Math.min(1, G + dt * .9); dirty = true; }
    if (Math.abs(mix - A) > .002) { A += (mix - A) * k; dirty = true; } else if (A !== mix) { A = mix; dirty = true; }
    if (Math.abs(year - Y) > .002) { Y += (year - Y) * k; dirty = true; } else if (Y !== year) { Y = year; dirty = true; }
    if (dirty) { dirty = false; const g = 1 - Math.pow(1 - G, 3);
      map.setPaintProperty('ext', 'fill-extrusion-height', height(+A.toFixed(3), +Y.toFixed(3), +g.toFixed(3)));
      map.setPaintProperty('ext', 'fill-extrusion-color', color(+A.toFixed(3), +Y.toFixed(3))); }
    if (auto) map.setBearing(map.getBearing() + dt * 2.2);
    requestAnimationFrame(tick);
  }
}
