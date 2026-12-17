/* shared behaviour for the story page: scroll reveal, tilt, grounds + chapter rail, closing button */
/* hover tooltips are centred on their point; near a screen edge, slide one back in (8 px margin). Charts call it after placing a tip */
window.PPkeep = tip => { tip.style.marginLeft = '0px'; const r = tip.getBoundingClientRect(), vw = document.documentElement.clientWidth;
  const s = r.left < 8 ? 8 - r.left : r.right > vw - 8 ? vw - 8 - r.right : 0; if (s) tip.style.marginLeft = s + 'px'; };
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // top nav (every page but the overview, which has none). Phones: the chevron opens the page list (Escape or a choice
  // closes it)
  const nav = document.querySelector('.lnav'), mb = nav && nav.querySelector('.menu');
  if (mb) {
    const close = () => { nav.classList.remove('open'); mb.setAttribute('aria-expanded', 'false'); };
    mb.addEventListener('click', () => mb.setAttribute('aria-expanded', String(nav.classList.toggle('open'))));
    nav.querySelectorAll('nav a').forEach(a => a.addEventListener('click', close));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) { close(); mb.focus(); } });
    document.addEventListener('click', e => { if (nav.classList.contains('open') && !nav.contains(e.target)) close(); });
  }
  // reveal on scroll
  const els = document.querySelectorAll('[data-reveal]');
  if (reduce || !('IntersectionObserver' in window)) els.forEach(e => e.classList.add('in'));
  else {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -10% 0px' });
    // arriving under the closing button's blue cover: start once it lifts, so the first screen's reveals are seen
    (window.PPshown || Promise.resolve()).then(() => els.forEach(e => io.observe(e)));
  }
  // tilt tiles towards the pointer (mouse and trackpad only)
  if (!reduce && matchMedia('(hover: hover) and (pointer: fine)').matches) {
    document.querySelectorAll('.tile').forEach(el => {
      el.addEventListener('pointermove', e => {
        const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
        el.style.rotate = `${-y} ${x} 0 ${Math.min(10, Math.hypot(x, y) * 16)}deg`;
        el.style.setProperty('--gx', (x + .5) * 100 + '%'); el.style.setProperty('--gy', (y + .5) * 100 + '%'); el.classList.add('tilt');
      });
      el.addEventListener('pointerleave', () => { el.style.rotate = ''; el.classList.remove('tilt'); });
    });
  }
  // <head> marked the page for 3D when the browser has WebGL at all; check it can really start (blocked GPUs can't), so the
  // stand-ins show at once instead of after the 3D code has downloaded
  if (/\bhas3d/.test(document.documentElement.className)) { let ok = false; try { const c = document.createElement('canvas'); ok = !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) {}
    if (!ok) document.documentElement.classList.remove('has3d', 'has3dc'); }
  // season grounds: whichever section crosses the middle of the screen sets the page colour
  const grounds = [...document.querySelectorAll('[data-ground]')];
  if (grounds[0]) document.body.dataset.ground = grounds[0].dataset.ground;
  if ('IntersectionObserver' in window && grounds.length) {
    const mid = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) document.body.dataset.ground = e.target.dataset.ground; }), { rootMargin: '-50% 0px -50% 0px' });
    grounds.forEach(s => mid.observe(s));
  }
  // near the end the page's root turns button-blue, so pulling past the bottom on an iPhone shows blue under the closing button
  const cur = document.querySelector('.nextp');
  if (cur && 'IntersectionObserver' in window) new IntersectionObserver(es => document.documentElement.classList.toggle('end', es[0].isIntersecting), { rootMargin: '100% 0px' }).observe(cur);
})();
/* motion layer (only under html.mo): opening splash, smooth scroll, word-mask headlines, rolling digits, self-drawing
   hairlines, staggered tile reveals, media wipes, statement fill, crossing ribbons, closing marquee, widening night cards.
   window.PPM is set only after setup succeeds; until then <head> keeps a failsafe which drops back to the static page. */
(() => {
  const D = document, H = D.documentElement;
  if (!H.classList.contains('mo')) return;
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), $$ = (s, r = D) => [...r.querySelectorAll(s)];
  const shown = window.PPshown || Promise.resolve();   // under an arrival cover (see <head>), reveals wait for it to lift
  const once = (els, f, m = '0px 0px -12% 0px') => { const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); f(e.target); } }), { rootMargin: m }); shown.then(() => els.forEach(e => io.observe(e))); };
  // smooth scrolling, if the library loaded
  let lenis = null;
  window.PPL = () => { if (lenis || !window.Lenis) return; window.PPLenis = lenis = new Lenis({ lerp: .1, autoRaf: true, allowNestedScroll: true }); if (H.classList.contains('intro')) lenis.stop(); };
  window.PPL();
  // in-page links (chapter rail, footnotes, footer, brand): Lenis's own anchor option lets the browser jump as well,
  // and the two scrolls land somewhere in between. Take the click, glide once to the target, keep the address
  // and Back button working, and move keyboard focus to the target.
  // land below the top nav (none on the overview, where --navh is 0)
  const navH = () => parseFloat(getComputedStyle(H).getPropertyValue('--navh')) || 0;
  const goTo = (t, immediate) => {
    lenis.scrollTo(Math.max(0, t.getBoundingClientRect().top + scrollY - navH(t)), { immediate, force: true });
    if (!t.matches('a[href],button,input,select,textarea,summary,[tabindex]')) t.setAttribute('tabindex', '-1');
    t.focus({ preventScroll: true });
  };
  D.addEventListener('click', e => {
    const a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a || !lenis || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const id = decodeURIComponent(a.getAttribute('href').slice(1)), t = id && D.getElementById(id);
    if (!t) return;
    e.preventDefault(); goTo(t); if (location.hash !== '#' + id) history.pushState(null, '', '#' + id);
  }, true);
  addEventListener('popstate', () => { if (!lenis) return; const t = location.hash && D.getElementById(decodeURIComponent(location.hash.slice(1))); t ? goTo(t) : lenis.scrollTo(0, { force: true }); });
  // scrub engine: one rAF pass over the visible scroll-linked elements
  const subs = new Map(); let raf = 0;
  // all reads first, then all writes: interleaving them would make the browser redo layout once per element per frame
  const tick = () => { raf = 0; const h = innerHeight, act = []; subs.forEach((s, el) => { if (s.on) act.push([s, el, el.getBoundingClientRect()]); }); act.forEach(([s, el, r]) => s.f(r, h, el)); };
  const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };
  const vis = new IntersectionObserver(es => { es.forEach(e => { const s = subs.get(e.target); if (s) s.on = e.isIntersecting; }); kick(); }, { rootMargin: '30% 0px' });
  const scrub = (el, f) => { subs.set(el, { f, on: false }); vis.observe(el); };
  addEventListener('scroll', kick, { passive: true }); addEventListener('resize', kick);
  // word masks
  const split = (el, cls) => { let i = 0; const walk = node => [...node.childNodes].forEach(n => {
    if (n.nodeType === 3) { const f = D.createDocumentFragment(); n.textContent.split(/([ \t\n\r\f]+)/).forEach(t => { if (!t) return; if (/^[ \t\n\r\f]+$/.test(t)) { f.append(t); return; }   // a no-break space keeps two words in one mask, so they wrap together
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
  // headlines: the opening headline is handled with the splash below, every other big one rises on scroll
  const opener = h => h.closest('.h3d-cap.c0,.fb3d');
  const heads = $$('.t-head,.t-hero,.h3d-cap h2,.spec>h2').filter(e => !opener(e));
  heads.forEach(h => { split(h); h.removeAttribute('data-reveal'); });
  $$('.h3d-cap:not(.c0) h2').forEach(h => { const c = h.closest('.h3d-cap'), up = () => h.classList.toggle('in', c.classList.contains('on')); new MutationObserver(up).observe(c, { attributes: true, attributeFilter: ['class'] }); up(); });
  once(heads.filter(h => !h.closest('.h3d-cap')), h => h.classList.add('in'));
  // numbers
  const nums = $$('.stats b:not(.grad),.tile .big:not(.grad),.tile .mid,.duel dd');
  nums.forEach(odo); once(nums, n => n.classList.add('in'));
  $$('.grad.big,.stats b.grad').forEach(g => { g.style.transition = 'opacity 1s var(--osmo),translate 1.2s var(--osmo)'; g.style.opacity = 0; g.style.translate = '0 40px'; once([g], x => { x.style.opacity = 1; x.style.translate = '0 0'; }); });
  // hairlines + groups
  $$('.stats').forEach(s => [...s.children].forEach((c, k) => c.style.setProperty('--k', k)));
  once($$('.spec,.stats,.foot .fn,.foot .dir'), e => e.classList.add('in'));
  const groups = $$('.bento,.duel,.aside');
  groups.forEach(g => { g.removeAttribute('data-reveal'); [...g.children].forEach((c, k) => { c.removeAttribute('data-reveal'); c.style.setProperty('--k', k); }); });
  once(groups, g => { g.classList.add('in'); setTimeout(() => g.classList.add('done'), 1500 + g.children.length * 90); }, '0px 0px -8% 0px');
  // media wipes
  $$('.panel,.mapcard,.stage,.c3d').filter(e => !e.closest('.bento')).forEach(el => { el.classList.add('wipe'); scrub(el, (r, h) => { const c = 1 - cl((h - r.top) / (h * .5)); el.style.setProperty('--c', c.toFixed(4)); el.classList.toggle('wiped', c <= 0); }); });
  // statement fill
  $$('.fill').forEach(p => { p.style.setProperty('--n', split(p, 'fw')); scrub(p, (r, h) => p.style.setProperty('--p', cl((h * .9 - r.top) / (r.height + h * .4)).toFixed(4))); });
  // night cards widen to full bleed while they fill the screen; an edge marked data-join (top / bottom) meets a full-width
  // black section and stays full width there, so no white corners show at the seam
  $$('.sec.dark,.scrub').forEach(el => { const j = el.dataset.join || '';
    scrub(el, (r, h) => { const e = Math.min(/top/.test(j) ? 1 : cl((h - r.top) / (h * .75)), /bottom/.test(j) ? 1 : cl(r.bottom / (h * .75))), g = cl(innerWidth * .016, 10, 22);
      el.style.setProperty('--gi', (g * (1 - e)).toFixed(1) + 'px'); el.style.setProperty('--gr', (28 * (1 - e)).toFixed(1) + 'px'); }); });
  // ribbons and closing marquee
  let lastY = scrollY, dir = 1, vel = 0, sd = 1;     // sd eases towards dir, so the ribbons turn round instead of snapping
  addEventListener('scroll', () => { const d = scrollY - lastY; lastY = scrollY; if (d) dir = Math.sign(d); vel = cl(vel + Math.abs(d) * .6, 0, 900); }, { passive: true });
  $$('.ribbons').forEach(sec => { const bands = $$('.rb', sec).map((b, i) => { const inn = b.querySelector('.rb-in'), t = inn.firstElementChild;
      for (let n = 0; n < 5; n++) inn.append(t.cloneNode(true)); return { b, inn, t, x: 0, s: i ? -1 : 1 }; });
    const measure = () => bands.forEach(o => { o.w = o.t.offsetWidth || 1; }); measure(); addEventListener('resize', measure); D.fonts?.ready.then(measure);
    let on = false, last = 0; new IntersectionObserver(es => { on = es[0].isIntersecting; last = 0; if (on) requestAnimationFrame(loop); }).observe(sec);
    // time-based (not per-frame) easing, so the motion is the same at 60 and 120 Hz
    const loop = now => { if (!on) return; const dt = Math.min(50, now - (last || now)) / 1000; last = now;
      vel *= Math.exp(-dt / .2); sd += (dir - sd) * (1 - Math.exp(-dt / .28));
      bands.forEach(o => { o.x -= (70 + vel) * dt * sd * o.s; o.x = ((o.x % o.w) - o.w) % o.w; o.inn.style.transform = `translate3d(${o.x.toFixed(2)}px,0,0)`; });
      requestAnimationFrame(loop); };
    scrub(sec, (r, h) => { const e = 1 - Math.pow(1 - cl((h - r.top) / (h * .6)), 3); bands[0].b.style.setProperty('--rx', (-28 * (1 - e)) + '%'); if (bands[1]) bands[1].b.style.setProperty('--rx', (28 * (1 - e)) + '%'); }); });
  $$('.mq').forEach((m, i) => { const t = m.firstElementChild; for (let n = 0; n < 3; n++) m.append(t.cloneNode(true));
    scrub(m, (r, h) => { const p = cl((h - r.top) / (h + r.height)); m.style.transform = `translateX(${i ? (-38 + p * 26) : (-8 - p * 26)}%)`; }); });
  // opening: hero headline + neighbours, after the splash or once fonts are in
  const heros = $$('.t-hero').filter(opener); heros.forEach(h => { split(h); h.style.setProperty('--d0', '.15s'); let d = .1; [...h.parentElement.children].forEach(c => { if (c !== h) { c.classList.add('up'); c.style.setProperty('--d', (d += .12).toFixed(2) + 's'); } }); });
  const ready = () => { H.classList.add('ready'); heros.forEach(h => { h.classList.add('in'); [...h.parentElement.children].forEach(c => c.classList.add('in')); }); kick(); };
  const sp = D.querySelector('.splash');
  if (H.classList.contains('intro') && sp) {
    // the opening waits for the reader: once U-N-S-O-W-N has formed, a hint asks them to scroll (or swipe); the curtain follows
    // the gesture and lifts once it has been pulled far enough, otherwise it springs back
    const slots = $$('.sp-slot', sp), ease = 'cubic-bezier(.625,.05,0,1)';
    let done = false, armed = false, pull = 0, idle = 0, ty = null, lastWheel = 0;
    const need = () => Math.min(150, innerHeight * .16);
    const set = (y, back) => { sp.style.transition = back ? `transform .7s ${ease}` : 'none'; sp.style.transform = y > 0 ? `translateY(${(-y).toFixed(1)}px)` : ''; };
    // under the curtain, go to the top of the story, or to the chapter the address names (old page links land there); coming
    // Back from a link the reader followed, to where they left off (noted in this history entry when they left, see below)
    const nav = performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
    const was = nav && nav.type === 'back_forward' && history.state && typeof history.state.ppY === 'number' ? history.state.ppY : null;
    const land = () => { const id = decodeURIComponent(location.hash.slice(1)), t = id && D.getElementById(id);
      scrollTo({ top: was != null ? Math.min(was, H.scrollHeight - innerHeight) : t ? Math.max(0, t.getBoundingClientRect().top + scrollY) : 0, behavior: 'instant' }); };
    const end = () => { if (done) return; done = true; land(); sp.classList.add('out'); sp.style.transition = `transform 1.05s ${ease}`; sp.style.transform = 'translateY(-100%)';
      setTimeout(ready, 250);
      // a trackpad keeps sending wheel events as it coasts: hold the page still until they pause, so it opens at the top
      const open = () => { if (performance.now() - lastWheel < 160) return setTimeout(open, 60); H.classList.remove('intro'); land(); lenis?.start(); sp.remove(); };
      setTimeout(open, 1100); };
    // each step waits for the one before it, so a busy first load can't make the letters appear before the last pictogram
    const flip = () => { if (sp.classList.contains('flip')) return; slots.forEach(s => s.style.setProperty('--w', (s.querySelector('b').offsetWidth / parseFloat(getComputedStyle(s).fontSize) + .02).toFixed(3) + 'em')); sp.classList.add('flip');
      // the hint comes once the 3D opening behind the curtain has drawn its first view (on a slow connection that takes a
      // while), but never more than 4 s later than usual: after that the map fills in where the reader already is
      const t0 = performance.now(), ask = () => { if (H.classList.contains('h3d-ready') || !H.classList.contains('has3d') || performance.now() - t0 > 4900) { armed = true; sp.classList.add('ask'); } else setTimeout(ask, 150); };
      setTimeout(ask, 900); };
    slots[slots.length - 1].addEventListener('animationend', () => setTimeout(flip, 160), { once: true });
    requestAnimationFrame(() => { sp.classList.add('go'); setTimeout(flip, 2600); });   // fallback if animationend never fires
    addEventListener('wheel', e => { lastWheel = performance.now(); if (!armed || done) return; pull = Math.max(0, pull + (e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY));
      if (pull >= need()) return end(); set(pull); clearTimeout(idle); idle = setTimeout(() => { if (!done) { pull = 0; set(0, true); } }, 240); }, { passive: true });
    addEventListener('touchstart', e => { ty = e.touches[0].clientY; }, { passive: true });
    addEventListener('touchmove', e => { if (done || ty == null) return; e.preventDefault(); if (armed) { pull = Math.max(0, ty - e.touches[0].clientY); set(pull); } }, { passive: false });
    addEventListener('touchend', () => { if (done || ty == null) return; ty = null; if (armed && pull >= need() * .6) end(); else { pull = 0; set(0, true); } });
    addEventListener('keydown', e => { if (!done && armed && ['ArrowDown', 'PageDown', ' ', 'Enter', 'End', 'Tab'].includes(e.key)) { e.preventDefault(); end(); } });
    sp.querySelector('.sp-hint')?.addEventListener('click', () => { if (armed) end(); });
  } else {
    Promise.race([D.fonts ? D.fonts.ready : 0, new Promise(r => setTimeout(r, 700))]).then(() => shown).then(() => requestAnimationFrame(ready));
    // a chapter page reached with Back / Forward or reloaded: put the reader back where they were, once everything has
    // loaded (the page turns the browser's own restoring off; the place is noted on pagehide, below). The overview's
    // reload starts at the top instead (Will's ask), see the opening above
    const nav = performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
    let was = nav && nav.type === 'back_forward' && history.state && typeof history.state.ppY === 'number' ? history.state.ppY : null;
    if (nav && nav.type === 'reload') { try { const v = sessionStorage.getItem('ppY:' + location.pathname); if (v !== null) was = +v; } catch (e) {} }
    if (was != null) {
      const put = () => requestAnimationFrame(() => { const y = Math.min(was, H.scrollHeight - innerHeight); window.PPLenis ? PPLenis.scrollTo(y, { immediate: true, force: true }) : scrollTo({ top: y, behavior: 'instant' }); });
      D.readyState === 'complete' ? put() : addEventListener('load', put, { once: true });
    }
  }
  // leaving for another page: note the scroll position in this history entry, so Back lands there after the opening
  // (the page turns the browser's own scroll restoring off, so a reload starts at the top)
  // (Chrome drops a history entry's state on reload, so the place is also kept per page for the tab's session)
  addEventListener('pagehide', () => { try { history.replaceState(Object.assign({}, history.state, { ppY: Math.round(window.PPnextY ?? scrollY) }), ''); sessionStorage.setItem('ppY:' + location.pathname, Math.round(window.PPnextY ?? scrollY)); } catch (e) {} });
  window.PPM = 1;
})();
/* keep the reader's place when the screen changes width (a phone turned on its side, a window resized). Safari doesn't
   do this at all and Chrome gives up on this page, whose scroll scenes are sized in screen heights, so a turned phone
   would land chapters away. A moment after each scroll stops, note the smallest thing crossing a line 30% down the
   screen and how far into it the line falls (with its parents up to the section, for when it is hidden or redrawn in
   the new layout; the section alone where nothing smaller crosses the line), or, inside a full-screen scene, how far
   through the scene the reader is; after a width change, put that back. Positions are layout positions, so a reveal
   animation still under way doesn't skew them. Height-only changes (a phone's address bar or keyboard) are left alone. */
(() => {
  const D = document, H = D.documentElement, LINE = .3, XS = [.5, .3, .7, .15, .85];
  const SCENE = '.h3d,.kin,.scrub,html.has3d .m3d,html.nxs .nextp', STICK = '.h3d-stick,.kin-in,.scrub .stick,.vis-stick,.cmp-pick,.splash,.m3d-stick,.nextp a';
  const top = e => { let y = 0; for (let n = e; n; n = n.offsetParent) y += n.offsetTop; return y; };   // page position, ignoring transforms
  const shown = e => e.isConnected && e.getClientRects().length > 0 && e.offsetHeight > 0;
  const html = e => { while (e && !(e instanceof HTMLElement)) e = e.parentElement; return e; };       // an SVG part -> its HTML box
  let place = null, w = H.clientWidth, t = 0, frozen = false;
  const max = () => H.scrollHeight - innerHeight;
  // the smallest element in the story (not a pinned one) under any of a few points at height y on the screen
  const under = y => { let el = null, eh = 1e9;
    for (const fx of XS) for (const p of D.elementsFromPoint(innerWidth * fx, y)) {
      const e = html(p); if (!e || !e.closest('main section') || e.closest(STICK)) continue;
      const h = e.offsetHeight; if (h > 0 && h <= innerHeight && h < eh) { el = e; eh = h; } break;
    }
    return el; };
  const note = () => {
    if (H.classList.contains('intro') || frozen) return;
    if (scrollY < 2) return void (place = { top: 1 });
    if (scrollY > max() - 2) return void (place = { end: 1 });
    const y = innerHeight * LINE, line = scrollY + y, scene = D.elementsFromPoint(innerWidth / 2, y).find(e => e.matches(SCENE));
    if (scene) return void (place = { scene, f: (scrollY - top(scene)) / Math.max(1, scene.offsetHeight - innerHeight) });
    let el = null, off = 0;
    for (const dy of [0, 24, 48, 96, 160, 240]) if ((el = under(y + dy))) { off = dy; break; }   // a gap: the next thing below
    // nothing small enough: the section itself
    if (!el) { el = D.elementsFromPoint(innerWidth / 2, y).find(e => e.matches('main section') && !e.closest(STICK)); off = 0; if (!el) return void (place = null); }
    const chain = [], sec = el.closest('main section');
    for (let e = el; e && sec.contains(e); e = e.parentElement) chain.push([e, (line + off - top(e)) / Math.max(1, e.offsetHeight)]);
    place = { chain, off };
  };
  const go = y => { y = Math.max(0, Math.min(max(), Math.round(y))); if (Math.abs(y - scrollY) < 2) return;
    const L = window.PPLenis; if (L) { L.resize(); L.scrollTo(y, { immediate: true, force: true }); } else scrollTo({ top: y, behavior: 'instant' }); };
  const restore = () => {
    const p = place; if (!p || H.classList.contains('intro')) return;
    if (p.top) return go(0);
    if (p.end) return go(max());
    if (p.scene) return shown(p.scene) && go(top(p.scene) + p.f * (p.scene.offsetHeight - innerHeight));
    const hit = p.chain.find(([e]) => shown(e)); if (!hit) return;
    go(top(hit[0]) + hit[1] * hit[0].offsetHeight - p.off - innerHeight * LINE);
  };
  addEventListener('scroll', () => { clearTimeout(t); t = setTimeout(note, 150); }, { passive: true });
  addEventListener('resize', () => {
    if (H.clientWidth === w) return; w = H.clientWidth;   // the layout width: a pinch-zoom on an iPhone changes innerWidth, not this
    // the other resize handlers (3D scenes, scrubbers) run first; then once more when late layout (fonts, maps) has settled.
    // The place stays as it was until the reader scrolls, taps, types or goes Back (late layout can move the page by itself),
    // so turning back lands exactly where they were
    frozen = true; requestAnimationFrame(restore); setTimeout(restore, 450);
  });
  ['wheel', 'touchstart', 'pointerdown', 'keydown', 'popstate', 'hashchange'].forEach(n => addEventListener(n, () => { frozen = false; }, { passive: true, capture: true }));
  addEventListener('load', () => setTimeout(note, 300));
})();
/* the closing button (Will, Dec 4): "either the button takes them there or they scroll down and it says the title and it
   expands across their page and then they are on that next page". A rounded blue card with the next chapter's name; keep
   scrolling and it widens to fill the screen, the name grows and a bar fills, and at the very end the next page opens.
   Both ways hand the name over, so the new page opens under the same blue and name, which then lift away (_head.html).
   Reduced motion: a plain full-screen button. */
(() => {
  const D = document, H = D.documentElement, sec = D.querySelector('.nextp');
  if (!sec || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const a = sec.querySelector('a'), name = sec.querySelector('.t').textContent.trim();
  const hand = () => { try { sessionStorage.setItem('pp:arrive', JSON.stringify({ t: name, to: new URL(a.href, location.href).pathname, at: Date.now() })); } catch (e) {} };
  a.addEventListener('click', e => { if (!e.defaultPrevented && !e.button && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) hand(); });
  if (!('IntersectionObserver' in window)) return;
  H.classList.add('nxs');
  const secTop = () => sec.getBoundingClientRect().top + scrollY;
  const prog = () => Math.min(1, Math.max(0, -sec.getBoundingClientRect().top / Math.max(1, sec.offsetHeight - innerHeight)));
  // carried over only by scrolling down through the end, never by landing there (Back, a reload, a turned phone)
  let raf = 0, armed = false, gone = false, near = false, lastY = scrollY;
  const paint = () => { raf = 0;
    const p = prog(), e = Math.min(1, p / .55), g = Math.max(0, (p - .55) / .45), down = scrollY > lastY; lastY = scrollY;
    a.style.setProperty('--e', e.toFixed(4)); a.style.setProperty('--g', g.toFixed(4));
    if (p < .9) armed = true;
    if (armed && down && !gone && p >= .98) { gone = true; window.PPnextY = Math.round(secTop()); hand(); location.assign(a.href); }
  };
  const tick = () => { if (near && !raf) raf = requestAnimationFrame(paint); };
  new IntersectionObserver(es => { near = es[0].isIntersecting; tick(); }, { rootMargin: '50% 0px' }).observe(sec);
  addEventListener('scroll', tick, { passive: true });
  addEventListener('resize', tick);
  // back from the next page with the old one kept in memory: it is still at the full-screen end, so go back to the card
  addEventListener('pageshow', e => { if (!e.persisted || !gone) return; gone = false; armed = false; window.PPnextY = undefined;
    const y = secTop(), L = window.PPLenis; L ? L.scrollTo(y, { immediate: true, force: true }) : scrollTo({ top: y, behavior: 'instant' }); lastY = scrollY; tick(); });
  paint();
})();
