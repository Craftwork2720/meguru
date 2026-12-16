"""Compare Lua and YOLO panel JSON results by IoU, F1 and overlay images."""

import os
import re
from pathlib import Path

from PIL import Image, ImageDraw

from common import load_json, page_id, panel_xyxy


def _norm_key(path):
    return os.path.normcase(os.path.abspath(str(path)))


def load_results(directory):
    out = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            record = load_json(path)
        except Exception:
            continue
        image = record.get("image")
        if image:
            out[_norm_key(image)] = record
    return out


def box_iou(a, b):
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    ua = ((ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter)
    return inter / ua if ua > 0.0 else 0.0


def match_panels(lua_panels, yolo_panels, threshold):
    pairs = []
    for i, lp in enumerate(lua_panels):
        for j, yp in enumerate(yolo_panels):
            iou = box_iou(lp, yp)
            if iou >= threshold:
                pairs.append((iou, i, j))
    pairs.sort(key=lambda t: (-t[0], t[1], t[2]))
    used_l, used_y = set(), set()
    matched = []
    for iou, i, j in pairs:
        if i in used_l or j in used_y:
            continue
        used_l.add(i)
        used_y.add(j)
        matched.append(iou)
    tp = len(matched)
    fp = len(lua_panels) - tp
    fn = len(yolo_panels) - tp
    precision = tp / float(tp + fp) if tp + fp else (1.0 if fn == 0 else 0.0)
    recall = tp / float(tp + fn) if tp + fn else (1.0 if fp == 0 else 0.0)
    f1 = (2.0 * tp / float(2 * tp + fp + fn)) if (2 * tp + fp + fn) else 1.0
    mean_iou = (sum(matched) / tp) if tp else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "mean_iou": mean_iou, "iou_sum": sum(matched),
    }


def _safe_name(text):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(text))[:80] or "page"


def draw_overlay(image_path, lua_record, yolo_record, out_path):
    with Image.open(image_path) as im:
        pic = im.convert("RGB")
    w, h = pic.size
    draw = ImageDraw.Draw(pic)
    width = max(2, int(round(min(w, h) / 350.0)))
    lua_boxes = list(panel_xyxy(lua_record or {}))
    yolo_boxes = list(panel_xyxy(yolo_record or {}))
    for index, (x0, y0, x1, y1) in enumerate(lua_boxes, 1):
        box = [x0 * w, y0 * h, x1 * w, y1 * h]
        draw.rectangle(box, outline=(255, 40, 40), width=width)
        draw.text((box[0] + 3, box[1] + 3), "L%d" % index, fill=(255, 40, 40))
    for index, (x0, y0, x1, y1) in enumerate(yolo_boxes, 1):
        box = [x0 * w, y0 * h, x1 * w, y1 * h]
        draw.rectangle(box, outline=(30, 90, 255), width=width)
        draw.text((box[0] + 3, max(0, box[3] - 14)), "Y%d" % index,
                  fill=(30, 90, 255))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pic.save(out_path)
    return out_path


def _aggregate(metrics):
    tp = sum(m["tp"] for m in metrics)
    fp = sum(m["fp"] for m in metrics)
    fn = sum(m["fn"] for m in metrics)
    precision = tp / float(tp + fp) if tp + fp else 0.0
    recall = tp / float(tp + fn) if tp + fn else 0.0
    f1 = (2.0 * tp / float(2 * tp + fp + fn)) if (2 * tp + fp + fn) else 1.0
    mean_iou = sum(m.get("iou_sum", 0.0) for m in metrics) / tp if tp else 0.0
    return {
        "pages": len(metrics),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "mean_iou": mean_iou,
        "lua_accepted_true": sum(1 for m in metrics if m.get("lua_accepted") is True),
        "lua_accepted_false": sum(1 for m in metrics if m.get("lua_accepted") is False),
        "errors": sum(1 for m in metrics if m.get("error")),
    }


def compare(lua_dir, yolo_dir, sets, out_dir, iou_thr=0.5, worst_n=10,
            png="all"):
    lua_results = load_results(lua_dir)
    yolo_results = load_results(yolo_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pages = []
    page_to_set = {}
    if sets:
        for name, page_paths in sets:
            for p in page_paths:
                page_to_set[_norm_key(p)] = name
                pages.append((name, Path(p).resolve()))
    else:
        every = {}
        for rec in list(lua_results.values()) + list(yolo_results.values()):
            key = _norm_key(rec.get("image", ""))
            if key:
                every[key] = Path(rec["image"]).resolve()
        for key in sorted(every):
            page_to_set[key] = "all"
            pages.append(("all", every[key]))

    per_page = []
    for set_name, page in pages:
        key = _norm_key(page)
        lua_rec = lua_results.get(key)
        yolo_rec = yolo_results.get(key)
        entry = {
            "set": set_name,
            "image": str(page),
            "name": page.name,
            "lua_panels": len(list(panel_xyxy(lua_rec or {}))),
            "yolo_panels": len(list(panel_xyxy(yolo_rec or {}))),
            "lua_accepted": (lua_rec or {}).get("accepted"),
            "lua_reason": (lua_rec or {}).get("reason"),
        }
        if lua_rec is None or yolo_rec is None:
            entry.update({"error": "missing %s result" % (
                "Lua" if lua_rec is None else "YOLO")})
        else:
            metrics = match_panels(list(panel_xyxy(lua_rec)),
                                   list(panel_xyxy(yolo_rec)), iou_thr)
            entry.update(metrics)
        entry["_lua_rec"] = lua_rec
        entry["_yolo_rec"] = yolo_rec
        per_page.append(entry)

    valid = [p for p in per_page if not p.get("error")]
    worst = sorted(valid, key=lambda p: (p["f1"], -(p["fp"] + p["fn"]),
                                         p["mean_iou"], p["image"]))[:worst_n]
    worst_keys = {_norm_key(p["image"]) for p in worst}
    if isinstance(png, str):
        png_mode = png
    else:
        png_mode = "all" if png else "none"
    overlay_for = set()
    if png_mode == "all":
        overlay_for = {_norm_key(p["image"]) for p in valid}
    elif png_mode == "worst":
        overlay_for = worst_keys
    overlays = {}
    if overlay_for:
        for entry in valid:
            key = _norm_key(entry["image"])
            if key not in overlay_for:
                continue
            stem = _safe_name(Path(entry["image"]).stem)
            fname = "%s__%s__%s.png" % (
                _safe_name(entry["set"]), stem, page_id(entry["image"]))
            out_path = out_dir / "overlays" / fname
            try:
                draw_overlay(entry["image"], entry["_lua_rec"], entry["_yolo_rec"],
                             out_path)
                rel = str(out_path.relative_to(out_dir)).replace("\\", "/")
                overlays[key] = rel
            except Exception as exc:
                entry["error"] = "overlay failed: %s" % exc
    for entry in per_page:
        key = _norm_key(entry["image"])
        if key in overlays:
            entry["overlay"] = overlays[key]
        entry.pop("_lua_rec", None)
        entry.pop("_yolo_rec", None)

    set_names = []
    if sets:
        set_names = [name for name, _ in sets]
    else:
        set_names = sorted({p["set"] for p in per_page})
    set_reports = {}
    for name in set_names:
        group = [p for p in per_page if p["set"] == name]
        valid_group = [p for p in group if not p.get("error")]
        agg = _aggregate(valid_group)
        agg["errors"] += len(group) - len(valid_group)
        set_reports[name] = agg
    overall = _aggregate(valid)
    overall["errors"] = len(per_page) - len(valid)
    report = {
        "iou_threshold": iou_thr,
        "sets": set_reports,
        "overall": overall,
        "worst": worst,
        "pages": per_page,
    }
    return report


def render_report_text(report):
    lines = []
    lines.append("Panel harness report")
    lines.append("IoU threshold: %.2f" % report["iou_threshold"])
    lines.append("")
    header = ("%-16s %5s %4s %4s %4s %7s %7s %7s %7s %8s" % (
        "set", "pages", "TP", "FP", "FN", "prec", "recall", "F1", "IoU", "acc/err"))
    lines.append(header)
    lines.append("-" * len(header))
    for name, m in report["sets"].items():
        lines.append("%-16s %5d %4d %4d %4d %7.3f %7.3f %7.3f %7.3f %8s" % (
            name[:16], m["pages"], m["tp"], m["fp"], m["fn"],
            m["precision"], m["recall"], m["f1"], m["mean_iou"],
            "%d/%d" % (m["lua_accepted_true"], m["errors"])))
    m = report["overall"]
    lines.append("-" * len(header))
    lines.append("%-16s %5d %4d %4d %4d %7.3f %7.3f %7.3f %7.3f %8s" % (
        "OVERALL", m["pages"], m["tp"], m["fp"], m["fn"],
        m["precision"], m["recall"], m["f1"], m["mean_iou"],
        "%d/%d" % (m["lua_accepted_true"], m["errors"])))
    lines.append("")
    lines.append("Worst pages:")
    if not report["worst"]:
        lines.append("  (none)")
    for p in report["worst"]:
        lines.append(
            "  F1=%.3f TP=%d FP=%d FN=%d IoU=%.3f set=%s image=%s" % (
                p["f1"], p["tp"], p["fp"], p["fn"], p["mean_iou"],
                p["set"], p["image"]))
        if p.get("overlay"):
            lines.append("    overlay: %s" % p["overlay"])
    errors = [p for p in report["pages"] if p.get("error")]
    if errors:
        lines.append("")
        lines.append("Errors:")
        for p in errors:
            lines.append("  %s: %s" % (p["image"], p["error"]))
    return "\n".join(lines) + "\n"
