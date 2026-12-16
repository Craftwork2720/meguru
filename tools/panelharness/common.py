"""Shared helpers for the panel evaluation harness."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def cache_root():
    override = os.environ.get("PANELHARNESS_CACHE")
    if override:
        return Path(override)
    return Path.home() / ".cache" / "meguru-panelharness"


def page_id(path):
    raw = str(Path(path).resolve()).lower() if os.name == "nt" else str(Path(path).resolve())
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_fingerprint(model_path):
    p = Path(model_path).resolve()
    st = p.stat()
    return "%s|%d|%d" % (str(p), st.st_size, st.st_mtime_ns)


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def round_frac(value):
    v = max(0.0, min(1.0, float(value)))
    return round(v, 6)


def panel_xyxy(record):
    """Yield (x0, y0, x1, y1) fractions clamped to [0, 1]."""
    for panel in record.get("panels") or []:
        x0 = round_frac(panel.get("x0", 0.0))
        y0 = round_frac(panel.get("y0", 0.0))
        x1 = round_frac(panel.get("x1", 0.0))
        y1 = round_frac(panel.get("y1", 0.0))
        if x1 > x0 and y1 > y0:
            yield (x0, y0, x1, y1)
