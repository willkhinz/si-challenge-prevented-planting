/* The simulation engine behind simulate.html (Will, Dec 15: "an interactive simulation ... that allows you to mess with the
   variables"). It repeats school_report/sim_school.py in the browser, on the same real 2026 fields (assets/sim/data.js,
   written by scripts/60_sim_assets.py):

   a simulated 10 km cell holds n fields. Each is unplanted with chance u. An unplanted field is drawn from the real fields the
   Sentinel-2 photos showed behind their neighbors; any other from the rest; each carries its real July leaf echo relative to
   its own real cell's median, and its real acres. One cell-wide offset (real cell-to-cell differences) is added to every
   field of the cell, so the echo of a cell as a whole varies as it does in the real data.
   - neighbor rule: a field is flagged when its echo is more than T dB below the MEDIAN OF ITS OWN CELL (the offset cancels)
   - absolute rule: flagged when its echo is more than T dB below the 2026 median of normal fields, whatever its neighbors do
   the estimate is the flagged share of the cell's acres; the truth is the unplanted share of the cell's acres.
   The real-data test (rule across the 12 counties) is step 9c's rule exactly: T = 3 dB reproduces county_validation_v3's rule_share.
   Works in a page (window.SimCore) and in node (module.exports), so the engine can be tested without a browser. */
(function (root) {
  'use strict';

  /* small, seeded random numbers (mulberry32) so a seed always gives the same cells */
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function median(sorted) {
    const n = sorted.length;
    return n % 2 ? sorted[(n - 1) >> 1] : (sorted[n / 2 - 1] + sorted[n / 2]) / 2;
  }

  /* the pools of real fields: normal ones (N) and the photo-unplanted ones (U), for all counties or one */
  function pools(D, county) {
    const f = D.f, N = { hv: [], ac: [] }, U = { hv: [], ac: [] };
    for (let i = 0; i < f.hv.length; i++) {
      if (county >= 0 && f.cy[i] !== county) continue;
      const P = f.u[i] ? U : N;
      P.hv.push(f.hv[i] / 1000);
      P.ac.push(f.ac[i]);
    }
    const s = Float64Array.from(N.hv).sort();
    return { N, U, med: median(s), nN: N.hv.length, nU: U.hv.length };
  }

  /* score one cell: both rules and the truth */
  function scoreCell(P, D, r, u, n, T, offScale) {
    const hv = new Float64Array(n), ac = new Float64Array(n), isU = new Uint8Array(n);
    let tot = 0, tru = 0;
    for (let i = 0; i < n; i++) {
      const un = P.nU > 0 && r() < u, S = un ? P.U : P.N, j = Math.floor(r() * S.hv.length);
      hv[i] = S.hv[j] - P.med; ac[i] = S.ac[j]; isU[i] = un ? 1 : 0;
      tot += ac[i]; if (un) tru += ac[i];
    }
    const off = D.offs[Math.floor(r() * D.offs.length)] * offScale;
    const sorted = Float64Array.from(hv).sort(), m = median(sorted);
    let nb = 0, ab = 0;
    for (let i = 0; i < n; i++) {
      if (hv[i] - m < -T) nb += ac[i];
      if (hv[i] + off < -T) ab += ac[i];
    }
    return { truth: tru / tot, nb: nb / tot, ab: ab / tot, hv, ac, isU, m, off, T, tot, tru };
  }

  function quant(sorted, q) {
    const p = q * (sorted.length - 1), i = Math.floor(p), w = p - i;
    return sorted[i] * (1 - w) + (sorted[Math.min(i + 1, sorted.length - 1)]) * w;
  }

  /* the sweep from normal to extreme: for each u, `reps` cells; mean truth, mean estimates and the 5-95% band of each rule */
  function sweepPoint(P, D, r, u, n, T, offScale, reps) {
    const t = new Float64Array(reps), a = new Float64Array(reps), b = new Float64Array(reps);
    for (let i = 0; i < reps; i++) {
      const c = scoreCell(P, D, r, u, n, T, offScale);
      t[i] = c.truth; a[i] = c.nb; b[i] = c.ab;
    }
    const mean = x => x.reduce((s, v) => s + v, 0) / x.length;
    const sa = Float64Array.from(a).sort(), sb = Float64Array.from(b).sort();
    return { u, truth: mean(t), nb: mean(a), nbLo: quant(sa, .05), nbHi: quant(sa, .95), ab: mean(b), abLo: quant(sb, .05), abHi: quant(sb, .95) };
  }

  /* where the neighbor rule stops being usable: the first true share at which its average estimate is more than 5 points BELOW
     the truth (linear between the simulated points, as the report does); null when it never is */
  function breakPoint(pts) {
    for (let i = 0; i < pts.length; i++) {
      const g = pts[i].truth - pts[i].nb;
      if (g > .05) {
        if (i === 0) return { u: pts[0].u, truth: pts[0].truth };
        const p = pts[i - 1], g0 = p.truth - p.nb, w = (.05 - g0) / (g - g0);
        return { u: p.u + w * (pts[i].u - p.u), truth: p.truth + w * (pts[i].truth - p.truth) };
      }
    }
    return null;
  }

  /* the real-data test: the neighbor rule on every real field of the 12 counties (T dB below the cell median) */
  function realRule(D, T) {
    const f = D.f, C = D.counties, flag = new Float64Array(C.length), tot = new Float64Array(C.length);
    for (let i = 0; i < f.hv.length; i++) {
      tot[f.cy[i]] += f.ac[i];
      if (f.hv[i] / 1000 < -T) flag[f.cy[i]] += f.ac[i];
    }
    const out = C.map((c, i) => ({ c, share: flag[i] / (tot[i] + c.noEcho), fsa: c.fsa }));
    const n = out.length, mx = out.reduce((s, o) => s + o.share, 0) / n, my = out.reduce((s, o) => s + o.fsa, 0) / n;
    let sxy = 0, sxx = 0, syy = 0;
    for (const o of out) { sxy += (o.share - mx) * (o.fsa - my); sxx += (o.share - mx) ** 2; syy += (o.fsa - my) ** 2; }
    const acres = out.reduce((s, o) => s + o.share * o.c.base, 0), fsaAcres = out.reduce((s, o) => s + o.c.fsaAcres, 0);
    return { rows: out, r: sxy / Math.sqrt(sxx * syy), acres, fsaAcres };
  }

  const api = { rng, pools, scoreCell, sweepPoint, breakPoint, realRule, median, quant };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.SimCore = api;
})(typeof window !== 'undefined' ? window : globalThis);
