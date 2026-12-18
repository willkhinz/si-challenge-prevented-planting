/* Simulation page (simulate.html; Will, Dec 15: "an interactive simulation ... that allows you to mess with the variables").
   The engine is js/simcore.js (the school report's sim_school.py, in the browser); the real fields it samples are
   assets/sim/data.js (scripts/60_sim_assets.py). This file reads the settings, runs the engine and draws three cards:
   1 the rule on the real fields of the 12 counties, 2 the sweep from a normal year to a flood year, 3 one simulated area.
   Charts are drawn at the pixel width they get, so their text stays 12-13 px on a phone, and redrawn when that changes.
   The settings are kept in the address (#T=3&u=10...) so a setup can be sent as a link. */
(() => {
  const D = window.PP_SIM, E = window.SimCore, $ = id => document.getElementById(id);
  if (!D || !E || !$('sxmain')) return;
  const NS = 'http://www.w3.org/2000/svg';
  const INK = '#f5f5f7', GREY = '#86868b', LINE = '#2c2c2e', S1 = '#2997ff', S2 = '#bf5af2', LB = '#1d4775', BAND = 'rgba(41,151,255,.16)';   // Apple dark palette (Dec 16)
  const pct = (v, d = 1) => v == null ? '—' : (v * 100).toFixed(d).replace(/\.0$/, '') + '%';
  const num = v => Math.round(v).toLocaleString('en-US');
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const txt = (p, x, y, s, a = {}) => { const e = mk('text', { x, y, ...a }, p); e.textContent = s; return e; };
  const C = D.counties, nameOf = i => i < 0 ? 'all 12 counties' : `${C[i].name} County, ${C[i].st}`;
  const DEF = { T: 3, u: 10, n: 110, c: -1, o: 1, r: 300, s: 2026, z: 0 };
  const S = { ...DEF };

  /* ---------- settings: read from the address, shown in the controls, written back ---------- */
  const q = new URLSearchParams(location.hash.slice(1));
  for (const k of Object.keys(DEF)) if (q.has(k) && isFinite(+q.get(k))) S[k] = +q.get(k);
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  S.T = clamp(S.T, .5, 6); S.u = clamp(Math.round(S.u), 0, 90); S.n = clamp(Math.round(S.n / 10) * 10, 20, 400); S.o = clamp(S.o, 0, 2);
  S.r = clamp(Math.round(S.r / 50) * 50, 50, 1000); S.s = clamp(Math.round(S.s), 1, 999999); S.c = clamp(Math.round(S.c), -1, C.length - 1); S.z = S.z ? 1 : 0;
  const sel = $('i-c');
  sel.innerHTML = `<option value="-1">All 12 counties</option>` + C.map((c, i) => `<option value="${i}">${c.name} County, ${c.st}</option>`).join('');
  const IN = { T: 'i-T', u: 'i-u', n: 'i-n', c: 'i-c', o: 'i-o', r: 'i-r', s: 'i-s' };
  const outs = () => {
    $('o-T').textContent = S.T + ' dB'; $('o-u').textContent = S.u + '%'; $('o-n').textContent = S.n;
    $('o-c').textContent = S.c < 0 ? 'all' : C[S.c].name; $('o-o').textContent = S.o + '×'; $('o-r').textContent = S.r;
    for (const k in IN) { const e = $(IN[k]); if (e && e.value != S[k]) e.value = S[k]; }
    $('z-full').setAttribute('aria-pressed', !S.z); $('z-zoom').setAttribute('aria-pressed', !!S.z);
  };
  const save = () => {
    const p = new URLSearchParams();
    for (const k of Object.keys(DEF)) if (S[k] !== DEF[k]) p.set(k, S[k]);
    history.replaceState(null, '', location.pathname + location.search + (p.toString() ? '#' + p : ''));
  };

  const pc = new Map(), poolFor = c => { if (!pc.has(c)) pc.set(c, E.pools(D, c)); return pc.get(c); };

  /* ---------- chart plumbing ---------- */
  const chartOf = id => {
    const w = $(id), svg = w.querySelector('svg'), tip = w.querySelector('.tip');
    return { w, svg, tip };
  };
  const frame = (ch, h) => {
    const W = Math.max(280, Math.round(ch.w.clientWidth || 600));
    ch.svg.setAttribute('viewBox', `0 0 ${W} ${h}`); ch.svg.setAttribute('width', W); ch.svg.setAttribute('height', h);
    ch.svg.replaceChildren();
    return { W, H: h };
  };
  const axes = (g, pl, pr, pt, pb, W, H, xs, ys, fx, fy, xl, yl) => {
    for (const t of ys) { const y = pt + (H - pt - pb) * (1 - t.f); mk('line', { x1: pl, x2: W - pr, y1: y, y2: y, stroke: LINE, 'stroke-width': 1 }, g); txt(g, pl - 8, y + 4, fy(t.v), { 'text-anchor': 'end', fill: GREY, 'font-size': 12 }); }
    for (const t of xs) { const x = pl + (W - pl - pr) * t.f; txt(g, x, H - pb + 18, fx(t.v), { 'text-anchor': 'middle', fill: GREY, 'font-size': 12 }); mk('line', { x1: x, x2: x, y1: H - pb, y2: H - pb + 4, stroke: GREY }, g); }
    mk('line', { x1: pl, x2: W - pr, y1: H - pb, y2: H - pb, stroke: GREY }, g);
    txt(g, pl + (W - pl - pr) / 2, H - 4, xl, { 'text-anchor': 'middle', fill: INK, 'font-size': 12.5, 'font-weight': 500 });
    const t = txt(g, 13, pt + (H - pt - pb) / 2, yl, { 'text-anchor': 'middle', fill: INK, 'font-size': 12.5, 'font-weight': 500 });
    t.setAttribute('transform', `rotate(-90 13 ${pt + (H - pt - pb) / 2})`);
  };
  const ticks = (max, step) => { const o = []; for (let v = 0; v <= max + 1e-9; v += step) o.push({ v, f: v / max }); return o; };
  const showTip = (ch, html, x, y) => { ch.tip.innerHTML = html; ch.tip.style.left = clamp(x, 70, ch.w.clientWidth - 70) + 'px'; ch.tip.style.top = y + 'px'; ch.tip.style.opacity = 1; };
  const hideTip = ch => { ch.tip.style.opacity = 0; };

  /* ---------- 1 · the rule on the real fields ---------- */
  let realR = null;
  function drawReal() {
    realR = E.realRule(D, S.T);
    const R = realR, ch = chartOf('sx-real-c');
    $('sx-real-t').innerHTML = `Each dot is one county: the share of its corn and soybean acres <b>FSA reported as prevented planting</b> (across) against the share the rule <b>flagged</b> from NISAR radar alone (up). Dots on the dashed line would be exact.`;
    $('sx-real-r').innerHTML = `<div><b>${R.r.toFixed(2)}</b><span>pattern match across the 12 counties (1 is perfect, 0 is none)</span></div><div><b>${num(R.acres)}</b><span>acres the rule flagged, against ${num(R.fsaAcres)} FSA reported</span></div>`;
    const h = Math.min(380, Math.max(260, ch.w.clientWidth * .62)), { W, H } = frame(ch, h), pl = 58, pr = 14, pt = 12, pb = 40;
    const mx = Math.max(.15, Math.ceil(Math.max(...R.rows.map(o => Math.max(o.share, o.fsa))) * 20) / 20);
    const g = mk('g', {}, ch.svg), X = v => pl + (W - pl - pr) * v / mx, Y = v => pt + (H - pt - pb) * (1 - v / mx);
    axes(g, pl, pr, pt, pb, W, H, ticks(mx, .05), ticks(mx, .05), v => Math.round(v * 100) + '%', v => Math.round(v * 100) + '%', 'FSA reported (share of corn and soybean acres)', 'Rule flagged');
    mk('line', { x1: X(0), y1: Y(0), x2: X(mx), y2: Y(mx), stroke: INK, 'stroke-dasharray': '5 5', 'stroke-width': 1.2 }, g);
    R.rows.forEach((o, i) => {
      const on = S.c === i, c = mk('circle', { cx: X(o.fsa), cy: Y(o.share), r: on ? 8 : 6, fill: on ? S2 : S1, 'fill-opacity': on ? 1 : .85, stroke: '#1d1d1f', 'stroke-width': 2, tabindex: 0, role: 'img', 'aria-label': `${nameOf(i)}: FSA ${pct(o.fsa)}, rule ${pct(o.share)}` }, g);
      c.style.cursor = 'pointer';
      const open = () => showTip(ch, `<b>${nameOf(i)}</b><br>FSA reported ${pct(o.fsa)} · rule ${pct(o.share)}`, X(o.fsa), Y(o.share));
      c.addEventListener('pointerenter', open); c.addEventListener('focus', open); c.addEventListener('pointerleave', () => hideTip(ch)); c.addEventListener('blur', () => hideTip(ch));
      c.addEventListener('click', () => { S.c = S.c === i ? -1 : i; changed(); });
    });
    ch.svg.setAttribute('aria-label', `Scatter of the 12 counties: FSA reported share against the rule's flagged share at ${S.T} dB; correlation ${R.r.toFixed(2)}`);
  }

  /* ---------- 2 · the sweep, normal to extreme ---------- */
  const GRID = [...Array(16).keys()].map(i => i * .02).concat([.35, .4, .45, .5, .55, .6, .65, .7, .75, .8, .85, .9]);
  let sweep = null, token = 0;
  function runSweep() {
    const my = ++token, P = poolFor(S.c), r = E.rng(S.s), pts = [];
    let i = 0;
    $('sx-sweep-c').style.opacity = .45;
    $('sx-live').classList.add('busy');
    const step = () => {
      if (my !== token) return;
      const t0 = performance.now();
      while (i < GRID.length && performance.now() - t0 < 24) { pts.push(E.sweepPoint(P, D, r, GRID[i], S.n, S.T, S.o, S.r)); i++; }
      if (i < GRID.length) return void setTimeout(step, 0);
      const mine = E.sweepPoint(P, D, E.rng(S.s + 7), S.u / 100, S.n, S.T, S.o, S.r);
      sweep = { pts, mine, brk: E.breakPoint(pts), P };
      $('sx-sweep-c').style.opacity = 1;
      drawSweep();
    };
    step();
  }
  function drawSweep() {
    if (!sweep) return;
    const { pts, mine, brk } = sweep, ch = chartOf('sx-sweep-c'), zoom = !!S.z;
    const h = Math.min(420, Math.max(280, ch.w.clientWidth * .66)), { W, H } = frame(ch, h), pl = 58, pr = 16, pt = 14, pb = 42;
    const mx = zoom ? .25 : .9, X = v => pl + (W - pl - pr) * v / mx, Y = v => pt + (H - pt - pb) * (1 - Math.min(v, mx) / mx);
    const g = mk('g', {}, ch.svg), step = zoom ? .05 : W < 460 ? .2 : .1;
    axes(g, pl, pr, pt, pb, W, H, ticks(mx, step), ticks(mx, step), v => Math.round(v * 100) + '%', v => Math.round(v * 100) + '%', 'Truly unplanted (share of the area’s acres)', 'Rule’s estimate');
    // the 2026 range of the 12 counties, and the 2019 flood
    const lo = Math.min(...C.map(c => c.fsa)), hi = Math.max(...C.map(c => c.fsa));
    mk('rect', { x: X(lo), y: pt, width: Math.max(2, X(hi) - X(lo)), height: H - pt - pb, fill: '#3a3a3c', 'fill-opacity': .7 }, g);
    txt(g, X(lo) + 4, pt + 13, zoom && W >= 460 ? '2026: the 12 counties' : '2026', { fill: GREY, 'font-size': 11.5 });
    if (!zoom) { mk('line', { x1: X(.69), x2: X(.69), y1: pt, y2: H - pb, stroke: GREY, 'stroke-dasharray': '2 4' }, g); txt(g, X(.69) - 5, pt + 13, (W < 460 ? '2019 flood' : '2019 flood: up to 69%'), { fill: GREY, 'font-size': 11.5, 'text-anchor': 'end' }); }
    mk('line', { x1: X(0), y1: Y(0), x2: X(mx), y2: Y(mx), stroke: INK, 'stroke-dasharray': '5 5', 'stroke-width': 1.2 }, g);
    const vis = pts.filter(p => p.truth <= mx + .03);
    // 5-95% band and line of the neighbor rule
    const up = vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.nbHi).toFixed(1)}`), dn = vis.slice().reverse().map(p => `${X(p.truth).toFixed(1)},${Y(p.nbLo).toFixed(1)}`);
    mk('polygon', { points: up.concat(dn).join(' '), fill: BAND }, g);
    mk('polyline', { points: vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.ab).toFixed(1)}`).join(' '), fill: 'none', stroke: S2, 'stroke-width': 2, 'stroke-dasharray': '1 0' }, g);
    mk('polyline', { points: vis.map(p => `${X(p.truth).toFixed(1)},${Y(p.nb).toFixed(1)}`).join(' '), fill: 'none', stroke: S1, 'stroke-width': 3, 'stroke-linejoin': 'round' }, g);
    if (brk && brk.truth <= mx) {
      mk('line', { x1: X(brk.truth), x2: X(brk.truth), y1: pt, y2: H - pb, stroke: S1, 'stroke-dasharray': '4 4', 'stroke-width': 1.4 }, g);
      txt(g, X(brk.truth) + 6, pt + 30, (W < 460 ? 'breaks: ' : 'stops following the truth: ') + pct(brk.truth), { fill: S1, 'font-size': 12, 'font-weight': 600 });
    }
    if (mine.truth <= mx) { mk('circle', { cx: X(mine.truth), cy: Y(mine.nb), r: 6.5, fill: '#1d1d1f', stroke: INK, 'stroke-width': 2.4 }, g); }
    // hover: nearest simulated point
    const hit = mk('rect', { x: pl, y: pt, width: W - pl - pr, height: H - pt - pb, fill: 'transparent' }, g);
    const dot = mk('circle', { r: 5, fill: S1, stroke: '#1d1d1f', 'stroke-width': 2, opacity: 0, 'pointer-events': 'none' }, g);
    const move = e => {
      const b = ch.svg.getBoundingClientRect(), x = (e.clientX - b.left) * W / b.width, t = (x - pl) / (W - pl - pr) * mx;
      let best = vis[0]; for (const p of vis) if (Math.abs(p.truth - t) < Math.abs(best.truth - t)) best = p;
      dot.setAttribute('cx', X(best.truth)); dot.setAttribute('cy', Y(best.nb)); dot.setAttribute('opacity', 1);
      showTip(ch, `<b>${pct(best.truth)} truly unplanted</b><br>Neighbor rule ${pct(best.nb)} <span style="opacity:.7">(5–95%: ${pct(best.nbLo)}–${pct(best.nbHi)})</span><br>Fixed-level rule ${pct(best.ab)}`, X(best.truth), Y(best.nb));
    };
    hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move);
    hit.addEventListener('pointerleave', () => { dot.setAttribute('opacity', 0); hideTip(ch); });
    ch.svg.setAttribute('aria-label', `Line chart from 0 to 90 percent truly unplanted: the neighbor rule's estimate stays between ${pct(Math.min(...pts.map(p => p.nb)))} and ${pct(Math.max(...pts.map(p => p.nb)))}; ${brk ? 'it falls more than 5 points below the truth at about ' + pct(brk.truth) + ' unplanted' : 'it never falls more than 5 points below the truth'}`);
    $('sx-sweep-k').innerHTML = `<span><i style="background:${S1}"></i>Neighbor rule: average, with the 5–95% spread of single areas</span><span><i style="background:${S2}"></i>Fixed-level rule</span><span><i style="background:none;border:1.5px dashed ${INK}"></i>Perfect estimate</span><span><i style="background:#1d1d1f;border:2px solid ${INK};border-radius:50%"></i>Your “truly unplanted” setting</span>`;
    const p0 = pts[0];
    $('sx-sweep-t').innerHTML = brk
      ? `With a <b>${S.T} dB</b> threshold on ${nameOf(S.c)}, the neighbor rule’s average estimate falls more than 5 points below the truth once about <b>${pct(brk.truth, 0)}</b> of the area’s acres are unplanted. In 2026 the 12 counties were between ${pct(lo, 0)} and ${pct(hi, 0)} (FSA).`
      : `With a <b>${S.T} dB</b> threshold on ${nameOf(S.c)}, the neighbor rule’s average estimate never falls more than 5 points below the truth, anywhere from 0 to 90% unplanted.`;
    $('sx-sweep-r').innerHTML =
      `<div><b>${pct(p0.nb)}</b><span>flagged when nothing is unplanted: the false-alarm floor</span></div>` +
      `<div><b>${brk ? pct(brk.truth, 0) : 'never'}</b><span>truly unplanted at which the rule stops following the truth</span></div>` +
      `<div><b>${pct(mine.nb)}</b><span>rule’s estimate at ${S.u}% unplanted (truth ${pct(mine.truth)}); single areas range ${pct(mine.nbLo)}–${pct(mine.nbHi)}</span></div>`;
    drawLive();
  }


  /* ---------- the glance strip at the top of the controls: the numbers every slider moves, so a change is seen where the
     slider is (the cards are often off screen, above all on a phone, where the controls sit above the charts) ---------- */
  function drawLive() {
    if (!sweep) return;
    const { mine, brk } = sweep, el = $('sx-live'), vals = {
      nb: pct(mine.nb), rg: `${pct(mine.nbLo, 0)}–${pct(mine.nbHi, 0)}`, ab: pct(mine.ab), bk: brk ? pct(brk.truth, 0) : 'never'
    };
    el.classList.remove('busy');
    for (const k in vals) {
      const d = el.querySelector(`[data-k=${k}]`), b = d.querySelector('b');
      if (b.textContent !== vals[k]) { const first = b.textContent === '–'; b.textContent = vals[k]; if (!first) { d.classList.remove('flash'); void d.offsetWidth; d.classList.add('flash'); } }
    }
    el.querySelector('[data-k=nb] span').textContent = `neighbor rule’s estimate (truth ${pct(mine.truth)})`;
  }

  /* ---------- 3 · one simulated area ---------- */
  let cellNo = 0;
  function drawCell() {
    const ch = chartOf('sx-cell-c'), P = poolFor(S.c);
    const cell = E.scoreCell(P, D, E.rng(S.s * 1000 + cellNo), S.u / 100, S.n, S.T, S.o);
    const h = Math.min(320, Math.max(230, ch.w.clientWidth * .5)), { W, H } = frame(ch, h), pl = 54, pr = 12, pt = 12, pb = 42;
    const lo = -10, hi = 6, bw = .5, nb = Math.round((hi - lo) / bw), cnt = [new Float64Array(nb), new Float64Array(nb)];
    for (let i = 0; i < cell.hv.length; i++) {
      const x = cell.hv[i] - cell.m, b = clamp(Math.floor((x - lo) / bw), 0, nb - 1);
      cnt[cell.isU[i]][b]++;
    }
    const my = Math.max(4, ...Array.from({ length: nb }, (_, i) => cnt[0][i] + cnt[1][i])), top = Math.ceil(my / 5) * 5 || 5;
    const g = mk('g', {}, ch.svg), X = v => pl + (W - pl - pr) * (v - lo) / (hi - lo), Y = v => pt + (H - pt - pb) * (1 - v / top);
    axes(g, pl, pr, pt, pb, W, H, [-10, -8, -6, -4, -2, 0, 2, 4, 6].map(v => ({ v, f: (v - lo) / (hi - lo) })), ticks(top, top <= 20 ? 5 : top <= 50 ? 10 : 20), v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v), v => v, 'Field’s July echo vs. the median of its area (dB)', 'Fields');
    mk('rect', { x: pl, y: pt, width: X(-S.T) - pl, height: H - pt - pb, fill: BAND }, g);
    for (let b = 0; b < nb; b++) {
      const x = X(lo + b * bw) + .5, w = Math.max(1, X(lo + (b + 1) * bw) - X(lo + b * bw) - 1);
      const y0 = H - pb, h0 = (H - pt - pb) * cnt[0][b] / top, h1 = (H - pt - pb) * cnt[1][b] / top;
      if (h0) mk('rect', { x, y: y0 - h0, width: w, height: h0, fill: '#3e6a99' }, g);
      if (h1) mk('rect', { x, y: y0 - h0 - h1, width: w, height: h1, fill: S2 }, g);
    }
    mk('line', { x1: X(-S.T), x2: X(-S.T), y1: pt, y2: H - pb, stroke: S1, 'stroke-width': 2 }, g);
    txt(g, X(-S.T) - 6, pt + 14, `flagged: more than ${S.T} dB below`, { fill: S1, 'font-size': 12, 'font-weight': 600, 'text-anchor': 'end' });
    /* for the model diagram (js/3d/simtree.js): this area and its settings. Read only: nothing there feeds back into the page */
    window.SimLast = { hv: cell.hv, isU: cell.isU, m: cell.m, off: cell.off, T: S.T, u: S.u, r: S.r, pool: nameOf(S.c) };
    window.dispatchEvent(new Event('sim:cell'));
    const k = cell.isU.reduce((s, v) => s + v, 0);
    ch.svg.setAttribute('aria-label', `Histogram of ${S.n} simulated fields' July echo against their area's median; ${k} are unplanted; the rule flags ${pct(cell.nb)} of the acres, truth ${pct(cell.truth)}`);
    $('sx-cell-t').innerHTML = `A simulated area of <b>${S.n} fields</b> from ${nameOf(S.c)} with <b>${S.u}%</b> of them unplanted. Blue fields were planted, purple ones were not. Fields left of the line are flagged.`;
    $('sx-cell-r').innerHTML =
      `<div><b>${pct(cell.truth)}</b><span>truly unplanted (share of the area’s acres; ${k} of ${S.n} fields)</span></div>` +
      `<div><b>${pct(cell.nb)}</b><span>neighbor rule’s estimate for this area</span></div>` +
      `<div><b>${pct(cell.ab)}</b><span>fixed-level rule’s estimate (${S.o}× area differences, this area’s offset ${cell.off >= 0 ? '+' : '−'}${Math.abs(cell.off).toFixed(1)} dB)</span></div>`;
  }

  /* ---------- wiring ---------- */
  let timer = 0, sweepTimer = 0;
  function changed(sweepToo = true) {
    outs(); save(); drawReal(); drawCell();
    clearTimeout(sweepTimer);
    if (sweepToo) sweepTimer = setTimeout(runSweep, 120);
  }
  const onInput = (k, conv) => e => { S[k] = conv(e.target.value); outs(); clearTimeout(timer); timer = setTimeout(() => { changed(); }, 60); };
  $('i-T').addEventListener('input', onInput('T', parseFloat));
  $('i-u').addEventListener('input', e => { S.u = parseInt(e.target.value, 10); outs(); save(); clearTimeout(timer); timer = setTimeout(() => { drawCell(); if (sweep) { sweep.mine = E.sweepPoint(poolFor(S.c), D, E.rng(S.s + 7), S.u / 100, S.n, S.T, S.o, S.r); drawSweep(); } }, 40); });
  $('i-n').addEventListener('input', onInput('n', v => parseInt(v, 10)));
  $('i-c').addEventListener('change', e => { S.c = parseInt(e.target.value, 10); changed(); });
  $('i-o').addEventListener('input', onInput('o', parseFloat));
  $('i-r').addEventListener('input', onInput('r', v => parseInt(v, 10)));
  $('i-s').addEventListener('change', e => { S.s = clamp(parseInt(e.target.value, 10) || DEF.s, 1, 999999); cellNo = 0; changed(); });
  $('b-new').addEventListener('click', () => { S.s = 1 + Math.floor(Math.random() * 999998); $('i-s').value = S.s; cellNo = 0; changed(); });
  $('b-reset').addEventListener('click', () => { Object.assign(S, DEF); cellNo = 0; changed(); });
  $('b-cell').addEventListener('click', () => { cellNo++; drawCell(); });
  $('z-full').addEventListener('click', () => { S.z = 0; outs(); save(); drawSweep(); });
  $('z-zoom').addEventListener('click', () => { S.z = 1; outs(); save(); drawSweep(); });
  document.querySelectorAll('.sx-chip').forEach(b => b.addEventListener('click', () => { S.T = +b.getAttribute('data-T'); changed(); }));
  document.querySelectorAll('.sx-pre button').forEach(b => b.addEventListener('click', () => {
    const p = b.dataset.pre; cellNo = 0;
    if (p === 'normal') { S.u = 5; S.c = -1; } else if (p === 'bad') { S.u = 15; S.c = -1; } else if (p === 'flood') { S.u = 50; S.c = -1; }
    else { S.c = C.findIndex(c => c.fips === '38021'); S.u = 10; }
    changed();
  }));
  let rw = 0;
  new ResizeObserver(() => { const w = $('sx-sweep-c').clientWidth; if (w && Math.abs(w - rw) > 2) { rw = w; drawReal(); drawSweep(); drawCell(); } }).observe($('sx-sweep-c'));
  outs(); drawReal(); drawCell(); runSweep();
})();
