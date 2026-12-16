"""Diff two Lua result directories page by page."""

import os
import re
from pathlib import Path

from PIL import Image, ImageDraw

from common import load_json, page_id, panel_xyxy


def _norm_key(path):
    return os.path.normcase(os.path.abspath(str(path)))


def _safe_name(text):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(text))[:80] or "page"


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


def match_panels(old_panels, new_panels, threshold):
    pairs = []
    for i, old_box in enumerate(old_panels):
        for j, new_box in enumerate(new_panels):
            iou = box_iou(old_box, new_box)
            if iou >= threshold:
                pairs.append((iou, i, j))
    pairs.sort(key=lambda t: (-t[0], t[1], t[2]))
    used_old, used_new = set(), set()
    matched = []
    for iou, i, j in pairs:
        if i in used_old or j in used_new:
            continue
        used_old.add(i)
        used_new.add(j)
        matched.append(iou)
    tp = len(matched)
    removed = len(old_panels) - tp
    added = len(new_panels) - tp
    mean_iou = (sum(matched) / tp) if tp else 0.0
    return {
        "tp": tp, "fp": removed, "fn": added,
        "mean_iou": mean_iou, "iou_sum": sum(matched),
    }


def draw_overlay(image_path, old_record, new_record, out_path):
    with Image.open(image_path) as im:
        pic = im.convert("RGB")
    w, h = pic.size
    draw = ImageDraw.Draw(pic)
    width = max(2, int(round(min(w, h) / 350.0)))
    old_boxes = list(panel_xyxy(old_record or {}))
    new_boxes = list(panel_xyxy(new_record or {}))
    for index, (x0, y0, x1, y1) in enumerate(old_boxes, 1):
        box = [x0 * w, y0 * h, x1 * w, y1 * h]
        draw.rectangle(box, outline=(255, 40, 40), width=width)
        draw.text((box[0] + 3, box[1] + 3), "O%d" % index, fill=(255, 40, 40))
    for index, (x0, y0, x1, y1) in enumerate(new_boxes, 1):
        box = [x0 * w, y0 * h, x1 * w, y1 * h]
        draw.rectangle(box, outline=(30, 90, 255), width=width)
        draw.text((box[0] + 3, max(0, box[3] - 14)), "N%d" % index,
                  fill=(30, 90, 255))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pic.save(out_path)
    return out_path


def _boxes(record):
    return sorted(tuple(box) for box in panel_xyxy(record or {}))


def _box_text(boxes):
    if not boxes:
        return "none"
    return " ".join("(%.3f,%.3f)-(%.3f,%.3f)" % tuple(b) for b in boxes)


def _aggregate(entries):
    valid = [p for p in entries if not p.get("error")]
    matched = sum(p["matched"] for p in valid)
    iou_sum = sum(p.get("iou_sum", 0.0) for p in valid)
    return {
        "pages": len(entries),
        "changed": sum(1 for p in valid if p.get("changed")),
        "unchanged": sum(1 for p in valid if not p.get("changed")),
        "old_panels": sum(p["old_panels"] for p in valid),
        "new_panels": sum(p["new_panels"] for p in valid),
        "matched": matched,
        "removed": sum(p["removed"] for p in valid),
        "added": sum(p["added"] for p in valid),
        "mean_iou": (iou_sum / matched) if matched else 0.0,
        "errors": len(entries) - len(valid),
    }


def diff(baseline_dir, current_dir, sets, out_dir, iou_thr=0.5,
         png="changed", limit=30):
    base_results = load_results(baseline_dir)
    curr_results = load_results(current_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pages = []
    if sets:
        for name, page_paths in sets:
            for p in page_paths:
                pages.append((name, Path(p).resolve()))
    else:
        every = {}
        for rec in list(base_results.values()) + list(curr_results.values()):
            key = _norm_key(rec.get("image", ""))
            if key:
                every[key] = Path(rec["image"]).resolve()
        for key in sorted(every):
            pages.append(("all", every[key]))

    per_page = []
    for set_name, page in pages:
        key = _norm_key(page)
        old_rec = base_results.get(key)
        new_rec = curr_results.get(key)
        old_boxes = _boxes(old_rec)
        new_boxes = _boxes(new_rec)
        entry = {
            "set": set_name,
            "image": str(page),
            "name": page.name,
            "changed": False,
            "old_panels": len(old_boxes),
            "new_panels": len(new_boxes),
            "old_accepted": (old_rec or {}).get("accepted"),
            "new_accepted": (new_rec or {}).get("accepted"),
            "old_reason": (old_rec or {}).get("reason"),
            "new_reason": (new_rec or {}).get("reason"),
            "old_boxes": [list(b) for b in old_boxes],
            "new_boxes": [list(b) for b in new_boxes],
        }
        if old_rec is None or new_rec is None:
            entry["error"] = "missing %s result" % (
                "baseline" if old_rec is None else "current")
        else:
            metrics = match_panels(list(old_boxes), list(new_boxes), iou_thr)
            entry.update({
                "matched": metrics["tp"],
                "removed": metrics["fp"],
                "added": metrics["fn"],
                "mean_iou": metrics["mean_iou"],
                "iou_sum": metrics["iou_sum"],
            })
            entry["changed"] = (
                old_boxes != new_boxes
                or entry["old_accepted"] != entry["new_accepted"]
                or entry["old_reason"] != entry["new_reason"])
        entry["_old_rec"] = old_rec
        entry["_new_rec"] = new_rec
        per_page.append(entry)

    valid = [p for p in per_page if not p.get("error")]
    changed = sorted(
        (p for p in valid if p.get("changed")),
        key=lambda p: (-(p["removed"] + p["added"]), p["mean_iou"], p["image"]))
    changed_keys = {_norm_key(p["image"]) for p in changed}
    if png == "all":
        overlay_for = {_norm_key(p["image"]) for p in valid}
    elif png == "changed":
        overlay_for = changed_keys
    else:
        overlay_for = set()
    overlays = {}
    if overlay_for:
        for entry in valid:
            key = _norm_key(entry["image"])
            if key not in overlay_for:
                continue
            stem = _safe_name(Path(entry["image"]).stem)
            fname = "diff__%s__%s__%s.png" % (
                _safe_name(entry["set"]), stem, page_id(entry["image"]))
            out_path = out_dir / "overlays" / fname
            try:
                draw_overlay(entry["image"], entry["_old_rec"], entry["_new_rec"],
                             out_path)
                rel = str(out_path.relative_to(out_dir)).replace("\\", "/")
                overlays[key] = rel
            except Exception as exc:
                entry["error"] = "overlay failed: %s" % exc
    for entry in per_page:
        key = _norm_key(entry["image"])
        if key in overlays:
            entry["overlay"] = overlays[key]
        entry.pop("_old_rec", None)
        entry.pop("_new_rec", None)

    set_names = [name for name, _ in sets] if sets else sorted(
        {p["set"] for p in per_page})
    set_reports = {}
    for name in set_names:
        set_reports[name] = _aggregate([p for p in per_page if p["set"] == name])
    report = {
        "iou_threshold": iou_thr,
        "baseline": str(Path(baseline_dir).resolve()),
        "current": str(Path(current_dir).resolve()),
        "sets": set_reports,
        "overall": _aggregate(per_page),
        "changed": changed,
        "pages": per_page,
    }
    return report


def render_report_text(report, limit=30):
    lines = [
        "Lua baseline diff",
        "baseline: %s" % report["baseline"],
        "current: %s" % report["current"],
        "IoU threshold: %.2f" % report["iou_threshold"],
        "",
    ]
    header = ("%-16s %5s %7s %5s %5s %5s %7s %7s %5s %7s %4s" % (
        "set", "pages", "changed", "same", "oldP", "newP", "matched",
        "removed", "added", "IoU", "err"))
    lines.append(header)
    lines.append("-" * len(header))
    rows = list(report["sets"].items()) + [("OVERALL", report["overall"])]
    for name, m in rows:
        lines.append(
            "%-16s %5d %7d %5d %5d %5d %7d %7d %5d %7.3f %4d" % (
                name[:16], m["pages"], m["changed"], m["unchanged"],
                m["old_panels"], m["new_panels"], m["matched"],
                m["removed"], m["added"], m["mean_iou"], m["errors"]))
    lines.append("")
    lines.append("Changed pages:")
    if not report["changed"]:
        lines.append("  (none)")
    shown = report["changed"]
    if limit and len(shown) > limit:
        shown = shown[:limit]
    for p in shown:
        lines.append(
            "  set=%s image=%s old=%d new=%d matched=%d removed=%d added=%d IoU=%.3f" % (
                p["set"], p["image"], p["old_panels"], p["new_panels"],
                p["matched"], p["removed"], p["added"], p["mean_iou"]))
        lines.append("    old accepted=%s reason=%s boxes=%s" % (
            p["old_accepted"], p["old_reason"], _box_text(p["old_boxes"])))
        lines.append("    new accepted=%s reason=%s boxes=%s" % (
            p["new_accepted"], p["new_reason"], _box_text(p["new_boxes"])))
        if p.get("overlay"):
            lines.append("    overlay: %s" % p["overlay"])
    if limit and len(report["changed"]) > limit:
        lines.append("  ... %d more changed pages in report.json" % (
            len(report["changed"]) - limit))
    errors = [p for p in report["pages"] if p.get("error")]
    if errors:
        lines.append("")
        lines.append("Errors:")
        for p in errors:
            lines.append("  %s: %s" % (p["image"], p["error"]))
    return "\n".join(lines) + "\n"
