/* Deck behavior for the Physics 2 presentation: one slide at a time, arrow keys / space / swipe / dots, the address (#model)
   so a slide can be reopened, speaker notes with a five-minute clock (N), full screen (F), and the three radar schematics on
   the physics slide. live.js listens for slide changes through window.Deck. */
(() => {
  const $ = id => document.getElementById(id);
  const slides = [...document.querySelectorAll('.slide')], N = slides.length;
  const NS = 'http://www.w3.org/2000/svg';
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const listeners = [];
  let cur = -1;

  /* ---------- the clock: starts on the first move off the title, 5:00 in all ---------- */
  let t0 = 0, tick = 0;
  const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const toSec = s => { const [m, x] = s.split(':').map(Number); return m * 60 + x; };
  const clock = () => {
    const el = t0 ? (Date.now() - t0) / 1000 : 0, end = toSec(slides[cur].dataset.end || '5:00');
    $('n-clock').textContent = mmss(el);
    const d = el - end;
    $('n-target').textContent = `This slide should end by ${mmss(end)}` + (t0 ? (d > 8 ? ` · ${mmss(d)} over` : d < -8 ? ` · ${mmss(-d)} ahead` : ' · on time') : ' · clock starts when you move on');
  };
  const startClock = () => { if (!t0) { t0 = Date.now(); tick = setInterval(clock, 500); } };
  $('n-reset').addEventListener('click', () => { t0 = Date.now(); if (!tick) tick = setInterval(clock, 500); clock(); });

  /* ---------- show a slide ---------- */
  function show(i, fromHash) {
    i = Math.max(0, Math.min(N - 1, i));
    if (i === cur) return;
    if (cur === 0 && i > 0) startClock();
    slides.forEach((s, k) => {
      const on = k === i;
      s.classList.toggle('on', on); s.classList.toggle('before', k < i);
      s.toggleAttribute('inert', !on); s.setAttribute('aria-hidden', on ? 'false' : 'true');
    });
    const was = cur; cur = i;
    slides[i].scrollTop = 0;
    document.querySelectorAll('#dots button').forEach((b, k) => b.setAttribute('aria-current', k === i ? 'true' : 'false'));
    $('prev').disabled = i === 0; $('next').disabled = i === N - 1;
    document.title = `${slides[i].dataset.name} · Which fields never got planted?`;
    const cue = slides[i].querySelector('.cue');
    $('n-body').innerHTML = cue ? cue.innerHTML : '';
    clock();
    if (!fromHash) history.replaceState(null, '', '#' + slides[i].id);
    listeners.forEach(f => f(i, was));
  }
  const go = d => show(cur + d);

  /* dots */
  const dots = $('dots');
  slides.forEach((s, k) => {
    const li = document.createElement('li'), b = document.createElement('button');
    b.type = 'button'; b.setAttribute('aria-label', `Slide ${k + 1}: ${s.dataset.name}`); b.title = s.dataset.name; b.innerHTML = '<i></i>';
    b.addEventListener('click', () => show(k)); li.appendChild(b); dots.appendChild(li);
  });
  $('prev').addEventListener('click', () => go(-1));
  $('next').addEventListener('click', () => go(1));

  /* keys: arrows and space move slides, except where they belong to a control */
  document.addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target, tag = t && t.tagName, typing = tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA' || (t && t.getAttribute && t.getAttribute('role') === 'tab');
    const k = e.key;
    if (k === 'n' || k === 'N') { $('b-notes').click(); return; }
    if (k === 'f' || k === 'F') { toggleFull(); return; }
    if (typing && (k === 'ArrowLeft' || k === 'ArrowRight' || k === 'ArrowUp' || k === 'ArrowDown' || k === 'Home' || k === 'End')) return;
    if (k === 'ArrowRight' || k === 'PageDown') { go(1); e.preventDefault(); }
    else if (k === 'ArrowLeft' || k === 'PageUp') { go(-1); e.preventDefault(); }
    else if (k === ' ' && tag !== 'BUTTON' && tag !== 'SUMMARY' && !typing) { go(e.shiftKey ? -1 : 1); e.preventDefault(); }
    else if (k === 'Home' && !typing) { show(0); e.preventDefault(); }
    else if (k === 'End' && !typing) { show(N - 1); e.preventDefault(); }
    else if (k === 'Escape' && !$('notes').hidden) { $('b-notes').click(); }
  });

  /* swipe on a phone: only a clearly horizontal move, and never from inside a chart, slider or the notes */
  let sx = 0, sy = 0, sOK = false;
  document.addEventListener('touchstart', e => { const t = e.target; sOK = !t.closest('input,select,.chart,.notes,.tabs'); sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, { passive: true });
  document.addEventListener('touchend', e => {
    if (!sOK) return;
    const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
    if (Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 1.8) go(dx < 0 ? 1 : -1);
  }, { passive: true });

  /* notes and full screen */
  $('b-notes').addEventListener('click', () => { const open = $('notes').hidden; $('notes').hidden = !open; $('b-notes').setAttribute('aria-pressed', open); });
  function toggleFull() { if (document.fullscreenElement) document.exitFullscreen(); else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => {}); }
  $('b-full').addEventListener('click', toggleFull);
  if (!document.documentElement.requestFullscreen) $('b-full').hidden = true;

  /* ---------- the three radar schematics (slide 3) ---------- */
  function scene(svg, o) {
    svg.setAttribute('viewBox', '0 0 300 200');
    const defs = mk('defs', {}, svg);
    const head = (id, col, sz = 11) => { const m = mk('marker', { id, viewBox: '0 0 10 10', refX: 8, refY: 5, markerWidth: sz, markerHeight: sz, markerUnits: 'userSpaceOnUse', orient: 'auto' }, defs); mk('path', { d: 'M1 1 L9 5 L1 9 Z', fill: col }, m); };
    head(o.id + 'i', '#6d7c8a'); head(o.id + 'e', '#2a6fdb', Math.max(12, o.w * 2.4));
    const gy = 148;                                           // ground line
    const g = mk('g', {}, svg);
    // ground
    mk('rect', { x: -400, y: gy, width: 1100, height: 80, fill: o.wet ? '#6a563f' : '#8c7656' }, g);   // wider than the view so a short, letterboxed scene keeps its ground edge to edge
    if (o.wet) for (const [y, a] of [[162, 0], [176, 14], [190, 6]]) mk('path', { d: `M${a - 400} ${y} q 20 -8 40 0` + ' t 40 0'.repeat(26), fill: 'none', stroke: '#6fb0f2', 'stroke-width': 2.4, opacity: .85 }, g);
    // plants
    let top = gy;
    if (o.canopy) {
      top = 86;
      for (let x = 24; x < 290; x += 21) {
        mk('line', { x1: x, y1: gy, x2: x + 2, y2: top + 6 + (x % 3) * 5, stroke: '#2f6f43', 'stroke-width': 2.5 }, g);
        for (const [dy, s] of [[0, -1], [16, 1], [30, -1], [44, 1]]) mk('ellipse', { cx: x + 2 + s * 8, cy: top + 14 + dy + (x % 3) * 3, rx: 9, ry: 3.6, fill: '#3f8a55', transform: `rotate(${s * -28} ${x + 2 + s * 8} ${top + 14 + dy + (x % 3) * 3})` }, g);
      }
    } else if (o.weeds) {
      for (let x = 30; x < 290; x += 52) { top = gy - 12; mk('path', { d: `M${x} ${gy} q 2 -9 -5 -13 M${x} ${gy} q 3 -8 7 -11`, fill: 'none', stroke: '#6d8a4f', 'stroke-width': 2 }, g); }
    }
    // pulse in (grey, dashed) and echo out (blue); both run along the slanted line of sight
    const dx = 0.42, hitY = o.canopy ? top + 4 : gy - 2, x0 = 66, inX = x0 + (hitY - 14) * dx;
    mk('line', { x1: x0, y1: 14, x2: inX, y2: hitY - 2, stroke: '#6d7c8a', 'stroke-width': 3, 'stroke-dasharray': '7 6', 'marker-end': `url(#${o.id}i)` }, g);
    const ex = inX + 30, eTop = 14;
    mk('line', { x1: ex, y1: hitY - 2, x2: ex - (hitY - 2 - eTop) * dx, y2: eTop + 4, stroke: '#2a6fdb', 'stroke-width': o.w, 'stroke-linecap': 'butt', 'marker-end': `url(#${o.id}e)` }, g);
    const t = mk('text', { x: 10, y: 20, fill: '#6d7c8a', 'font-size': 11, 'font-family': "'IBM Plex Mono',monospace" }, g); t.textContent = 'pulse';
    const t2 = mk('text', { x: 292, y: 20, fill: '#2a6fdb', 'font-size': 11, 'text-anchor': 'end', 'font-family': "'IBM Plex Mono',monospace" }, g); t2.textContent = 'echo';
  }
  scene($('sc-a'), { id: 'sa', wet: true, w: 10 });
  scene($('sc-b'), { id: 'sb', canopy: true, w: 4 });
  scene($('sc-c'), { id: 'sc', weeds: true, w: 2 });

  window.Deck = { on: f => listeners.push(f), get index() { return cur; } };
  const h = location.hash.slice(1), k = slides.findIndex(s => s.id === h);
  show(k >= 0 ? k : 0, true);
  if (k < 0) history.replaceState(null, '', location.pathname + location.search);
})();
