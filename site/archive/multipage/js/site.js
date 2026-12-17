/* shared behaviour for every page: nav menu, scroll reveal, "+" detail sheets, highlight galleries */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // nav menu (phones)
  const nav = document.querySelector('.lnav'), mb = nav && nav.querySelector('.menu');
  const closeNav = () => { nav.classList.remove('open'); mb.setAttribute('aria-expanded', 'false'); };
  if (mb) {
    mb.addEventListener('click', () => { const o = nav.classList.toggle('open'); mb.setAttribute('aria-expanded', String(o)); });
    nav.querySelectorAll('nav a').forEach(a => a.addEventListener('click', closeNav));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) { closeNav(); mb.focus(); } });
  }
  // reveal on scroll
  const els = document.querySelectorAll('[data-reveal]');
  if (reduce || !('IntersectionObserver' in window)) els.forEach(e => e.classList.add('in'));
  else {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -10% 0px' });
    els.forEach(e => io.observe(e));
  }
  // "+" buttons open detail sheets
  document.querySelectorAll('[data-modal]').forEach(b => b.addEventListener('click', () => {
    const d = document.getElementById(b.dataset.modal); if (d && d.showModal) d.showModal();
  }));
  document.querySelectorAll('dialog.modal').forEach(d => {
    const x = d.querySelector('.x'); if (x) x.addEventListener('click', () => d.close());
    d.addEventListener('click', e => { if (e.target === d) d.close(); });
  });
  // tilt cards and tiles towards the pointer (mouse and trackpad only)
  if (!reduce && matchMedia('(hover: hover) and (pointer: fine)').matches) {
    document.querySelectorAll('.card, .tile').forEach(el => {
      el.addEventListener('pointermove', e => {
        const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
        el.style.rotate = `${-y} ${x} 0 ${Math.min(10, Math.hypot(x, y) * 16)}deg`;
        el.style.setProperty('--gx', (x + .5) * 100 + '%'); el.style.setProperty('--gy', (y + .5) * 100 + '%'); el.classList.add('tilt');
      });
      el.addEventListener('pointerleave', () => { el.style.rotate = ''; el.classList.remove('tilt'); });
    });
  }
  // season grounds + chapter rail: whichever section crosses the middle of the screen sets the page colour
  const grounds = [...document.querySelectorAll('[data-ground]')], chs = [...document.querySelectorAll('[data-ch]')];
  let rail = null;
  if (chs.length > 2) {
    rail = document.createElement('nav'); rail.className = 'chap'; rail.setAttribute('aria-label', 'Chapters');
    chs.forEach((s, i) => {
      if (!s.id) s.id = 'ch-' + i;
      const a = document.createElement('a'); a.href = '#' + s.id; a.innerHTML = `<i></i><span>${s.dataset.ch}</span>`;
      a.setAttribute('aria-label', s.dataset.ch); rail.appendChild(a);
    });
    document.body.appendChild(rail);
  }
  if (grounds[0]) document.body.dataset.ground = grounds[0].dataset.ground;
  if ('IntersectionObserver' in window && (grounds.length || rail)) {
    const mid = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      const s = e.target;
      if (s.dataset.ground) document.body.dataset.ground = s.dataset.ground;
      if (rail && s.dataset.ch) {
        const i = chs.indexOf(s);
        rail.querySelectorAll('a').forEach((a, k) => { a.classList.toggle('on', k === i); if (k === i) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
        rail.classList.toggle('ondark', s.matches('.dark, .h3d, .scrub'));
      }
    }), { rootMargin: '-50% 0px -50% 0px' });
    new Set([...grounds, ...chs]).forEach(s => mid.observe(s));
  }
  // closing curtain: today's date and the next 12-day NISAR repeat over the first frame (passes from Mar 12, 2026)
  const today = new Date(), fmt = d => d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
  document.querySelectorAll('[data-today]').forEach(e => e.textContent = 'Today · ' + fmt(today));
  const p0 = Date.UTC(2026, 2, 12), day = 864e5, t = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const next = new Date(p0 + Math.max(0, Math.ceil((t - p0) / (12 * day))) * 12 * day);
  document.querySelectorAll('[data-nextpass]').forEach(e => e.textContent = 'Next NISAR pass over track 033 ≈ ' + next.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }));
  // highlight galleries
  document.querySelectorAll('[data-gallery]').forEach(g => {
    const rail = g.querySelector('.rail'), pv = g.querySelector('.prev'), nx = g.querySelector('.next');
    if (!rail || !pv || !nx) return;
    const step = () => rail.querySelector('.card').getBoundingClientRect().width + 10;
    pv.addEventListener('click', () => rail.scrollBy({ left: -step(), behavior: reduce ? 'auto' : 'smooth' }));
    nx.addEventListener('click', () => rail.scrollBy({ left: step(), behavior: reduce ? 'auto' : 'smooth' }));
    const upd = () => { pv.disabled = rail.scrollLeft < 4; nx.disabled = rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 4; };
    rail.addEventListener('scroll', upd, { passive: true }); addEventListener('resize', upd); upd();
  });
})();
/* motion layer (only under html.mo): opening splash, smooth scroll, word-mask headlines, rolling digits, self-drawing
   hairlines, staggered tile reveals, media wipes, statement fill, crossing ribbons, closing marquee, widening night cards.
   window.PPM is set only after setup succeeds; until then <head> keeps a failsafe which drops back to the static page. */
(() => {
  const D = document, H = D.documentElement;
  if (!H.classList.contains('mo')) return;
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), $$ = (s, r = D) => [...r.querySelectorAll(s)];
  const once = (els, f, m = '0px 0px -12% 0px') => { const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); f(e.target); } }), { rootMargin: m }); els.forEach(e => io.observe(e)); };
  // smooth scrolling, if the library loaded
  let lenis = null;
  window.PPL = () => { if (lenis || !window.Lenis) return; window.PPLenis = lenis = new Lenis({ lerp: .1, anchors: { offset: -64 }, autoRaf: true, allowNestedScroll: true, prevent: n => !!(n.closest && n.closest('dialog')) }); if (H.classList.contains('intro')) lenis.stop(); };
  window.PPL();
  $$('dialog.modal').forEach(d => { new MutationObserver(() => d.open ? lenis?.stop() : lenis?.start()).observe(d, { attributes: true, attributeFilter: ['open'] }); });
  // scrub engine: one rAF pass over the visible scroll-linked elements
  const subs = new Map(); let raf = 0;
  const tick = () => { raf = 0; const h = innerHeight; subs.forEach((s, el) => { if (s.on) s.f(el.getBoundingClientRect(), h, el); }); };
  const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };
  const vis = new IntersectionObserver(es => { es.forEach(e => { const s = subs.get(e.target); if (s) s.on = e.isIntersecting; }); kick(); }, { rootMargin: '30% 0px' });
  const scrub = (el, f) => { subs.set(el, { f, on: false }); vis.observe(el); };
  addEventListener('scroll', kick, { passive: true }); addEventListener('resize', kick);
  // word masks
  const split = (el, cls) => { let i = 0; const walk = node => [...node.childNodes].forEach(n => {
    if (n.nodeType === 3) { const f = D.createDocumentFragment(); n.textContent.split(/(\s+)/).forEach(t => { if (!t) return; if (/^\s+$/.test(t)) { f.append(t); return; }
      const s = D.createElement('span'); s.style.setProperty('--i', i++);
      if (cls === 'fw') { s.className = 'fw'; s.textContent = t; } else { s.className = 'wi'; s.textContent = t; const w = D.createElement('span'); w.className = 'w'; w.append(s); f.append(w); return; }
      f.append(s); }); n.replaceWith(f); }
    else if (n.nodeType === 1 && !n.matches('br,sup,a,button,svg')) walk(n); });
    walk(el); el.classList.add('sp'); return i; };
  // rolling digits
  const odo = el => { const txt = el.textContent, v = D.createElement('span'); v.setAttribute('aria-hidden', 'true'); [...el.childNodes].forEach(n => v.append(n)); let k = 0;
    const walk = node => [...node.childNodes].forEach(n => { if (n.nodeType === 3 && /\d/.test(n.textContent)) { const f = D.createDocumentFragment();
      [...n.textContent].forEach(ch => { if (!/\d/.test(ch)) { f.append(ch); return; } const d = +ch, s0 = (d + 4 + k * 3) % 10, len = 11 + (d - s0 + 10) % 10;
        const od = D.createElement('span'); od.className = 'od'; od.innerHTML = `<i>${d}</i><span style="--k:${k++};--y:${-(len - 1) / len * 100}%">${Array.from({ length: len }, (_, j) => `<span>${(s0 + j) % 10}</span>`).join('')}</span>`; f.append(od); });
      n.replaceWith(f); } else if (n.nodeType === 1) walk(n); });
    walk(v); const sr = D.createElement('span'); sr.className = 'vh'; sr.textContent = txt; el.append(sr, v); el.classList.add('odo'); };
  // headlines (not in dialogs)
  const heads = $$('.t-head,.gal-head h2,.h3d-cap h2,.curtain .line,.spec>h2,.mq-none').filter(e => !e.closest('dialog'));
  heads.forEach(h => { split(h); h.removeAttribute('data-reveal'); });
  $$('.h3d-cap:not(.c0) h2').forEach(h => { const c = h.closest('.h3d-cap'), up = () => h.classList.toggle('in', c.classList.contains('on')); new MutationObserver(up).observe(c, { attributes: true, attributeFilter: ['class'] }); up(); });
  once(heads.filter(h => !h.closest('.h3d-cap')), h => h.classList.add('in'));
  // numbers
  const nums = $$('.stats b:not(.grad),.tile .big:not(.grad),.tile .mid,.card .num:not(.grad),.duel dd').filter(e => !e.closest('dialog'));
  nums.forEach(odo); once(nums, n => n.classList.add('in'));
  $$('.grad.big,.stats b.grad,.card .num.grad').forEach(g => { g.style.transition = 'opacity 1s var(--osmo),translate 1.2s var(--osmo)'; g.style.opacity = 0; g.style.translate = '0 40px'; once([g], x => { x.style.opacity = 1; x.style.translate = '0 0'; }); });
  // hairlines + groups
  $$('.stats').forEach(s => [...s.children].forEach((c, k) => c.style.setProperty('--k', k)));
  once($$('.spec,.stats,.foot .fn,.foot .crumbs,.foot .dir'), e => e.classList.add('in'));
  const groups = $$('.bento,.rail,.duel,.aside');
  groups.forEach(g => { g.removeAttribute('data-reveal'); [...g.children].forEach((c, k) => { c.removeAttribute('data-reveal'); c.style.setProperty('--k', k); }); });
  once(groups, g => { g.classList.add('in'); setTimeout(() => g.classList.add('done'), 1500 + g.children.length * 90); }, '0px 0px -8% 0px');
  // media wipes
  $$('.panel,.mapcard,.stage,.c3d').filter(e => !e.closest('dialog,.bento')).forEach(el => { el.classList.add('wipe'); scrub(el, (r, h) => { const c = 1 - cl((h - r.top) / (h * .5)); el.style.setProperty('--c', c.toFixed(4)); el.classList.toggle('wiped', c <= 0); }); });
  // statement fill
  $$('.fill').forEach(p => { p.style.setProperty('--n', split(p, 'fw')); scrub(p, (r, h) => p.style.setProperty('--p', cl((h * .9 - r.top) / (r.height + h * .4)).toFixed(4))); });
  // night cards widen to full bleed while they fill the screen
  $$('.sec.dark,.scrub').forEach(el => scrub(el, (r, h) => { const e = Math.min(cl((h - r.top) / (h * .75)), cl(r.bottom / (h * .75))), g = cl(innerWidth * .016, 10, 22);
    el.style.setProperty('--gi', (g * (1 - e)).toFixed(1) + 'px'); el.style.setProperty('--gr', (28 * (1 - e)).toFixed(1) + 'px'); }));
  // ribbons and closing marquee
  let lastY = scrollY, dir = 1, vel = 0;
  addEventListener('scroll', () => { const d = scrollY - lastY; lastY = scrollY; if (d) dir = Math.sign(d); vel = cl(vel + Math.abs(d) * .6, 0, 900); }, { passive: true });
  $$('.ribbons').forEach(sec => { const bands = $$('.rb', sec).map((b, i) => { const inn = b.querySelector('.rb-in'), t = inn.firstElementChild;
      for (let n = 0; n < 5; n++) inn.append(t.cloneNode(true)); return { b, inn, t, x: 0, s: i ? -1 : 1 }; });
    let on = false, last = 0; new IntersectionObserver(es => { on = es[0].isIntersecting; if (on) requestAnimationFrame(loop); }).observe(sec);
    const loop = now => { if (!on) return; const dt = Math.min(50, now - (last || now)) / 1000; last = now; vel *= .92;
      bands.forEach(o => { const w = o.t.offsetWidth || 1; o.x -= (70 + vel) * dt * dir * o.s; o.x = ((o.x % w) - w) % w; o.inn.style.transform = `translateX(${o.x.toFixed(1)}px)`; });
      requestAnimationFrame(loop); };
    scrub(sec, (r, h) => { const e = 1 - Math.pow(1 - cl((h - r.top) / (h * .6)), 3); bands[0].b.style.setProperty('--rx', (-28 * (1 - e)) + '%'); if (bands[1]) bands[1].b.style.setProperty('--rx', (28 * (1 - e)) + '%'); }); });
  $$('.mq').forEach((m, i) => { const t = m.firstElementChild; for (let n = 0; n < 3; n++) m.append(t.cloneNode(true));
    scrub(m, (r, h) => { const p = cl((h - r.top) / (h + r.height)); m.style.transform = `translateX(${i ? (-38 + p * 26) : (-8 - p * 26)}%)`; }); });
  // opening: hero headline + neighbours, after the splash or once fonts are in
  const heros = $$('.t-hero'); heros.forEach(h => { split(h); h.style.setProperty('--d0', '.15s'); let d = .1; [...h.parentElement.children].forEach(c => { if (c !== h) { c.classList.add('up'); c.style.setProperty('--d', (d += .12).toFixed(2) + 's'); } }); });
  const ready = () => { H.classList.add('ready'); heros.forEach(h => { h.classList.add('in'); [...h.parentElement.children].forEach(c => c.classList.add('in')); }); kick(); };
  const sp = D.querySelector('.splash');
  if (H.classList.contains('intro') && sp) {
    // the opening waits for the reader: once N-I-S-A-R has formed, a hint asks them to scroll (or swipe); the curtain follows
    // the gesture and lifts once it has been pulled far enough, otherwise it springs back
    const slots = $$('.sp-slot', sp), ease = 'cubic-bezier(.625,.05,0,1)';
    let done = false, armed = false, pull = 0, idle = 0, ty = null, lastWheel = 0;
    const need = () => Math.min(150, innerHeight * .16);
    const set = (y, back) => { sp.style.transition = back ? `transform .7s ${ease}` : 'none'; sp.style.transform = y > 0 ? `translateY(${(-y).toFixed(1)}px)` : ''; };
    const end = () => { if (done) return; done = true; sp.classList.add('out'); sp.style.transition = `transform 1.05s ${ease}`; sp.style.transform = 'translateY(-100%)';
      setTimeout(ready, 250);
      // a trackpad keeps sending wheel events as it coasts: hold the page still until they pause, so it opens at the top
      const open = () => { if (performance.now() - lastWheel < 160) return setTimeout(open, 60); H.classList.remove('intro'); lenis?.start(); sp.remove(); };
      setTimeout(open, 1100); };
    // each step waits for the one before it, so a busy first load can't make the letters appear before the last pictogram
    const flip = () => { if (sp.classList.contains('flip')) return; slots.forEach(s => s.style.setProperty('--w', (s.querySelector('b').offsetWidth / parseFloat(getComputedStyle(s).fontSize) + .02).toFixed(3) + 'em')); sp.classList.add('flip');
      setTimeout(() => { armed = true; sp.classList.add('ask'); }, 900); };
    slots[slots.length - 1].addEventListener('animationend', () => setTimeout(flip, 160), { once: true });
    requestAnimationFrame(() => { sp.classList.add('go'); setTimeout(flip, 2600); });   // fallback if animationend never fires
    addEventListener('wheel', e => { lastWheel = performance.now(); if (!armed || done) return; pull = Math.max(0, pull + (e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY));
      if (pull >= need()) return end(); set(pull); clearTimeout(idle); idle = setTimeout(() => { if (!done) { pull = 0; set(0, true); } }, 240); }, { passive: true });
    addEventListener('touchstart', e => { ty = e.touches[0].clientY; }, { passive: true });
    addEventListener('touchmove', e => { if (done || ty == null) return; e.preventDefault(); if (armed) { pull = Math.max(0, ty - e.touches[0].clientY); set(pull); } }, { passive: false });
    addEventListener('touchend', () => { if (done || ty == null) return; ty = null; if (armed && pull >= need() * .6) end(); else { pull = 0; set(0, true); } });
    addEventListener('keydown', e => { if (!done && armed && ['ArrowDown', 'PageDown', ' ', 'Enter', 'End', 'Tab'].includes(e.key)) { e.preventDefault(); end(); } });
    sp.querySelector('.sp-hint')?.addEventListener('click', () => { if (armed) end(); });
  } else Promise.race([D.fonts ? D.fonts.ready : 0, new Promise(r => setTimeout(r, 700))]).then(() => requestAnimationFrame(ready));
  window.PPM = 1;
})();
