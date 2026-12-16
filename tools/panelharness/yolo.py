"""YOLO ONNX reference detector for the panel harness (CPU, onnxruntime)."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

from common import (atomic_write_json, cache_root, file_sha256, load_json,
                    model_fingerprint, page_id, round_frac)


def _require_ort():
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError(
            "onnxruntime is required for YOLO: pip install -r "
            "tools/panelharness/requirements.txt") from exc
    return ort


def _letterbox(im, target_w, target_h):
    w, h = im.size
    ratio = min(target_w / float(w), target_h / float(h))
    nw = max(1, int(round(w * ratio)))
    nh = max(1, int(round(h * ratio)))
    resized = im.resize((nw, nh), Image.BILINEAR)
    canvas = Image.new("RGB", (target_w, target_h), (114, 114, 114))
    ox = (target_w - nw) // 2
    oy = (target_h - nh) // 2
    canvas.paste(resized, (ox, oy))
    return canvas, ratio, ox, oy


def _nms(boxes, scores, iou_thr):
    if len(boxes) == 0:
        return []
    keep = []
    order = sorted(range(len(boxes)), key=lambda i: -scores[i])
    while order:
        i = order.pop(0)
        keep.append(i)
        rest = []
        for j in order:
            if _iou(boxes[i], boxes[j]) <= iou_thr:
                rest.append(j)
        order = rest
    return keep


def _iou(a, b):
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    ua = (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter
    return inter / ua if ua > 0.0 else 0.0


class YoloDetector:
    def __init__(self, model_path, conf=0.25, iou=0.5, class_id=0, fmt="auto"):
        ort = _require_ort()
        self.model_path = str(Path(model_path).resolve())
        if not Path(self.model_path).is_file():
            raise FileNotFoundError("YOLO ONNX model not found: %s" % self.model_path)
        self.conf = float(conf)
        self.iou = float(iou)
        self.class_id = class_id
        self.fmt = fmt
        self.session = ort.InferenceSession(
            self.model_path, providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        shape = list(inp.shape)
        if len(shape) == 4:
            self.input_h = int(shape[2]) if isinstance(shape[2], int) else 1024
            self.input_w = int(shape[3]) if isinstance(shape[3], int) else 1024
        else:
            self.input_h = self.input_w = 1024
        self.input_name = inp.name

    def _decode(self, output):
        arr = np.asarray(output)
        if arr.ndim == 3:
            arr = arr[0]
        if arr.ndim != 2:
            raise RuntimeError("unsupported YOLO output shape: %r" % (arr.shape,))
        end2end = False
        if self.fmt == "end2end":
            end2end = True
        elif self.fmt == "auto" and arr.shape[1] == 6 and arr.shape[0] <= 1000:
            end2end = True
        if end2end:
            if arr.shape[1] != 6:
                raise RuntimeError("end2end output must have 6 columns, got %r" % (arr.shape,))
            boxes = arr[:, :4].astype(np.float64)
            scores = arr[:, 4].astype(np.float64)
            classes = np.rint(arr[:, 5]).astype(np.int32)
        else:
            if arr.shape[0] <= 100 and arr.shape[1] > arr.shape[0]:
                arr = arr.T
            if arr.shape[1] < 5:
                raise RuntimeError("raw YOLO output has fewer than 5 columns: %r" % (arr.shape,))
            cx, cy, bw, bh = (arr[:, i].astype(np.float64) for i in range(4))
            boxes = np.stack([cx - bw / 2.0, cy - bh / 2.0,
                              cx + bw / 2.0, cy + bh / 2.0], axis=1)
            if arr.shape[1] == 5:
                scores = arr[:, 4].astype(np.float64)
                classes = np.zeros(len(arr), dtype=np.int32)
            else:
                cls_scores = arr[:, 4:].astype(np.float64)
                classes = np.argmax(cls_scores, axis=1).astype(np.int32)
                scores = np.max(cls_scores, axis=1)
        picked = []
        for i in range(len(boxes)):
            if scores[i] < self.conf:
                continue
            if self.class_id is not None and int(classes[i]) != int(self.class_id):
                continue
            picked.append((i, scores[i], boxes[i]))
        # NMS within the selected class (end2end boxes may also carry weak duplicates).
        picked.sort(key=lambda item: -item[1])
        keep = []
        for idx, score, box in picked:
            if all(_iou(box, k[2]) <= self.iou for k in keep):
                keep.append((idx, score, box))
        return keep

    def detect(self, image_path):
        im = Image.open(image_path)
        im.load()
        rgb = im.convert("RGB")
        width, height = im.size
        canvas, ratio, ox, oy = _letterbox(rgb, self.input_w, self.input_h)
        arr = np.asarray(canvas, dtype=np.float32) / 255.0
        tensor = np.transpose(arr, (2, 0, 1))[None, ...].copy()
        out = self.session.run(None, {self.input_name: tensor})[0]
        panels = []
        for _, score, box in self._decode(out):
            bx0, by0, bx1, by1 = box
            x0 = (bx0 - ox) / ratio
            y0 = (by0 - oy) / ratio
            x1 = (bx1 - ox) / ratio
            y1 = (by1 - oy) / ratio
            x0 = max(0.0, min(float(width), x0))
            y0 = max(0.0, min(float(height), y0))
            x1 = max(0.0, min(float(width), x1))
            y1 = max(0.0, min(float(height), y1))
            if x1 - x0 < 1.0 or y1 - y0 < 1.0:
                continue
            panels.append({
                "x0": round_frac(x0 / width),
                "y0": round_frac(y0 / height),
                "x1": round_frac(x1 / width),
                "y1": round_frac(y1 / height),
            })
        panels.sort(key=lambda p: (p["y0"], p["x0"], p["x1"], p["y1"]))
        return {
            "image": str(Path(image_path).resolve()),
            "width": width,
            "height": height,
            "panels": panels,
            "source": "yolo",
            "accepted": None,
            "reason": None,
        }


def cache_key(model_path, image_path, conf, iou, class_id, fmt):
    raw = "|".join([
        file_sha256(image_path),
        model_fingerprint(model_path),
        "conf=%.6f" % float(conf),
        "iou=%.6f" % float(iou),
        "class=%s" % str(class_id),
        "fmt=%s" % str(fmt),
        "v=1",
    ])
    return _sha256_text(raw)


def _sha256_text(text):
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_yolo(pages, out_dir, model_path, cache_dir=None, conf=0.25, iou=0.5,
             class_id=0, fmt="auto", force=False):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    yolo_cache = Path(cache_dir) / "yolo" if cache_dir else cache_root() / "yolo"
    yolo_cache.mkdir(parents=True, exist_ok=True)
    detector = None
    records = []
    for page in pages:
        page = Path(page)
        key = cache_key(model_path, page, conf, iou, class_id, fmt)
        cache_file = yolo_cache / (key + ".json")
        out_file = out_dir / (page_id(page) + ".json")
        if cache_file.exists() and not force:
            record = load_json(cache_file)
            record["image"] = str(page.resolve())
        else:
            if detector is None:
                detector = YoloDetector(model_path, conf=conf, iou=iou,
                                        class_id=class_id, fmt=fmt)
            record = detector.detect(page)
            atomic_write_json(cache_file, record)
        atomic_write_json(out_file, record)
        records.append(record)
    return records
