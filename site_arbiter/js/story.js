/* Unsown, storytelling version (site_v2; Will, Dec 16: "make it even more into the storytelling/scrolldown thing where you walk
   the user through the site, the model, the research ... keep the content the same, but just make it even more impressive and
   interactive"). Runs after site.js on every page and only adds:
     - the route (.jr): every chapter as a stop on one line, this one highlighted, the ones before it filled in; each stop a link
     - chapter openers (.cho): the chapter's number, name and question held on screen, settling back as you scroll on
     - pinned scenes (.scn): a picture holds still while the steps scroll past it on cards, and each step changes the picture
         nums   story: 19.6 million acres as squares, then 2026 and North Dakota, then the calendar to FSA's Aug 12 count
         radar  story: clouds over a field; the camera is blocked, short waves bounce off the leaves, NISAR's reach the soil
         sig    story: the season of the fields behind their neighbors, drawn as you scroll (data: assets/v2/signatures.js)
         early  results: the season's clock runs forward over the existing chart; the correlation reached by each date
     - tabs which follow the scroll (.pt): the 2019 flood-year regions, one after another, still clickable
     - Dive deeper cards which rise in and settle back as you pass them
   Every number shown comes from the page's own data (assets/data.js, assets/v2/signatures.js) or its text. Nothing here
   changes a number on the page. Without motion (html.mo) the scenes still follow the steps, with every change instant; without
   JavaScript, the steps read as a plain list (story.css). */
(() => {
  const D = document, H = D.documentElement, NS = 'http://www.w3.org/2000/svg';
  const mo = H.classList.contains('mo');
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), $$ = (s, r = D) => [...r.querySelectorAll(s)];
  const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const navH = () => parseFloat(getComputedStyle(H).getPropertyValue('--navh')) || 0;
  const mk = (t, a = {}, p) => { const e = D.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const tx = (p, x, y, s, a = {}) => { const e = mk('text', { x, y, ...a }, p); e.textContent = s; return e; };
  const MS = Date.UTC(2026, 2, 1), ME = Date.UTC(2026, 10, 1), frac = d => (Date.parse(d) - MS) / (ME - MS);
  const fmt = d => new Date(Date.parse(d)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).replace(' ', ' ');
  const shown = window.PPshown || Promise.resolve();

  /* ---------- one scroll loop for everything scroll-linked here (reads first, then writes) ---------- */
  const subs = []; let raf = 0;
  const tick = () => { raf = 0; const vh = innerHeight, act = subs.filter(s => s.on).map(s => [s, s.el.getBoundingClientRect()]); act.forEach(([s, r]) => s.f(r, vh)); };
  const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };
  const vis = 'IntersectionObserver' in window ? new IntersectionObserver(es => { es.forEach(e => { const s = subs.find(x => x.el === e.target); if (s) s.on = e.isIntersecting; }); kick(); }, { rootMargin: '60% 0px' }) : null;
  const add = (el, f) => { const s = { el, f, on: !vis }; subs.push(s); vis && vis.observe(el); kick(); };
  addEventListener('scroll', kick, { passive: true }); addEventListener('resize', kick);

  /* ---------- the route ---------- */
  const CH = [['story', 'The story'], ['model', 'Inside the model'], ['results', 'Results'], ['counties', 'Every county'], ['simulate', 'Simulation'], ['beyond', 'Beyond 2026'], ['built', 'How it’s built'], ['specs', 'Tech Specs']];
  const N = CH.length;
  $$('.jr').forEach(nav => {
    const ci = CH.findIndex(c => c[0] === nav.dataset.cur);
    nav.style.setProperty('--jn', N);
    nav.innerHTML = '<ol>' + CH.map((c, i) => `<li class="${ci < 0 ? 'next' : i < ci ? 'done' : i === ci ? 'cur' : 'next'}" style="--k:${i}"><a href="${c[0]}.html"${i === ci ? ' aria-current="step"' : ''}><span class="d" aria-hidden="true"></span><span class="n">${i < N - 1 ? '<span class="nw">Chapter </span>' + (i + 1) : '<span class="nw">Reference</span><span class="ns">Ref</span>'}</span><span class="t">${c[1]}</span></a></li>`).join('') + '</ol>';
    nav._ci = ci;
    if (ci >= 0) nav.style.setProperty('--jf', ci > 0 ? ci / (N - 1) : 0);
  });

  /* ---------- chapter openers ---------- */
  $$('.cho').forEach(c => {
    const t = c.querySelector('.cho-t'), jr = c.querySelector('.jr');
    if (t && mo) { let i = 0; t.innerHTML = t.textContent.trim().split(/ +/).map(w => `<span class="w"><span class="wi" style="--i:${i++}">${w}</span></span>`).join(' '); t.setAttribute('aria-label', t.textContent); }
    if (!mo) return;
    const ci = jr ? jr._ci : -1, full = ci > 0 ? ci / (N - 1) : 0, prev = ci > 0 ? (ci - 1) / (N - 1) : 0;
    if (jr) jr.style.setProperty('--jf', prev);
    add(c, (r, vh) => {
      const nh = navH(), p = cl((nh - r.top) / Math.max(1, r.height - (vh - nh)));
      c.style.setProperty('--cp', p.toFixed(4));
      if (jr) jr.style.setProperty('--jf', (prev + (full - prev) * ease(cl((p - .04) / .34))).toFixed(4));
    });
  });
  Promise.race([D.fonts ? D.fonts.ready : 0, new Promise(r => setTimeout(r, 700))]).then(() => shown).then(() => requestAnimationFrame(() => $$('.cho').forEach(c => { c.classList.add('in'); setTimeout(() => c.classList.add('done'), 2400); })));

  /* ---------- the route on the overview and the Dive deeper page: its stops light up one after another ---------- */
  if (mo && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); e.target.classList.add('lit'); } }), { rootMargin: '0px 0px -15% 0px' });
    $$('.route').forEach(r => { r.classList.add('dim'); shown.then(() => io.observe(r)); });
  }

  /* ---------- reading progress: a thin line under the top bar of each chapter page fills as you read on ---------- */
  const lnav = D.querySelector('.lnav');
  if (lnav && D.querySelector('.cho')) {
    const rp = D.createElement('i'); rp.className = 'rp'; rp.setAttribute('aria-hidden', 'true'); lnav.appendChild(rp);
    let q = 0; const upd = () => { q = 0; const m = H.scrollHeight - innerHeight; rp.style.setProperty('--rp', m > 0 ? cl(scrollY / m).toFixed(4) : 0); };
    addEventListener('scroll', () => { if (!q) q = requestAnimationFrame(upd); }, { passive: true }); addEventListener('resize', upd); upd();
  }

  /* ---------- pinned scenes ---------- */
  const SC = {};
  /* scene: the numbers (story). One square = 100,000 acres: 2019's 19.6 million fill in, then 2026's 3.48 million stay with
     North Dakota's 618,767 in blue, then the season's calendar up to FSA's first count on Aug 12 */
  SC.nums = (sec, art) => {
    const svg = mk('svg', { viewBox: '0 0 560 580', class: 'nums', 'aria-hidden': 'true' }, art);
    mk('rect', { x: 0, y: 0, width: 560, height: 580, rx: 28, class: 'art-bg' }, svg);
    const title = tx(svg, 51, 44, '', { class: 'ttl cap' });
    const g = mk('g', { class: 'grid' }, svg), C = 28, G = 5, X0 = 51, Y0 = 66, sq = [];
    for (let k = 0; k < 196; k++) sq.push(mk('rect', { x: X0 + (k % 14) * (C + G), y: Y0 + Math.floor(k / 14) * (C + G), width: C, height: C, rx: 6, class: 'sq', fill: '#2c2c2e' }, g));
    const part = (k, f, col) => mk('rect', { x: X0 + (k % 14) * (C + G), y: Y0 + Math.floor(k / 14) * (C + G), width: C * f, height: C, rx: 4, fill: col, opacity: 0, class: 'sq' }, g);
    const pND = part(6, .19, '#2997ff'), pUS = part(34, .8, '#bf5af2');
    tx(g, 51, 556, 'Each square: 100,000 acres', { class: 'lbl' });
    // the calendar
    const cal = mk('g', { class: 'cal' }, svg), x = d => 40 + frac(d) * 480, axY = 360;
    mk('line', { x1: 40, x2: 520, y1: axY, y2: axY, stroke: '#d2d2d7', 'stroke-width': 2 }, cal);
    ['Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct'].forEach((m, i) => { const xm = x(`2026-${String(i + 3).padStart(2, '0')}-01`); mk('line', { x1: xm, x2: xm, y1: axY, y2: axY + 6, stroke: '#86868b' }, cal); tx(cal, xm + 3, axY + 24, m, { class: 'lbl' }); });
    const passes = (window.PP_DATA && PP_DATA.passes) || [];
    passes.forEach(d => mk('line', { x1: x(d), x2: x(d), y1: axY - 26, y2: axY - 4, stroke: '#2997ff', 'stroke-width': 2.4, 'stroke-linecap': 'round' }, cal));
    if (passes.length) tx(cal, x(passes[0]), axY - 40, `NISAR passed over ${passes.length} times, every 12 days`, { class: 'lbl', fill: '#2997ff' });
    const fx = x('2026-08-12');
    mk('line', { x1: fx, x2: fx, y1: 170, y2: axY, stroke: '#f5f5f7', 'stroke-width': 2 }, cal); mk('circle', { cx: fx, cy: 170, r: 6, fill: '#f5f5f7' }, cal);
    tx(cal, fx - 12, 172, 'Aug 12', { 'text-anchor': 'end', 'font-size': 34, 'font-weight': 700, fill: '#f5f5f7' });
    tx(cal, fx - 12, 196, "FSA's first 2026 county numbers", { 'text-anchor': 'end', class: 'lbl' });
    const T = ['2019: 19.6 million acres unplanted', '2026: 3.48 million acres · North Dakota in blue', ''];
    let lastS = -1, lastN = -1;
    return (t, i, lp) => {
      if (i !== lastS) { svg.dataset.s = i; title.textContent = T[i] || ''; lastS = i; lastN = -1; }
      if (i === 0) {
        const n = Math.round(196 * ease(cl(lp * 1.3 + .05)));
        if (n !== lastN) { sq.forEach((s, k) => s.setAttribute('fill', k < n ? '#bf5af2' : '#2c2c2e')); pND.setAttribute('opacity', 0); pUS.setAttribute('opacity', 0); lastN = n; }
      } else if (lastN !== -2) {
        sq.forEach((s, k) => s.setAttribute('fill', k < 6 ? '#2997ff' : k < 34 ? '#bf5af2' : '#232325'));
        pND.setAttribute('opacity', 1); pUS.setAttribute('opacity', 1); lastN = -2;
      }
    };
  };

  /* scene: wet springs are cloudy springs (story). A side view: three satellites, a band of rain clouds, planted rows either side
     of a soaked, unplanted field. Step 1 the camera is blocked; step 2 short waves bounce off the leaf tops; step 3 NISAR's long
     waves reach the stems and soil. (An illustration of the page's text, not to scale.) */
  SC.radar = (sec, art) => {
    const svg = mk('svg', { viewBox: '0 0 600 560', class: 'rad', 'aria-hidden': 'true' }, art);
    const defs = mk('defs', {}, svg), sky = mk('linearGradient', { id: 'v2sky', x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    mk('stop', { offset: 0, 'stop-color': '#0b1626' }, sky); mk('stop', { offset: .62, 'stop-color': '#0f0f10' }, sky);
    const cp = mk('clipPath', { id: 'v2clip' }, defs); mk('rect', { x: 0, y: 0, width: 600, height: 560, rx: 28 }, cp);
    const root = mk('g', { 'clip-path': 'url(#v2clip)' }, svg);
    mk('rect', { x: 0, y: 0, width: 600, height: 560, fill: 'url(#v2sky)' }, root);
    // ground: planted rows either side, a soaked field in the middle
    mk('rect', { x: 0, y: 450, width: 600, height: 110, fill: '#b8a487' }, root);
    mk('rect', { x: 222, y: 450, width: 156, height: 110, fill: '#8f7a5d' }, root);
    [[262, 476, 28, 5], [328, 496, 36, 6], [290, 520, 22, 4]].forEach(([cx, cy, rx, ry]) => mk('ellipse', { cx, cy, rx, ry, fill: '#8ebdf0', opacity: .8 }, root));
    const crop = mk('g', {}, root);
    for (const [a, b] of [[16, 214], [388, 592]]) for (let x = a; x <= b; x += 14) {
      const h = 58 + ((x * 7) % 9);
      mk('line', { x1: x, y1: 450, x2: x + 1, y2: 450 - h, stroke: '#3c8d48', 'stroke-width': 2.4, 'stroke-linecap': 'round' }, crop);
      mk('path', { d: `M${x},${434} q-10,-3 -14,-12 M${x},${422} q10,-3 14,-12 M${x + 1},${410 - (h - 58)} q-8,-3 -11,-10`, fill: 'none', stroke: '#4fae5c', 'stroke-width': 2.2, 'stroke-linecap': 'round' }, crop);
    }
    const lab = (x, s) => tx(root, x, 540, s, { 'text-anchor': 'middle', 'font-size': 12, 'font-weight': 600, fill: '#fff' });
    lab(115, 'Planted'); lab(300, 'Too wet to plant'); lab(490, 'Planted');
    // rain and clouds (they drift; the band repeats every 150 units, so a 300-unit drift loops without a seam)
    const rain = mk('g', { class: 'rain cl' }, root);
    for (let x = 12; x < 600; x += 22) mk('line', { x1: x, y1: 238, x2: x - 6, y2: 340, stroke: '#a9c9ec', 'stroke-width': 1.6, 'stroke-linecap': 'round', opacity: .75 }, rain);
    const clouds = mk('g', { class: 'cl' }, root), drift = mk('g', { class: 'drift' }, clouds);
    for (let cx = -240; cx <= 900; cx += 150) { const cy = 208 + ((cx / 150) % 2 ? 8 : -4), c = mk('g', { fill: (cx / 150) % 2 ? '#e2e6eb' : '#d8dde3' }, drift);
      [[-44, 6, 26], [-12, -12, 34], [26, -2, 30], [56, 8, 22]].forEach(([dx, dy, r]) => mk('circle', { cx: cx + dx, cy: cy + dy, r }, c));
      mk('rect', { x: cx - 70, y: cy + 4, width: 148, height: 28, rx: 14 }, c); }
    // satellites
    const SX = [110, 300, 490], NAME = ['Sentinel-2', 'Sentinel-1', 'NISAR'], SUB = ['camera', 'short-wave radar · 5.6 cm', 'long-wave radar · 24 cm'];
    SX.forEach((x, k) => {
      const s = mk('g', { class: `sat s${k}`, transform: `translate(${x},62)` }, root);
      mk('rect', { x: -38, y: -6, width: 24, height: 12, rx: 2, fill: '#3e5c86' }, s); mk('rect', { x: 14, y: -6, width: 24, height: 12, rx: 2, fill: '#3e5c86' }, s);
      if (k === 2) { mk('line', { x1: 0, y1: -10, x2: 0, y2: -22, stroke: '#b8902a', 'stroke-width': 2 }, s); mk('ellipse', { cx: 0, cy: -26, rx: 20, ry: 6, fill: 'none', stroke: '#c9a227', 'stroke-width': 2.4 }, s); }
      mk('rect', { x: -11, y: -11, width: 22, height: 22, rx: 4, fill: k === 2 ? '#c9a227' : '#8e8e93', stroke: k === 2 ? '#a07f1f' : '#48484a', 'stroke-width': 1.2 }, s);
      if (k === 0) mk('circle', { cx: 0, cy: 12, r: 4.5, fill: '#1d1d1f' }, s); else mk('rect', { x: -15, y: 11, width: 30, height: 4, rx: 2, fill: '#6e6e73' }, s);
      tx(s, 0, 44, NAME[k], { 'text-anchor': 'middle', 'font-size': 14, 'font-weight': 600, fill: '#f5f5f7' });
      tx(s, 0, 60, SUB[k], { 'text-anchor': 'middle', class: 'lbl', 'font-size': 11.5 });
    });
    // the three looks
    const wave = (x, y0, y1, amp, wl) => { let d = `M${x},${y0}`; const s = Math.sign(y1 - y0); for (let y = y0; s > 0 ? y <= y1 : y >= y1; y += 2 * s) d += `L${(x + amp * Math.sin(2 * Math.PI * (y - y0) / wl)).toFixed(1)},${y}`; return d; };
    const beams = [];
    const halo = { 'paint-order': 'stroke', stroke: '#0f0f10', 'stroke-width': 5, 'stroke-linejoin': 'round' };
    { const b = mk('g', { class: 'bm b0' }, root);
      const p = mk('path', { d: 'M110,136 L110,176', stroke: '#8e8e93', 'stroke-width': 2.2, 'stroke-dasharray': '5 5', fill: 'none' }, b);
      mk('path', { d: 'M102,178 l16,16 M118,178 l-16,16', stroke: '#f5f5f7', 'stroke-width': 3, 'stroke-linecap': 'round' }, b);
      tx(b, 128, 162, 'Blocked by clouds', { class: 'note tag t0', fill: '#f5f5f7', ...halo }); beams.push([p]); }
    const radarBeam = (k, x, xr, yEnd, amp, wl, col, label, lx, ly, anchor) => {
      const b = mk('g', { class: `bm b${k}` }, root);
      const down = mk('path', { d: wave(x, 136, yEnd, amp, wl), stroke: col, 'stroke-width': 2.6, fill: 'none', class: 'go', 'stroke-linecap': 'round' }, b);
      const back = mk('path', { d: wave(xr, yEnd, 136, amp * .8, wl), stroke: col, 'stroke-width': 2, fill: 'none', class: 'go', opacity: .5, 'stroke-linecap': 'round' }, b);
      mk('path', { d: wave(x, 136, yEnd, amp, wl), stroke: '#fff', 'stroke-width': 2.6, fill: 'none', class: 'flow' }, b);
      mk('circle', { cx: x, cy: yEnd, r: 5, fill: col }, b);
      tx(b, lx, ly, label, { class: `note tag t${k}`, fill: col, 'text-anchor': anchor, ...halo });
      beams.push([down, back]);
    };
    radarBeam(1, 300, 318, 384, 5, 11, '#3d86d6', 'Bounces off the leaf tops', 326, 378, 'start');
    radarBeam(2, 490, 466, 468, 10, 40, '#2997ff', 'Reaches the stems and soil', 452, 300, 'end');
    tx(root, 490, 142, 'every 12 days', { class: 'tag t2', 'text-anchor': 'middle', 'font-size': 12, 'font-weight': 600, fill: '#2997ff', ...halo });
    beams.forEach(ps => ps.forEach(p => { const L = p.getTotalLength ? p.getTotalLength() : 600; p.style.strokeDasharray = `${L} ${L}`; p.style.strokeDashoffset = L; p._L = L; }));
    let lastS = -1, seen = 0;
    return (t, i) => {
      if (!svg.classList.contains('go')) svg.classList.add('go');
      if (i !== lastS) { svg.dataset.s = i; seen = Math.max(seen, i);
        beams.forEach((ps, k) => ps.forEach(p => { p.style.strokeDashoffset = k + 1 <= seen ? 0 : p._L; }));
        lastS = i; }
    };
  };

  /* scene: unplanted fields don't stay bare (story). The fields behind their neighbors (the camera's unplanted examples) and the
     fields planted on time, each compared with its neighbors: radar leaf echo on the 18 passes, greenness on the clear days.
     Lines are the typical field, shading the middle half (as in the site's picture). Step 0 draws the season as you scroll;
     steps 1-3 point at May 23, the summer and mid-July. Hover for the values. */
  SC.sig = (sec, art) => {
    const S = window.PP_SIG; if (!S) return null;
    const svg = mk('svg', { viewBox: '0 0 640 610', class: 'sig', 'aria-hidden': 'true' }, art);
    mk('rect', { x: 0, y: 0, width: 640, height: 610, rx: 28, class: 'art-bg' }, svg);
    const L = 70, R = 604, x = d => L + frac(d) * (R - L), BLUE = '#2997ff', PURP = '#bf5af2';
    const defs = mk('defs', {}, svg), clip = mk('clipPath', { id: 'v2sigclip' }, defs), cr = mk('rect', { x: 0, y: 0, width: R + 30, height: 610 }, clip);
    const panes = [];
    const pane = (key, top, h, lo, hi, ticks, title, unit, cls) => {
      const g = mk('g', { class: 'pane ' + cls }, svg), y = v => top + (1 - (v - lo) / (hi - lo)) * h;
      tx(g, L, top - 16, title, { class: 'ttl' });
      const ax = mk('g', { class: 'ax' }, g);
      ticks.forEach(t => { mk('line', { x1: L, x2: R, y1: y(t), y2: y(t), stroke: t === 0 ? '#86868b' : '#2c2c2e', 'stroke-dasharray': t === 0 ? '4 4' : '' }, ax); tx(ax, L - 10, y(t) + 4, (t > 0 ? '+' : t < 0 ? '−' : '') + Math.abs(t) + unit, { 'text-anchor': 'end' }); });
      tx(ax, R, y(0) - 6, 'the neighbors', { 'text-anchor': 'end', 'font-size': 11 });
      ['Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct'].forEach((m, i) => tx(ax, x(`2026-${String(i + 3).padStart(2, '0')}-01`) + 2, top + h + 18, m));
      const data = mk('g', { 'clip-path': 'url(#v2sigclip)' }, g);
      for (const [grp, col] of [['planted', BLUE], ['unplanted', PURP]]) {
        const pts = S[`${grp}_${key}`];
        mk('path', { d: 'M' + pts.map(p => `${x(p[0]).toFixed(1)},${y(p[2]).toFixed(1)}`).join('L') + 'L' + pts.slice().reverse().map(p => `${x(p[0]).toFixed(1)},${y(p[3]).toFixed(1)}`).join('L') + 'Z', fill: col, opacity: .13 }, data);
        mk('path', { d: 'M' + pts.map(p => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join('L'), fill: 'none', stroke: col, 'stroke-width': 2.6, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, data);
      }
      panes.push({ key, top, h, y, g, unit });
      return { g, y };
    };
    const A = pane('radar', 62, 196, -4, 6, [-4, -2, 0, 2, 4, 6], 'Radar echo compared with the neighbors', ' dB', 'r');
    const B = pane('ndvi', 362, 176, -.5, .1, [-.4, -.2, 0], 'Greenness compared with the neighbors', '', 'g');
    // key
    const key = mk('g', {}, svg);
    [['Fields behind their neighbors', PURP], ['Fields planted on time', BLUE]].forEach(([s, c], k) => { const kx = L + k * 230; mk('rect', { x: kx, y: 584, width: 14, height: 4, rx: 2, fill: c }, key); tx(key, kx + 20, 590, s, { class: 'lbl' }); });
    // the three things the steps point at
    const u = S.unplanted_radar, may = u.find(p => p[0] === '2026-05-23'), gr = S.unplanted_ndvi;
    const low = gr.reduce((a, b) => b[1] < a[1] ? b : a), back = gr.find(p => p[0] > low[0] && p[1] > -.1);
    const halo = { 'paint-order': 'stroke', stroke: '#0f0f10', 'stroke-width': 5, 'stroke-linejoin': 'round' };
    const h1 = mk('g', { class: 'hl h1' }, svg); mk('rect', { x: x(may[0]) - 9, y: 62, width: 18, height: 196, rx: 9, fill: PURP, opacity: .1 }, h1);
    mk('circle', { cx: x(may[0]), cy: A.y(may[1]), r: 7, fill: '#0f0f10', stroke: PURP, 'stroke-width': 3 }, h1);
    tx(h1, x(may[0]) + 14, A.y(may[1]) - 4, `${may[1] > 0 ? '+' : ''}${Math.round(may[1])} dB on May 23: soaked soil`, { 'font-size': 13, 'font-weight': 600, fill: PURP, ...halo });
    const h2 = mk('g', { class: 'hl h2' }, svg); mk('rect', { x: x('2026-06-28'), y: A.y(-1), width: x('2026-10-14') - x('2026-06-28'), height: A.y(-3) - A.y(-1), rx: 8, fill: PURP, opacity: .1 }, h2);
    tx(h2, (x('2026-06-28') + x('2026-10-14')) / 2, A.y(-3) + 22, '−2 to −3 dB all summer: less stem and leaf', { 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 600, fill: PURP, ...halo });
    const h3 = mk('g', { class: 'hl h3' }, svg);
    mk('circle', { cx: x(low[0]), cy: B.y(low[1]), r: 7, fill: '#0f0f10', stroke: PURP, 'stroke-width': 3 }, h3);
    tx(h3, x(low[0]) + 14, B.y(low[1]) + 5, `${Math.abs(low[1]).toFixed(1)} less green by mid-July`, { 'font-size': 13, 'font-weight': 600, fill: PURP, ...halo });
    if (back) { mk('circle', { cx: x(back[0]), cy: B.y(back[1]), r: 6, fill: '#0f0f10', stroke: PURP, 'stroke-width': 2.6 }, h3); tx(h3, x(back[0]) + 12, B.y(back[1]) - 10, 'caught up in August', { 'font-size': 13, 'font-weight': 600, fill: PURP, ...halo }); }
    // the edge of what has been drawn, with its date
    const edge = mk('g', {}, svg), el = mk('line', { y1: 28, y2: 548, stroke: '#f5f5f7', 'stroke-width': 1, opacity: .25 }, edge), et = tx(edge, 0, 22, '', { 'text-anchor': 'middle', 'font-size': 11.5, 'font-weight': 600, fill: '#f5f5f7' });
    // hover: the values on the nearest date
    const tip = D.createElement('div'); tip.className = 'tipv'; art.appendChild(tip);
    const hair = mk('line', { y1: 50, y2: 548, stroke: '#f5f5f7', opacity: 0, class: 'hair' }, svg);
    const hit = mk('rect', { x: L, y: 50, width: R - L, height: 500, fill: 'transparent' }, svg);
    hit.addEventListener('pointermove', e => {
      const b = svg.getBoundingClientRect(), vx = (e.clientX - b.left) * 640 / b.width, vy = (e.clientY - b.top) * 610 / b.height;
      const p = vy < 310 ? panes[0] : panes[1], near = (arr) => arr.reduce((a, c) => Math.abs(x(c[0]) - vx) < Math.abs(x(a[0]) - vx) ? c : a);
      const pu = near(S[`unplanted_${p.key}`]), pp = S[`planted_${p.key}`].find(c => c[0] === pu[0]) || near(S[`planted_${p.key}`]);
      const f = v => (v > 0 ? '+' : v < 0 ? '−' : '') + (p.key === 'radar' ? Math.abs(v).toFixed(1) + ' dB' : Math.abs(v).toFixed(2));
      hair.setAttribute('x1', x(pu[0])); hair.setAttribute('x2', x(pu[0])); hair.setAttribute('opacity', .3);
      tip.innerHTML = `<b>${fmt(pu[0])}</b> · ${p.key === 'radar' ? 'radar echo' : 'greenness'}<br><span style="color:#d6a8ee">behind their neighbors ${f(pu[1])}</span><br><span style="color:#9cc8f5">planted on time ${f(pp[1])}</span>`;
      const k = b.width / 640; tip.style.left = (x(pu[0]) * k + (b.left - art.getBoundingClientRect().left)) + 'px'; tip.style.top = (p.y(pu[1]) * k + (b.top - art.getBoundingClientRect().top)) + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip);
    });
    hit.addEventListener('pointerleave', () => { tip.style.opacity = 0; hair.setAttribute('opacity', 0); });
    let lastS = -1;
    return (t, i, lp) => {
      const f = i === 0 ? ease(cl(lp * 1.15)) : 1, xe = L + f * (R - L);
      cr.setAttribute('width', xe); el.setAttribute('x1', xe); el.setAttribute('x2', xe);
      const d = new Date(MS + f * (ME - MS)); et.setAttribute('x', cl(xe, L + 24, R - 24)); et.textContent = f < 1 ? fmt(d.toISOString()) : '';
      edge.style.opacity = f < 1 ? 1 : 0;
      if (i !== lastS) { svg.dataset.s = i; lastS = i; }
    };
  };

  /* scene: the signal comes early (results). The page's own chart (drawn by results.js in #cB) gets a clock: as you scroll, the
     date moves on through the season, what hasn't happened yet stays under a veil, and the readout shows the correlation
     reached with radar up to that date (12 counties: the field model; 97 counties: the county model). */
  SC.early = (sec, art) => {
    const fig = art.querySelector('#cB'), svg = fig && fig.querySelector('svg'), P = window.PP_DATA;
    if (!svg || !P) return null;
    const W = 920, l = 44, r = 110, iw = W - l - r, xd = d => l + frac(d) * iw;
    const mon = { Jun: '06', Jul: '07', Oct: '10' }, d97 = c => { const [m, dd] = c.split(' '); return `2026-${mon[m]}-${dd.padStart(2, '0')}`; };
    const s12 = P.early12.map(o => [o.cutoff, o.r]), s97 = P.early97.map(o => [d97(o.cutoff), o.r]);
    const bg = getComputedStyle(fig).backgroundColor || '#1d1d1f';
    const fog = mk('g', { class: 'v2-fog' }, svg), veil = mk('rect', { x: 0, y: 0, width: 0, height: 272, fill: bg, opacity: .86 }, fog);
    const cur = mk('line', { y1: 8, y2: 270, stroke: '#f5f5f7', 'stroke-width': 1.5 }, fog), knob = mk('circle', { r: 5, cy: 8, fill: '#f5f5f7' }, fog);
    const rd = art.querySelector('.early-read'), rdD = rd && rd.querySelector('.d b'), rd12 = rd && rd.querySelector('.c1 b'), rd97 = rd && rd.querySelector('.c2 b');
    const steps = $$('.scn-step', sec).map(s => s.dataset.d || '2026-03-12');
    const at = (s, d) => { let v = null; s.forEach(([c, r]) => { if (c <= d) v = r; }); return v; };
    return (t, i, lp) => {
      const a = Date.parse(steps[Math.max(0, i - 1)] || steps[0]), b = Date.parse(steps[i]), m = i === 0 ? a : a + (b - a) * ease(cl(lp * 2.2));
      const d = new Date(m).toISOString().slice(0, 10), xc = xd(d);
      veil.setAttribute('x', xc); veil.setAttribute('width', Math.max(0, W + 10 - xc));
      cur.setAttribute('x1', xc); cur.setAttribute('x2', xc); knob.setAttribute('cx', xc);
      if (rdD) { rdD.textContent = fmt(d); const a12 = at(s12, d), a97 = at(s97, d); rd12.textContent = a12 == null ? '–' : a12.toFixed(2); rd97.textContent = a97 == null ? '–' : a97.toFixed(2); }
    };
  };

  /* start the scenes (after every drawing above is defined) */
  $$('.scn').forEach(sec => {
    const steps = $$('.scn-step', sec), cards = steps.map(s => s.querySelector('.scn-card') || s), art = sec.querySelector('.scn-art');
    const up = art && SC[sec.dataset.scn] ? SC[sec.dataset.scn](sec, art, steps) : null;
    if (art && steps.length > 1) { const d = D.createElement('div'); d.className = 'scn-dots'; d.setAttribute('aria-hidden', 'true'); d.innerHTML = steps.map(() => '<i></i>').join(''); art.appendChild(d); }
    const dots = art ? $$('.scn-dots i', art) : [];
    let last = -1;
    add(sec, (r, vh) => {
      const line = vh * (innerWidth < 834 ? .8 : .64), tops = cards.map(c => c.getBoundingClientRect().top);
      let i = 0; tops.forEach((t, k) => { if (t <= line) i = k; });
      const gap = i < tops.length - 1 ? tops[i + 1] - tops[i] : steps[i].getBoundingClientRect().height;
      const lp = cl((line - tops[i]) / Math.max(1, gap));
      if (i !== last) { steps.forEach((s, k) => s.classList.toggle('on', k === i)); dots.forEach((d, k) => d.classList.toggle('on', k === i)); sec.dataset.step = i; last = i; }
      sec.style.setProperty('--sp', cl((-r.top) / Math.max(1, r.height - vh)).toFixed(4));
      if (up) up(i + lp, i, lp);
      // the 3D version of a scene, where there is one (js/3d/*.js), follows the same steps
      if (sec._3d) sec._3d(i + lp, i, lp);
    });
    sec.addEventListener('pp:3d', e => { sec._3d = e.detail; last = -1; kick(); });
  });

  /* ---------- tabs which follow the scroll (2019 flood-year regions): pinned while they fit on the screen ---------- */
  $$('.pt').forEach(pt => {
    const inn = pt.querySelector('.pt-in'), tabs = $$('[role=tab]', pt), n = tabs.length, bar = pt.querySelector('.pt-bar');
    if (!inn || n < 2) return;
    let on = false, h = 0, cur = tabs.findIndex(t => t.getAttribute('aria-selected') === 'true');
    const measure = () => { pt.classList.remove('pinned'); h = inn.offsetHeight; on = mo && innerWidth >= 900 && h + 40 <= innerHeight - navH(); pt.classList.toggle('pinned', on); pt.style.setProperty('--n', n); pt.style.setProperty('--h', h + 'px'); kick(); };
    measure(); addEventListener('resize', () => { clearTimeout(pt._t); pt._t = setTimeout(measure, 150); }); D.fonts?.ready.then(measure);
    const topOf = vh => navH() + Math.max(16, (vh - navH() - h) / 2);
    tabs.forEach((t, k) => t.addEventListener('click', e => {
      if (!on || !e.isTrusted) return;
      const r = pt.getBoundingClientRect(), y = scrollY + r.top - topOf(innerHeight) + (k + .5) / n * (r.height - h);
      window.PPLenis ? PPLenis.scrollTo(y, { force: true }) : scrollTo({ top: y, behavior: 'smooth' });
    }));
    add(pt, (r, vh) => {
      if (!on) return;
      const p = cl((topOf(vh) - r.top) / Math.max(1, r.height - h)), k = Math.min(n - 1, Math.floor(p * n));
      bar && bar.style.setProperty('--pp', p.toFixed(4));
      if (k !== cur) { cur = k; tabs[k].click(); }
    });
  });

  /* ---------- Dive deeper: each chapter card rises in, then settles back once it has gone by ---------- */
  if (mo) $$('.ch-card').forEach(c => add(c, (r, vh) => {
    c.style.setProperty('--ce', ease(cl((vh - r.top) / (vh * .36))).toFixed(4));
    c.style.setProperty('--cx', cl((vh * .3 - r.bottom) / (vh * .3)).toFixed(4));
  }));
})();
