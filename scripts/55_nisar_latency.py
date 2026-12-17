"""Step 55: when was each 2026 NISAR pass of the study frame (track 033 ascending, frame 025) produced?

The paper's timing claim ("an estimate could be ready about three weeks before FSA's first numbers") needs the radar data
to exist in July. NASA's catalog (CMR) gives each provisional GCOV granule's ProductionDateTime. Dec 4: the passes up to
Jun 16, 2026 all carry a production date of Aug 10, 2026; from Jun 28 on they were produced 2-12 days after the pass.
Writes outputs/tables/nisar_033A025_production_dates.csv (pass date, production date, days in between, granule name).
Read-only query to the public CMR API; no login needed.
"""
import pathlib
from datetime import datetime

import pandas as pd
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
r = requests.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json",
                 params={"short_name": "NISAR_L2_GCOV_PROVISIONAL_V1", "temporal": "2026-03-01T00:00:00Z,2026-10-20T00:00:00Z",
                         "bounding_box": "-98.6,46.0,-98.4,46.2", "page_size": 200}, timeout=120)
r.raise_for_status()
rows = []
for it in r.json()["items"]:
    u = it["umm"]
    if "_033_A_025_" not in u["GranuleUR"]:
        continue
    t = u["TemporalExtent"]["RangeDateTime"]["BeginningDateTime"][:10]
    p = u["DataGranule"]["ProductionDateTime"][:10]
    rows.append({"pass_date": t, "production_date": p,
                 "days_after_pass": (datetime.fromisoformat(p) - datetime.fromisoformat(t)).days, "granule": u["GranuleUR"]})
out = pd.DataFrame(rows).sort_values("pass_date")
out.to_csv(ROOT / "outputs/tables/nisar_033A025_production_dates.csv", index=False)
print(out.to_string(index=False))
