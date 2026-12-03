"""Will's rule: never let the Mac drop below 50 GB free. Downloaders call require_free() (5 GB margin)."""
import shutil


def free_gb(path="/") -> float:
    return shutil.disk_usage(path).free / 1e9


def require_free(min_gb: float = 55.0, path="/"):
    f = free_gb(path)
    if f < min_gb:
        raise SystemExit(f"STOP: only {f:.0f} GB free on the Mac (rule: keep >= 50 GB). Clean caches first.")
    return f
