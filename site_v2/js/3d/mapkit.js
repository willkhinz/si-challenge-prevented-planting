/* Shared MapLibre GL setup for the 3D maps (the same open-source map library and imagery source as the NASA Space Apps
   project): a real satellite basemap, a dark sky at the horizon when the camera tilts, and helpers to place the site's
   data on it. MapLibre 6.18 is vendored in js/vendor/maplibre (BSD-3-Clause, see LICENSE.txt there); its worker has to
   come from the same origin, which is why it isn't loaded from a CDN. */
import * as ML from 'maplibre-gl';
export { ML };

const VENDOR = new URL('../vendor/maplibre/', import.meta.url).href;
ML.setWorkerUrl(VENDOR + 'maplibre-gl-worker.mjs');

export function loadCss() {
  if (document.querySelector('link[data-maplibre]')) return;
  const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = VENDOR + 'maplibre-gl.css'; l.dataset.maplibre = '';
  document.head.append(l);
}

/* Satellite tiles come through this small loader (MapLibre's public addProtocol hook): a download that drops, or a server
   that answers with an error, is tried again twice (after 0.8 s and 2 s) before MapLibre hears about it, so a flaky
   connection leaves no black squares. A tile the server doesn't have (404) or one MapLibre cancels is not retried. */
const wait = (ms, signal) => new Promise(res => { const t = setTimeout(res, ms); signal.addEventListener('abort', () => { clearTimeout(t); res(); }, { once: true }); });
ML.addProtocol('esri', async (params, abort) => {
  const url = params.url.replace(/^esri:\/\//, 'https://');
  for (let n = 0; ; n++) {
    let r = null;
    try { r = await fetch(url, { signal: abort.signal }); }
    catch (e) { if (abort.signal.aborted || n >= 2) throw e; }                   // the connection dropped: try again
    if (r) {
      if (r.ok) return { data: await r.arrayBuffer() };
      if (r.status < 500 || n >= 2) throw new Error(`satellite tile ${r.status}: ${url}`);
    }
    await wait(n ? 2000 : 800, abort.signal);
  }
});

/* Esri World Imagery: real farm fields under the data. `dim` darkens it so coloured data stays readable on top. */
export function baseStyle({ dim = 1, sat = -.15 } = {}) {
  return {
    version: 8,
    sources: {
      img: { type: 'raster', tiles: ['esri://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], tileSize: 256, maxzoom: 18,
        attribution: 'Imagery © Esri, Maxar, Earthstar Geographics' },
    },
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#000' } },
      { id: 'img', type: 'raster', source: 'img', paint: { 'raster-brightness-max': dim, 'raster-saturation': sat, 'raster-fade-duration': 250 } },
    ],
    sky: { 'sky-color': '#000000', 'horizon-color': '#0b2340', 'fog-color': '#05080d', 'sky-horizon-blend': .55, 'horizon-fog-blend': .6, 'fog-ground-blend': .35, 'atmosphere-blend': 1 },
  };
}

/* Both maps look out towards the horizon at 45-60 degrees of tilt, where MapLibre still loads every distant tile at full
   detail (it switches to coarser tiles for distant ground only above 60 degrees): about 260 satellite tiles for the
   opening view, most of them for a thin strip near the horizon. In the wide views (below zoom 8: the opening, the
   county map) let it use coarser tiles there from 20 degrees on: about a third as many downloads, and the picture looks
   the same. The close-ups keep MapLibre's own choice (coarser there showed as soft distant fields). This reaches into
   MapLibre's tile chooser (the vendored 6.18), so it is guarded: if that part ever changes, nothing happens. */
let lodSet = false;
function farTilesCoarser(m) {
  if (lodSet) return; lodSet = true;
  try {
    const pr = m._camera.transform.getCoveringTilesDetailsProvider(), P = Object.getPrototypeOf(pr), own = P.allowVariableZoom;
    if (typeof own === 'function') P.allowVariableZoom = function (tr, o) { return own.call(this, tr, o) || (tr.pitch > 20 && tr.zoom < 8); };
  } catch (e) { /* a different MapLibre: keep its own behaviour */ }
}

/* resolve once the style is in (not 'load', which waits for every tile): tiles keep filling in afterwards */
export function makeMap(opts) {
  loadCss();
  const m = new ML.Map({ attributionControl: { compact: true }, maxPitch: 85, fadeDuration: 0, ...opts });
  farTilesCoarser(m);
  /* a satellite tile that still failed after the loader's retries is only a warning (the map keeps working without it);
     every other map error is logged as an error, as MapLibre would without this listener */
  let warned = false;
  m.on('error', e => { if (e.sourceId === 'img' && e.tile) { if (!warned) { warned = true; console.warn('Satellite imagery is not loading (offline or blocked); the map works without it.'); } } else console.error(e.error || e); });
  return Promise.race([
    new Promise(res => m.once('style.load', () => res(m))),
    new Promise((_, rej) => setTimeout(() => rej(new Error('MapLibre style.load timeout')), 8000)),
  ]);
}

/* the opening flight and the county prisms both need the county and state outlines: download each file once and give
   every caller its own parsed copy (they add properties to the features). A failed download is not kept, so it can be retried. */
const texts = new Map();
export function fetchJSON(u) {
  if (!texts.has(u)) texts.set(u, fetch(u, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(u + ' ' + r.status); return r.text(); })
    .catch(e => { texts.delete(u); throw e; }));
  return texts.get(u).then(JSON.parse);
}

/* probability scale for the 3D fields (0 to 0.6), as a MapLibre expression on a property: blue, from dim to bright, so on
   the darkened satellite map the likeliest never-planted fields stand out (the light 2D maps go light to dark instead) */
export const probExpr = (prop, max = .6) => ['interpolate', ['linear'], ['get', prop], 0, '#1d3b5c', max * .25, '#1d64b8', max * .5, '#0a84ff', max * .75, '#5ac8fa', max, '#c4efff'];

/* bilinear position inside a quad given as [TL, TR, BR, BL] lon/lat corners; u, v in 0..1 from the top left */
export function quadLngLat(C, u, v) {
  const top = [C[0][0] + (C[1][0] - C[0][0]) * u, C[0][1] + (C[1][1] - C[0][1]) * u];
  const bot = [C[3][0] + (C[2][0] - C[3][0]) * u, C[3][1] + (C[2][1] - C[3][1]) * u];
  return [top[0] + (bot[0] - top[0]) * v, top[1] + (bot[1] - top[1]) * v];
}

/* A Three.js scene drawn inside the map (MapLibre custom layer). Scene units are metres: x east, y up, z south, around
   `origin` [lng, lat]. Returns the layer plus its scene and a `ready` promise for the renderer. */
export function threeLayer(THREE, id, origin, setup) {
  const mc = ML.MercatorCoordinate.fromLngLat(origin, 0), s = mc.meterInMercatorCoordinateUnits();
  const local = new THREE.Matrix4().makeTranslation(mc.x, mc.y, mc.z).scale(new THREE.Vector3(s, -s, s)).multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2));
  const scene = new THREE.Scene(), camera = new THREE.Camera();
  let renderer = null, map = null, pending = null;
  const layer = {
    id, type: 'custom', renderingMode: '3d', scene, visible: true,
    // hide an object until its shaders have compiled in the background (KHR_parallel_shader_compile), so it never stalls a frame
    warm(obj) { obj.visible = false; pending = obj; map && map.triggerRepaint(); },
    onAdd(m, gl) { map = m; renderer = new THREE.WebGLRenderer({ canvas: m.getCanvas(), context: gl, antialias: true }); renderer.autoClear = false; setup && setup(scene, renderer); renderer.resetState(); },
    render(gl, args) {
      if (!renderer || !layer.visible) return;
      camera.projectionMatrix = new THREE.Matrix4().fromArray(args.defaultProjectionData.mainMatrix).multiply(local);
      renderer.resetState();
      if (pending) {
        const o = pending; pending = null; o.visible = true;
        o.traverse(c => { const m = c.material; if (m) ['map', 'normalMap'].forEach(k => m[k] && renderer.initTexture(m[k])); });
        const ready = renderer.compileAsync(scene, camera); o.visible = false;
        ready.then(() => { o.visible = true; map.triggerRepaint(); }, () => { o.visible = true; });
        renderer.resetState();
      }
      renderer.render(scene, camera);
    },
    onRemove() { renderer && renderer.dispose(); },
  };
  return layer;
}
