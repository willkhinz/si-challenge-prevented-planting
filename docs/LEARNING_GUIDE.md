# Learning Guide: what you need to understand to defend this project

Read this alongside `LAB_NOTEBOOK.md`. Each section ends with **judge questions** you should be able
to answer without notes.

---

## 1. Prevented planting (the problem)
- Crop insurance (USDA's Risk Management Agency, through private insurers) pays a farmer who **couldn't
  plant** an insured crop by the **final planting date** because of an insured cause, usually too much
  water. The payment is a share of the guarantee: typically 55% for corn and 60% for soybeans.
- **Late planting period:** about 25 days after the final date. You can still plant, but coverage drops
  1% per day.
- In ND/SD the final dates are corn about May 25–31 and soybeans about June 10, so by mid-July every
  field that will be planted has been planted.
- Farmers report PP acres to their FSA office within 15 days after the final planting date. **FSA's
  county totals are our ground truth.** They're self-reported and later spot-checked, so they're not
  perfect either.
- PP is often **partial**: plant the dry ground, claim the wet sloughs. That's why we also built a
  pixel-level model, not just a whole-field one.

**Judge questions:** Why can't you just use FSA's data? (It's county totals, months late, and not a map.)
Why does a field-level map matter? (Targeted checks, faster payouts, and finding where the water problems are.)

## 2. Radar and SAR basics
- A **Synthetic Aperture Radar** satellite sends microwave pulses and measures the echo
  (**backscatter**). It works at night and **through clouds**, which is what matters in a wet spring.
- **Wavelength (band):** NISAR's L-band is about 24 cm and Sentinel-1's C-band is about 5.5 cm. Longer
  waves pass through leaves and interact with stems and soil. That makes L-band more sensitive to
  biomass and to what's under the canopy.
- **Polarization:** the radar sends and receives Horizontal or Vertical waves.
  - **HH** (send H, receive H): surface scattering. Sensitive to soil moisture and roughness. **Open
    water is very dark** in HH because it's a smooth mirror that bounces the signal away.
  - **HV** (send H, receive V): **volume scattering** from a canopy. A growing corn or soy crop scrambles
    the polarization, so HV goes **up by several dB** as the canopy grows. Bare soil has low HV.
- **Decibels (dB):** 10·log10(power). Each +3 dB is double the power and +10 dB is ten times.
- **Speckle:** grainy noise in radar images. We reduce it by averaging pixels (3x3 smoothing, or the
  whole field).
- **Incidence angle:** fields at the near and far edges of the 240 km swath are seen at different angles,
  so their brightness differs. We handle this by comparing each field to its **neighbors within 10 km**
  on the same date ("relative" features). Neighbors share the angle and the weather.
- **GCOV:** NISAR's "Geocoded Polarimetric Covariance" product. It's already terrain-corrected and
  on a 10 m map grid. We used HHHH (HH power) and HVHV (HV power).

**Judge questions:** Why radar instead of normal satellite photos? Why is HV the key channel? What's speckle?
What does "provisional" data mean? (Calibrated but not fully validated yet, so it's a limitation.)

## 3. Optical NDVI (how the labels were made)
- **NDVI** = (NIR − Red) / (NIR + Red). Healthy plants reflect near-infrared and absorb red, so NDVI is high
  for green canopy (0.7–0.9) and low for bare soil (0.1–0.3).
- Sentinel-2 can't see through clouds, but over a whole summer there are enough clear days to
  confidently label many fields: green by July–August means planted; never green means unplanted.
- We only labeled **confident** cases and left ambiguous ones (weedy, cover crop, late planted) unlabeled.
- **Data bug I found and fixed:** the Sentinel-2 files said they needed a "−1000 offset", but the data had
  already been corrected. Applying it twice made every pixel negative, so every pixel got masked.
  Lesson: check the actual values, not just the metadata.

**Judge questions:** If you used optical to make labels, why do you need radar at all? (Optical labels only
work after the fact and need clear skies. Radar works every 12 days regardless. The model learns radar
patterns from optical's best days so it can work when optical can't.) Aren't your labels biased? (Yes,
toward clear-cut cases. That's why we also check against FSA and a hand-labeled sample.)

## 4. The machine learning model
- **XGBoost (gradient-boosted decision trees):** builds hundreds of small decision trees, each fixing the
  previous ones' mistakes. It's strong on tables of features like ours and fast. It can also tell us which
  features it used most (feature importance).
- **Features:** numbers describing each field's radar history. Examples: mean HV in August, HV growth
  from spring to summer, lowest HH in June (flooding), and "how much darker than neighbors."
- **Class imbalance:** only about 5% of acres were unplanted. We weight the rare class more
  (`scale_pos_weight`) so the model doesn't just say "planted" every time.
- **Leave-one-county-out cross-validation:** train on 11 counties and test on the 12th, repeated 12 times.
  Testing on a county the model never saw is the honest test. A random split would let neighboring
  fields "leak" information and inflate the score.
- **Metrics:** Precision = of fields flagged unplanted, how many really were. Recall = of truly unplanted
  fields, how many we caught. F1 combines the two. PR-AUC is quality across all thresholds and is good
  for rare classes. Pearson r measures how well county estimates track FSA.

**Judge questions:** How do you know you're not overfitting? Why not a neural network? (Tabular data,
limited labels, interpretability. A neural net is a next step on pixels.) What would a false positive
mean for a farmer, and how do you prevent harm?

## 5. Safety and responsible SI
- A field-level "this wasn't planted" map could be misused to accuse a farmer. Our outputs are
  **review suggestions**: public maps are **county-level only**, and we publish error rates.
- No personal data is used. CSB fields aren't ownership parcels, and they come from public imagery.
- SI-written code was checked by running each step on test cases (for example the 20 km dummy-field
  test), cross-checking against independent data (FSA), and reading the code. The Sentinel-2 offset bug
  was caught exactly this way.

## 6. Numbers to know cold
- 2019: 19.6M PP acres, about $4.2B in PP indemnities (CRS R46180).
- 2026: 3.48M PP acres nationally; study counties 271,851 (FSA, as of Nov 5, 2026).
- NISAR: launched 2025 (NASA-ISRO), L-band, 12-day repeat. We used 18 dates from Mar 12 to Oct 14, 2026.
- 82,615 fields; 4.07M acres; 12 counties.
- Results: county r = 0.90 (field) / 0.94 (pixel); May 31 early warning r = 0.79; acres 185k–357k vs FSA 255k.
- The key insight: PP fields are *behind their neighbors* at the end of the planting window. They don't stay bare.
