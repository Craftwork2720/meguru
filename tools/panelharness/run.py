#!/usr/bin/env python3
"""Panel detector evaluation harness (YOLO reference + LuaJIT Panel.detect)."""

import argparse
import os
import sys
from pathlib import Path

from common import atomic_write_json
from compare import compare, render_report_text
from lua import run_lua
from sets import all_sets_pages, load_sets, resolve_pages
from yolo import run_yolo


def _model_path(args):
    model = getattr(args, "model", None) or os.environ.get("PANEL_YOLO_MODEL")
    if not model:
        raise SystemExit("--model PATH or PANEL_YOLO_MODEL is required")
    return model


def _inputs(args):
    if not args.input:
        raise SystemExit("--input PATH is required")
    return resolve_pages(args.input)


def cmd_yolo(args):
    pages = _inputs(args)
    records = run_yolo(
        pages, args.out, _model_path(args), cache_dir=args.cache,
        conf=args.conf, iou=args.iou, class_id=args.class_id,
        fmt=args.yolo_format, force=args.force)
    print("YOLO: %d pages -> %s" % (len(records), args.out))


def cmd_lua(args):
    pages = _inputs(args)
    records = run_lua(pages, args.out, luajit=args.luajit,
                      manga=not args.no_manga)
    print("Lua: %d pages -> %s" % (len(records), args.out))


def _write_and_print(report, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out_dir / "report.json", report)
    text = render_report_text(report)
    (out_dir / "report.txt").write_text(text, encoding="utf-8")
    sys.stdout.write(text)


def cmd_compare(args):
    sets = None
    if args.sets or args.set:
        sets = load_sets(args.sets, args.set)
    report = compare(
        args.lua, args.yolo, sets, args.out, iou_thr=args.iou_threshold,
        worst_n=args.worst, png=args.png)
    _write_and_print(report, args.out)


def cmd_all(args):
    sets = load_sets(args.sets, args.set)
    pages = all_sets_pages(sets)
    out = Path(args.out)
    model = _model_path(args)
    print("Pages: %d in %d sets" % (len(pages), len(sets)))
    run_yolo(
        pages, out / "yolo", model, cache_dir=args.cache, conf=args.conf,
        iou=args.iou, class_id=args.class_id, fmt=args.yolo_format,
        force=args.force)
    run_lua(pages, out / "lua", luajit=args.luajit, manga=not args.no_manga)
    report = compare(
        out / "lua", out / "yolo", sets, out,
        iou_thr=args.iou_threshold, worst_n=args.worst, png=args.png)
    _write_and_print(report, out)


def _add_yolo_args(p):
    p.add_argument("--model", help="YOLO ONNX model path (or PANEL_YOLO_MODEL)")
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--iou", type=float, default=0.5,
                   help="NMS IoU threshold for YOLO")
    p.add_argument("--class-id", type=int, default=0,
                   help="YOLO class treated as panel (default 0)")
    p.add_argument("--yolo-format", choices=("auto", "end2end", "raw"),
                   default="auto")
    p.add_argument("--force", action="store_true", help="ignore YOLO cache")


def _add_lua_args(p):
    p.add_argument("--luajit", help="LuaJIT executable or WSL command")
    p.add_argument("--no-manga", action="store_true",
                   help="pass manga=false to Panel.detect")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("yolo", help="run YOLO ONNX over pages")
    p.add_argument("--input", action="append", required=True,
                   help="folder, image, .txt/.json list (repeatable)")
    p.add_argument("--out", required=True)
    p.add_argument("--cache", help="cache directory")
    _add_yolo_args(p)
    p.set_defaults(func=cmd_yolo)

    p = sub.add_parser("lua", help="run Panel.detect through LuaJIT")
    p.add_argument("--input", action="append", required=True)
    p.add_argument("--out", required=True)
    _add_lua_args(p)
    p.set_defaults(func=cmd_lua)

    p = sub.add_parser("compare", help="compare Lua and YOLO JSON results")
    p.add_argument("--lua", required=True)
    p.add_argument("--yolo", required=True)
    p.add_argument("--sets", help="JSON map of set name -> sources")
    p.add_argument("--set", action="append",
                   help="NAME=PATH[,PATH...] (repeatable)")
    p.add_argument("--out", required=True)
    p.add_argument("--iou-threshold", type=float, default=0.5)
    p.add_argument("--worst", type=int, default=10)
    p.add_argument("--png", choices=("all", "worst", "none"), default="all")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("all", help="YOLO + Lua + compare + report")
    p.add_argument("--sets", help="JSON map of set name -> sources")
    p.add_argument("--set", action="append",
                   help="NAME=PATH[,PATH...] (repeatable)")
    p.add_argument("--out", required=True)
    p.add_argument("--cache", help="cache directory")
    _add_yolo_args(p)
    _add_lua_args(p)
    p.add_argument("--iou-threshold", type=float, default=0.5)
    p.add_argument("--worst", type=int, default=10)
    p.add_argument("--png", choices=("all", "worst", "none"), default="all")
    p.set_defaults(func=cmd_all)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
