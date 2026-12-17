/* "Inside the model": follow one real Dickey County field through the model (what it sees, what one tree asks, how
   the 400 trees' votes add up), and a heat map of what the trees ask about most.
   Data: assets/model.js (window.PP_MODEL), written by scripts/54_model_assets.py. */
(() => {
  const M = window.PP_MODEL, NS = 'http://www.w3.org/2000/svg', $ = id => document.getElementById(id);
  if (!M || !$('model')) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const LEAF = '#30d158', SOIL = '#64d2ff', VOTE = '#2997ff', RULE = 'rgba(255,255,255,.14)', DIM = '#86868b', TXT = '#f5f5f7';
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  // text colour goes in style, so the stylesheet's default chart grey can't override it
  const txt = (p, x, y, s, a = {}) => { const { fill, ...rest } = a, e = mk('text', { x, y, ...rest }, p); if (fill) e.style.fill = fill; e.textContent = s; return e; };
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov'];
  const fmtD = d => { const [, m, dd] = d.split('-'); return `${MON[+m - 1]}\u00a0${+dd}`; };   // no-break space: a date never splits over two lines
  const pct = v => v < .01 ? 'under 1%' : v > .99 ? 'over 99%' : Math.round(v * 100) + '%';
  const pct1 = v => (v * 100).toFixed(1) + '%';
  const dB = (v, signed) => (signed && v > 0 ? '+' : '') + v.toFixed(1).replace('-', '−') + '\u00a0dB';
  const T0 = Date.UTC(2026, 2, 1), T1 = Date.UTC(2026, 9, 25), tx = d => (Date.parse(d) - T0) / (T1 - T0);
  const NOTE = {
    unplanted: n => `${n.acres} acres. On Jun 30 the camera satellite saw it far behind its neighbors, one of the examples of "unplanted".`,
    planted: n => `${n.acres} acres. On Jun 30 it was as green as its neighbors: planted on time.`,
    hard: n => `${n.acres} acres. On Jun 30 the camera couldn't call it either way, so it was never an example.`
  };

  /* ---------- 1 · what it sees: leaf and soil echo vs the neighbors, every pass ---------- */
  const S = { W: 420, H: 250, l: 40, r: 14, t: 26, b: 26 };
  const sv = $('mdl-sees'), sx = d => S.l + tx(d) * (S.W - S.l - S.r);
  const LO = -6, HI = 7, sy = v => S.t + (1 - (Math.max(LO, Math.min(HI, v)) - LO) / (HI - LO)) * (S.H - S.t - S.b);
  const drawSees = n => {
    sv.innerHTML = '';
    [['2026-05-23', 'May 23'], ['2026-07-22', 'Jul 22']].forEach(([d, l]) => {
      mk('rect', { x: sx(d) - 9, y: S.t, width: 18, height: S.H - S.t - S.b, fill: 'rgba(41,151,255,.13)', rx: 4 }, sv);
      txt(sv, sx(d), S.t - 9, l, { 'text-anchor': 'middle', fill: VOTE, 'font-weight': 600 });
    });
    [-4, 0, 4].forEach(v => { mk('line', { x1: S.l, x2: S.W - S.r, y1: sy(v), y2: sy(v), stroke: v ? RULE : 'rgba(255,255,255,.45)', 'stroke-dasharray': v ? '' : '4 4' }, sv);
      txt(sv, S.l - 8, sy(v) + 4, v ? (v > 0 ? '+' : '−') + Math.abs(v) : '0', { 'text-anchor': 'end' }); });
    ['Apr', 'Jun', 'Aug', 'Oct'].forEach((m, i) => txt(sv, sx(`2026-${String(4 + i * 2).padStart(2, '0')}-01`), S.H - 6, m, { 'text-anchor': 'middle' }));
    [['soilR', SOIL], ['leafR', LEAF]].forEach(([k, c]) => {
      const pts = M.dates.map((d, i) => [d, n[k][i]]).filter(p => p[1] !== null);
      mk('path', { d: 'M' + pts.map(([d, v]) => `${sx(d).toFixed(1)},${sy(v).toFixed(1)}`).join('L'), fill: 'none', stroke: c, 'stroke-width': 2.4, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, sv);
      pts.forEach(([d, v]) => mk('circle', { cx: sx(d), cy: sy(v), r: 3.2, fill: c }, sv));
    });
    sv.setAttribute('aria-label', `This field's leaf and soil echo compared with its neighbors on every pass. May 23: leaf ${dB(n.leafR[6], 1)}; Jul 22: leaf ${dB(n.leafR[11], 1)}.`);
  };

  /* ---------- 2 · what one tree asks: the path through tree 1 of 400 ---------- */
  const tv = $('mdl-tree'), TD = M.depth, TW = 420, TH = 150;
  const nodeXY = (lvl, i) => [12 + (i + .5) * (TW - 24) / 2 ** lvl, 14 + lvl * (TH - 28) / TD];
  const drawTree = n => {
    tv.innerHTML = '';
    for (let l = 0; l < TD; l++) for (let i = 0; i < 2 ** l; i++) {
      const [x, y] = nodeXY(l, i);
      [0, 1].forEach(k => { const [cx, cy] = nodeXY(l + 1, i * 2 + k); mk('line', { x1: x, y1: y, x2: cx, y2: cy, stroke: RULE, 'stroke-width': 1 }, tv); });
    }
    for (let l = 0; l <= TD; l++) for (let i = 0; i < 2 ** l; i++) { const [x, y] = nodeXY(l, i); mk('circle', { cx: x, cy: y, r: l === TD ? 2 : 3, fill: '#48484a' }, tv); }
    let i = 0, pts = [nodeXY(0, 0)];
    n.path.forEach((s, l) => { i = i * 2 + (s.a === 'no' ? 1 : 0); pts.push(nodeXY(l + 1, i)); });
    const p = mk('path', { d: 'M' + pts.map(q => q.join(',')).join('L'), fill: 'none', stroke: VOTE, 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', class: 'mdl-draw' }, tv);
    pts.forEach((q, k) => mk('circle', { cx: q[0], cy: q[1], r: k === pts.length - 1 ? 6 : 4.5, fill: k === pts.length - 1 ? TXT : VOTE }, tv));
    txt(tv, nodeXY(0, 0)[0] - 12, 9, 'first question', { fill: DIM, 'text-anchor': 'end' });
    draw(p);
    const after = n.curve[0][1];
    $('mdl-path').innerHTML = n.path.map(s => {
      const rel = /R$/.test(s.fam);
      return `<li><span class="mdl-q">${s.q.replace(/([A-Z][a-z]{2}) (\d)/g, '$1\u00a0$2')}:</span> below ${dB(s.lt, rel)}? <b class="${s.a === 'yes' ? 'y' : 'n'}">${s.a === 'yes' ? 'Yes' : s.a === 'no' ? 'No' : 'No data'}</b>${s.v === null ? '' : ` <span class="mdl-v">(${dB(s.v, rel)})</span>`}</li>`;
    }).join('') + `<li class="end">This tree moves the chance from ${pct1(M.base)} to ${pct1(after)}.</li>`;
  };

  /* ---------- 3 · the vote adds up: the chance after 1, 2, ... 400 trees ---------- */
  const V = { W: 420, H: 250, l: 44, r: 16, t: 18, b: 30 };
  const vv = $('mdl-vote'), vx = k => V.l + k / M.trees * (V.W - V.l - V.r), vy = p => V.t + (1 - p) * (V.H - V.t - V.b);
  const drawVote = n => {
    vv.innerHTML = '';
    [0, .5, 1].forEach(p => { mk('line', { x1: V.l, x2: V.W - V.r, y1: vy(p), y2: vy(p), stroke: p === .5 ? 'rgba(255,255,255,.45)' : RULE, 'stroke-dasharray': p === .5 ? '4 4' : '' }, vv);
      txt(vv, V.l - 8, vy(p) + 4, Math.round(p * 100) + '%', { 'text-anchor': 'end' }); });
    [0, 100, 200, 300, 400].forEach(k => txt(vv, vx(k), V.H - 10, k, { 'text-anchor': 'middle' }));
    const pts = [[0, M.base], ...n.curve];
    const p = mk('path', { d: 'M' + pts.map(([k, v]) => `${vx(k).toFixed(1)},${vy(v).toFixed(1)}`).join('L'), fill: 'none', stroke: VOTE, 'stroke-width': 2.6, 'stroke-linejoin': 'round', class: 'mdl-draw' }, vv);
    mk('circle', { cx: vx(0), cy: vy(M.base), r: 4, fill: DIM }, vv);
    txt(vv, vx(0) + 8, vy(M.base) + (M.base < .5 ? -10 : 18), `start ${pct1(M.base)}`, { fill: DIM });
    const end = mk('circle', { cx: vx(M.trees), cy: vy(n.p), r: 6, fill: TXT, class: 'mdl-end' }, vv);
    draw(p, () => end.classList.add('on'));
    $('mdl-out').innerHTML = `<b>${pct(n.p)}</b> chance it was never planted`;
    vv.setAttribute('aria-label', `The chance this field was never planted, after each of the 400 trees: it starts at ${pct1(M.base)} and ends at ${pct(n.p)}.`);
  };

  // a line draws itself once the walk-through is on screen; until then it waits, hidden (its text is already in place)
  let seen = false; const waiting = [];
  const draw = (p, done) => {
    if (reduce || !p.getTotalLength) { done && done(); return; }
    const L = p.getTotalLength(); p.style.strokeDasharray = L; p.style.strokeDashoffset = L;
    const go = () => { p.getBoundingClientRect(); p.style.transition = 'stroke-dashoffset 1.3s cubic-bezier(.4,0,.2,1)'; p.style.strokeDashoffset = 0;
      if (done) setTimeout(done, 1250); };
    seen ? go() : waiting.push(go);
  };
  const reveal = () => { seen = true; waiting.splice(0).forEach(go => go()); };

  /* ---------- the picker ---------- */
  const btns = [...document.querySelectorAll('#mdl-pick button')];
  const show = key => {
    const n = M.examples.find(e => e.key === key);
    btns.forEach(b => b.setAttribute('aria-pressed', b.dataset.k === key));
    $('mdl-note').textContent = NOTE[key](n);
    drawSees(n); drawTree(n); drawVote(n);
  };
  btns.forEach(b => b.addEventListener('click', () => { seen = true; show(b.dataset.k); }));
  // fill everything in now, so the page never grows under the reader (a late fill moved everything below by ~90 px and
  // threw in-page links off target); only the lines wait to draw themselves until the reader gets here
  show('unplanted');
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { reveal(); io.disconnect(); } }), { rootMargin: '0px 0px -25% 0px' });
    io.observe($('mdl-walk'));
  } else reveal();
  addEventListener('beforeprint', reveal);   // print CSS shows the lines finished either way

  /* ---------- what the trees ask about most ---------- */
  const ROWS = [['leafR', 'Leaf echo vs neighbors'], ['soilR', 'Soil echo vs neighbors'], ['leaf', 'Leaf echo'], ['soil', 'Soil echo']];
  const RAMP = ['#2c2c2e', '#1d3b5c', '#1d64b8', '#0a84ff', '#5ac8fa', '#c4efff'];
  const mix = (a, b, t) => '#' + [1, 3, 5].map(i => Math.round(parseInt(a.substr(i, 2), 16) * (1 - t) + parseInt(b.substr(i, 2), 16) * t).toString(16).padStart(2, '0')).join('');
  const colour = v => { const t = Math.min(1, Math.sqrt(v / .2)) * (RAMP.length - 1), i = Math.min(RAMP.length - 2, Math.floor(t)); return mix(RAMP[i], RAMP[i + 1], t - i); };
  const hv = $('mdl-heat'), fig = hv.closest('figure'), tip = fig.querySelector('.tip');
  const drawHeat = () => {
    const narrow = fig.clientWidth < 620;
    hv.innerHTML = '';
    const n = M.dates.length, lab = narrow ? 56 : 190, cell = narrow ? (fig.clientWidth - lab - 4) / 4 : (980 - lab - 70) / n, ch = narrow ? 26 : 46;
    const top = narrow ? 50 : 28, W = narrow ? fig.clientWidth : 980, H = narrow ? top + n * ch + 30 : 30 + 4 * ch + 34;
    hv.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const put = (r, j, x, y, w, h) => {
      const v = M.grid[ROWS[r][0]][j], c = mk('rect', { x: x + 1.5, y: y + 1.5, width: w - 3, height: h - 3, rx: 5, fill: colour(v), tabindex: -1 }, hv);
      if (v >= .03) txt(hv, x + w / 2, y + h / 2 + 5, Math.round(v * 100) + '%', { 'text-anchor': 'middle', fill: v > .1 ? '#000' : TXT, 'font-weight': 600, 'pointer-events': 'none' });
      const say = () => { tip.innerHTML = `<b>${ROWS[r][1]}, ${fmtD(M.dates[j])}</b><br>${(v * 100).toFixed(1)}% of what the model learned`;
        const fr = fig.getBoundingClientRect(), cr = c.getBoundingClientRect(); tip.style.left = (cr.left - fr.left + cr.width / 2) + 'px'; tip.style.top = (cr.top - fr.top) + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip); };
      c.addEventListener('pointerenter', say); c.addEventListener('click', say); c.addEventListener('pointerleave', () => tip.style.opacity = 0);
    };
    if (!narrow) {
      M.dates.forEach((d, j) => { if ([0, 2, 4, 6, 8, 11, 14, 16].includes(j)) txt(hv, lab + (j + .5) * cell, 18, fmtD(d), { 'text-anchor': 'middle', fill: j === 6 || j === 11 ? VOTE : DIM, 'font-weight': j === 6 || j === 11 ? 600 : 400 }); });
      ROWS.forEach(([k, name], r) => {
        const y = 28 + r * ch;
        txt(hv, lab - 14, y + ch / 2 + 5, name, { 'text-anchor': 'end', fill: TXT });
        M.dates.forEach((_, j) => put(r, j, lab + j * cell, y, cell, ch));
        txt(hv, lab + n * cell + 12, y + ch / 2 + 5, Math.round(M.fam_share[k] * 100) + '%', { fill: DIM });
      });
    } else {
      [['Compared with neighbors', 0], ['On their own', 2]].forEach(([t, r]) => {
        txt(hv, lab + (r + 1) * cell, 12, t, { 'text-anchor': 'middle', fill: DIM, 'font-size': 11 });
        mk('line', { x1: lab + r * cell + 6, x2: lab + (r + 2) * cell - 6, y1: 19, y2: 19, stroke: RULE }, hv); });
      ['Leaf echo', 'Soil echo', 'Leaf echo', 'Soil echo'].forEach((t, r) => txt(hv, lab + (r + .5) * cell, 38, t, { 'text-anchor': 'middle', fill: TXT, 'font-size': 12 }));
      M.dates.forEach((d, j) => {
        const y = top + j * ch;
        txt(hv, lab - 8, y + ch / 2 + 4, fmtD(d), { 'text-anchor': 'end', fill: j === 6 || j === 11 ? VOTE : DIM, 'font-weight': j === 6 || j === 11 ? 600 : 400, 'font-size': 12 });
        ROWS.forEach((_, r) => put(r, j, lab + r * cell, y, cell, ch));
      });
      ROWS.forEach(([k], r) => txt(hv, lab + (r + .5) * cell, top + n * ch + 20, Math.round(M.fam_share[k] * 100) + '%', { 'text-anchor': 'middle', fill: DIM, 'font-size': 12 }));
    }
  };
  drawHeat();
  let lastNarrow = fig.clientWidth < 620;
  addEventListener('resize', () => { const nw = fig.clientWidth < 620; if (nw !== lastNarrow || nw) { lastNarrow = nw; drawHeat(); } });
  $('mdl-rest').textContent = `The other ${100 - Math.round((M.fam_share.leafR + M.fam_share.soilR + M.fam_share.leaf + M.fam_share.soil) * 100)}% comes from monthly averages and season summaries: ${Math.round(M.fam_share.summaryR * 100)}% compared with the neighbors, ${Math.round(M.fam_share.summary * 100)}% on their own.`;
  $('mdl-tbl').innerHTML = `<table class="dtable"><thead><tr><th>Pass</th>${ROWS.map(r => `<th class="n">${r[1]}</th>`).join('')}</tr></thead><tbody>${M.dates.map((d, j) => `<tr><td>${fmtD(d)}</td>${ROWS.map(r => `<td class="n">${(M.grid[r[0]][j] * 100).toFixed(1)}%</td>`).join('')}</tr>`).join('')}</tbody></table>`;
})();
