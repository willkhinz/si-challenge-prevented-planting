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
    # final (January) releases for the multi-year SMAP model (step 33)
    "fsa_2015_final": "https://www.fsa.usda.gov/sites/default/files/documents/2015_fsa_acres_Jan2016_sq19.zip",
    "fsa_2016_final": "https://www.fsa.usda.gov/sites/default/files/documents/2016_fsa_acres_jan2017_edr32.zip",
    "fsa_2017_final": "https://www.fsa.usda.gov/sites/default/files/documents/2017_fsa_acres_jan2018.zip",
    "fsa_2018_final": "https://www.fsa.usda.gov/sites/default/files/documents/2018_fsa_acres_Jan-2019-kgcr.zip",
    "fsa_2020_final": "https://www.fsa.usda.gov/sites/default/files/documents/2020_fsa_acres_as_of_010521-BbO60I.zip",
    "fsa_2021_final": "https://www.fsa.usda.gov/sites/default/files/documents/2021_fsa_acres_web_as_of_010322.zip",
    "fsa_2022_final": "https://www.fsa.usda.gov/sites/default/files/documents/vc8Jn1nR42.zip",
    "fsa_2023_final": "https://www.fsa.usda.gov/sites/default/files/documents/3QPVeIgPizDl.zip",
    "fsa_2024_final": "https://www.fsa.usda.gov/documents/FnNg0ix5oKdi",
    "fsa_2025_final": "https://www.fsa.usda.gov/documents/doisjehvqfz9zip",
}


def resolve(url):
    """Some FSA links are HTML landing pages; follow them to the real .zip."""
    import re
    if url.lower().endswith(".zip"):
        return url
    html = requests.get(url, timeout=120, headers={"User-Agent": "research-script"}).text
    m = re.search(r'href="((?:https://www\.fsa\.usda\.gov)?/sites/default/files/[^"]+\.zip)"', html, re.I)
    if not m:
        raise RuntimeError(f"no zip link on {url}")
    h = m.group(1)
    return h if h.startswith("http") else "https://www.fsa.usda.gov" + h

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "fsa"
OUT.mkdir(parents=True, exist_ok=True)

for name, url in FILES.items():
    zpath = OUT / f"{name}.zip"
    if not zpath.exists():
        print("downloading", name)
        r = requests.get(resolve(url), timeout=300, headers={"User-Agent": "research-script"})
        r.raise_for_status()
        if not r.content[:2] == b"PK":
            raise RuntimeError(f"{name}: not a zip")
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
