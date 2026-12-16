"""Page-set loading for the panel harness.

A set source is a folder, a single image, a .txt list (one path per line), or a
.json list/file. Paths inside a list or JSON file resolve relative to that file.
"""

import json
from pathlib import Path

from common import IMAGE_EXTENSIONS, load_json


def _is_image(path):
    return path.suffix.lower() in IMAGE_EXTENSIONS


def expand_source(source, base_dir):
    p = Path(source)
    if not p.is_absolute():
        p = base_dir / p
    p = p.resolve()
    if not p.exists():
        raise FileNotFoundError("set source does not exist: %s" % p)
    if p.is_dir():
        files = [q for q in p.rglob("*") if q.is_file() and _is_image(q)]
        return sorted(files, key=lambda q: str(q).lower())
    if p.suffix.lower() == ".txt":
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            out.extend(expand_source(line, p.parent))
        return out
    if p.suffix.lower() == ".json":
        data = load_json(p)
        if isinstance(data, dict):
            data = data.get("pages") or data.get("files") or data.get("images") or []
        if not isinstance(data, list):
            raise ValueError("JSON list expected in %s" % p)
        out = []
        for item in data:
            out.extend(expand_source(item, p.parent))
        return out
    if _is_image(p):
        return [p]
    raise ValueError("unsupported set source: %s" % p)


def resolve_pages(sources):
    pages = []
    seen = set()
    for source in sources:
        for p in expand_source(source, Path.cwd()):
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                pages.append(p)
    return pages


def load_sets(sets_path=None, set_args=None):
    """Return an ordered dict-like list of (name, [page paths])."""
    result = []
    seen_names = set()
    used_paths = {}
    if sets_path:
        p = Path(sets_path).resolve()
        data = load_json(p)
        if isinstance(data, list):
            data = {"pages": data}
        if not isinstance(data, dict):
            raise ValueError("sets file must be a JSON object mapping names to sources")
        for name, sources in data.items():
            if isinstance(sources, str):
                sources = [sources]
            if not isinstance(sources, list):
                raise ValueError("set %r must be a list of sources" % name)
            pages = []
            for source in sources:
                pages.extend(expand_source(source, p.parent))
            result.append((str(name), _unique_checked(pages, str(name), used_paths)))
            seen_names.add(str(name))
    for arg in set_args or []:
        if "=" not in arg:
            raise ValueError("--set expects NAME=PATH[,PATH...]")
        name, raw = arg.split("=", 1)
        name = name.strip()
        if not name:
            raise ValueError("--set needs a name")
        if name in seen_names:
            raise ValueError("duplicate set name: %s" % name)
        sources = [s.strip() for s in raw.split(",") if s.strip()]
        pages = resolve_pages(sources)
        result.append((name, _unique_checked(pages, name, used_paths)))
        seen_names.add(name)
    if not result:
        raise ValueError("no sets given; provide --sets FILE or --set NAME=PATH")
    return result


def _unique_checked(pages, set_name, used_paths):
    out = []
    seen = set()
    for p in pages:
        key = str(p.resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        if key in used_paths:
            raise ValueError("page %s belongs to sets %s and %s" % (
                p, used_paths[key], set_name))
        used_paths[key] = set_name
        out.append(p.resolve())
    return out


def all_sets_pages(sets):
    out = []
    for _, pages in sets:
        out.extend(pages)
    return out
