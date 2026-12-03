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

---

## 2026-12-02 (evening): Study area changed from Ohio to the James River valley (ND/SD)

**What happened:** Pulled the official FSA 2026 crop-acreage file (as of Nov 5, 2026). It has
a "Prevented Acres" column for every county and crop, which confirms we have real ground truth.
But **Ohio's 2026 prevented planting was tiny**: the worst county (Huron) lost about 3% of its corn
and soy, and most counties lost under 1%. The wet May caught up.

**Where 2026 PP actually happened (corn + soy, FSA):**
- North Dakota (454k ac) and South Dakota (212k ac). These are wet-season losses in the James River valley.
- Colorado and the Nebraska panhandle also had a lot of PP, but that's from drought or irrigation-water
  shortage, which is a different cause. Excluded to keep one clear story (too wet to plant).
- For scale: 2026 national PP across all crops = 3.48M acres; 2019 = 19.8M acres.

**New study area:** 12 counties fully inside NISAR track 033 ascending, frame 025. All 18 NISAR
acquisitions from Mar 12 to Oct 14, 2026 cover them, about every 12 days, always from the same
viewing geometry.

| County | FSA corn+soy PP acres | PP share |
|---|---|---|
| Dickey ND | 51,755 | 12.8% |
| LaMoure ND | 50,340 | 9.2% |
| Sargent ND | 44,030 | 11.8% |
| Barnes ND | 40,323 | 7.2% |
| Stutsman ND | 35,976 | 5.0% |
| Griggs ND | 10,552 | 4.6% |
| McPherson SD | 6,512 | 3.5% |
| McIntosh ND | 5,371 | 2.4% |
| Emmons ND | 3,528 | 1.1% |
| Logan ND | 2,691 | 1.4% |
| Kidder ND | 2,515 | 1.4% |
| Campbell SD | 1,829 | 1.1% |

All-crop PP in these counties: **271,851 acres** (corn 197k, soy 58k, wheat 6k, sunflower 4k, canola 3k).
Having both high-PP and low-PP counties gives a gradient to test against.

**Why this is better than Ohio anyway:** it has more PP, a single NISAR track with 18 dates, and big
uniform fields. Final planting dates there: corn May 25–31, soybeans June 10 (DTN), plus about 25 days
of late planting. So **any cropland field with no crop canopy by mid-July was not planted.**

**NISAR files are about 6.8 GB each** (36,000 x 36,000 pixels at 10 m, UTM 14N, gzip chunks of 512x512).
We stream only the chunks over the counties and compute per-field averages as we go.
Measured speed is about 4 chunks/s per connection, so several dates run in parallel.

**Field boundaries:** USDA NASS Crop Sequence Boundaries 2018–2025 (released Mar 27, 2026).
These are field-like polygons with the Cropland Data Layer crop for each year 2018–2025.
They're public domain.

**Labels plan:** clear-sky Sentinel-2 NDVI (greenness) per field from July to September, used to
create *reference* labels for confident cases only (clearly planted vs. clearly never green).
The radar model learns from those, and is then checked against FSA county totals, which come
from farmer reports rather than satellites. That makes FSA an independent check.
Clear Sentinel-2 days with under 10% cloud: Jul 16, 18, 31; Aug 2, 6, 7, 22, 27; Sep 4, 13.
