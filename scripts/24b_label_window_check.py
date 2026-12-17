"""Step 24b: the circularity check behind "C-band's field advantage comes from re-measuring the label" (LAB_NOTEBOOK,
L-band vs C-band), saved as a table so the paper's numbers have a source (Dec 4: a verifier found the 0.91 / 0.77 only in
the notebook).

The labels are made from Sentinel-2 greenness between Jun 26 and Jul 22, and C-band VH on Jul 2 nearly copies them.
So: the same leave-one-county-out test as step 24 (same labels, same model, same county shares vs FSA), for NISAR
L-band (L) and Sentinel-1 C-band (C), once with every date and once with every radar date inside Jun 26 - Jul 22 removed.
Writes outputs/tables/l_vs_c_no_label_window.csv.
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd

# step 24's helpers without running step 24: read its source up to the main loop
src = (ROOT / "scripts/24_sensor_comparison.py").read_text()
src = src[:src.index("rows = []")]
ns = {"__file__": str(ROOT / "scripts/24_sensor_comparison.py")}
exec(compile(src, "24_sensor_comparison.py", "exec"), ns)
radar_block, evaluate, r = ns["radar_block"], ns["evaluate"], ns["r"]
load_radar_long_region = ns["load_radar_long_region"]

LO, HI = pd.Timestamp("2026-06-26"), pd.Timestamp("2026-07-22")


def s1_long():
    import re
    frames = []
    for p in sorted((r.interim / "s1stats").glob("*.parquet")):
        df = pd.read_parquet(p)
        df["date"] = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
        frames.append(df)
    return pd.concat(frames)


rows = []
for sensor, prefix, long in (("NISAR L-band", "L_", load_radar_long_region(r)), ("Sentinel-1 C-band", "C_", s1_long())):
    for which, keep in (("all dates", long), ("label-window dates removed", long[(long.date < LO) | (long.date > HI)])):
        row = evaluate(radar_block(keep.copy(), prefix, None), sensor, which)
        row["dates_used"] = int(keep.date.nunique())
        rows.append(row)
out = pd.DataFrame(rows).rename(columns={"features": "sensor", "horizon": "dates"})
out.to_csv(ROOT / "outputs/tables/l_vs_c_no_label_window.csv", index=False)
print(out.round(3).to_string(index=False))
