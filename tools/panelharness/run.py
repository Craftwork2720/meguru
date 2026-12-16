#!/usr/bin/env python3
"""Panel detector evaluation harness (LuaJIT Panel.detect + baseline diff)."""

import argparse
import sys
from pathlib import Path

from common import atomic_write_json
from diff import diff, render_report_text
from lua import run_lua
from sets import all_sets_pages, load_sets, resolve_pages


def _input_pages(args):
    if getattr(args, "sets", None) or getattr(args, "set", None):
        return all_sets_pages(load_sets(args.sets, args.set))
    if not args.input:
        raise SystemExit("--input or --sets/--set is required")
    return resolve_pages(args.input)


def cmd_lua(args):
    pages = _input_pages(args)
    records = run_lua(pages, args.out, luajit=args.luajit,
                      manga=not args.no_manga)
    print("Lua: %d pages -> %s" % (len(records), args.out))


def cmd_diff(args):
    sets = None
    if args.sets or args.set:
        sets = load_sets(args.sets, args.set)
    report = diff(
        args.baseline, args.current, sets, args.out,
        iou_thr=args.iou_threshold, png=args.png, limit=args.limit)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out_dir / "report.json", report)
    text = render_report_text(report, limit=args.limit)
    (out_dir / "report.txt").write_text(text, encoding="utf-8")
    sys.stdout.write(text)


def _add_lua_args(p):
    p.add_argument("--luajit", help="LuaJIT executable or WSL command")
    p.add_argument("--no-manga", action="store_true",
                   help="pass manga=false to Panel.detect")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("lua", help="run Panel.detect through LuaJIT")
    p.add_argument("--input", action="append",
                   help="folder, image, .txt/.json list (repeatable)")
    p.add_argument("--sets", help="JSON map of set name -> sources")
    p.add_argument("--set", action="append",
                   help="NAME=PATH[,PATH...] (repeatable)")
    p.add_argument("--out", required=True)
    _add_lua_args(p)
    p.set_defaults(func=cmd_lua)

    p = sub.add_parser("diff", help="diff two Lua result directories")
    p.add_argument("--baseline", required=True)
    p.add_argument("--current", required=True)
    p.add_argument("--sets", help="JSON map of set name -> sources")
    p.add_argument("--set", action="append",
                   help="NAME=PATH[,PATH...] (repeatable)")
    p.add_argument("--out", required=True)
    p.add_argument("--iou-threshold", type=float, default=0.5)
    p.add_argument("--png", choices=("changed", "all", "none"),
                   default="changed")
    p.add_argument("--limit", type=int, default=30,
                   help="changed pages printed in report.txt (0 = all)")
    p.set_defaults(func=cmd_diff)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
