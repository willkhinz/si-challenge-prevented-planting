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

/* Esri World Imagery: real farm fields under the data. `dim` darkens it so coloured data stays readable on top. */
export function baseStyle({ dim = 1, sat = -.15 } = {}) {
  return {
    version: 8,
    sources: {
      img: { type: 'raster', tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], tileSize: 256, maxzoom: 18,
        attribution: 'Imagery © Esri, Maxar, Earthstar Geographics' },
    },
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#000' } },
      { id: 'img', type: 'raster', source: 'img', paint: { 'raster-brightness-max': dim, 'raster-saturation': sat, 'raster-fade-duration': 250 } },
    ],
    sky: { 'sky-color': '#000000', 'horizon-color': '#0b2340', 'fog-color': '#05080d', 'sky-horizon-blend': .55, 'horizon-fog-blend': .6, 'fog-ground-blend': .35, 'atmosphere-blend': 1 },
  };
}

/* resolve once the style is in (not 'load', which waits for every tile): tiles keep filling in afterwards */
export function makeMap(opts) {
  loadCss();
  const m = new ML.Map({ attributionControl: { compact: true }, maxPitch: 85, fadeDuration: 0, ...opts });
  return Promise.race([
    new Promise(res => m.once('style.load', () => res(m))),
    new Promise((_, rej) => setTimeout(() => rej(new Error('MapLibre style.load timeout')), 8000)),
  ]);
}

export const fetchJSON = u => fetch(u, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); });

/* probability ramp of the 2D maps (RdYlGn reversed, 0 to 0.6), as a MapLibre expression on a property */
export const rygExpr = (prop, max = .6) => ['interpolate', ['linear'], ['get', prop], 0, '#1a9850', max * .25, '#91cf60', max * .5, '#fee08b', max * .75, '#fc8d59', max, '#d73027'];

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
  let renderer = null, map = null;
  const layer = {
    id, type: 'custom', renderingMode: '3d', scene, visible: true,
    onAdd(m, gl) { map = m; renderer = new THREE.WebGLRenderer({ canvas: m.getCanvas(), context: gl, antialias: true }); renderer.autoClear = false; setup && setup(scene); },
    render(gl, args) {
      if (!renderer || !layer.visible) return;
      camera.projectionMatrix = new THREE.Matrix4().fromArray(args.defaultProjectionData.mainMatrix).multiply(local);
      renderer.resetState(); renderer.render(scene, camera);
    },
    onRemove() { renderer && renderer.dispose(); },
  };
  return layer;
}
