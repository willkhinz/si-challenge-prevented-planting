# Lab Notebook

A dated record of what was done, why, and what happened. It's written so Will can explain
every choice to judges, and it feeds the "Process and Learning" section of the write-up.

---

## 2026-12-02: Project chosen and scoped

**Decision:** Detect prevented-planting (PP) fields with NISAR L-band radar, NW Ohio, 2026 season.

**Why this problem**
- National scale: 19.6M PP acres and about $4.2B in PP indemnities in 2019 (CRS R46180).
- Radar fits it: wet planting seasons are cloudy, and radar sees through clouds.
- Official truth data exists: FSA publishes county-level prevented-planted acres every year.

**Why NW Ohio 2026**
- The spring was wet; Ohio planting stalled in May 2026 (Brownfield Ag News).
- Final planting dates: corn June 5, soybeans June 20 (Brownfield). A field that is still bare
  or flooded after those dates is a likely PP field.
- NISAR coverage check (NASA CMR, GCOV provisional, NW Ohio box -84.8,40.6,-83.0,41.7):
  Mar 3, Apr 6, May 10, **Jun 29, Jul 15** granules. The decisive months are well covered.

**Prior work found (sets the novelty bar)**
- Lawal et al. 2021 (Remote Sensing 13:2430): Sentinel-1 (C-band) + Landsat flood likelihood
  intersected with CDL fallow pixels, South Dakota 2019, county totals within 10% of FSA.
- 2025 SAR study of prevented rice sowing in coastal India (crop insurance use).
- Commercial: PlanetWatchers, Agrograph (closed, paid), plus patent US10062119B2.
- **Gap:** no published study using NISAR L-band for U.S. prevented planting; no open,
  field-level, free tool.

**Plan for the Dec 23 entry:** NISAR only; threshold baseline, then gradient-boosted classifier;
check against FSA county totals plus a blind hand-labeled sample.
**Plan for the research paper (Jan–Mar 2027):** add Sentinel-1 C-band and compare L vs C.

**Constraint noted:** local disk ~23 GB free, so NISAR files are read in pieces over the
network (or cropped then deleted). Nothing large is kept.
