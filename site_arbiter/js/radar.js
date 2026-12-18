/* Story, "Why radar" (Dec 17, second version): the scene is now photographed, not drawn live. Will asked for it to look
   as close to real life as possible, so it was built and rendered in Blender (Cycles): a slice of North Dakota farmland,
   30 by 12 m and 3 m deep, cut out like a museum section, with rain-wet corn either side of a field too wet to plant, a
   storm cloud raining on it, and what comes down from the three satellites, which stay out of the picture. 73 frames
   (scripts/70_radar_scene.py, 71_radar_frames.py, 72_radar_web.py) follow the cards: the scroll picks the frame, so the
   camera glides from the opening view up to the cloud top (Sentinel-2's light stops there), down to the leaf tops
   (Sentinel-1's short waves bounce off them) and along a row of corn to the soil (NISAR's long waves reach it). The labels
   are page text laid over the picture at points projected from the scene, frame by frame. Frames load key views first,
   then fill in; reduced motion shows only the four key views. Needs no WebGL. While the reader rests on one of the four
   views, a 4 s video loop of it plays over the still (scripts/73_radar_loops.py, 74_radar_loops_web.py): the corn leans
   in the gusts, the rain keeps falling, the cloud churns and the waves travel down their beams. Its first frame is the
   still, so it fades in without a jump; scrolling on fades it out again. None under reduced motion or Save-Data. Phones
   get a crop of each frame (the subject sits right of the cards on wide screens, in the middle of the crop). The drawing
   (story.js) shows until the first frame is in, and stays for browsers which can't load the frames. */
const sec = document.getElementById('why-radar');
const VER = new URL(import.meta.url).searchParams.get('v');
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const easeO = x => 1 - Math.pow(1 - cl(x), 3);
const url = p => new URL('../assets/radar/' + p + (VER ? '?v=' + VER : ''), import.meta.url).href;

if (sec) {
  const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); init().catch(e => { console.warn('Radar frames off:', e); sec.classList.remove('on3d'); }); } }, { rootMargin: '150% 0px' });
  io.observe(sec);
}

async function init() {
  const meta = await (await fetch(url('frames.json'))).json();
  const N = meta.n, PER = meta.per, FW = meta.w, FH = meta.h, C0 = meta.crop[0];
  const stage = sec.querySelector('.scn-stage'), art = sec.querySelector('.scn-art');
  const box = document.createElement('div'); box.className = 'st3d rdq'; box.setAttribute('aria-hidden', 'true');
  const cv = document.createElement('canvas'), g = cv.getContext('2d', { alpha: false });
  const lay = document.createElement('div'); lay.className = 'rd-labs';
  const credit = document.createElement('p'); credit.className = 'st-credit'; credit.textContent = 'Rendered in Blender, not to scale · soil and sky textures: Poly Haven (CC0)';
  box.append(cv, lay, credit); stage.prepend(box);

  /* the labels: beside their point (l: to the right, r: to the left, c: centred), each shown on its own step */
  const labs = [];
  const lab = (key, html, cls, show) => { const e = document.createElement('div'); e.className = 'rd-l ' + cls; e.innerHTML = html; lay.appendChild(e); labs.push({ key, e, show, op: 0, w: 0, h: 0 }); };
  lab('s2', '<b>Sentinel-2</b><span>camera</span>', 'l', i => i >= 1 ? (i === 1 ? 1 : .45) : 0);
  lab('blocked', 'Blocked by clouds', 'l note', i => i === 1 ? 1 : 0);
  lab('s1', '<b>Sentinel-1</b><span>short-wave radar · 5.6 cm</span>', 'r', i => i >= 2 ? (i === 2 ? 1 : .45) : 0);
  lab('bounce', 'Bounces off the leaf tops', 'l note', i => i === 2 ? 1 : 0);
  lab('nisar', '<b>NISAR</b><span>long-wave radar · 24 cm</span><span class="b">every 12 days</span>', 'l', i => i >= 3 ? 1 : 0);
  lab('reach', 'Reaches the stems and soil', 'r note', i => i === 3 ? 1 : 0);
  [['planted_l', 'Planted'], ['wet', 'Too wet to plant'], ['planted_r', 'Planted']].forEach(([k, s]) => lab(k, s, 'c gnd', i => i === 0 ? 1 : .7));
  const size = () => labs.forEach(L => { L.w = L.e.offsetWidth; L.h = L.e.offsetHeight; });

  /* frames: the four key views first, then halves, quarters, ... so a fast scroll always has a near one to show */
  const phone = () => innerWidth < 834;
  let set = phone() ? 'm' : 'd';
  const imgs = new Array(N).fill(null);
  let want = 0, have = -1, cur = 0, raf = 0, last = 0, shown = -1, dirty = true, vis = false;
  const order = [];
  for (let step = PER; step >= 1; step = Math.floor(step / 2)) for (let j = 0; j < N; j += step) if (!order.includes(j)) order.push(j);
  const need = RM ? order.filter(j => j % PER === 0) : order;
  let gen = 0;
  const load = () => {
    const my = ++gen, queue = need.slice();
    const next = () => {
      if (my !== gen || !queue.length) return;
      const j = queue.shift();
      if (imgs[j] && imgs[j].set === set) return next();
      const im = new Image(); im.decoding = 'async';
      im.src = url(`${set}/f${String(j).padStart(3, '0')}.webp`);
      im.decode().then(() => { if (my === gen) { imgs[j] = { im, set }; dirty = true; kick(); } }, () => {}).finally(next);
    };
    for (let k = 0; k < 4; k++) next();
  };

  /* where the picture goes: wide screens fill the stage (cover); phones fit the crop across the stage's width, centred
     in the drawing's place above the cards */
  let W = 0, H = 0, dpr = 1, fit = { s: 1, dx: 0, dy: 0, sx: 0 };
  const layout = () => {
    const r = stage.getBoundingClientRect();
    W = Math.round(r.width); H = Math.round(r.height); dpr = Math.min(2, devicePixelRatio || 1);
    cv.width = Math.max(1, Math.round(W * dpr)); cv.height = Math.max(1, Math.round(H * dpr));
    cv.style.width = W + 'px'; cv.style.height = H + 'px';
    if (!phone()) {
      const s = Math.max(W / FW, H / FH);
      fit = { s, dx: (W - FW * s) / 2, dy: (H - FH * s) / 2, sx: 0 };
    } else {
      const a = art.getBoundingClientRect(), cw = FW * (1 - C0), s = W / cw;
      const top = a.top - r.top, ah = a.height;
      fit = { s, dx: 0, dy: top + Math.max(0, (ah - FH * s) / 2), sx: C0 * FW };
    }
    const want = phone() ? 'm' : 'd';
    if (want !== set) { set = want; load(); }
    vids.forEach((o, h) => { if (!o) return; if (o.set !== set) vdrop(h); else vplace(o); });
    size(); dirty = true; kick();
  };

  /* the loops: one video per view, made when the reader reaches the step before it (once its still is in); started a
     quarter second after the reader comes to rest on the view, shown from its first frame on screen, paused after its
     fade-out. Each is downloaded whole and played from memory: the site's host ignores partial (range) requests, which
     Safari needs to play a video straight from a server. */
  const LO = meta.loops && !RM && !(navigator.connection && navigator.connection.saveData) ? meta.loops : null;
  const vids = [];
  let act = -1, wait = 0;
  const vplace = o => {
    const x0 = o.set === 'm' ? LO.crop : 0, s = fit.s;     // the share of the frame's width where the video starts
    Object.assign(o.v.style, { left: (fit.dx + (x0 * FW - fit.sx) * s) + 'px', top: fit.dy + 'px', width: FW * (1 - x0) * s + 'px', height: FH * s + 'px' });
  };
  const vget = h => {
    if (!LO || h < 0 || h >= LO.n) return null;
    if (vids[h]) return vids[h];
    const v = document.createElement('video');
    v.className = 'rd-v'; v.muted = v.defaultMuted = true; v.loop = true; v.playsInline = true; v.preload = 'auto';
    v.setAttribute('muted', ''); v.setAttribute('playsinline', ''); v.disablePictureInPicture = true;
    const o = vids[h] = { v, set, bad: false, src: '' };
    v.addEventListener('error', () => { o.bad = true; if (act === h) vstop(); });
    fetch(url(`${set}/loop${h}.mp4`)).then(r => { if (!r.ok) throw new Error(r.status); return r.blob(); }).then(b => {
      if (vids[h] !== o) return;
      o.src = URL.createObjectURL(new Blob([b], { type: 'video/mp4' }));
      v.src = o.src;
      if (act === h) vplay(h);                 // the reader is already resting on it
    }).catch(() => { o.bad = true; });
    lay.before(v); vplace(o);
    return o;
  };
  const vdrop = h => {
    const o = vids[h];
    if (act === h) vstop();
    o.v.removeAttribute('src'); o.v.load(); o.v.remove();
    if (o.src) URL.revokeObjectURL(o.src);
    vids[h] = null;
  };
  const vstart = h => {
    const o = vget(h);
    if (!o || o.bad) return;
    act = h;
    if (o.src) vplay(h);
  };
  const vplay = h => {
    const o = vids[h], v = o.v, show = () => { if (act === h) v.classList.add('on'); };
    const first = () => { if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(show); else show(); };
    try { v.currentTime = 0; } catch (e) { /* not loaded yet: it starts at 0 anyway */ }
    if (!v.paused) return first();             // back before its fade-out ended: it is still playing
    v.addEventListener('playing', first, { once: true });
    const p = v.play();
    if (p && p.catch) p.catch(() => {});      // not allowed (e.g. Low Power Mode) or cut short: the still stays
  };
  function vstop() {
    clearTimeout(wait); wait = 0;
    if (act < 0) return;
    const h = act, o = vids[h]; act = -1;
    if (!o) return;
    o.v.classList.remove('on');
    setTimeout(() => { if (act !== h) o.v.pause(); }, 650);
  }
  const hold = () => {                        // the view the reader rests on, with its still on screen; else -1
    const h = Math.round(want);
    return vis && Math.abs(want - h) < 1e-4 && Math.abs(have - want) < .5 / PER && shown === h * PER ? h : -1;
  };
  const vcheck = () => {
    if (!LO) return;
    if (vis) for (const k of [cur, cur + 1]) if (k < LO.n && imgs[k * PER] && imgs[k * PER].set === set) vget(k);
    const h = hold();
    if (act >= 0 && act !== h) vstop();
    if (h < 0) { clearTimeout(wait); wait = 0; return; }
    if (act !== h && !wait) wait = setTimeout(() => { wait = 0; const k = hold(); if (k >= 0 && act !== k) vstart(k); }, 250);
  };

  /* the story's position: a step holds for its first 42%, then glides to the next view */
  const update = (t, i, lp) => { want = i + (RM ? 0 : easeO((lp - .42) / .58) * (i < 3 ? 1 : 0)); cur = i; kick(); };
  sec.dispatchEvent(new CustomEvent('pp:3d', { detail: update }));

  const nearest = j => { for (let d = 0; d < N; d++) { if (imgs[j - d]) return j - d; if (imgs[j + d]) return j + d; } return -1; };
  const draw = j => {
    const f = imgs[j], sc = f.set === 'm' ? FW * (1 - C0) / f.im.naturalWidth : FW / f.im.naturalWidth;   // image px -> frame px
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
    const fx = f.set === 'm' ? fit.sx : 0;                 // the frame x where this image starts
    const dx = fit.dx + (fx - fit.sx) * fit.s, iw = f.im.naturalWidth * sc * fit.s, ih = f.im.naturalHeight * sc * fit.s;
    g.imageSmoothingQuality = 'high';
    g.drawImage(f.im, dx, fit.dy, iw, ih);
  };
  const place = (j, dt) => {
    const A = meta.frames[j], f = RM ? 1 : 1 - Math.exp(-dt * 9);   // the fade takes the same time at any frame rate
    labs.forEach(L => {
      const target = L.show(cur); L.op += (target - L.op) * f;
      const p = A[L.key];
      let ok = p && L.op > .01;
      let x = 0, y = 0;
      if (ok) {
        x = fit.dx + (p[0] * FW - fit.sx) * fit.s; y = fit.dy + p[1] * FH * fit.s;
        ok = x > 8 && x < W - 8 && y > 8 && y < H - 8 && (!phone() || (y > fit.dy && y < fit.dy + FH * fit.s));
      }
      L.e.style.opacity = ok ? L.op.toFixed(3) : 0;
      if (!ok) return;
      const k = L.e.classList;
      let left = k.contains('l') ? x + 14 : k.contains('r') ? x - 14 - L.w : x - L.w / 2;
      left = Math.min(Math.max(left, 10), W - L.w - 10);
      L.e.style.transform = `translate(${left.toFixed(1)}px,${(y - L.h / 2).toFixed(1)}px)`;
    });
  };
  const tick = t => {
    raf = 0;
    const dt = Math.min(.1, (t - (last || t)) / 1000); last = t;
    have = have < 0 || RM ? want : have + (want - have) * (1 - Math.exp(-dt * 7));
    const c = cl(have, 0, (N - 1) / PER), j = Math.round(c * PER), k = nearest(j);
    if (k >= 0 && (k !== shown || dirty)) { draw(k); shown = k; dirty = false; if (!sec.classList.contains('on3d')) sec.classList.add('on3d'); }
    if (shown >= 0) place(shown, dt || 1 / 60);
    const moving = Math.abs(want - have) > .0008 || labs.some(L => Math.abs(L.show(cur) - L.op) > .01);
    vcheck();
    if (vis && (moving || k !== j)) kick();
  };
  function kick() { if (!raf && vis) raf = requestAnimationFrame(tick); }

  new IntersectionObserver(es => { vis = es[0].isIntersecting; if (vis) { last = 0; kick(); } else vcheck(); }, { rootMargin: '10% 0px' }).observe(sec);
  new ResizeObserver(layout).observe(stage);
  document.fonts && document.fonts.ready.then(() => { size(); dirty = true; kick(); });
  layout(); load();
  window.PPradar = { get have() { return have; }, get shown() { return shown; }, get loaded() { return imgs.filter(Boolean).length; }, get vis() { return vis; }, get raf() { return raf; }, get loop() { return act; }, get vids() { return vids; }, N };
}
