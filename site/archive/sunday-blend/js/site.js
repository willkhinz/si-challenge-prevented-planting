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
