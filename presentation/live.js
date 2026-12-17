/* The adjustable model for the Physics 2 presentation (slide 6), and the title slide's field map.
   Engine: simcore.js (a copy of the competition site's, same real 2026 fields in sim-data.js). Nothing here touches ../site.
   A simulated 10 km area holds n fields. Each is unplanted with chance u; each carries its real July HV echo relative to its real
   area's median, and its real acres. The rule flags a field when its echo is more than T dB below the median of its own area.
   Three views of the same settings: one area as a map of tiles, the sweep from a normal year to a flood year, and the rule on the
   12 real counties against what farmers reported to FSA. */
(() => {
  const D = window.PP_SIM, E = window.SimCore, $ = id => document.getElementById(id);
  if (!D || !E) return;
  const NS = 'http://www.w3.org/2000/svg';
  const INK = '#141c24', GREY = '#4f5b67', LINE = '#e1e6eb', BLUE = '#2a6fdb', VIOL = '#8944ab', SOIL = '#8a6a47', BAND = 'rgba(42,111,219,.16)';
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const pct = (v, d = 1) => v == null ? '—' : (v * 100).toFixed(d).replace(/\.0$/, '') + '%';
  const num = v => Math.round(v).toLocaleString('en-US');
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const txt = (p, x, y, s, a = {}) => { const e = mk('text', { x, y, ...a }, p); e.textContent = s; return e; };
  const C = D.counties, nameOf = i => i < 0 ? 'all 12 counties' : `${C[i].name} County, ${C[i].st}`;

  /* ---------- a treemap of fields: each tile's area is the field's acres ---------- */
  function squarify(vals, X, Y, W, H) {
    const n = vals.length, tot = vals.reduce((s, v) => s + v, 0), k = W * H / tot, a = vals.map(v => v * k), out = new Array(n);
    const worst = (i, j, side) => { let s = 0, mx = 0, mn = Infinity; for (let q = i; q <= j; q++) { s += a[q]; mx = Math.max(mx, a[q]); mn = Math.min(mn, a[q]); } return Math.max(side * side * mx / (s * s), s * s / (side * side * mn)); };
    let i = 0, x = X, y = Y, w = W, h = H;
    while (i < n) {
      const side = Math.min(w, h); let j = i, wst = worst(i, i, side);
      while (j + 1 < n) { const nw = worst(i, j + 1, side); if (nw <= wst) { wst = nw; j++; } else break; }
      let s = 0; for (let q = i; q <= j; q++) s += a[q];
      if (w >= h) { const cw = s / h; let yy = y; for (let q = i; q <= j; q++) { const hh = a[q] / cw; out[q] = { x, y: yy, w: cw, h: hh }; yy += hh; } x += cw; w -= cw; }
      else { const rh = s / w; let xx = x; for (let q = i; q <= j; q++) { const ww = a[q] / rh; out[q] = { x: xx, y, w: ww, h: rh }; xx += ww; } y += rh; h -= rh; }
      i = j + 1;
    }
    return out;
  }
  const grey = x => { const L = Math.round(40 + clamp((x + 7) / 12, 0, 1) * 195); return `rgb(${L},${L + 2},${L + 7})`; };

  /* draw one area: tiles shaded by echo, blue outline = flagged, violet dot = truly unplanted */
  function drawMosaic(svg, W, H, cell, o) {
    svg.replaceChildren(); svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const n = cell.hv.length, order = Array.from({ length: n }, (_, i) => i).sort((a, b) => cell.ac[b] - cell.ac[a]);
    const R = squarify(order.map(i => cell.ac[i]), 0, 0, W, H), g = mk('g', {}, svg), out = [];
    order.forEach((i, q) => {
      const r = R[q], x = cell.hv[i] - cell.m, flag = x < -cell.T, un = !!cell.isU[i], ins = r.w > 6 && r.h > 6 ? 1 : .3;
      const rect = mk('rect', { x: r.x + ins, y: r.y + ins, width: Math.max(.5, r.w - 2 * ins), height: Math.max(.5, r.h - 2 * ins), rx: 2, fill: grey(x) }, g);
      let ring = null, dot = null;
      if (o.flags && flag) { const s = Math.min(2.6, Math.min(r.w, r.h) / 4); ring = mk('rect', { x: r.x + ins + s / 2, y: r.y + ins + s / 2, width: Math.max(.5, r.w - 2 * ins - s), height: Math.max(.5, r.h - 2 * ins - s), rx: 1.5, fill: 'none', stroke: BLUE, 'stroke-width': s, 'pointer-events': 'none' }, g); }
      if (o.truth && un) { dot = mk('circle', { cx: r.x + r.w / 2, cy: r.y + r.h / 2, r: clamp(Math.min(r.w, r.h) * .2, 2.6, 10), fill: VIOL, stroke: '#fff', 'stroke-width': 1.6, 'pointer-events': 'none', class: o.dotClass || '' }, g); }
      out.push({ rect, r, x, flag, un, ac: cell.ac[i] });
    });
    return out;
  }

  /* ---------- the title slide's map ---------- */
  const fig = document.querySelector('.t-fig'), hero = $('hero');
  function drawHero() {
    const P = E.pools(D, -1), cell = E.scoreCell(P, D, E.rng(71), .13, 110, 3, 1);
    drawMosaic(hero, 640, 500, cell, { flags: false, truth: true, dotClass: 'hero-dot' });
  }
  drawHero();
  const replay = () => { fig.classList.remove('go'); void fig.offsetWidth; requestAnimationFrame(() => requestAnimationFrame(() => fig.classList.add('go'))); };

  /* ---------- settings ---------- */
  const DEF = { T: 3, u: 10, n: 110, c: -1, o: 1, r: 300, s: 2026 };
  const S = { ...DEF };
  let tab = 'area', zoom = 0, cellNo = 0, view = { flags: true, truth: true };
  const sel = $('i-c');
  sel.innerHTML = `<option value="-1">All 12 counties</option>` + C.map((c, i) => `<option value="${i}">${c.name} County, ${c.st}</option>`).join('');
  const IN = { T: 'i-T', u: 'i-u', n: 'i-n', c: 'i-c', o: 'i-o', r: 'i-r', s: 'i-s' };
  const outs = () => {
    $('o-T').textContent = S.T + ' dB'; $('o-u').textContent = S.u + '%'; $('o-n').textContent = S.n; $('o-o').textContent = S.o + '×'; $('o-r').textContent = S.r;
    for (const k in IN) { const e = $(IN[k]); if (e && e.value != S[k]) e.value = S[k]; }
    document.querySelectorAll('.pre button').forEach(b => { const u = { normal: 5, bad: 15, flood: 50 }[b.dataset.pre]; b.setAttribute('aria-pressed', S.u === u && S.c < 0); });
    $('z-full').setAttribute('aria-pressed', !zoom); $('z-zoom').setAttribute('aria-pressed', !!zoom);
    $('g-flag').setAttribute('aria-pressed', view.flags); $('g-truth').setAttribute('aria-pressed', view.truth);
  };
  const pc = new Map(), poolFor = c => { if (!pc.has(c)) pc.set(c, E.pools(D, c)); return pc.get(c); };

  /* ---------- chart plumbing (charts are drawn at the pixel width they get, so their text keeps its size) ---------- */
  const chartOf = id => { const w = $(id); return { w, svg: w.querySelector('svg'), tip: w.querySelector('.tip') }; };
  const frame = (ch, h) => {
    const W = Math.max(280, Math.round(ch.w.clientWidth || 600));
    ch.svg.setAttribute('viewBox', `0 0 ${W} ${h}`); ch.svg.setAttribute('width', W); ch.svg.setAttribute('height', h); ch.svg.replaceChildren();
    return { W, H: h };
  };
  /* chart height = the room this slide has left under the chart's own heading, minus what sits below it (set the texts first) */
  const hAvail = (ch, lo, ratio, W) => {
    const sl = $('model'), sr = sl.getBoundingClientRect(), cr = ch.w.getBoundingClientRect(), st = $('stage').getBoundingClientRect();
    const room = sr.height - parseFloat(getComputedStyle(sl).paddingBottom) - (cr.top - sr.top + sl.scrollTop) - (st.bottom - cr.bottom) - 6;
    return Math.round(Math.max(lo, Math.min(W * ratio, room)));
  };
  const axes = (g, pl, pr, pt, pb, W, H, xs, ys, fx, fy, xl, yl) => {
    for (const t of ys) { const y = pt + (H - pt - pb) * (1 - t.f); mk('line', { x1: pl, x2: W - pr, y1: y, y2: y, stroke: LINE }, g); txt(g, pl - 8, y + 4, fy(t.v), { 'text-anchor': 'end', fill: GREY, 'font-size': 13 }); }
    for (const t of xs) { const x = pl + (W - pl - pr) * t.f; txt(g, x, H - pb + 19, fx(t.v), { 'text-anchor': 'middle', fill: GREY, 'font-size': 13 }); mk('line', { x1: x, x2: x, y1: H - pb, y2: H - pb + 4, stroke: GREY }, g); }
    mk('line', { x1: pl, x2: W - pr, y1: H - pb, y2: H - pb, stroke: GREY }, g);
    txt(g, pl + (W - pl - pr) / 2, H - 3, xl, { 'text-anchor': 'middle', fill: INK, 'font-size': 13, 'font-weight': 500 });
    const t = txt(g, 14, pt + (H - pt - pb) / 2, yl, { 'text-anchor': 'middle', fill: INK, 'font-size': 13, 'font-weight': 500 });
    t.setAttribute('transform', `rotate(-90 14 ${pt + (H - pt - pb) / 2})`);
  };
  const ticks = (max, step) => { const o = []; for (let v = 0; v <= max + 1e-9; v += step) o.push({ v, f: v / max }); return o; };
  const showTip = (ch, html, x, y) => { ch.tip.innerHTML = html; ch.tip.style.left = clamp(x, 80, ch.w.clientWidth - 80) + 'px'; ch.tip.style.top = Math.max(y, 24) + 'px'; ch.tip.style.opacity = 1; };
  const hideTip = ch => { ch.tip.style.opacity = 0; };

  /* ---------- tab 1: one area ---------- */
  function drawArea() {
    const ch = chartOf('c-area'), P = poolFor(S.c);
    if (!ch.w.clientWidth) return;
    const cell = E.scoreCell(P, D, E.rng(S.s * 1000 + cellNo), S.u / 100, S.n, S.T, S.o);
    let a = 0, b = 0, m = 0, k = 0;
    for (let i = 0; i < cell.hv.length; i++) {
      const flag = cell.hv[i] - cell.m < -S.T, un = !!cell.isU[i];
      if (un) k++;
      if (flag && un) a++; else if (flag) b++; else if (un) m++;
    }
    $('area-t').innerHTML = `A simulated area of <b>${S.n} fields</b> from ${nameOf(S.c)}, <b>${S.u}%</b> of them never planted. Each tile is a field, sized by its acres and shaded by its July echo: <b>darker is weaker</b>.`;
    $('area-r').innerHTML =
      `<div class="tr"><b>${pct(cell.truth)}</b><span>of this area’s acres were truly unplanted (${k} of ${S.n} fields)</span></div>` +
      `<div class="ok"><b>${pct(cell.nb)}</b><span>of its acres flagged by the rule: ${a} caught, ${b} false alarms, ${m} missed</span></div>` +
      `<div class="no"><b>${pct(cell.ab)}</b><span>flagged by a fixed-level rule that ignores neighbors (this area’s echo is shifted ${cell.off >= 0 ? '+' : '−'}${Math.abs(cell.off).toFixed(1)} dB)</span></div>`;
    const W = Math.max(280, Math.round(ch.w.clientWidth)), H = hAvail(ch, 200, .56, W);
    ch.svg.setAttribute('width', W); ch.svg.setAttribute('height', H);
    const tiles = drawMosaic(ch.svg, W, H, cell, view);
    tiles.forEach(t => {
      const open = () => { const c = ch.w.getBoundingClientRect(), r = ch.svg.getBoundingClientRect(); showTip(ch, `<b>${num(t.ac)} acres</b><br>echo ${t.x >= 0 ? '+' : '−'}${Math.abs(t.x).toFixed(1)} dB vs the area median<br>${t.flag ? 'flagged' : 'not flagged'} · ${t.un ? 'truly unplanted' : 'planted'}`, t.r.x + t.r.w / 2 + (r.left - c.left), t.r.y + (r.top - c.top)); };
      t.rect.addEventListener('pointerenter', open); t.rect.addEventListener('pointerleave', () => hideTip(ch));
    });
    ch.svg.setAttribute('aria-label', `Map of ${S.n} simulated fields shaded by July radar echo; ${k} are truly unplanted; the rule at ${S.T} dB flags ${a + b}, catching ${a} of them, with ${b} false alarms and ${m} misses`);
  }

  /* ---------- tab 2: the sweep, normal to extreme ---------- */
  const GRID = [...Array(16).keys()].map(i => i * .02).concat([.35, .4, .45, .5, .55, .6, .65, .7, .75, .8, .85, .9]);
  let sweep = null, token = 0;
  function runSweep() {
    const my = ++token, P = poolFor(S.c), r = E.rng(S.s), pts = [];
    let i = 0;
    const step = () => {
      if (my !== token) return;
      const t0 = performance.now();
      while (i < GRID.length && performance.now() - t0 < 24) { pts.push(E.sweepPoint(P, D, r, GRID[i], S.n, S.T, S.o, S.r)); i++; }
      if (i < GRID.length) return void setTimeout(step, 0);
      sweep = { pts, mine: E.sweepPoint(P, D, E.rng(S.s + 7), S.u / 100, S.n, S.T, S.o, S.r), brk: E.breakPoint(pts) };
      $('c-sweep').style.opacity = 1;
      if (tab === 'sweep') drawSweep();
    };
    $('c-sweep').style.opacity = .45;
    step();
  }
  function drawSweep() {
    if (!sweep) return;
    const { pts, mine, brk } = sweep, ch = chartOf('c-sweep');
    if (!ch.w.clientWidth) return;
    const lo = Math.min(...C.map(c => c.fsa)), hi = Math.max(...C.map(c => c.fsa));
    $('sweep-k').innerHTML = `<span><i style="background:${BLUE}"></i>Neighbor rule: average, with the 5–95% spread of single areas</span><span><i style="background:${SOIL}"></i>Fixed-level rule (ignores neighbors)</span><span><i style="background:none;border-top:2px dashed ${INK};height:0"></i>Perfect estimate</span><span><i style="background:#fff;border:2px solid ${INK};border-radius:50%;width:.7rem;height:.7rem"></i>Your “truly unplanted” setting</span>`;
    $('sweep-t').innerHTML = brk
      ? `With a <b>${S.T} dB</b> threshold on ${nameOf(S.c)}, the neighbor rule’s estimate falls more than 5 points below the truth once about <b>${pct(brk.truth, 0)}</b> of the acres are unplanted. In 2026 the 12 counties had ${pct(lo, 0)} to ${pct(hi, 0)} (FSA).`
      : `With a <b>${S.T} dB</b> threshold on ${nameOf(S.c)}, the neighbor rule never falls more than 5 points below the truth, anywhere from 0 to 90% unplanted.`;
    $('sweep-r').innerHTML =
      `<div class="no"><b>${pct(pts[0].nb)}</b><span>flagged when nothing is unplanted: the false-alarm floor</span></div>` +
      `<div class="ok"><b>${brk ? pct(brk.truth, 0) : 'never'}</b><span>truly unplanted at which the rule stops following the truth</span></div>` +
      `<div class="tr"><b>${pct(mine.nb)}</b><span>rule’s estimate at ${S.u}% unplanted (truth ${pct(mine.truth)}); single areas ${pct(mine.nbLo)}–${pct(mine.nbHi)}</span></div>`;
  
    const W0 = Math.round(ch.w.clientWidth), { W, H } = frame(ch, hAvail(ch, 220, .46, W0)), pl = 60, pr = 16, pt = 14, pb = 44, small = W < 460;
    const mx = zoom ? .25 : .9, X = v => pl + (W - pl - pr) * v / mx, Y = v => pt + (H - pt - pb) * (1 - Math.min(v, mx) / mx);
    const g = mk('g', {}, ch.svg), step = zoom ? .05 : small ? .2 : .1;
    axes(g, pl, pr, pt, pb, W, H, ticks(mx, step), ticks(mx, step), v => Math.round(v * 100) + '%', v => Math.round(v * 100) + '%', small ? 'Truly unplanted' : 'Truly unplanted (share of the area’s acres)', small ? 'Estimate' : 'Rule’s estimate');
    mk('rect', { x: X(lo), y: pt, width: Math.max(2, X(hi) - X(lo)), height: H - pt - pb, fill: '#dfe5ea', 'fill-opacity': .85 }, g);
    txt(g, X(lo) + 4, pt + 14, zoom && !small ? '2026: the 12 counties' : '2026', { fill: GREY, 'font-size': 12 });
    if (!zoom) { mk('line', { x1: X(.69), x2: X(.69), y1: pt, y2: H - pb, stroke: GREY, 'stroke-dasharray': '2 4' }, g); txt(g, X(.69) - 5, pt + 14, small ? '2019 flood' : '2019 flood: up to 69%', { fill: GREY, 'font-size': 12, 'text-anchor': 'end' }); }
    mk('line', { x1: X(0), y1: Y(0), x2: X(mx), y2: Y(mx), stroke: INK, 'stroke-dasharray': '5 5', 'stroke-width': 1.2 }, g);
    const vis = pts.filter(p => p.truth <= mx + .03);
    const up = vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.nbHi).toFixed(1)}`), dn = vis.slice().reverse().map(p => `${X(p.truth).toFixed(1)},${Y(p.nbLo).toFixed(1)}`);
    mk('polygon', { points: up.concat(dn).join(' '), fill: BAND }, g);
    mk('polyline', { points: vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.ab).toFixed(1)}`).join(' '), fill: 'none', stroke: SOIL, 'stroke-width': 2.2 }, g);
    mk('polyline', { points: vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.nb).toFixed(1)}`).join(' '), fill: 'none', stroke: BLUE, 'stroke-width': 3.4, 'stroke-linejoin': 'round' }, g);
    if (brk && brk.truth <= mx) {
      mk('line', { x1: X(brk.truth), x2: X(brk.truth), y1: pt, y2: H - pb, stroke: BLUE, 'stroke-dasharray': '4 4', 'stroke-width': 1.5 }, g);
      txt(g, X(brk.truth) + 7, pt + 34, (small ? 'breaks: ' : 'stops following the truth: ') + pct(brk.truth), { fill: BLUE, 'font-size': 13, 'font-weight': 500 });
    }
    if (mine.truth <= mx) mk('circle', { cx: X(mine.truth), cy: Y(mine.nb), r: 7, fill: '#fff', stroke: INK, 'stroke-width': 2.6 }, g);
    const hit = mk('rect', { x: pl, y: pt, width: W - pl - pr, height: H - pt - pb, fill: 'transparent' }, g);
    const dot = mk('circle', { r: 5.5, fill: BLUE, stroke: '#fff', 'stroke-width': 2, opacity: 0, 'pointer-events': 'none' }, g);
    const move = e => {
      const b = ch.svg.getBoundingClientRect(), x = (e.clientX - b.left) * W / b.width, t = (x - pl) / (W - pl - pr) * mx;
      let best = vis[0]; for (const p of vis) if (Math.abs(p.truth - t) < Math.abs(best.truth - t)) best = p;
      dot.setAttribute('cx', X(best.truth)); dot.setAttribute('cy', Y(best.nb)); dot.setAttribute('opacity', 1);
      showTip(ch, `<b>${pct(best.truth)} truly unplanted</b><br>Neighbor rule ${pct(best.nb)} (5–95%: ${pct(best.nbLo)}–${pct(best.nbHi)})<br>Fixed-level rule ${pct(best.ab)}`, X(best.truth), Y(best.nb));
    };
    hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move);
    hit.addEventListener('pointerleave', () => { dot.setAttribute('opacity', 0); hideTip(ch); });
    ch.svg.setAttribute('aria-label', `Line chart from 0 to 90 percent truly unplanted: the neighbor rule's estimate stays between ${pct(Math.min(...pts.map(p => p.nb)))} and ${pct(Math.max(...pts.map(p => p.nb)))}; ${brk ? 'it falls more than 5 points below the truth at about ' + pct(brk.truth) + ' unplanted' : 'it never falls more than 5 points below the truth'}`);
  }

  /* ---------- tab 3: the rule on the 12 real counties ---------- */
  function drawReal() {
    const R = E.realRule(D, S.T), ch = chartOf('c-real');
    $('real-t').innerHTML = `Each dot is a county: the share of its corn and soybean acres <b>FSA reported as prevented planting</b> (across) against the share the rule <b>flagged</b> from radar alone (up). Dots on the dashed line would be exact.`;
    $('real-r').innerHTML = `<div class="ok"><b>${R.r.toFixed(2)}</b><span>pattern match across the 12 counties (1 is perfect, 0 is none)</span></div><div class="no"><b>${num(R.acres)}</b><span>acres the rule flagged, against ${num(R.fsaAcres)} FSA reported</span></div><div class="tr"><b>${S.T} dB</b><span>threshold used. The full model on slide 4 reached 0.90</span></div>`;
    if (!ch.w.clientWidth) return;
    const W0 = Math.round(ch.w.clientWidth), { W, H } = frame(ch, hAvail(ch, 220, .46, W0)), pl = 60, pr = 16, pt = 12, pb = 44, small = W < 460;
    const mx = Math.max(.15, Math.ceil(Math.max(...R.rows.map(o => Math.max(o.share, o.fsa))) * 20) / 20);
    const g = mk('g', {}, ch.svg), X = v => pl + (W - pl - pr) * v / mx, Y = v => pt + (H - pt - pb) * (1 - v / mx);
    axes(g, pl, pr, pt, pb, W, H, ticks(mx, .05), ticks(mx, .05), v => Math.round(v * 100) + '%', v => Math.round(v * 100) + '%', small ? 'FSA reported' : 'FSA reported (share of corn and soybean acres)', small ? 'Flagged' : 'Rule flagged');
    mk('line', { x1: X(0), y1: Y(0), x2: X(mx), y2: Y(mx), stroke: INK, 'stroke-dasharray': '5 5', 'stroke-width': 1.2 }, g);
    R.rows.forEach((o, i) => {
      const on = S.c === i, c = mk('circle', { cx: X(o.fsa), cy: Y(o.share), r: on ? 9 : 7, fill: on ? INK : BLUE, 'fill-opacity': on ? 1 : .85, stroke: '#fff', 'stroke-width': 2, tabindex: 0, role: 'img', 'aria-label': `${nameOf(i)}: FSA ${pct(o.fsa)}, rule ${pct(o.share)}` }, g);
      c.style.cursor = 'pointer';
      const open = () => showTip(ch, `<b>${nameOf(i)}</b><br>FSA reported ${pct(o.fsa)} · rule ${pct(o.share)}`, X(o.fsa), Y(o.share));
      c.addEventListener('pointerenter', open); c.addEventListener('focus', open); c.addEventListener('pointerleave', () => hideTip(ch)); c.addEventListener('blur', () => hideTip(ch));
      c.addEventListener('click', () => { S.c = S.c === i ? -1 : i; changed(); });
    });
    ch.svg.setAttribute('aria-label', `Scatter of the 12 counties: FSA reported share against the rule's flagged share at ${S.T} dB; correlation ${R.r.toFixed(2)}`);
  }

  /* ---------- tabs and wiring ---------- */
  const TABS = ['area', 'sweep', 'real'];
  function render() {
    outs();
    if (tab === 'area') drawArea(); else if (tab === 'sweep') drawSweep(); else drawReal();
  }
  function setTab(t, focus) {
    tab = t;
    TABS.forEach(k => { const b = $('t-' + k), on = k === t; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; $('p-' + k).hidden = !on; if (on && focus) b.focus(); });
    render();
  }
  TABS.forEach((k, i) => {
    $('t-' + k).addEventListener('click', () => setTab(k));
    $('t-' + k).addEventListener('keydown', e => {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { setTab(TABS[(i + (e.key === 'ArrowRight' ? 1 : TABS.length - 1)) % TABS.length], true); e.preventDefault(); }
    });
  });
  let sweepTimer = 0;
  function changed(sweepToo = true) {
    render();
    clearTimeout(sweepTimer);
    if (sweepToo) sweepTimer = setTimeout(runSweep, 120);
  }
  let timer = 0;
  const onInput = (k, conv) => e => { S[k] = conv(e.target.value); outs(); clearTimeout(timer); timer = setTimeout(() => changed(), 40); };
  $('i-T').addEventListener('input', onInput('T', parseFloat));
  $('i-u').addEventListener('input', e => {
    S.u = parseInt(e.target.value, 10); outs(); clearTimeout(timer);
    timer = setTimeout(() => { if (sweep) sweep.mine = E.sweepPoint(poolFor(S.c), D, E.rng(S.s + 7), S.u / 100, S.n, S.T, S.o, S.r); render(); }, 30);
  });
  $('i-n').addEventListener('input', onInput('n', v => parseInt(v, 10)));
  $('i-c').addEventListener('change', e => { S.c = parseInt(e.target.value, 10); changed(); });
  $('i-o').addEventListener('input', onInput('o', parseFloat));
  $('i-r').addEventListener('input', onInput('r', v => parseInt(v, 10)));
  $('i-s').addEventListener('change', e => { S.s = clamp(parseInt(e.target.value, 10) || DEF.s, 1, 999999); cellNo = 0; changed(); });
  $('b-new').addEventListener('click', () => { S.s = 1 + Math.floor(Math.random() * 999998); cellNo = 0; changed(); });
  $('b-reset').addEventListener('click', () => { Object.assign(S, DEF); cellNo = 0; zoom = 0; view = { flags: true, truth: true }; changed(); });
  $('b-cell').addEventListener('click', () => { cellNo++; drawArea(); });
  $('g-flag').addEventListener('click', () => { view.flags = !view.flags; outs(); drawArea(); });
  $('g-truth').addEventListener('click', () => { view.truth = !view.truth; outs(); drawArea(); });
  $('z-full').addEventListener('click', () => { zoom = 0; outs(); drawSweep(); });
  $('z-zoom').addEventListener('click', () => { zoom = 1; outs(); drawSweep(); });
  document.querySelectorAll('.chip').forEach(b => b.addEventListener('click', () => { S.T = +b.getAttribute('data-T'); changed(); }));
  document.querySelectorAll('.pre button').forEach(b => b.addEventListener('click', () => {
    const p = b.dataset.pre; cellNo = 0; S.c = -1; S.u = { normal: 5, bad: 15, flood: 50 }[p];
    if (p === 'flood' && tab === 'area') setTab('sweep'); else changed();
  }));
  let rw = 0;
  new ResizeObserver(() => { const w = $('stage').clientWidth; if (w && Math.abs(w - rw) > 2) { rw = w; render(); } }).observe($('stage'));
  addEventListener('resize', () => render());

  /* the model is drawn when its slide opens (a hidden slide has no width); the title map replays its reveal */
  if (window.Deck) window.Deck.on(i => {
    const id = document.querySelectorAll('.slide')[i].id;
    if (id === 'model') { render(); if (!sweep) runSweep(); }
    if (id === 'title') replay();
  });
  outs(); runSweep(); replay();
})();
