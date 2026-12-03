# Data sources (all public)

| Data | What it gives us | Where | Notes |
|---|---|---|---|
| NISAR L2 GCOV (provisional), NASA-ISRO | L-band radar backscatter (HH, HV) every ~12 days | NASA Earthdata / ASF DAAC, collection `NISAR_L2_GCOV_PROVISIONAL_V1` | Free Earthdata login. Track 033A frame 025 used. |
| FSA Crop Acreage Data, 2026 (as of Nov 5, 2026) | Prevented-planted acres by county and crop (farmer-reported) | fsa.usda.gov, Crop Acreage Data page | Independent ground truth at county level. 2019 file also downloaded for context. |
| USDA NASS Crop Sequence Boundaries 2018–2025 | Field polygons + crop history 2018–2025 | nass.usda.gov, Crop Sequence Boundaries page | Public domain; released Mar 27, 2026 |
| Sentinel-2 L2A (ESA Copernicus) | Optical NDVI on clear days, used for reference labels | AWS open data via Element 84 Earth Search STAC | Free, no login |
| U.S. Census cartographic boundaries 2024 (500k) | County outlines | census.gov | |
| RMA final planting dates (via DTN reporting) | Corn May 25–31, soybeans June 10 in ND/SD | dtnpf.com 2025-05-27 article; RMA county actuarial docs | Confirm 2026 county dates from RMA actuarial data before final write-up |
