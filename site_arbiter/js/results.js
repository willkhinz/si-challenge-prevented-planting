/* The county swipe map, the county list, three charts and the flood-year tabs. Used by results.html (map, list, charts
   B and A) and beyond.html (chart D, flood-year tabs): each part runs only where its elements are on the page.
   Data: assets/data.js (window.PP_DATA) and assets/atlas.js (window.PP_ATLAS), both written by scripts/46_site_assets.py. */
(() => {
  const D = window.PP_DATA, A = window.PP_ATLAS, NS = 'http://www.w3.org/2000/svg', $ = id => document.getElementById(id);
  const CS = getComputedStyle(document.documentElement), cv = v => CS.getPropertyValue(v).trim();
  const S1 = cv('--s1'), S2 = cv('--s2'), INK = cv('--ink'), GREY = cv('--grey');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const RAMP = ['#16283d', '#1b3d63', '#1d5490', '#1d6fd0', '#0a84ff', '#3ea8ff', '#8fd8ff'];   // dim -> bright on the black page
  const pct = v => v === 0 ? '0%' : (v * 100).toFixed(1) + '%';
  const corr = (x, y) => { const n = x.length, mx = x.reduce((a, b) => a + b) / n, my = y.reduce((a, b) => a + b) / n; let sxy = 0, sxx = 0, syy = 0; for (let i = 0; i < n; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) ** 2; syy += (y[i] - my) ** 2; } return sxy / Math.sqrt(sxx * syy); };
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };

  /* ---------------- county swipe map ---------------- */
  if ($('mapwrap')) {
  const MODES = {
    n26: { key: 'n26', est: 'nisar', estName: 'NISAR estimate', short: 'NISAR', cuts: [.005, .01, .02, .04, .08, .12], axisMax: .16, frameLabel: 'NISAR area' },
    s19: { key: 's19', est: 'radar', estName: 'Sentinel-1 estimate', short: 'Sentinel-1', cuts: [.05, .1, .2, .3, .4, .5], axisMax: .7, frameLabel: 'Region' }
  };
  let mode = MODES.n26, sel = null, split = .5;
  const svg = $('cmap'); svg.setAttribute('viewBox', `0 0 ${A.w} ${A.h}`);
  const bin = v => { let i = 0; while (i < mode.cuts.length && v >= mode.cuts[i]) i++; return i; };
  const pl = [], pr = [];
  A.counties.forEach((c, i) => {
    const a = mk('path', { d: c.d, stroke: '#000', 'stroke-width': .8 }), b = a.cloneNode();
    $('gL').appendChild(a); $('gR').appendChild(b); pl.push(a); pr.push(b);
    mk('path', { d: c.d, 'data-i': i }, $('gHit'));
  });
  A.states.forEach(s => mk('path', { d: s.d }, $('gStates')));
  A.frames.forEach(f => mk('path', { d: f.d }, $('gFrames')));
  const paint = () => A.counties.forEach((c, i) => { const d = c[mode.key]; pl[i].setAttribute('fill', d ? RAMP[bin(d.fsa)] : 'url(#hatch)'); pr[i].setAttribute('fill', d ? RAMP[bin(d[mode.est])] : 'url(#hatch)'); });
  const legend = () => { $('ramp').innerHTML = RAMP.map(c => `<i style="background:${c}"></i>`).join(''); $('rampl').innerHTML = ['0', ...mode.cuts.map(v => (v * 100) + '%')].map(t => `<span>${t}</span>`).join(''); };
  const nums = () => {
    const C = A.counties.filter(c => c[mode.key]);
    if (mode.key === 'n26') {
      const ac = C.reduce((s, c) => s + c.n26.nisar * c.n26.acres, 0), fa = C.reduce((s, c) => s + c.n26.fsa * c.n26.acres, 0);
      $('nums').innerHTML = `<div><b>${corr(C.map(c => c.n26.fsa), C.map(c => c.n26.nisar)).toFixed(2)}</b><span>correlation with FSA, ${C.length} counties</span></div><div><b>${Math.round(ac / 1e3)}k</b><span>acres estimated unplanted</span></div><div><b>${Math.round(fa / 1e3)}k</b><span>acres FSA reported</span></div>`;
    } else {
      const by = {}; C.forEach(c => { (by[c.s19.region] ??= []).push(c); });
      const nm = { '171D066': '10 SD counties', '070D067': '5 SD counties', '105A024': '24 MN + SD counties' };
      $('nums').innerHTML = Object.entries(by).map(([k, v]) => `<div><b>${corr(v.map(c => c.s19.fsa), v.map(c => c.s19.radar)).toFixed(2)}</b><span>r, ${nm[k] || k}</span></div>`).join('');
    }
  };
  const show = i => {
    sel = i; const c = A.counties[i], d = c[mode.key]; $('selp').setAttribute('d', c.d);
    document.querySelectorAll('#tb tr').forEach(r => r.classList.toggle('on', +r.dataset.i === i));
    if (!d) { $('sel').innerHTML = `<p class="cname">${c.name}</p><p class="cmeta">${c.st} · not in this test</p><p class="empty">Outside the ${mode.key === 'n26' ? '97 counties I ran NISAR on' : 'three Sentinel-1 regions'}.</p>`; return; }
    const diff = (d[mode.est] - d.fsa) * 100;
    $('sel').innerHTML = `<p class="cname">${c.name} County</p><p class="cmeta">${c.st} · ${mode.key === 'n26' ? 'NISAR area ' + d.frame + ' · ' + Math.round(d.acres / 1e3) + 'k corn + soybean acres' : 'Sentinel-1 region ' + d.region}</p>
      <div class="cpair"><div><b>${pct(d.fsa)}</b><span>FSA reported</span></div><div><b class="e">${pct(d[mode.est])}</b><span>${mode.estName}</span></div></div>
      <p class="cnote">${Math.abs(diff).toFixed(1)} points ${diff >= 0 ? 'above' : 'below'} the report.${mode.key === 'n26' ? ` About ${Math.round(Math.abs(d.nisar - d.fsa) * d.acres).toLocaleString()} acres apart.` : ` USDA's crop map: ${pct(d.cdl)} fallow.`}</p>
      ${c.n26 ? `<p class="cnote"><a class="chev" href="counties.html?c=${c.fips}">${c.name} County up close: every model, the data and every field</a></p>` : ''}`;
  };
  const table = () => {
    const k = mode.key, st = $('stf').value, s = $('sort').value;
    const rows = A.counties.map((c, i) => ({ c, i, d: c[k] })).filter(r => r.d && (!st || r.c.st === st));
    rows.sort(s === 'name' ? (a, b) => a.c.name.localeCompare(b.c.name) : s === 'miss' ? (a, b) => Math.abs(b.d[mode.est] - b.d.fsa) - Math.abs(a.d[mode.est] - a.d.fsa) : (a, b) => b.d.fsa - a.d.fsa);
    const X = v => Math.min(100, v / mode.axisMax * 100);
    $('axis').innerHTML = [0, .25, .5, .75, 1].map(t => `<span>${Math.round(t * mode.axisMax * 100)}%</span>`).join('');
    $('frh').textContent = mode.frameLabel; $('eh').textContent = mode.short; $('ekey').textContent = mode.estName;
    $('tb').innerHTML = rows.map(({ c, i, d }) => { const a = X(d.fsa), b = X(d[mode.est]);
      return `<tr data-i="${i}" tabindex="0" aria-label="${c.name} ${c.st}: FSA ${pct(d.fsa)}, estimate ${pct(d[mode.est])}"><td>${c.name}</td><td class="st">${c.st}</td><td class="fr">${d.frame || d.region}</td><td class="n">${pct(d.fsa)}</td><td class="n">${pct(d[mode.est])}</td><td class="bar"><div class="track"><i class="ln" style="left:${Math.min(a, b)}%;width:${Math.abs(a - b)}%"></i><i class="p e" style="left:${b}%"></i><i class="p f" style="left:${a}%"></i></div></td></tr>`; }).join('');
    if (sel != null) document.querySelectorAll('#tb tr').forEach(r => r.classList.toggle('on', +r.dataset.i === sel));
  };
  const toMap = () => $('mapwrap').scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' });
  $('tb').addEventListener('click', e => { const r = e.target.closest('tr'); if (r) { show(+r.dataset.i); toMap(); } });
  $('tb').addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.dataset.i) { e.preventDefault(); show(+e.target.dataset.i); } });
  $('sort').onchange = $('stf').onchange = table;
  document.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { const i = A.counties.findIndex(c => c.fips === b.dataset.go); if (mode.key !== 'n26') setMode('n26'); show(i); });
  const wrap = $('mapwrap'), tip = $('tip'), H = $('gHit');
  H.addEventListener('pointermove', e => { const i = e.target.getAttribute('data-i'); if (i == null) return; const c = A.counties[i], d = c[mode.key], r = wrap.getBoundingClientRect();
    tip.innerHTML = d ? `<b>${c.name}, ${c.st}</b><br>FSA ${pct(d.fsa)} · ${mode.short} ${pct(d[mode.est])}` : `<b>${c.name}, ${c.st}</b><br>not in this test`;
    tip.style.left = (e.clientX - r.left) + 'px'; tip.style.top = (e.clientY - r.top) + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip); });
  H.addEventListener('pointerleave', () => tip.style.opacity = 0);
  H.addEventListener('click', e => { const i = e.target.getAttribute('data-i'); if (i != null) show(+i); });
  const knob = $('knob');
  const setSplit = v => { split = Math.max(0, Math.min(1, v)); const x = split * A.w; $('clipLr').setAttribute('width', x); $('clipRr').setAttribute('x', x);
    knob.style.left = (split * 100) + '%'; knob.setAttribute('aria-valuenow', Math.round(split * 100)); $('tagL').style.opacity = split < .2 ? 0 : 1; $('tagR').style.opacity = split > .8 ? 0 : 1; };
  let drag = false;
  knob.addEventListener('pointerdown', e => { drag = true; knob.setPointerCapture(e.pointerId); });
  knob.addEventListener('pointermove', e => { if (!drag) return; const r = wrap.getBoundingClientRect(); setSplit((e.clientX - r.left) / r.width); });
  knob.addEventListener('pointerup', () => drag = false);
  knob.addEventListener('pointercancel', () => drag = false);
  knob.addEventListener('keydown', e => { const s = { ArrowLeft: -.05, ArrowRight: .05, ArrowDown: -.05, ArrowUp: .05 }[e.key]; if (s) { e.preventDefault(); setSplit(split + s); } if (e.key === 'Home') { e.preventDefault(); setSplit(0); } if (e.key === 'End') { e.preventDefault(); setSplit(1); } });
  $('frames').onchange = e => $('gFrames').style.display = e.target.checked ? '' : 'none';
  const setMode = k => { mode = MODES[k]; $('m26').setAttribute('aria-pressed', k === 'n26'); $('m19').setAttribute('aria-pressed', k === 's19');
    $('tagR').textContent = mode.estName; $('frames').closest('label').style.visibility = k === 'n26' ? 'visible' : 'hidden';
    if (k !== 'n26') { $('frames').checked = false; $('gFrames').style.display = 'none'; }
    paint(); legend(); nums(); table(); if (sel != null) show(sel); };
  $('m26').onclick = () => setMode('n26'); $('m19').onclick = () => setMode('s19');
  setSplit(.5); setMode('n26');
  }

  /* ---------------- charts ---------------- */
  const T0 = Date.UTC(2026, 2, 1), T1 = Date.UTC(2026, 10, 1), tx = d => (Date.parse(d) - T0) / (T1 - T0);
  const fmtD = d => new Date(Date.parse(d)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).replace(' ', '\u00a0');   // a date never splits over two lines
  const MONTHS = ['Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct'];
  const txt = (p, x, y, s, a = {}) => { const e = mk('text', { x, y, ...a }, p); e.textContent = s; return e; };
  const frame = (id, W, H, m) => { const fig = $(id); return { fig, svg: fig.querySelector('svg'), tip: fig.querySelector('.tip'), W, H, m, iw: W - m.l - m.r, ih: H - m.t - m.b }; };
  const showTip = (f, html, vx, vy) => { const r = f.svg.getBoundingClientRect(), fr = f.fig.getBoundingClientRect(), k = r.width / f.W; f.tip.innerHTML = html; f.tip.style.left = (r.left - fr.left + vx * k) + 'px'; f.tip.style.top = (r.top - fr.top + vy * k) + 'px'; f.tip.style.opacity = 1; window.PPkeep && PPkeep(f.tip); };
  const hideTip = f => f.tip.style.opacity = 0;
  const grid = (f, g, ticks, y, fmt) => ticks.forEach(t => { mk('line', { x1: f.m.l, x2: f.W - f.m.r, y1: y(t), y2: y(t), stroke: '#2c2c2e' }, g); txt(g, f.m.l - 10, y(t) + 4, fmt(t), { 'text-anchor': 'end' }); });
  const line = (g, pts, c) => { mk('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), fill: 'none', stroke: c, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, g); pts.forEach(p => mk('circle', { cx: p[0], cy: p[1], r: 4.5, fill: c, stroke: '#1d1d1f', 'stroke-width': 2 }, g)); };
  const dtable = (id, head, rows) => $(id).innerHTML = `<table class="dtable"><thead><tr>${head.map((h, i) => `<th${i ? ' class="n"' : ''}>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td${i ? ' class="n"' : ''}>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  const months = (g, f, x) => MONTHS.forEach((m, i) => txt(g, x(`2026-${String(i + 3).padStart(2, '0')}-01`), f.H - 8, m));
  const crosshair = (f, onMove) => { const hair = mk('line', { y1: f.m.t, y2: f.H - f.m.b, stroke: INK, opacity: 0 }, f.svg), hit = mk('rect', { x: f.m.l - 20, y: f.m.t, width: f.iw + 40, height: f.ih, fill: 'transparent' }, f.svg);
    hit.addEventListener('pointermove', e => { const r = f.svg.getBoundingClientRect(), vx = (e.clientX - r.left) * f.W / r.width, x = onMove(vx); hair.setAttribute('x1', x); hair.setAttribute('x2', x); hair.setAttribute('opacity', .25); });
    hit.addEventListener('pointerleave', () => { hideTip(f); hair.setAttribute('opacity', 0); }); };

  // B: how early
  if ($('cB')) { const f = frame('cB', 920, 300, { l: 44, r: 110, t: 14, b: 30 }), g = mk('g', {}, f.svg);
    const x = d => f.m.l + tx(d) * f.iw, y = v => f.m.t + (1 - (v - .4) / .6) * f.ih;
    grid(f, g, [.4, .6, .8, 1], y, t => t.toFixed(1)); months(g, f, x);
    const fx = x('2026-08-12'); mk('line', { x1: fx, x2: fx, y1: f.m.t, y2: f.H - f.m.b, stroke: INK, 'stroke-dasharray': '3 4' }, g); txt(g, fx + 6, f.m.t + 12, 'FSA first release, Aug 12', { fill: INK });
    const mon = { Jun: '06', Jul: '07', Oct: '10' }, d97 = r => { const [m, dd] = r.cutoff.split(' '); return `2026-${mon[m]}-${dd.padStart(2, '0')}`; };
    const P12 = D.early12.map(r => ({ d: r.cutoff, r: r.r, n: '12 counties', c: S1 })), P97 = D.early97.map(r => ({ d: d97(r), r: r.r, n: '97 counties', c: S2 }));
    line(g, P97.map(p => [x(p.d), y(p.r)]), S2); line(g, P12.map(p => [x(p.d), y(p.r)]), S1);
    txt(g, x(P12.at(-1).d) + 10, y(P12.at(-1).r) + 4, '12 counties', { class: 'lab', fill: S1 }); txt(g, x(P97.at(-1).d) + 10, y(P97.at(-1).r) + 4, '97 counties', { class: 'lab', fill: S2 });
    [...P12, ...P97].forEach(p => { const h = mk('circle', { cx: x(p.d), cy: y(p.r), r: 14, fill: 'transparent' }, f.svg);
      h.addEventListener('pointerenter', () => showTip(f, `<i style="background:${p.c}"></i><b>${p.n}</b><br>radar up to ${fmtD(p.d)}: correlation ${p.r.toFixed(2)}`, x(p.d), y(p.r))); h.addEventListener('pointerleave', () => hideTip(f)); });
    dtable('tB', ['Radar up to', 'Model', 'Correlation with FSA'], [...P12, ...P97].map(p => [fmtD(p.d), p.n, p.r.toFixed(2)])); }

  // A: L vs C by pass
  if ($('cA')) { const f = frame('cA', 920, 340, { l: 44, r: 110, t: 14, b: 30 }), g = mk('g', {}, f.svg);
    const x = d => f.m.l + tx(d) * f.iw, y = v => f.m.t + (1 - v) * f.ih;
    grid(f, g, [0, .25, .5, .75, 1], y, t => t.toFixed(2)); months(g, f, x);
    mk('line', { x1: f.m.l, x2: f.W - f.m.r, y1: y(.5), y2: y(.5), stroke: GREY, 'stroke-dasharray': '4 4' }, g);
    txt(g, f.W - f.m.r + 8, y(.5) + 4, 'no difference'); txt(g, f.W - f.m.r + 8, y(.9), 'stronger echo'); txt(g, f.W - f.m.r + 8, y(.1), 'weaker echo');
    const L = D.lvc_timeline.filter(r => r.sensor.startsWith('NISAR')), C = D.lvc_timeline.filter(r => r.sensor.startsWith('Sentinel'));
    line(g, C.map(r => [x(r.date), y(r.auc)]), S2); line(g, L.map(r => [x(r.date), y(r.auc)]), S1);
    const m23 = L.find(r => r.date === '2026-05-23'), j22 = L.find(r => r.date === '2026-07-22');
    txt(g, x(m23.date) - 8, y(m23.auc) - 10, 'May 23: soaked', { class: 'lab', fill: S1, 'text-anchor': 'end' });
    txt(g, x(j22.date) + 10, y(j22.auc) + 18, 'Jul 22: less crop', { class: 'lab', fill: S1 });
    txt(g, x(L.at(-1).date) + 8, y(L.at(-1).auc) + 4, 'NISAR', { class: 'lab', fill: S1 }); txt(g, x(C.at(-1).date) + 8, y(C.at(-1).auc) + 4, 'Sentinel-1', { class: 'lab', fill: S2 });
    const near = (arr, t) => arr.reduce((a, b) => Math.abs(Date.parse(b.date) - t) < Math.abs(Date.parse(a.date) - t) ? b : a);
    crosshair(f, vx => { const t = T0 + (vx - f.m.l) / f.iw * (T1 - T0), a = near(L, t), b = near(C, t);
      showTip(f, `<i style="background:${S1}"></i>NISAR ${fmtD(a.date)}: ${a.auc.toFixed(2)}<br><i style="background:${S2}"></i>Sentinel-1 ${fmtD(b.date)}: ${b.auc.toFixed(2)}`, x(a.date), Math.min(y(a.auc), y(b.auc))); return x(a.date); });
    dtable('tA', ['Date', 'Satellite', 'Score (AUC)'], D.lvc_timeline.map(r => [fmtD(r.date), r.sensor, r.auc.toFixed(2)])); }

  // D: forecast by year
  if ($('cD')) { const f = frame('cD', 920, 320, { l: 52, r: 110, t: 14, b: 30 }), g = mk('g', {}, f.svg);
    const Y = D.forecast, n = Y.length, x = i => f.m.l + i / (n - 1) * f.iw, y = v => f.m.t + (1 - v / 6) * f.ih;
    grid(f, g, [0, 2, 4, 6], y, t => t + 'M'); Y.forEach((r, i) => txt(g, x(i), f.H - 8, r.year, { 'text-anchor': 'middle' }));
    const S = [['history', S2, 'Past years'], ['forecast', S1, 'Forecast'], ['fsa', INK, 'FSA']];
    S.forEach(([k, c]) => line(g, Y.map((r, i) => [x(i), y(r[k])]), c));
    const ends = S.map(([k, c, lab]) => ({ c, lab, v: y(Y.at(-1)[k]) })).sort((a, b) => a.v - b.v); ends.forEach((e, i) => { if (i && e.v - ends[i - 1].v < 16) e.v = ends[i - 1].v + 16; });
    ends.forEach(e => txt(g, x(n - 1) + 12, e.v + 4, e.lab, { class: 'lab', fill: e.c }));
    crosshair(f, vx => { const i = Math.max(0, Math.min(n - 1, Math.round((vx - f.m.l) / f.iw * (n - 1)))), d = Y[i];
      showTip(f, `<b>${d.year}</b><br><i style="background:${INK}"></i>FSA ${d.fsa.toFixed(2)}M<br><i style="background:${S1}"></i>Forecast ${d.forecast.toFixed(2)}M<br><i style="background:${S2}"></i>Past years ${d.history.toFixed(2)}M`, x(i), Math.min(y(d.fsa), y(d.forecast), y(d.history))); return x(i); });
    dtable('tD', ['Year', 'FSA', 'Forecast', 'Past years'], Y.map(d => [d.year, d.fsa.toFixed(2) + 'M', d.forecast.toFixed(2) + 'M', d.history.toFixed(2) + 'M'])); }

  /* ---------------- flood-year tabs ---------------- */
  const tabs = [...document.querySelectorAll('[role=tab]')];
  const pick = t => { tabs.forEach(b => { const on = b === t; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; $(b.getAttribute('aria-controls')).hidden = !on; }); };
  tabs.forEach((t, i) => { t.addEventListener('click', () => pick(t)); t.addEventListener('keydown', e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const n = tabs[(i + d + tabs.length) % tabs.length]; pick(n); n.focus(); } }); });
})();
