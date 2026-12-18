"""Arbiter Hacks copy: every file in the staged upload (python3 tools/arbiter/assetcheck.py <live url> <staged site folder>), fetched from the live Worker: status 200, a sensible content type, the same bytes."""
import concurrent.futures as cf
import hashlib
import pathlib
import sys
import urllib.request

BASE = sys.argv[1].rstrip("/") + "/"
SITE = pathlib.Path(sys.argv[2])
files = [p for p in SITE.rglob("*") if p.is_file() and p.name != "_redirects"]
TYPES = {".html": "text/html", ".css": "text/css", ".js": "javascript", ".json": "json", ".webp": "image/webp", ".jpg": "image/jpeg",
         ".png": "image/png", ".mp4": "video/mp4", ".glb": "model/gltf-binary", ".svg": "image/svg", ".pdf": "pdf", ".mjs": "javascript",
         ".geojson": "json", ".woff2": "font"}


def check(p):
    rel = p.relative_to(SITE).as_posix()
    req = urllib.request.Request(BASE + rel, headers={"User-Agent": "unsown-smoke-test"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            ct = r.headers.get("content-type", "")
            ok = r.status == 200 and hashlib.md5(body).digest() == hashlib.md5(p.read_bytes()).digest()
            want = TYPES.get(p.suffix, "")
            return rel, r.status, ct, ok and (want in ct if want else True)
    except Exception as e:
        return rel, getattr(e, "code", "ERR"), str(e)[:60], False


with cf.ThreadPoolExecutor(12) as ex:
    res = list(ex.map(check, files))
bad = [r for r in res if not r[3]]
print(f"{len(res)} files checked against {BASE}: {len(res) - len(bad)} OK, {len(bad)} problems")
for r in bad[:20]:
    print("  ", r)
for path in ("", "index.html", "built.html", "nope.html"):
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={"User-Agent": "unsown-smoke-test"}), timeout=30) as r:
            print(f"  /{path}: {r.status} {r.headers.get('content-type')} {len(r.read())} bytes")
    except Exception as e:
        print(f"  /{path}: {getattr(e, 'code', 'ERR')}")
