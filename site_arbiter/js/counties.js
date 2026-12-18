/* County explorer (counties.html; Will, Dec 10): pick any of the 97 counties and see what FSA reported, what every model
   estimated without seeing that report, the radar, soil moisture, rain and snow that went in, every field the model
   scored, and the county's past years.
   Data: assets/cx/index.js (window.PP_CX, one record per county) and assets/cx/<fips>.json (its field outlines, chances
   and radar by pass, fetched when the county opens), both written by scripts/59_county_explorer.py; county shapes from
   assets/atlas.js. A county opens from counties.html?c=<FIPS>. Charts are drawn at the pixel width they get, so their
   text stays 12-13 px on a phone, and redrawn when that width changes. */
(() => {
  const X = window.PP_CX, A = window.PP_ATLAS, $ = id => document.getElementById(id), main = $('cxmain');
  if (!X || !A || !main) return;
  const NS = 'http://www.w3.org/2000/svg', V = window.PPV || '';
  const C = X.counties, byF = Object.fromEntries(C.map(c => [c.fips, c]));
  const INK = '#f5f5f7', GREY = '#86868b', LINE = '#2c2c2e', S1 = '#2997ff', EST = '#64d2ff', S2 = '#bf5af2';   // Apple dark palette (the site is dark, Dec 16)
  const RAMP = ['#16283d', '#1b3d63', '#1d5490', '#1d6fd0', '#0a84ff', '#3ea8ff', '#8fd8ff'];   // dim -> bright on black
  const CH = ['#1b2a3d', '#1d4775', '#1d64b8', '#0a84ff', '#3ea8ff', '#8fd8ff'];          // field chance: <2, 2-5, 5-10, 10-20, 20-50, 50%+
  const CH_CUT = [.02, .05, .1, .2, .5], CH_LAB = ['under 2%', '2–5%', '5–10%', '10–20%', '20–50%', '50% or more'];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const pct = (v, d = 1) => v == null ? '—' : v === 0 ? '0%' : (v * 100).toFixed(d) + '%';
  const num = v => Math.round(v).toLocaleString('en-US');
  const kac = v => v >= 9950 ? (v / 1e3).toFixed(v >= 99500 ? 0 : 1).replace(/\.0$/, '') + 'k' : num(v);
  const ord = n => n + ((n % 100 >= 11 && n % 100 <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'));
  const fmtD = d => new Date(Date.parse(d)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).replace(' ', ' ');
  const esc = s => String(s).replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const txt = (p, x, y, s, a = {}) => { const e = mk('text', { x, y, ...a }, p); e.textContent = s; return e; };
  const label = c => `${c.name} County, ${c.st}`;
  const chBin = p => { let i = 0; while (i < CH_CUT.length && p >= CH_CUT[i]) i++; return i; };

  /* every estimate, in plain words (names as on the Results page's Compare tool) */
  const M = [
    { k: 'LLP', g: 0, name: 'NISAR county model', uses: 'NISAR radar and OPERA water maps, learned from other counties’ FSA totals', r: .77 },
    { k: 'SMAPLLP', g: 0, name: 'County model + SMAP', uses: 'The same, with NASA SMAP soil moisture added', r: .75 },
    { k: 'BLEND', g: 0, name: 'County model + history', uses: 'Average of the county model and the county’s median FSA share, 2015–2025', r: .84 },
    { k: 'OPT', g: 0, name: 'Camera examples at scale', uses: 'NISAR field model taught by Sentinel-2 photo examples: the first try at 97 counties, which failed', r: .21 },
    { k: 'SMAP', g: 1, name: 'NASA SMAP alone', uses: 'Soil moisture only (9 km), learned from other counties’ FSA totals', r: .70 },
    { k: 'GEO', g: 1, name: 'Neighbors’ FSA shares', uses: 'Nearby counties’ 2026 FSA shares: needs the very report it predicts', r: .76 },
    { k: 'LAST', g: 1, name: 'Last year’s FSA share', uses: 'This county’s 2025 FSA share', r: .77 },
    { k: 'L', g: 2, name: 'NISAR field model', uses: 'NISAR radar, each field compared with its neighbors, taught by photo examples from the other 11 counties', r: .90 },
    { k: 'PX', g: 2, name: 'NISAR pixel model', uses: 'The same radar, 20 m pixel by pixel, so partly unplanted fields count', r: .94 },
    { k: 'RULE', g: 2, name: 'Simple radar rule', uses: 'Leaf echo at least 3 dB below the neighbors in July; no model', r: .76 },
    { k: 'LAB', g: 2, name: 'Photo examples', uses: 'Acres the Sentinel-2 photos showed behind their neighbors at the end of planting: what the field model learned from, not a radar estimate', r: .90 }
  ];
  const GROUPS = ['NISAR, 97 counties, each held out', 'Without NISAR', 'First 12 counties, each estimated from the other 11'];
  const GCOL = [EST, GREY, S2];

  /* ---------------- the picker: map, search, suggestions, list ---------------- */
  const svg = $('cxmap'); svg.setAttribute('viewBox', `0 0 ${A.w} ${A.h}`);
  const gC = mk('g', {}, svg), gS = mk('g', { fill: 'none', stroke: INK, 'stroke-width': 1.3, 'pointer-events': 'none' }, svg);
  const selh = mk('path', { fill: 'none', stroke: '#000', 'stroke-width': 9, 'stroke-linejoin': 'round', 'pointer-events': 'none' }, svg);
  const selp = mk('path', { fill: 'none', stroke: INK, 'stroke-width': 3.5, 'stroke-linejoin': 'round', 'pointer-events': 'none' }, svg);
  const paths = {};
  A.counties.forEach(a => { const on = byF[a.fips]; const p = mk('path', { d: a.d, stroke: '#000', 'stroke-width': .8, fill: on ? RAMP[0] : '#1d1d1f' }, gC);
    if (on) { p.dataset.f = a.fips; p.classList.add('on'); paths[a.fips] = p; } });
  A.states.forEach(s => mk('path', { d: s.d }, gS));
  const SHADE = {
    f: { cuts: [.005, .01, .02, .04, .08, .12], v: c => c.fsa, title: 'Share of corn + soybean acres reported unplanted' },
    e: { cuts: [.005, .01, .02, .04, .08, .12], v: c => c.est.LLP, title: 'Share the NISAR county model estimated' },
    m: { title: 'Estimate minus report, in points' }
  };
  const MISS = [['#3ea8ff', 'over 6 below'], ['#1d6fd0', '3–6 below'], ['#1b3d63', '1–3 below'], ['#3a3a3c', 'within 1'], ['#4a2a5e', '1–3 above'], ['#8f45b8', '3–6 above'], ['#d084f5', 'over 6 above']];
  const missBin = d => { const a = Math.abs(d) * 100; const s = a < 1 ? 0 : a < 3 ? 1 : a < 6 ? 2 : 3; return d < 0 ? 3 - s : 3 + s; };
  let shade = 'f';
  const paint = () => {
    const S = SHADE[shade];
    C.forEach(c => { let col; if (shade === 'm') col = MISS[missBin(c.est.LLP - c.fsa)][0]; else { let i = 0; while (i < S.cuts.length && S.v(c) >= S.cuts[i]) i++; col = RAMP[i]; } paths[c.fips].setAttribute('fill', col); });
    $('cxleg').innerHTML = shade === 'm'
      ? `<span>${S.title}</span><span class="cx-mkey">${MISS.map(([c, t]) => `<span><i style="background:${c}"></i>${t}</span>`).join('')}</span>`
      : `<span>${S.title}</span><span class="ramp-w"><span class="ramp">${RAMP.map(c => `<i style="background:${c}"></i>`).join('')}</span><span class="ramp-lab">${['0', ...S.cuts.map(v => (v * 100) + '%')].map(t => `<span>${t}</span>`).join('')}</span></span>`;
    ['f', 'e', 'm'].forEach(k => $('sh-' + k).setAttribute('aria-pressed', k === shade));
  };
  ['f', 'e', 'm'].forEach(k => $('sh-' + k).onclick = () => { shade = k; paint(); });
  const wrapM = svg.parentNode, tip = $('cxtip');
  gC.addEventListener('pointermove', e => { const f = e.target.dataset && e.target.dataset.f; if (!f) { tip.style.opacity = 0; return; } const c = byF[f], r = wrapM.getBoundingClientRect();
    tip.innerHTML = `<b>${esc(c.name)}, ${c.st}</b><br>FSA ${pct(c.fsa)} · NISAR ${pct(c.est.LLP)}`; tip.style.left = (e.clientX - r.left) + 'px'; tip.style.top = (e.clientY - r.top) + 'px'; tip.style.opacity = 1; window.PPkeep && PPkeep(tip); });
  gC.addEventListener('pointerleave', () => tip.style.opacity = 0);
  gC.addEventListener('click', e => { const f = e.target.dataset && e.target.dataset.f; if (f) pick(f, true); });

  // search: type a name, choose from the list
  const opts = [...C].sort((a, b) => a.name.localeCompare(b.name) || a.st.localeCompare(b.st));
  $('cxl').innerHTML = opts.map(c => `<option value="${esc(c.name)}, ${c.st}"></option>`).join('');
  const find = s => { s = s.trim().toLowerCase().replace(/\s+county\b/, ''); if (!s) return null;
    return opts.find(c => `${c.name}, ${c.st}`.toLowerCase() === s) || opts.find(c => c.name.toLowerCase() === s.split(',')[0].trim()) || opts.find(c => c.name.toLowerCase().startsWith(s)); };
  const q = $('cxq');
  q.addEventListener('change', () => { const c = find(q.value); if (c) { pick(c.fips, true); q.value = ''; q.blur(); } });
  q.addEventListener('keydown', e => { if (e.key === 'Enter') { const c = find(q.value); if (c) { e.preventDefault(); pick(c.fips, true); q.value = ''; q.blur(); } } });

  // suggestions
  const hardest = C.reduce((a, b) => b.fsa > a.fsa ? b : a), worst = C.reduce((a, b) => Math.abs(b.est.LLP - b.fsa) > Math.abs(a.est.LLP - a.fsa) ? b : a);
  const close = C.filter(c => c.fsa >= .05).reduce((a, b) => Math.abs(b.est.LLP - b.fsa) < Math.abs(a.est.LLP - a.fsa) ? b : a);
  const sugg = [['38021', 'Dickey, ND', 'the model walk-through'], [hardest.fips, `${hardest.name}, ${hardest.st}`, worst.fips === hardest.fips ? 'hardest hit, biggest miss' : 'hardest hit'],
    ...(worst.fips === hardest.fips ? [] : [[worst.fips, `${worst.name}, ${worst.st}`, 'biggest miss']]), [close.fips, `${close.name}, ${close.st}`, 'closest of the hard-hit'], ['?', 'Surprise me', '']];
  $('cxquick').innerHTML = sugg.map(([f, t, s]) => `<button data-f="${f}">${esc(t)}${s ? `<span>${esc(s)}</span>` : ''}</button>`).join('');
  $('cxquick').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; let f = b.dataset.f; if (f === '?') { do f = C[Math.floor(Math.random() * C.length)].fips; while (f === cur); } pick(f, true); });

  // the list
  const table = () => { const s = $('cxsort').value, rows = [...C];
    rows.sort(s === 'name' ? (a, b) => a.name.localeCompare(b.name) : s === 'miss' ? (a, b) => Math.abs(b.est.LLP - b.fsa) - Math.abs(a.est.LLP - a.fsa) : (a, b) => b.fsa - a.fsa);
    $('cxtb').innerHTML = rows.map(c => `<tr data-f="${c.fips}" tabindex="0"${c.fips === cur ? ' class="on"' : ''}><td>${esc(c.name)}, ${c.st}</td><td class="n">${pct(c.fsa)}</td><td class="n">${pct(c.est.LLP)}</td></tr>`).join(''); };
  $('cxsort').onchange = table;
  $('cxtb').addEventListener('click', e => { const r = e.target.closest('tr'); if (r) pick(r.dataset.f, true); });
  $('cxtb').addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.dataset.f) { e.preventDefault(); pick(e.target.dataset.f, true); } });

  /* ---------------- the county ---------------- */
  let cur = null, req = 0;
  const cache = new Map();
  const load = f => { if (!cache.has(f)) cache.set(f, fetch(`assets/cx/${f}.json${V ? '?v=' + V : ''}`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })); return cache.get(f); };
  const atlasD = Object.fromEntries(A.counties.map(a => [a.fips, a.d]));

  function pick(f, user) {
    const c = byF[f]; if (!c) return;
    cur = f; selp.setAttribute('d', atlasD[f] || ''); selh.setAttribute('d', atlasD[f] || '');
    document.querySelectorAll('#cxtb tr').forEach(r => r.classList.toggle('on', r.dataset.f === f));
    try { history.replaceState(history.state, '', `?c=${f}${location.hash}`); } catch (e) {}
    document.title = `Unsown · ${c.name} County, ${c.st}`;
    render(c);
    if (user && matchMedia('(max-width: 999px)').matches) { const y = main.getBoundingClientRect().top + scrollY - 70; window.PPLenis ? PPLenis.scrollTo(y, { duration: reduce ? 0 : .8 }) : scrollTo({ top: y, behavior: reduce ? 'auto' : 'smooth' }); }
  }

  function render(c) {
    const token = ++req, diff = c.est.LLP - c.fsa, est = c.est.LLP * c.base;
    state.j = null; state.redraw = null;
    const firstPass = c.passes && c.passes[0], late = firstPass && firstPass > '2026-05-31';
    const where = [`NISAR area ${c.frame}`, `${num(c.base)} corn + soybean acres (FSA)`, `${num(c.fields.n)} fields scored`];
    const tags = [c.in12 ? 'One of the first 12 counties' : '', c.y2019 ? 'In the 2019 flood test' : ''].filter(Boolean);
    main.innerHTML = `
<article class="cx-card cx-head">
<p class="cx-k">${esc(c.st === 'ND' ? 'North Dakota' : c.st === 'SD' ? 'South Dakota' : 'Minnesota')}${tags.map(t => ` · <span class="cx-tag">${t}</span>`).join('')}</p>
<h3 class="cx-name">${esc(c.name)} County</h3>
<p class="cmeta">${where.join(' · ')}</p>
<div class="cx-pair">
<div><b>${pct(c.fsa)}</b><span>FSA reported: ${num(c.fsa_ac)} acres never planted</span></div>
<div><b class="e">${pct(c.est.LLP)}</b><span>NISAR county model: about ${num(Math.round(est / 100) * 100)} acres, made without this county's report</span></div>
</div>
<p class="cnote">${Math.abs(diff * 100).toFixed(1)} points ${diff >= 0 ? 'above' : 'below'} the report. ${c.rank_fsa === 1 ? 'The most' : ord(c.rank_fsa) + ' most'} unplanted of 97 by FSA's numbers; ${c.rank_est === 1 ? 'the top' : ord(c.rank_est)} by the model's.${c.rank_est - c.rank_fsa >= 15 ? ' The model ranked it far lower than FSA did.' : c.rank_fsa - c.rank_est >= 15 ? ' The model ranked it far higher than FSA did.' : ''}</p>
<p class="cx-links"><a class="chev" href="results.html#map">On the Results map</a>${c.fips === '38021' ? '<a class="chev" href="model.html#m3d">Inside the model walks through this county</a>' : ''}${c.y2019 ? '<a class="chev" href="beyond.html#flood">The 2019 flood test</a>' : ''}</p>
</article>

<article class="cx-card" aria-labelledby="cx-est-h">
<p class="cx-k">Estimates vs the report</p>
<h3 id="cx-est-h">Every model, one county.</h3>
<p class="cx-sub">The ring is what FSA reported; each dot is one model's estimate for ${esc(c.name)} County, made without that report. The score in grey is how well the model did across all its counties (correlation with FSA; 1.0 is a perfect match).</p>
<div class="cx-est" id="cx-est"></div>
<details class="nums"><summary>Show the numbers</summary><div class="cx-tw" id="cx-est-t"></div></details>
</article>

<article class="cx-card" aria-labelledby="cx-rad-h">
<p class="cx-k">What went in · radar</p>
<h3 id="cx-rad-h">What NISAR saw, pass by pass.</h3>
<p class="cx-sub">On each NISAR pass over the county: the typical echo of the 10% of fields the county model rated most likely unplanted, and of the other 90%. The leaf echo (HV) grows with the crop; fields which were never planted stay low in July.${late ? ` <b>NISAR's first pass over this area was ${fmtD(firstPass)}</b>, after the final planting dates (corn May 25–31, soybeans Jun 10), so the model saw no spring passes here.` : ''}</p>
<div class="seg" role="group" aria-label="Echo"><button id="cx-hv" aria-pressed="true">Leaf echo (HV)</button><button id="cx-hh" aria-pressed="false">Soil echo (HH)</button></div>
<div class="legend cx-leg"><span><i style="background:${S1}"></i>10% of fields most likely unplanted</span><span><i style="background:${GREY}"></i>the other 90%</span></div>
<figure class="chart cx-chart" id="cx-rad"><svg role="img" aria-label="Radar echo by pass"></svg><div class="tip"></div></figure>
<p class="cap" id="cx-rad-n"></p>
</article>

<article class="cx-card" aria-labelledby="cx-wx-h">
<p class="cx-k">What went in · soil and weather</p>
<h3 id="cx-wx-h">How wet the spring was.</h3>
<p class="cx-sub">SMAP soil moisture is an input to the SMAP models above and to the forecast under Past years; rain is an input to the forecast. Snow is shown for context only.</p>
<div class="cx-two">
<div><p class="cx-mini">Soil wetness, NASA SMAP (root zone, county median)</p>
<figure class="chart cx-chart" id="cx-sm"><svg role="img" aria-label="Soil wetness compared with normal, April to July 2026"></svg><div class="tip"></div></figure>
<p class="cap">A percentile for the date at that spot: 50 is normal, 90 is wetter than 90% of past readings for that time of year.</p></div>
<div><p class="cx-mini">Rain, NASA GPM (mm): 2026 against the 2015–2025 average</p>
<figure class="chart cx-chart" id="cx-rain"><svg role="img" aria-label="Rain in 2026 against the average"></svg><div class="tip"></div></figure>
<div class="legend cx-leg"><span><i style="background:${S1}"></i>2026</span><span><i style="background:#636366"></i>2015–2025 average</span></div></div>
</div>
<div class="cx-snow" id="cx-snow"></div>
</article>

<article class="cx-card" aria-labelledby="cx-fld-h">
<p class="cx-k">What came out · every field</p>
<h3 id="cx-fld-h">${num(c.fields.n)} fields, one number.</h3>
<div class="seg" role="group" aria-label="Fields show" id="cx-lay"><button data-l="p" aria-pressed="true">County model</button>${c.in12 ? '<button data-l="p12" aria-pressed="false">Field model</button><button data-l="lab" aria-pressed="false">Photo examples</button>' : ''}</div>
<figure class="cx-fmap" id="cx-fmap"><canvas role="img" aria-label="Map of the county's corn and soybean fields, shaded by the chance each was never planted"></canvas><div class="tip"></div>
<div class="cx-zoom"><button data-z="1" aria-label="Zoom in">+</button><button data-z="-1" aria-label="Zoom out">−</button><button data-z="0" aria-label="Whole county">⤢</button></div></figure>
<div class="mlegend" id="cx-fleg"></div>
<div class="cx-chain" id="cx-chain"></div>
<div class="cx-hist" id="cx-hist"></div>
</article>

<article class="cx-card" aria-labelledby="cx-past-h">
<p class="cx-k">Past years</p>
<h3 id="cx-past-h">${esc(c.name)} County since 2015.</h3>
<div class="legend cx-leg"><span><i style="background:${INK}"></i>FSA reported</span><span><i style="background:${S2}"></i>Forecast from earlier years, no radar</span><span><i class="dot" style="background:${EST}"></i>NISAR county model, 2026</span>${c.y2019 ? `<span><i class="dot ring" style="border-color:${S1}"></i>Sentinel-1 radar, 2019</span>` : ''}</div>
<figure class="chart cx-chart" id="cx-past"><svg role="img" aria-label="Share of corn and soybean acres unplanted each year, 2015 to 2026"></svg><div class="tip"></div></figure>
<p class="cap">The forecast is the one on the Beyond 2026 page: soil moisture, rain and the county's history, learned from earlier years only, with data up to July 5 (one model run).${c.y2019 ? ` In 2019 Sentinel-1's short-wave radar estimated ${pct(c.y2019.radar)} for this county (FSA ${pct(c.y2019.fsa)}; USDA's crop map showed ${pct(c.y2019.cdl)} fallow).` : ''}</p>
</article>`;
    estimates(c); drawAll(c, null);
    const fm = $('cx-fmap'); fm.classList.add('wait');
    load(c.fips).then(j => { if (token !== req) return; fm.classList.remove('wait'); state.j = j; drawAll(c, j); setupFields(c, j); })
      .catch(() => { if (token !== req) return; fm.classList.remove('wait'); fm.innerHTML = '<p class="empty" style="padding:24px">The fields for this county did not load. Reload the page to try again.</p>'; });
    $('cx-hv').onclick = () => { state.band = 'hv'; $('cx-hv').setAttribute('aria-pressed', true); $('cx-hh').setAttribute('aria-pressed', false); radar(c, state.j); };
    $('cx-hh').onclick = () => { state.band = 'hh'; $('cx-hh').setAttribute('aria-pressed', true); $('cx-hv').setAttribute('aria-pressed', false); radar(c, state.j); };
  }
  const state = { band: 'hv', j: null, layer: 'p' };

  /* every estimate against the report: one row each, the ring is FSA */
  function estimates(c) {
    const rows = M.filter(m => c.est[m.k] != null), mx = Math.max(.05, c.fsa, ...rows.map(m => c.est[m.k])) * 1.08;
    const step = mx > .3 ? .1 : mx > .12 ? .05 : mx > .06 ? .02 : .01, ticks = []; for (let t = 0; t <= mx + 1e-9; t += step) ticks.push(t);
    const X = v => Math.min(100, v / mx * 100);
    let h = `<div class="cx-er cx-ax"><span></span><div class="axis">${ticks.map(t => `<span style="left:${X(t)}%">${Math.round(t * 100)}%</span>`).join('')}</div><span></span></div>`;
    [0, 1, 2].forEach(g => { const rs = rows.filter(m => m.g === g); if (!rs.length) return;
      h += `<p class="cx-eg"><i style="background:${GCOL[g]}"></i>${GROUPS[g]}</p>`;
      rs.forEach(m => { const v = c.est[m.k], a = X(c.fsa), b = X(v), main = m.k === 'LLP' || m.k === 'L';
        h += `<div class="cx-er${main ? ' main' : ''}" tabindex="0" aria-label="${esc(m.name)}: ${pct(v)}, FSA ${pct(c.fsa)}"><div class="cx-en"><b>${esc(m.name)}</b><span>${esc(m.uses)}</span></div>
<div class="track"><i class="ln" style="left:${Math.min(a, b)}%;width:${Math.abs(a - b)}%"></i><i class="p e" style="left:${b}%;background:${GCOL[g]}"></i><i class="p f" style="left:${a}%"></i></div>
<div class="cx-ev"><b>${pct(v)}</b><span>${kac(v * c.base)} ac · r ${m.r.toFixed(2)}</span></div></div>`; }); });
    $('cx-est').innerHTML = h;
    $('cx-est-t').innerHTML = `<table class="dtable"><thead><tr><th>Estimate</th><th class="n">Share</th><th class="n">Acres</th><th class="n">vs FSA</th><th class="n">r, all counties</th></tr></thead><tbody>
<tr><td><b>FSA reported</b></td><td class="n">${pct(c.fsa, 2)}</td><td class="n">${num(c.fsa_ac)}</td><td class="n">—</td><td class="n">—</td></tr>
${rows.map(m => { const v = c.est[m.k]; return `<tr><td>${esc(m.name)}</td><td class="n">${pct(v, 2)}</td><td class="n">${num(v * c.base)}</td><td class="n">${((v - c.fsa) * 100 >= 0 ? '+' : '−') + Math.abs((v - c.fsa) * 100).toFixed(2)}</td><td class="n">${m.r.toFixed(2)}</td></tr>`; }).join('')}
</tbody></table><p class="cap">Acres are each share times FSA's ${num(c.base)} corn and soybean acres for the county. "vs FSA" is in percentage points.</p>`;
  }

  /* ---------------- charts, drawn at their real width ---------------- */
  const frame = (id, H, m) => { const fig = $(id); if (!fig) return null; const W = Math.max(280, Math.round(fig.clientWidth)); const svgE = fig.querySelector('svg'); svgE.innerHTML = '';
    svgE.setAttribute('viewBox', `0 0 ${W} ${H}`); svgE.setAttribute('width', W); svgE.setAttribute('height', H);
    return { fig, svg: svgE, tip: fig.querySelector('.tip'), W, H, m, iw: W - m.l - m.r, ih: H - m.t - m.b }; };
  const showTip = (f, html, x, y) => { f.tip.innerHTML = html; f.tip.style.left = x + 'px'; f.tip.style.top = y + 'px'; f.tip.style.opacity = 1; window.PPkeep && PPkeep(f.tip); };
  const hideTip = f => f.tip.style.opacity = 0;
  const gridY = (f, g, ticks, y, fmt) => ticks.forEach(t => { mk('line', { x1: f.m.l, x2: f.W - f.m.r, y1: y(t), y2: y(t), stroke: LINE }, g); txt(g, f.m.l - 8, y(t) + 4, fmt(t), { 'text-anchor': 'end' }); });
  const path = (g, pts, col, a = {}) => mk('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), fill: 'none', stroke: col, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', ...a }, g);
  const dots = (g, pts, col, r = 3.5) => pts.forEach(p => mk('circle', { cx: p[0], cy: p[1], r, fill: col, stroke: '#1d1d1f', 'stroke-width': 1.5 }, g));
  const hover = (f, onMove) => { const hair = mk('line', { y1: f.m.t, y2: f.H - f.m.b, stroke: INK, opacity: 0 }, f.svg), hit = mk('rect', { x: f.m.l - 10, y: 0, width: f.iw + 20, height: f.H, fill: 'transparent' }, f.svg);
    const mv = e => { const r = f.svg.getBoundingClientRect(), vx = (e.clientX - r.left) * f.W / r.width, x = onMove(vx); if (x == null) return; hair.setAttribute('x1', x); hair.setAttribute('x2', x); hair.setAttribute('opacity', .25); };
    hit.addEventListener('pointermove', mv); hit.addEventListener('pointerdown', mv);
    hit.addEventListener('pointerleave', () => { hideTip(f); hair.setAttribute('opacity', 0); }); };
  const T0 = Date.UTC(2026, 2, 1), T1 = Date.UTC(2026, 9, 20);
  const monthsAxis = (f, g, x, from = 2, to = 9) => { for (let mo = from; mo <= to; mo++) { const d = Date.UTC(2026, mo, 1); if (d < T0 || d > T1) continue; const xx = x(new Date(d).toISOString().slice(0, 10)); txt(g, xx, f.H - 6, new Date(d).toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' }), { 'text-anchor': 'middle' }); } };
  const band = (f, g, x, a, b, t) => { const xa = x(a), xb = x(b); mk('rect', { x: xa, y: f.m.t, width: Math.max(1, xb - xa), height: f.ih, fill: '#232325' }, g); if (t) txt(g, (xa + xb) / 2, f.m.t + 12, t, { 'text-anchor': 'middle', class: 'sm' }); };

  function radar(c, j) {
    const f = frame('cx-rad', 260, { l: 46, r: 14, t: 22, b: 26 }); if (!f) return;
    const g = mk('g', {}, f.svg), x = d => f.m.l + (Date.parse(d) - T0) / (T1 - T0) * f.iw;
    band(f, g, x, '2026-05-25', '2026-06-10', 'final planting dates');
    const fx = x('2026-08-12'); mk('line', { x1: fx, x2: fx, y1: f.m.t, y2: f.H - f.m.b, stroke: INK, 'stroke-dasharray': '3 4', opacity: .6 }, g); txt(g, fx + 5, f.m.t + 12, 'FSA, Aug 12', { class: 'sm' });
    monthsAxis(f, g, x);
    if (!j) { txt(g, f.W / 2, f.H / 2, 'Loading the passes…', { 'text-anchor': 'middle' }); return; }
    const R = j.radar, [top, rest] = R[state.band], all = [...top, ...rest].filter(v => v != null);
    if (!R.dates.length) { txt(g, f.W / 2, f.H / 2, 'No passes with enough fields', { 'text-anchor': 'middle' }); return; }
    let lo = Math.floor(Math.min(...all) - .5), hi = Math.ceil(Math.max(...all) + .5); if (hi - lo < 4) { const m = (hi + lo) / 2; lo = Math.floor(m - 2); hi = Math.ceil(m + 2); }
    const y = v => f.m.t + (1 - (v - lo) / (hi - lo)) * f.ih, st = (hi - lo) > 8 ? 2 : 1, tk = []; for (let t = lo; t <= hi; t += st) tk.push(t);
    gridY(f, g, tk, y, t => t + ' dB');
    const P = a => R.dates.map((d, i) => a[i] == null ? null : [x(d), y(a[i])]).filter(Boolean);
    path(g, P(rest), GREY); dots(g, P(rest), GREY); path(g, P(top), S1); dots(g, P(top), S1);
    hover(f, vx => { let k = 0, bd = 1e9; R.dates.forEach((d, i) => { const dd = Math.abs(x(d) - vx); if (dd < bd) { bd = dd; k = i; } });
      showTip(f, `<b>${fmtD(R.dates[k])}</b><br><i style="background:${S1}"></i>most likely unplanted: ${top[k] == null ? '—' : top[k].toFixed(1) + ' dB'}<br><i style="background:${GREY}"></i>the rest: ${rest[k] == null ? '—' : rest[k].toFixed(1) + ' dB'}`, x(R.dates[k]), Math.min(y(top[k] ?? hi), y(rest[k] ?? hi))); return x(R.dates[k]); });
    $('cx-rad-n').textContent = `${R.dates.length} passes, ${fmtD(R.dates[0])} to ${fmtD(R.dates.at(-1))}, NISAR area ${c.frame}. Typical (median) echo of ${num(R.n_top)} and ${num(R.n_rest)} fields. Lower dB is a weaker echo.`;
  }

  function soil(c) {
    const f = frame('cx-sm', 200, { l: 34, r: 10, t: 16, b: 26 }); if (!f) return;
    const g = mk('g', {}, f.svg); if (!c.smap) { txt(g, f.W / 2, f.H / 2, 'No SMAP data for this county', { 'text-anchor': 'middle' }); return; }
    const D = X.sm_dates, a = Date.parse(D[0]), b = Date.parse(D.at(-1)) + 864e5, x = d => f.m.l + (Date.parse(d) - a) / (b - a) * f.iw, y = v => f.m.t + (1 - v / 100) * f.ih;
    band(f, g, x, '2026-05-25', '2026-06-10', '');
    gridY(f, g, [0, 50, 100], y, t => t);
    mk('line', { x1: f.m.l, x2: f.W - f.m.r, y1: y(50), y2: y(50), stroke: GREY, 'stroke-dasharray': '4 4' }, g);
    ['2026-04-01', '2026-05-01', '2026-06-01', '2026-07-01'].forEach(d => txt(g, x(d) + 2, f.H - 6, fmtD(d).split(' ')[0], { 'text-anchor': 'start' }));
    const pts = D.map((d, i) => [x(d), y(c.smap[i])]);
    mk('path', { d: 'M' + pts.map(p => p.join(',')).join('L') + `L${pts.at(-1)[0]},${y(0)}L${pts[0][0]},${y(0)}Z`, fill: S1, opacity: .12 }, g); path(g, pts, S1);
    hover(f, vx => { let k = 0, bd = 1e9; D.forEach((d, i) => { const dd = Math.abs(x(d) - vx); if (dd < bd) { bd = dd; k = i; } });
      showTip(f, `<b>${fmtD(D[k])}</b><br>${ord(Math.round(c.smap[k]))} percentile for the date (50 is normal)`, x(D[k]), y(c.smap[k])); return x(D[k]); });
  }

  function rain(c) {
    const f = frame('cx-rain', 200, { l: 34, r: 6, t: 16, b: 34 }); if (!f) return;
    const g = mk('g', {}, f.svg); if (!c.rain) { txt(g, f.W / 2, f.H / 2, 'No rain data for this county', { 'text-anchor': 'middle' }); return; }
    const W = ['Mar', 'Apr', 'May 1–20', 'May 21–Jun 10', 'Jun 11–Jul 5', 'Jul 6–31'], WL = [['Mar'], ['Apr'], ['May', '1–20'], ['May 21–', 'Jun 10'], ['Jun 11–', 'Jul 5'], ['Jul', '6–31']];
    const mx = Math.max(10, ...c.rain.y26, ...c.rain.past) * 1.1, st = mx > 150 ? 50 : mx > 60 ? 25 : 10, tk = []; for (let t = 0; t <= mx; t += st) tk.push(t);
    const y = v => f.m.t + (1 - v / mx) * f.ih, bw = f.iw / W.length;
    gridY(f, g, tk, y, t => t);
    W.forEach((w, i) => { const x0 = f.m.l + i * bw, w2 = Math.min(16, bw * .32);
      mk('rect', { x: x0 + bw / 2 - w2 - 1, y: y(c.rain.y26[i]), width: w2, height: y(0) - y(c.rain.y26[i]), rx: 3, fill: S1 }, g);
      mk('rect', { x: x0 + bw / 2 + 1, y: y(c.rain.past[i]), width: w2, height: y(0) - y(c.rain.past[i]), rx: 3, fill: '#636366' }, g);
      WL[i].forEach((t, n) => txt(g, x0 + bw / 2, f.H - 20 + n * 13, t, { 'text-anchor': 'middle', class: 'sm' })); });
    hover(f, vx => { const i = Math.max(0, Math.min(W.length - 1, Math.floor((vx - f.m.l) / bw))), cx = f.m.l + (i + .5) * bw;
      showTip(f, `<b>${W[i]}</b><br><i style="background:${S1}"></i>2026: ${Math.round(c.rain.y26[i])} mm<br><i style="background:#636366"></i>average: ${Math.round(c.rain.past[i])} mm`, cx, y(Math.max(c.rain.y26[i], c.rain.past[i]))); return cx; });
  }

  function snow(c) {
    const el = $('cx-snow'); if (!el) return;
    if (!c.snow) { el.innerHTML = ''; return; }
    const L = ['Mar 1', 'Mar 15', 'Apr 1'];
    el.innerHTML = `<p class="cx-mini">For context, snow water on the ground, NOAA SNODAS (mm): 2026, with the 2015–2025 average in grey</p><div class="cx-sn">${L.map((l, i) => `<div><b>${Math.round(c.snow.y26[i])}<small> / ${Math.round(c.snow.past[i])}</small></b><span>${l}</span></div>`).join('')}</div>`;
  }

  function past(c) {
    const f = frame('cx-past', 250, { l: 44, r: 14, t: 16, b: 26 }); if (!f) return;
    const g = mk('g', {}, f.svg), Y = Array.from({ length: 12 }, (_, i) => 2015 + i);
    const fc = Y.map(yr => yr >= 2019 ? c.fc[yr - 2019] : null), vals = [...c.hist, ...fc, c.est.LLP, c.y2019 ? c.y2019.radar : null].filter(v => v != null);
    const mx = Math.max(.05, ...vals) * 1.12, st = mx > .4 ? .1 : mx > .2 ? .05 : mx > .1 ? .02 : .01, tk = []; for (let t = 0; t <= mx + 1e-9; t += st) tk.push(t);
    const x = yr => f.m.l + (yr - 2015) / 11 * f.iw, y = v => f.m.t + (1 - v / mx) * f.ih;
    gridY(f, g, tk, y, t => Math.round(t * 100) + '%');
    Y.forEach(yr => { if (f.W >= 520 || yr % 2 === 1 || yr === 2026) txt(g, x(yr), f.H - 6, String(yr), { 'text-anchor': 'middle' }); });
    const seg = (arr, col, a) => { let run = []; const flush = () => { if (run.length > 1) path(g, run, col, a); dots(g, run, col); run = []; };
      Y.forEach((yr, i) => { if (arr[i] == null) flush(); else run.push([x(yr), y(arr[i])]); }); flush(); };
    seg(fc, S2, { 'stroke-dasharray': '5 4' }); seg(c.hist, INK);
    mk('circle', { cx: x(2026), cy: y(c.est.LLP), r: 6, fill: EST, stroke: '#1d1d1f', 'stroke-width': 2 }, g);
    if (c.y2019) mk('circle', { cx: x(2019), cy: y(c.y2019.radar), r: 6, fill: '#1d1d1f', stroke: S1, 'stroke-width': 2.5 }, g);
    hover(f, vx => { const i = Math.max(0, Math.min(11, Math.round((vx - f.m.l) / f.iw * 11))), yr = 2015 + i, rows = [];
      rows.push(`<i style="background:${INK}"></i>FSA ${pct(c.hist[i])}`); if (fc[i] != null) rows.push(`<i style="background:${S2}"></i>forecast ${pct(fc[i])}`);
      if (yr === 2026) rows.push(`<i style="background:${EST}"></i>NISAR ${pct(c.est.LLP)}`); if (yr === 2019 && c.y2019) rows.push(`<i style="background:${S1}"></i>Sentinel-1 ${pct(c.y2019.radar)}`);
      showTip(f, `<b>${yr}</b><br>${rows.join('<br>')}`, x(yr), y(Math.max(...[c.hist[i], fc[i]].filter(v => v != null), 0))); return x(yr); });
  }

  function drawAll(c, j) { radar(c, j); soil(c); rain(c); snow(c); past(c); }

  /* ---------------- every field: canvas map, layers, zoom, the arithmetic ---------------- */
  function setupFields(c, j) {
    const fig = $('cx-fmap'), cv = fig.querySelector('canvas'), tipF = fig.querySelector('.tip'), ctx = cv.getContext('2d');
    // decode the outlines once: county units (25 m), y up
    if (!j._rings) { const dec = d => { const out = new Float32Array(d.length); let x = 0, y = 0; for (let i = 0; i < d.length; i += 2) { x += d[i]; y += d[i + 1]; out[i] = x; out[i + 1] = y; } return out; };
      j._rings = j.f.map(dec); j._county = dec(j.county);
      j._bb = j._rings.map(r => { let a = 1e9, b = 1e9, cc = -1e9, d = -1e9; for (let i = 0; i < r.length; i += 2) { a = Math.min(a, r[i]); cc = Math.max(cc, r[i]); b = Math.min(b, r[i + 1]); d = Math.max(d, r[i + 1]); } return [a, b, cc, d]; }); }
    state.layer = 'p'; let z = 1, cx0 = j.w / 2, cy0 = j.h / 2, hi = -1;
    const fill = i => { const L = state.layer;
      if (L === 'lab') { const v = j.lab[i]; return v === 1 ? S2 : v === 0 ? '#636366' : '#2c2c2e'; }
      const v = (L === 'p12' ? j.p12 : j.p)[i]; return v < 0 ? '#2c2c2e' : CH[chBin(v / 1000)]; };
    let W = 0, H = 0, k = 1;
    const size = () => { const w = fig.clientWidth, maxH = Math.min(640, innerHeight * .7); k = Math.min(w / j.w, maxH / j.h); W = Math.round(w); H = Math.round(j.h * k);
      const dpr = Math.min(2, devicePixelRatio || 1); cv.width = W * dpr; cv.height = H * dpr; cv.style.height = H + 'px'; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
    const toS = (ux, uy) => [(ux - cx0) * k * z + W / 2, H / 2 - (uy - cy0) * k * z];
    const toU = (sx, sy) => [(sx - W / 2) / (k * z) + cx0, (H / 2 - sy) / (k * z) + cy0];
    const ringPath = r => { ctx.beginPath(); for (let i = 0; i < r.length; i += 2) { const [sx, sy] = toS(r[i], r[i + 1]); i ? ctx.lineTo(sx, sy) : ctx.moveTo(sx, sy); } ctx.closePath(); };
    const draw = () => { ctx.clearRect(0, 0, W, H); ctx.fillStyle = '#141416'; ringPath(j._county); ctx.fill();
      const [ua, ub] = toU(0, H), [uc, ud] = toU(W, 0);
      // paint low chances first so the likely-unplanted fields sit on top
      const order = j._order || (j._order = {});
      const key = state.layer; if (!order[key]) { const arr = key === 'lab' ? j.lab : key === 'p12' ? j.p12 : j.p; order[key] = j._rings.map((_, i) => i).sort((a, b) => arr[a] - arr[b]); }
      ctx.lineWidth = z > 3 ? .6 : .3; ctx.strokeStyle = 'rgba(255,255,255,.7)';
      for (const i of order[key]) { const b = j._bb[i]; if (b[2] < ua || b[0] > uc || b[3] < ub || b[1] > ud) continue; ringPath(j._rings[i]); ctx.fillStyle = fill(i); ctx.fill(); if (z > 1.5) ctx.stroke(); }
      ctx.lineWidth = 1.5; ctx.strokeStyle = INK; ringPath(j._county); ctx.stroke();
      if (hi >= 0) { ctx.lineWidth = 2.5; ctx.strokeStyle = INK; ringPath(j._rings[hi]); ctx.stroke(); } };
    const inside = (r, px, py) => { let o = false; for (let i = 0, n = r.length, jj = n - 2; i < n; jj = i, i += 2) { const xi = r[i], yi = r[i + 1], xj = r[jj], yj = r[jj + 1]; if ((yi > py) !== (yj > py) && px < (xj - xi) * (py - yi) / (yj - yi) + xi) o = !o; } return o; };
    const at = (sx, sy) => { const [ux, uy] = toU(sx, sy); for (let i = j._rings.length - 1; i >= 0; i--) { const b = j._bb[i]; if (ux < b[0] || ux > b[2] || uy < b[1] || uy > b[3]) continue; if (inside(j._rings[i], ux, uy)) return i; } return -1; };
    const legend = () => { const L = state.layer;
      $('cx-fleg').innerHTML = L === 'lab' ? `<span><i class="sq" style="background:${S2}"></i>behind the neighbors at the end of planting (unplanted example)</span><span><i class="sq" style="background:#636366"></i>planted example</span><span><i class="sq" style="background:#2c2c2e"></i>in between or no clear photo</span>`
        : `<span>Chance the field was never planted</span><span class="ramp-w"><span class="ramp">${CH.map(col => `<i style="background:${col}"></i>`).join('')}</span><span class="ramp-lab">${['0', '2%', '5%', '10%', '20%', '50%'].map(t => `<span>${t}</span>`).join('')}</span></span>`; };
    const chain = () => { const L = state.layer, F = L === 'p12' ? c.fields12 : c.fields, share = L === 'p12' ? c.est.L : c.est.LLP, nm = L === 'p12' ? 'field model' : 'county model';
      if (L === 'lab') { $('cx-chain').innerHTML = `<p class="cx-sub">The photo examples are what the field model learned from, in the other 11 counties: ${num(c.fields12.labeled)} fields here looked behind their neighbors at the end of planting. As a share of acres: ${pct(c.est.LAB)} (FSA ${pct(c.fsa)}). The field model never saw this county's examples.</p>`; $('cx-hist').innerHTML = ''; return; }
      $('cx-chain').innerHTML = `<div class="cx-steps">
<div><b>${num(F.n)}</b><span>fields scored, ${num(F.acres)} acres</span></div>
<div><b>${num(F.exp)}</b><span>acres × chance, added up: ${pct(F.share)} of the acres scored</span></div>
<div><b>× ${num(c.base)}</b><span>FSA's corn and soybean acres for the county</span></div>
<div class="r"><b>${num(share * c.base)}</b><span>acres estimated never planted by the ${nm}, against FSA's ${num(c.fsa_ac)}</span></div></div>
${F.over50 ? `<p class="cap">${num(F.over50)} fields have a chance of 50% or more.</p>` : `<p class="cap">No field has a chance of 50% or more: the county model spreads small chances over many fields, which add up to the county total.</p>`}`;
      const tot = F.hist.reduce((a, b) => a + b, 0) || 1, mxh = Math.max(...F.hist) || 1;
      $('cx-hist').innerHTML = `<p class="cx-mini">Acres by chance</p>${F.hist.map((v, i) => `<div class="cx-hb"><span>${CH_LAB[i]}</span><i><b style="width:${v / mxh * 100}%;background:${CH[i]}"></b></i><em>${kac(v)} ac · ${Math.round(v / tot * 100)}%</em></div>`).join('')}`; };
    const setLayer = l => { state.layer = l; fig.parentNode.querySelectorAll('#cx-lay button').forEach(b => b.setAttribute('aria-pressed', b.dataset.l === l)); legend(); chain(); draw(); };
    $('cx-lay').onclick = e => { const b = e.target.closest('button'); if (b) setLayer(b.dataset.l); };
    const zoomTo = (nz, sx = W / 2, sy = H / 2) => { const [ux, uy] = toU(sx, sy); z = Math.max(1, Math.min(16, nz)); if (z === 1) { cx0 = j.w / 2; cy0 = j.h / 2; } else { cx0 = ux - (sx - W / 2) / (k * z); cy0 = uy + (sy - H / 2) / (k * z); }
      cv.style.touchAction = z > 1 ? 'none' : 'pan-y'; fig.classList.toggle('zoomed', z > 1); draw(); };
    fig.querySelector('.cx-zoom').onclick = e => { const b = e.target.closest('button'); if (!b) return; const d = +b.dataset.z; zoomTo(d === 0 ? 1 : z * (d > 0 ? 2 : .5)); };
    cv.addEventListener('dblclick', e => { const r = cv.getBoundingClientRect(); zoomTo(z * 2, e.clientX - r.left, e.clientY - r.top); });
    let drag = null;
    cv.addEventListener('pointerdown', e => { if (z > 1) { drag = { x: e.clientX, y: e.clientY, cx: cx0, cy: cy0, id: e.pointerId }; cv.setPointerCapture(e.pointerId); } });
    cv.addEventListener('pointerup', () => drag = null); cv.addEventListener('pointercancel', () => drag = null);
    cv.addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top;
      if (drag) { cx0 = drag.cx - (e.clientX - drag.x) / (k * z); cy0 = drag.cy + (e.clientY - drag.y) / (k * z); tipF.style.opacity = 0; draw(); return; }
      const i = at(sx, sy); if (i !== hi) { hi = i; draw(); }
      if (i < 0) { tipF.style.opacity = 0; return; }
      const rows = [`${num(j.a[i])} acres`];
      if (j.p[i] >= 0) rows.push(`county model: ${(j.p[i] / 10).toFixed(1)}% chance`);
      if (j.p12 && j.p12[i] >= 0) rows.push(`field model: ${(j.p12[i] / 10).toFixed(1)}% chance`);
      if (j.lab && j.lab[i] >= 0) rows.push(j.lab[i] ? 'photo: behind its neighbors' : 'photo: planted');
      tipF.innerHTML = rows.join('<br>'); tipF.style.left = sx + 'px'; tipF.style.top = sy + 'px'; tipF.style.opacity = 1; window.PPkeep && PPkeep(tipF); });
    cv.addEventListener('pointerleave', () => { tipF.style.opacity = 0; if (hi >= 0) { hi = -1; draw(); } });
    state.redraw = () => { size(); draw(); };
    size(); legend(); chain(); draw();
  }

  // redraw the charts and the field map when their width changes (rotation, window resize)
  let lastW = 0;
  new ResizeObserver(() => { const w = main.clientWidth; if (Math.abs(w - lastW) < 2) return; lastW = w; const c = byF[cur]; if (!c) return; drawAll(c, state.j && state.j.fips === cur ? state.j : null); state.redraw && state.j && state.j.fips === cur && state.redraw(); }).observe(main);

  paint(); table();
  const want = new URLSearchParams(location.search).get('c');
  pick(byF[want] ? want : '38021', false);
})();
