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
  // highlight galleries
  document.querySelectorAll('[data-gallery]').forEach(g => {
    const rail = g.querySelector('.rail'), pv = g.querySelector('.prev'), nx = g.querySelector('.next');
    if (!rail || !pv || !nx) return;
    const step = () => rail.querySelector('.card').getBoundingClientRect().width + 20;
    pv.addEventListener('click', () => rail.scrollBy({ left: -step(), behavior: reduce ? 'auto' : 'smooth' }));
    nx.addEventListener('click', () => rail.scrollBy({ left: step(), behavior: reduce ? 'auto' : 'smooth' }));
    const upd = () => { pv.disabled = rail.scrollLeft < 4; nx.disabled = rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 4; };
    rail.addEventListener('scroll', upd, { passive: true }); addEventListener('resize', upd); upd();
  });
})();
