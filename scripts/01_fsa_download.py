"""Step 1: download FSA county crop-acreage files (planted / prevented / failed acres).

Source: https://www.fsa.usda.gov/tools/informational/freedom-information-act-foia/electronic-reading-room/frequently-requested/crop-acreage-data
"""
import pathlib
import zipfile

import requests

FILES = {
    # crop year 2026, cumulative reports as of Nov 10 2026 (latest available on 2026-12-02)
    "fsa_2026_nov10": "https://www.fsa.usda.gov/sites/default/files/2026-11/Wrcdk92KC1587MaHom35213.zip",
    # crop year 2019 (record PP year), final-ish report as of Jan 1 2020, used for context and the paper
    "fsa_2019_jan2020": "https://www.fsa.usda.gov/sites/default/files/documents/2019_fsa_acres_jan2020_stlno1.zip",
}

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "fsa"
OUT.mkdir(parents=True, exist_ok=True)

for name, url in FILES.items():
    zpath = OUT / f"{name}.zip"
    if not zpath.exists():
        print("downloading", name)
        r = requests.get(url, timeout=300, headers={"User-Agent": "research-script"})
        r.raise_for_status()
        zpath.write_bytes(r.content)
    dest = OUT / name
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for member in z.namelist():
            # guard against path traversal in untrusted archives
            target = (dest / member).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ValueError(f"unsafe path in zip: {member}")
        z.extractall(dest)
    print(name, "->", sorted(p.name for p in dest.rglob("*") if p.is_file()))
