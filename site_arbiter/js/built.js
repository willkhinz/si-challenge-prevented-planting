/* How it's built (site_arbiter/built.html): the chapter's two moving pictures, each its own.
   - the layer stack: a pinned scene (.scn in story.js) whose frames follow the scroll. The frames are a Blender render of one
     real 10 km square of Sargent County, ND, one data layer added per step (scripts/built_scene/stack.py writes
     assets/built/stack/f###.webp and tags.json, where each layer's name sits on every frame).
   - the held-out counties: the first test's 12 counties, hidden one at a time, each with the two numbers the Counties page
     shows for it (assets/built/loco.js, written by scripts/82_built_loco.py). Click a county to hide it yourself.
   Runs after site.js and story.js (all three deferred). Nothing here changes a number. */
(() => {
  const D = document, NS = 'http://www.w3.org/2000/svg';
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const V = (() => { try { return new URL(D.currentScript.src).searchParams.get('v') || ''; } catch (e) { return ''; } })();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- the layer stack ---------- */
  const sec = D.querySelector('.hb-stack'), cv = sec && sec.querySelector('.hb-cv'), tagBox = sec && sec.querySelector('.hb-tags');
  if (cv) {
    const base = 'assets/built/stack/', ctx = cv.getContext('2d');
    let meta = null, imgs = [], want = 0, shown = -1, loading = false, step = 0, tags = [];
    const draw = () => {
      if (!meta) return;
      // the nearest frame which has arrived (they load in the background, the first one first)
      let k = -1; for (let d = 0; d < meta.n && k < 0; d++) { if (imgs[want - d]?.ok) k = want - d; else if (imgs[want + d]?.ok) k = want + d; }
      if (k >= 0 && k !== shown) { ctx.drawImage(imgs[k], 0, 0, cv.width, cv.height); shown = k; }
      place(k >= 0 ? k : 0);
    };
    const place = k => {
      const r = cv.getBoundingClientRect(), s = Math.min(r.width / meta.w, r.height / meta.h), ox = (r.width - meta.w * s) / 2, oy = (r.height - meta.h * s) / 2;
      const narrow = innerWidth < 834;            // phones: only the current layer's name, in one place above the stack
      meta.layers.forEach((L, j) => {
        const p = L.at[k] || [0, 0, 0], el = tags[j];
        el.style.transform = narrow ? 'translate(4px,2px)' : `translate(${(ox + p[0] * s).toFixed(1)}px,${(oy + p[1] * s - 9).toFixed(1)}px)`;
        el.classList.toggle('on', !!p[2]); el.classList.toggle('cur', j === Math.min(step, meta.layers.length - 1));
        if (L.d && el._i) el._i.textContent = L.d[k] ? `${L.sub.split(',')[0]}, now ${L.d[k]}` : L.sub;
      });
    };
    const load = () => {
      if (loading || !meta) return; loading = true;
      // every frame, a few at a time, starting from the one the reader is on
      const order = [...Array(meta.n).keys()].sort((a, b) => Math.abs(a - want) - Math.abs(b - want));
      let next = 0;
      const one = () => { if (next >= order.length) return; const i = order[next++], im = imgs[i];
        if (im.ok || im.src) return one();
        im.onload = () => { im.ok = true; if (Math.abs(i - want) <= Math.abs(shown - want) || shown < 0) draw(); one(); };
        im.onerror = one; im.src = base + meta.f.replace('#', String(i).padStart(3, '0')) + '?v=' + V; };
      for (let c = 0; c < 6; c++) one();
    };
    fetch(base + 'tags.json?v=' + V).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(m => {
      meta = m; cv.width = m.w; cv.height = m.h; imgs = Array.from({ length: m.n }, () => new Image());
      tags = m.layers.map(L => { const e = D.createElement('div'); e.className = 'hb-tag'; e.innerHTML = `${L.name}<i>${L.sub}</i>`; e._i = e.querySelector('i'); tagBox.appendChild(e); return e; });
      const f0 = imgs[0]; f0.onload = () => { f0.ok = true; draw(); }; f0.src = base + m.f.replace('#', '000') + '?v=' + V;
      if ('IntersectionObserver' in window) new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) load(); }, { rootMargin: '150% 0px' }).observe(sec);
      else load();
      // story.js moves the steps (t = card + progress toward the next card). The frames run over 6 states: the passes
      // arrive (0-1) while the first card is read, then each card's layer lands over states k .. k+0.9 as that card comes
      // up (t = k-0.35 .. k+0.15) and rests while it is read; the last card's state 5-6 closes the stack up.
      const ss = x => x * x * (3 - 2 * x), S = m.states || 6;
      const stateAt = t => {
        if (t <= .65) return Math.max(0, t) / .65;
        const k = Math.min(5, Math.floor(t + .35)), a = t - (k - .35);
        return cl(a < .5 ? k + .9 * ss(a / .5) : k + .9 + .1 * Math.min(1, (a - .5) / .5), 0, S);
      };
      sec.dispatchEvent(new CustomEvent('pp:3d', { detail: (t, i) => {
        step = i; want = Math.round(stateAt(t) / S * (m.n - 1)); draw(); } }));
      addEventListener('resize', () => { shown = -1; draw(); });
    }).catch(() => { cv.style.display = 'none'; });
  }

  /* ---------- what comes next: each date's name on the road (assets/built/ahead.json, from scripts/built_scene/ahead.py) ---------- */
  const road = D.querySelector('.hb-road');
  if (road) fetch('assets/built/ahead.json?v=' + V).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(j => {
    const box = road.querySelector('.hb-pins');
    j.pins.forEach(p => { const e = D.createElement('div'), [x, y] = p.at;
      e.className = 'hb-pin p-' + (p.w || 'up') + (x < 14 ? ' l' : x > 86 ? ' r' : '') + (/Jul 20|Aug 10/.test(p.t) ? ' w' : '');
      e.style.left = x + '%'; e.style.top = y + '%'; e.innerHTML = `${p.t}<i>${p.s}</i>`; box.appendChild(e); });
  }).catch(() => {});

  /* ---------- the held-out counties ---------- */
  const L = window.PP_LOCO, svg = D.querySelector('.hb-map'), read = D.querySelector('.hb-read');
  if (L && svg && read) {
    const pc = v => (v * 100).toFixed(1) + '%';
    svg.setAttribute('viewBox', L.vb.join(' '));
    // the two states' outlines (faint) and names, so the counties have a place
    (L.states || []).forEach(s => { const p = D.createElementNS(NS, 'path'); p.setAttribute('d', s.d); p.setAttribute('class', 'st'); p.setAttribute('vector-effect', 'non-scaling-stroke'); svg.appendChild(p); });
    const [vx, vy, vw, vh] = L.vb;
    [['North Dakota', vx + 4, vy + 11, 'start'], ['South Dakota', vx + vw - 4, vy + vh - 5, 'end']].forEach(([t, x, y, a]) => {
      const e = D.createElementNS(NS, 'text'); e.setAttribute('class', 'stn'); e.setAttribute('x', x); e.setAttribute('y', y); e.setAttribute('text-anchor', a); e.textContent = t; svg.appendChild(e); });
    const g = D.createElementNS(NS, 'g'), lab = D.createElementNS(NS, 'text');
    const paths = L.c.map((c, k) => { const p = D.createElementNS(NS, 'path'); p.setAttribute('d', c.d); p.setAttribute('vector-effect', 'non-scaling-stroke');
      p.addEventListener('click', () => { user = true; go(k); }); p.appendChild(D.createElementNS(NS, 'title')).textContent = `${c.n} County, ${c.st}`; g.appendChild(p); return p; });
    lab.setAttribute('text-anchor', 'middle'); svg.append(g, lab);
    const key = D.createElement('p'); key.className = 'hb-key'; key.innerHTML = '<span><i></i>The model learns from these 11</span><span><i class="h"></i>Hidden, then estimated</span>';
    read.after(key);
    let cur = -1, timer = 0, vis = false, user = false;
    const go = k => {
      cur = k; const c = L.c[k];
      paths.forEach((p, j) => p.classList.toggle('hid', j === k));
      g.appendChild(paths[k]);                   // on top, so its dashed outline is whole
      lab.setAttribute('x', c.x); lab.setAttribute('y', c.y + 3.5); lab.textContent = c.n;
      read.innerHTML = `<span class="k">Hidden from the model</span><b class="n">${c.n} County, ${c.st}</b><span class="v">estimated <b>${pc(c.est)}</b> · reported to FSA <b>${pc(c.fsa)}</b></span>`;
    };
    const tick = () => { clearTimeout(timer); if (!vis || user) return; go((cur + 1) % L.c.length); timer = setTimeout(tick, reduce ? 4200 : 2600); };
    go(0);
    // the numbers, as a table, for anyone who would rather read them
    const det = D.createElement('details'); det.className = 'nums';
    det.innerHTML = '<summary>Show the numbers</summary><table><thead><tr><th>County</th><th>Estimated</th><th>Reported to FSA</th></tr></thead><tbody>' +
      L.c.map(c => `<tr><td>${c.n}, ${c.st}</td><td>${pc(c.est)}</td><td>${pc(c.fsa)}</td></tr>`).join('') + '</tbody></table>';
    svg.closest('figure').appendChild(det);
    if ('IntersectionObserver' in window) new IntersectionObserver(es => { vis = es[es.length - 1].isIntersecting; if (vis) timer = setTimeout(tick, 1400); else clearTimeout(timer); }, { threshold: .35 }).observe(svg);
  }
})();
