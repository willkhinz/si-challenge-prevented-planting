"""Run one check on every page of the site and print each page's last lines.

    python3 each.py audit.py d          python3 each.py a11y.py m          python3 each.py headshape.py 390x844
    node checks:  python3 each.py wk_audit.cjs d
"""
import json
import os
import subprocess
import sys

from pagecfg import PAGES

here = os.path.dirname(os.path.abspath(__file__))
check, args = sys.argv[1], sys.argv[2:]
cmd = (["node", check] if check.endswith(".cjs") else [sys.executable, check]) + args
tail = int(os.environ.get("TAIL", "3"))
for page in PAGES:
    try:   # a browser which hangs on closing (seen Dec 4 when two checks shared the machine) must not stall the round
        r = subprocess.run(cmd, cwd=here, env={**os.environ, "PAGE": page}, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired as e:
        print(f"== {page} {check} {' '.join(args)}  (TIMED OUT after 300 s)")
        print("  ", ((e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""))[-300:])
        continue
    text = (r.stdout + r.stderr).strip()
    print(f"== {page} {check} {' '.join(args)}" + ("" if r.returncode == 0 else f"  (exit {r.returncode})"))
    # a check that ends with a JSON report: one line, lists as their length, then the first few list items
    i, j = text.find("{"), text.rfind("}")
    try:
        d = json.loads(text[i:j + 1])
        print("  ", {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in d.items()})
        for k, v in d.items():
            if isinstance(v, list) and v and k not in ("env", "after"):
                print("     ", k, json.dumps(v[:3])[:280])
        continue
    except Exception:
        pass
    for line in text.splitlines()[-tail:]:
        print("  ", line[:300])
