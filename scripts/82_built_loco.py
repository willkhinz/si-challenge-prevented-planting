"""Step 82: data for "Checked on counties it never saw" on the How it's built page (site_arbiter/built.html).

The first test's 12 counties, each hidden in turn: its outline and the two numbers the site already shows for it on the
Counties page (assets/cx/index.js): the field model's estimate, from the model which learned only from the other 11
(est.L), and the share of corn and soybean acres farmers reported to FSA (fsa). Outlines are the county map's own
(assets/atlas.js), so nothing here is a new number. Writes site_arbiter/assets/built/loco.js (window.PP_LOCO).
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
A = ROOT / "site_arbiter/assets"


def load(path, name):
    s = re.sub(r"^\s*/\*.*?\*/", "", path.read_text(), flags=re.S)      # a leading comment, if any
    m = re.match(r"\s*window\.%s\s*=\s*" % name, s)
    assert m, f"{path} does not start with window.{name}="
    return json.loads(s[m.end():].rstrip().rstrip(";"))


atlas = load(A / "atlas.js", "PP_ATLAS")
idx = load(A / "cx/index.js", "PP_CX")
rows = idx["counties"]
c12 = [c for c in rows if c.get("in12")]
assert len(c12) == 12, len(c12)
shape = {c["fips"]: c["d"] for c in atlas["counties"]}


def pts(d):
    return [(float(x), float(y)) for x, y in re.findall(r"(-?\d+\.?\d*),(-?\d+\.?\d*)", d)]


def centroid(p):          # area-weighted centroid of the outline (the largest ring is the county)
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        k = x0 * y1 - x1 * y0
        a += k; cx += (x0 + x1) * k; cy += (y0 + y1) * k
    return (cx / (3 * a), cy / (3 * a)) if abs(a) > 1e-9 else (sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p))


out = []
for c in c12:
    d = shape[c["fips"]]
    p = pts(d)
    x, y = centroid(p)
    out.append({"f": c["fips"], "n": c["name"], "st": c["st"], "d": d, "x": round(x, 1), "y": round(y, 1),
                "est": round(c["est"]["L"], 4), "fsa": round(c["fsa"], 4)})
allp = [q for c in out for q in pts(c["d"])]
x0, x1 = min(x for x, _ in allp), max(x for x, _ in allp)
y0, y1 = min(y for _, y in allp), max(y for _, y in allp)
pad = 14
vb = [round(x0 - pad, 1), round(y0 - pad, 1), round(x1 - x0 + 2 * pad, 1), round(y1 - y0 + 2 * pad, 1)]
states = [{"st": s["st"], "d": s["d"]} for s in atlas["states"] if s["st"] in ("ND", "SD")]      # drawn faint, clipped to the box
out.sort(key=lambda c: (round(c["y"] / 40), c["x"]))          # hidden in turn, north to south, west to east
(A / "built").mkdir(exist_ok=True)
(A / "built/loco.js").write_text("window.PP_LOCO=" + json.dumps({"vb": vb, "c": out, "states": states}, separators=(",", ":")) + ";\n")
print("wrote assets/built/loco.js:", len(out), "counties, viewBox", vb)
for c in out:
    print(f'  {c["n"]:10s} {c["st"]}  est {c["est"]*100:4.1f}%  fsa {c["fsa"]*100:4.1f}%')
