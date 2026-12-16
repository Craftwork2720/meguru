"""Run meguru/panel.lua through LuaJIT outside KOReader."""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from common import atomic_write_json, page_id


def _repo_root():
    return Path(__file__).resolve().parents[2]


def _luma_bytes(im):
    if im.mode == "L":
        return im.tobytes()
    rgb = np.asarray(im.convert("RGB"), dtype=np.int64)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    luma = (4898 * r + 9618 * g + 1869 * b) // 16384
    return luma.astype(np.uint8).tobytes()


def _write_pgm(path, width, height, raw):
    with open(path, "wb") as fh:
        fh.write(("P5\n%d %d\n255\n" % (width, height)).encode("ascii"))
        fh.write(raw)


def _wsl_path(path):
    p = Path(path).resolve()
    s = str(p)
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        if not rest.startswith("/"):
            rest = "/" + rest
        return "/mnt/%s%s" % (drive, rest)
    return s.replace("\\", "/")


def _find_luajit(explicit=None):
    """Return ('native', cmd) or ('wsl', cmd_in_wsl)."""
    if explicit:
        candidate = Path(explicit)
        if candidate.is_file():
            return "native", [str(candidate)]
        found = shutil.which(explicit)
        if found:
            return "native", [found]
        return "wsl", explicit
    found = shutil.which("luajit")
    if found:
        return "native", [found]
    if shutil.which("wsl"):
        check = subprocess.run(
            ["wsl", "bash", "-lc", "test -x /usr/lib/koreader/luajit"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if check.returncode == 0:
            return "wsl", "/usr/lib/koreader/luajit"
    raise RuntimeError(
        "luajit not found; pass --luajit PATH (or use WSL with /usr/lib/koreader/luajit)")


def run_lua(pages, out_dir, luajit=None, manga=True):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    repo = _repo_root()
    plugin = repo / "meguru.koplugin"
    runner = Path(__file__).resolve().parent / "lua_runner.lua"
    if not (plugin / "meguru" / "panel.lua").is_file():
        raise FileNotFoundError("panel.lua not found under %s" % plugin)
    mode, luajit_cmd = _find_luajit(luajit)
    records = {}
    with tempfile.TemporaryDirectory(prefix="panelharness_lua_") as tmp:
        tmp = Path(tmp)
        manifest = tmp / "manifest.tsv"
        result_file = tmp / "results.jsonl"
        with open(manifest, "w", encoding="utf-8") as mf:
            for index, page in enumerate(pages):
                page = Path(page).resolve()
                from PIL import Image
                with Image.open(page) as im:
                    im.load()
                    w, h = im.size
                    raw = _luma_bytes(im)
                pgm = tmp / ("%05d.pgm" % index)
                _write_pgm(pgm, w, h, raw)
                pgm_field = _wsl_path(pgm) if mode == "wsl" else str(pgm)
                mf.write("%s\t%s\t%s\n" % (page, pgm_field, "1" if manga else "0"))
        if mode == "native":
            cmd = list(luajit_cmd) + [
                str(runner), "--repo", str(plugin), "--manifest", str(manifest),
                "--out", str(result_file)]
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace")
        else:
            command = "cd /usr/lib/koreader && %s %s --repo %s --manifest %s --out %s" % (
                shlex.quote(luajit_cmd), shlex.quote(_wsl_path(runner)),
                shlex.quote(_wsl_path(plugin)), shlex.quote(_wsl_path(manifest)),
                shlex.quote(_wsl_path(result_file)))
            proc = subprocess.run(
                ["wsl", "bash", "-lc", command], capture_output=True, text=True,
                encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            raise RuntimeError(
                "LuaJIT runner failed (%d): %s\n%s" % (
                    proc.returncode, proc.stdout.strip(), proc.stderr.strip()))
        if not result_file.exists():
            raise RuntimeError("LuaJIT runner produced no output: %s" % proc.stderr)
        for line in result_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            records[record["image"]] = record
    out_records = []
    for page in pages:
        page = Path(page).resolve()
        key = str(page)
        if key not in records:
            raise RuntimeError("no Lua result for %s" % page)
        record = records[key]
        out_file = out_dir / (page_id(page) + ".json")
        atomic_write_json(out_file, record)
        out_records.append(record)
    return out_records
