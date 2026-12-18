"""A faithful port of meguru/panel.lua, to run the detector without a Lua
interpreter. A development aid, not part of the plugin.

Run it as `python tools/panelprobe.py <image> [flags]`. The defaults are the
shipped behaviour; each flag names an experiment:

* `loose` gives the sheared projection the straight cut's ink allowance, which
  is what the detector did before `PANEL_SHEAR_INK_RATIO` was separated out.
* `root` stops the sheared search at depth 0; `all` (the default) is the shipped
  `PANEL_SHEAR_MAX_DEPTH`.
* `noclip` lets the sheared row projection write outside the region. The shipped
  code always clips, so this is not a behaviour that exists in the plugin.
* `noveto` empties the body pass and with it the guard that refuses a split
  through a detected panel. That is the parent commit's behaviour, for an A/B on
  the same page.
* `nofit` skips the re-measurement of a sheared split's line (`refine_sheared_split`),
  which is the parent commit's behaviour: the ladder's slope is taken as it stands.
  For an A/B on a page whose separators are drawn at an angle.

**What this models and what it does not**, per CLAUDE.md's rule about mirrors:
it models the *arithmetic* of the detector - the ink predicate, the two
projections, the recursive cut, the sheared search, emitLeaf, the containment
filter, and the bodies of ink the cut is not allowed to run through - because
those are the parts a measurement can settle. It does not model
Lua's evaluation rules, which is why anything derived here about *values* is
evidence and anything derived here about *Lua semantics* is not.

Two inputs are approximations of the device's, and both are named where they
happen: the downscale is a single PIL resample where the plugin decodes at the
capped native size and resamples again, and MuPDF's own render is not modelled.
"""

import math
import sys
from collections import Counter

import numpy as np
from PIL import Image

PANEL_SCAN_WIDTH = 480
PANEL_SCAN_MAX_CELLS = 1200000
PANEL_INK_DELTA = 40
PANEL_BG_RING_FRAC = 0.01
PANEL_BG_MID_LO, PANEL_BG_MID_HI = 32, 224
PANEL_BG_DARK_MODE_FRAC = 0.20
# A bright peak rescues a bimodal ring whose median lands in the valley.
PANEL_BG_WHITE_MODE_FRAC = 0.15
PANEL_SEPARATOR_MIN_LUMA = 245
PANEL_SEPARATOR_FRAC = 0.80
PANEL_SEPARATOR_EDGE_FRAC = 0.03
# A dark page keeps a cell of itself around each panel; see meguru/panel.lua.
PANEL_DARK_BG_LUMA = 128
PANEL_DARK_FRAME_CELLS = 1
PANEL_GUTTER_INK_RATIO = 0.005
PANEL_DARK_GUTTER_INK_RATIO = 0.05
PANEL_DARK_VETO_SIDES = 3
PANEL_GUTTER_RATIO = 0.004
PANEL_MIN_SIDE_FRAC = 0.03
PANEL_MIN_AREA_FRAC = 0.005
PANEL_SLIVER_ASPECT = 4
PANEL_SLIVER_INK_FRAC = 0.02
PANEL_MAX_DEPTH = 6
PANEL_MAX_PANELS = 40
PANEL_SHEAR_SLOPES = [0.005, -0.005, 0.0075, -0.0075,
                      0.010, -0.010, 0.0125, -0.0125,
                      0.015, -0.015, 0.030, -0.030, 0.045, -0.045,
                      0.060, -0.060, 0.075, -0.075, 0.090, -0.090,
                      0.105, -0.105, 0.120, -0.120, 0.135, -0.135,
                      0.150, -0.150, 0.180, -0.180, 0.210, -0.210,
                      0.240, -0.240, 0.270, -0.270, 0.300, -0.300]
PANEL_SHEAR_MAX_DEPTH = 4
PANEL_SHEAR_TRIGGER = 0.35
PANEL_SHEAR_STEP = 2
PANEL_SHEAR_INK_RATIO = 0.005
PANEL_SHEAR_STEEP_SLOPE = 0.150
PANEL_SHEAR_MIN_GUTTER = 2
# The line the ladder found is re-measured from the pixels; see meguru/panel.lua's
# refineShearedSplit for the page that made this necessary and what each guard is
# bracketed against.
PANEL_SHEAR_FIT_MIN_SAMPLES = 8
PANEL_SHEAR_FIT_MIN_FRAC = 0.25
PANEL_SHEAR_FIT_MAX_RESIDUAL = 2.5
PANEL_SHEAR_FIT_SLOPE_MAX = 0.315
PANEL_SHEAR_REFINE_EPS = 0.005
PANEL_SHEAR_CHILD_INK = 0.06
PANEL_SHEAR_GAP_FRAC = 0.10
# A corridor's own line reaches narrow slanted gutters the ladder misses.
PANEL_CHAIN_GAP_FRAC = 0.03
PANEL_CHAIN_BREAK_LINES = 2
PANEL_CHAIN_MIN_FRAC = 0.25
PANEL_CHAIN_MAX_RESIDUAL = 1.5
PANEL_CHAIN_MAX_SLOPES = 6
PANEL_CHAIN_SLOPE_DEDUP = 0.001
# A page mostly made of small ink components is text, not a panel grid.
PANEL_TEXT_COMPONENT_FRAC = 0.003
PANEL_TEXT_INK_FRAC = 0.40
PANEL_TEXT_BORDER_FRAC = 0.60
PANEL_TEXT_BORDER_SMALL_FRAC = 0.60
PANEL_TEXT_LEAF_FRAC = 0.90
PANEL_TEXT_CHILD_FRAC = 0.55
PANEL_STRAIGHT_TEXT_FRAC = 0.85
PANEL_TEXT_CHILD_AREA_FRAC = 0.35
PANEL_SPARSE_INK_FRAC = 0.15
PANEL_DARK_SPLASH_COVER = 0.90
PANEL_DARK_SPLASH_SIDES = 2
PANEL_OCCLUDED_GUTTER_INK = 0.10
PANEL_OCCLUDED_MEAN_INK = 0.03
PANEL_OCCLUDED_GUTTER_MAX_THICK = 28
PANEL_OCCLUDED_LINE_SUPPORT = 0.60
PANEL_OCCLUDED_LINE_NEAR = 4
PANEL_OCCLUDED_COVER = 0.75
PANEL_OCCLUDED_GAP_FRAC = 0.15
PANEL_OCCLUDED_ANCHOR_FRAC = 0.12
PANEL_OCCLUDED_CHILD_INK = 0.06
PANEL_OCCLUDED_MAX_DEPTH = 3
# A drawn panel border is a thin ink band standing out of its neighbours.
PANEL_LINE_SUPPORT = 0.85
PANEL_LINE_SOFT = 0.78
PANEL_LINE_SHARP = 0.85
PANEL_LINE_DARK_CONTRAST = 0.45
PANEL_LINE_GUTTER_CLEAR = 0.85
PANEL_LINE_GUTTER_PAIR = 0.70
PANEL_LINE_MAX_THICK = 6
PANEL_LINE_THIN_MAX = 2
PANEL_LINE_VETO_SIDES = 2
# A thick solid bar across the region is a border only at nearly full span.
PANEL_THICK_LINE_MIN = 4
PANEL_THICK_LINE_MAX = 20
PANEL_THICK_LINE_SUPPORT = 0.97
# Dense artwork can drop only slightly beside a black band; a bar drops sharply.
PANEL_THICK_LINE_SHARP = 0.80
PANEL_EDGE_BAR_MIN = 8
PANEL_EDGE_BAR_LUMA = 96
PANEL_EDGE_BAR_DARK = 0.85
PANEL_LINE_LIGHT = 0.40
PANEL_LINE_CHILD_INK = 0.06
# A narrow strip stranded at the page edge is margin, not a panel.
PANEL_LINE_EDGE_STRIP = 0.12
# A line well inside a framed panel is artwork, not a border between panels.
PANEL_LINE_FRAME_SIDES = 3
PANEL_LINE_FRAME_MARGIN = 0.10
PANEL_HATCH_GAP = 18
PANEL_HATCH_LINE_SUPPORT = 0.80
PANEL_HATCH_BANDS = 6
PANEL_HATCH_WIDE_SUPPORT = 0.60
PANEL_HATCH_WIDE_THIN = 10
PANEL_HATCH_WIDE_THICK = 2
# Disables the re-measurement, which is the parent commit's behaviour (see
# `refine_sheared_split`). The default is the shipped behaviour.
NOFIT = False
SINGLE_RATIO, PAGE_COV_MIN, COV_MIN = 0.6, 0.4, 0.5

# The bodies of ink, and the evidence a panel's frame leaves. These five are the
# reference's values, unchanged; only the prefix is this file's, so that what they
# feed is not mistaken for a detector. They feed a *veto*: a split whose band runs
# through the box of a body that shows a frame is refused, because a full-width
# empty band inside a panel's own drawing is not a separator. See `blocked`.
PANEL_BODY_MIN_SIDE_FRAC = 0.02
PANEL_BODY_MIN_AREA_FRAC = 0.002
PANEL_BODY_FRAME_SUPPORT = 0.80
PANEL_BODY_FRAME_TOL_FRAC = 0.003
PANEL_BODY_FRAME_MIN = 1


def luma_array(im):
    """Image.rasterFor's luma: Rec.601, and not the mean of three channels."""
    a = np.asarray(im.convert("RGB"), dtype=np.float64)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return np.floor((4898 * r + 9618 * g + 1869 * b) / 16384)


def has_white_separator(L):
    h, w = L.shape
    xm = max(1, int(w * PANEL_SEPARATOR_EDGE_FRAC))
    ym = max(1, int(h * PANEL_SEPARATOR_EDGE_FRAC))
    row_req = -(-int(w * PANEL_SEPARATOR_FRAC) // 1)
    col_req = -(-int(h * PANEL_SEPARATOR_FRAC) // 1)
    row_ok = (L >= PANEL_SEPARATOR_MIN_LUMA).sum(axis=1)
    for y in range(ym, h - ym):
        if row_ok[y] >= row_req:
            return True
    col_ok = (L >= PANEL_SEPARATOR_MIN_LUMA).sum(axis=0)
    for x in range(xm, w - xm):
        if col_ok[x] >= col_req:
            return True
    return False


def background_for(L):
    h, w = L.shape
    ring = max(1, int(min(w, h) * PANEL_BG_RING_FRAC))
    mask = np.zeros((h, w), dtype=bool)
    mask[:ring, :] = True
    mask[h - ring:, :] = True
    mask[ring:h - ring, :ring] = True
    mask[ring:h - ring, w - ring:] = True
    vals = np.clip(L[mask], 0, 255).astype(int)
    bins = np.bincount(vals, minlength=256)
    mode = int(bins.argmax())
    if (PANEL_BG_MID_LO <= mode < PANEL_DARK_BG_LUMA
            and bins[mode] >= vals.size * PANEL_BG_DARK_MODE_FRAC):
        return mode
    half = vals.size / 2
    cum = 0
    for v in range(256):
        cum += bins[v]
        if cum >= half:
            if PANEL_BG_MID_LO <= v < PANEL_BG_MID_HI:
                if has_white_separator(L):
                    return 255
                if int(bins[224:256].max()) >= vals.size * PANEL_BG_WHITE_MODE_FRAC:
                    return 255
            return v
    return 255


def build_ink_map(L, bg):
    return (np.abs(L - bg) > PANEL_INK_DELTA).astype(np.uint8)


# ---------------------------------------------------------------------------
# Bodies of ink, and the veto they arm
# ---------------------------------------------------------------------------

def line_support(values, first, last, tolerance):
    """What fraction of one side is supported by a single straight line.

    Ported from 83a3b7a's `lineSupport`, values and sampling unchanged. It is the
    evidence that a *tilted* frame is a frame: a boundary drawn at six degrees is
    still a straight line, where a curved face outline is not one over most of its
    extent. `tolerance` is in cells, and forgives a stroke being two cells thick.
    """
    span = last - first
    if span <= 0:
        return 0.0
    best = 0.0
    for a in range(5):
        for b in range(a + 3, 9):
            i = first + int(span * a / 8)
            j = first + int(span * b / 8)
            slope = (values[j] - values[i]) / (j - i)
            if abs(slope) <= 0.35:
                count = 0
                for k in range(first, last + 1):
                    if abs(values[k] - values[i] - (k - i) * slope) <= tolerance:
                        count += 1
                ratio = count / (span + 1)
                if ratio > best:
                    best = ratio
                    if best >= PANEL_BODY_FRAME_SUPPORT:
                        return best
    return best


def frame_sides(ys, xs, w, h, box, tolerance):
    """How many of the body's four sides are a straight line.

    The left and right sides are the body's own leftmost and rightmost cell in each
    row, the top and bottom its topmost and bottommost in each column: reading a
    side as an extreme per line is what makes a slanted one read as a line rather
    than as a wall. Absolute indices, as in the Lua - the arrays are sized to the
    map and only the box's span is read back.
    """
    left = [float("inf")] * h
    right = [-1] * h
    top = [float("inf")] * w
    bottom = [-1] * w
    for y, x in zip(ys, xs):
        if x < left[y]:
            left[y] = x
        if x > right[y]:
            right[y] = x
        if y < top[x]:
            top[x] = y
        if y > bottom[x]:
            bottom[x] = y
    bx, by, bw, bh = box
    sides = 0
    for values, first, last in ((left, by, by + bh - 1), (right, by, by + bh - 1),
                                (top, bx, bx + bw - 1), (bottom, bx, bx + bw - 1)):
        if line_support(values, first, last, tolerance) >= PANEL_BODY_FRAME_SUPPORT:
            sides += 1
    return sides


def collect_bodies(data, min_side_frac, min_area):
    """Every substantial 8-connected body of ink, as a box plus its frame evidence.

    A port of `collectComponents` and the frame evidence it carries, and only of
    that: the containment rule, the small-box `hasFrame` test, the joining of
    floating bodies and the tier grouping are all left behind, because a veto needs
    to know where a panel's box *is* and not which boxes are panels in the end.

    Bodies below either size floor are dropped before any evidence is computed,
    which is what keeps the cost proportional to the page's real structure rather
    than to its noise - and what keeps a *stipple* of small ink from arming a veto.
    """
    h, w = data.shape
    flat = data.reshape(-1)
    seen = bytearray(w * h)
    # Sized to the ink count and not to the cell count: a cell enters the queue when
    # it is first marked seen, once, so one body can never put more in it than the
    # page has ink. The plugin does the same, for the memory.
    queue = [0] * max(1, int(flat.sum()))
    tolerance = max(1, min(w, h) * PANEL_BODY_FRAME_TOL_FRAC)
    bodies = []
    small_ink = 0
    small_mask = np.zeros(w * h, dtype=np.uint8)
    small_cutoff = w * h * PANEL_TEXT_COMPONENT_FRAC
    for index in range(w * h):
        if flat[index] == 0 or seen[index]:
            continue
        seen[index] = 1
        queue[0] = index
        head, tail = 0, 1
        left, right, top, bottom = w, 0, h, 0
        while head < tail:
            position = queue[head]
            head += 1
            y, x = divmod(position, w)
            if x < left:
                left = x
            if x > right:
                right = x
            if y < top:
                top = y
            if y > bottom:
                bottom = y
            for ny in range(max(0, y - 1), min(h - 1, y + 1) + 1):
                row = ny * w
                for neighbour in range(row + max(0, x - 1),
                                       row + min(w - 1, x + 1) + 1):
                    if not seen[neighbour] and flat[neighbour]:
                        seen[neighbour] = 1
                        queue[tail] = neighbour
                        tail += 1
        if tail < small_cutoff:
            small_ink += tail
            small_mask[queue[:tail]] = 1
        bw, bh = right - left + 1, bottom - top + 1
        if bw < w * min_side_frac or bh < h * min_side_frac or bw * bh < min_area:
            continue
        ys = [position // w for position in queue[:tail]]
        xs = [position - (position // w) * w for position in queue[:tail]]
        bodies.append({"x": left, "y": top, "w": bw, "h": bh,
                       "sides": frame_sides(ys, xs, w, h,
                                            (left, top, bw, bh), tolerance)})
    return bodies, small_ink, small_mask


def blocked(ctx, x0, x1, y0, y1, axis, min_sides=None, region=None):
    """The body whose interior this band runs through, or None.

    `x0..x1` and `y0..y1` are the band's own extent in cells, inclusive, and `axis`
    says which of the two the cut would separate along. The band has to lie
    *strictly* inside the body on that axis - a band at the body's own edge is the
    frame, and cutting there is what the cut is for - and the body has to span the
    region on the other, so that a body a node merely clips at its edge does not
    veto a split of that node.

    That second condition is the conservative one, and the price is named rather
    than hidden: two framed panels side by side with a white band across both leave
    neither body spanning the region, so no veto fires and the cut still runs
    through them. Widening it to a plain overlap catches that case and refuses more
    legitimate splits with it.
    """
    for body in ctx.bodies:
        if region is not None:
            rl, rt, rr, rb = region
            if (body["sides"] < PANEL_LINE_FRAME_SIDES
                    and body["x"] <= rl and body["x"] + body["w"] - 1 >= rr
                    and body["y"] <= rt and body["y"] + body["h"] - 1 >= rb):
                continue
        if min_sides is not None and body["sides"] < min_sides:
            continue
        if axis == "rows":
            inside = body["y"] < y0 and body["y"] + body["h"] - 1 > y1
            spans = body["x"] <= x0 and body["x"] + body["w"] - 1 >= x1
        else:
            inside = body["x"] < x0 and body["x"] + body["w"] - 1 > x1
            spans = body["y"] <= y0 and body["y"] + body["h"] - 1 >= y1
        if inside and spans:
            return body
    return None


class Ctx:
    def __init__(self, w, h, manga=True):
        self.w, self.h = w, h
        self.rows = [0] * h
        self.cols = [0] * w
        self.ink_ratio = PANEL_GUTTER_INK_RATIO
        min_dim = min(w, h)
        self.min_gutter = max(1, int(min_dim * PANEL_GUTTER_RATIO))
        self.min_side = max(4, int(min_dim * PANEL_MIN_SIDE_FRAC))
        self.min_area = int(w * h * PANEL_MIN_AREA_FRAC)
        self.sliver_ink = 0
        self.shear_step = PANEL_SHEAR_STEP
        self.slope_hint = None
        self.shear_searches = 0
        self.shear_splits = 0
        # The framed bodies a split may not run through, and how many splits they
        # took. Empty means no veto, which is the parent commit's behaviour.
        self.bodies = []
        self.small_mask = None
        self.dark_bg = False
        self.vetoes = 0
        self.lines = 0
        self.disable_lines = False
        self.thick_found = False
        self.dark = None


def edges_slanted(edges):
    if not edges:
        return False
    return any(edges[k][1] != 0 for k in ("l", "r", "t", "bo"))


def edge_span(edges, y, lo, hi):
    """The x cells on row y inside all four edge planes, inclusive."""
    la, lb = edges["l"]
    ra, rb = edges["r"]
    ta, tb = edges["t"]
    ba, bb = edges["bo"]
    v = math.ceil(la + lb * y)
    if v > lo:
        lo = v
    v = math.floor(ra + rb * y)
    if v < hi:
        hi = v
    if tb > 0:
        v = math.floor((y - ta) / tb)
        if v < hi:
            hi = v
    elif tb < 0:
        v = math.ceil((y - ta) / tb)
        if v > lo:
            lo = v
    elif y < ta:
        return 1, 0
    if bb > 0:
        v = math.ceil((y - ba) / bb)
        if v > lo:
            lo = v
    elif bb < 0:
        v = math.floor((y - ba) / bb)
        if v < hi:
            hi = v
    elif y > ba:
        return 1, 0
    return lo, hi


def project(data, x0, y0, x1, y1, rows, cols, edges=None):
    """Inclusive bounds, absolute indices - the reference's shape."""
    for x in range(x0, x1 + 1):
        cols[x] = 0
    if not edges_slanted(edges):
        for y in range(y0, y1 + 1):
            row = data[y]
            cnt = 0
            for x in range(x0, x1 + 1):
                if row[x]:
                    cnt += 1
                    cols[x] += 1
            rows[y] = cnt
        return
    for y in range(y0, y1 + 1):
        lo, hi = edge_span(edges, y, x0, x1)
        cnt = 0
        if lo <= hi:
            row = data[y]
            for x in range(lo, hi + 1):
                if row[x]:
                    cnt += 1
                    cols[x] += 1
        rows[y] = cnt


def trim_range(proj, frm, to):
    while frm <= to and proj[frm] == 0:
        frm += 1
    while to >= frm and proj[to] == 0:
        to -= 1
    return frm, to


def find_widest_gutter(proj, frm, to, span, ink_ratio, min_length):
    max_ink = span * ink_ratio
    best = (None, None, 0)
    run_start = None
    i = frm
    while i <= to:
        if proj[i] <= max_ink:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None and run_start > frm:
                length = i - run_start
                if length >= min_length and length > best[2]:
                    best = (run_start, i - 1, length)
            run_start = None
        i += 1
    return best


def collect_gutters(proj, frm, to, span, ink_ratio, min_length):
    max_ink = span * ink_ratio
    guts = []
    run_start = None
    i = frm
    while i <= to:
        if proj[i] <= max_ink:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None and run_start > frm:
                length = i - run_start
                if length >= min_length:
                    guts.append((run_start, i - 1, length))
            run_start = None
        i += 1
    guts.sort(key=lambda g: -g[2])
    return guts


def project_cols_sheared(data, x0, y0, x1, y1, slope, cols, step, edges=None):
    for x in range(x0, x1 + 1):
        cols[x] = 0
    ymid = (y0 + y1) // 2
    slanted = edges_slanted(edges)
    for y in range(y0, y1 + 1, step):
        shift = int(np.floor(slope * (y - ymid) + 0.5))
        row = data[y]
        lo = max(x0, x0 + shift)
        hi = min(x1, x1 + shift)
        if slanted:
            elo, ehi = edge_span(edges, y, x0, x1)
            lo = max(lo, elo)
            hi = min(hi, ehi)
        for x in range(lo, hi + 1):
            if row[x]:
                t = x - shift
                cols[t] += 1


def project_rows_sheared(data, x0, y0, x1, y1, slope, rows, step, edges=None):
    for y in range(y0, y1 + 1):
        rows[y] = 0
    xmid = (x0 + x1) // 2
    slanted = edges_slanted(edges)
    for y in range(y0, y1 + 1):
        row = data[y]
        xs, xe = x0, x1
        if slanted:
            elo, ehi = edge_span(edges, y, x0, x1)
            if elo > xs:
                xs = x0 + int(math.ceil((elo - x0) / step)) * step
            if ehi < xe:
                xe = ehi
        for x in range(xs, xe + 1, step):
            if row[x]:
                t = y - int(np.floor(slope * (x - xmid) + 0.5))
                if NOCLIP:
                    if 0 <= t < len(rows):
                        rows[t] += 1
                elif y0 <= t <= y1:
                    rows[t] += 1


def min_in_range(proj, frm, to):
    return min(proj[frm:to + 1])


def line_bands(projection, frm, to, span, support=None, soften=False):
    """Thin ink bands standing out of their neighbours: drawn panel borders."""
    if support is None:
        support = PANEL_LINE_SUPPORT
    bands = []
    index = frm + 1
    while index < to:
        if projection[index] >= span * support:
            a = index
            while a - 1 >= frm and projection[a - 1] >= span * support:
                a -= 1
            b = index
            while b + 1 <= to and projection[b + 1] >= span * support:
                b += 1
            thick = b - a + 1
            if thick <= PANEL_LINE_MAX_THICK:
                lo = projection[a - 1] if a - 1 >= frm else 0
                hi = projection[b + 1] if b + 1 <= to else 0
                sharp = (projection[a] + projection[b]) / 2
                add = max(lo, hi) < sharp * PANEL_LINE_SHARP
                if soften and not add and thick == 1:
                    soft = span * PANEL_LINE_SOFT
                    if max(lo, hi) >= soft:
                        if lo >= hi:
                            a -= 1
                        else:
                            b += 1
                        thick = 2
                        lo = projection[a - 1] if a - 1 >= frm else 0
                        hi = projection[b + 1] if b + 1 <= to else 0
                        sharp = (projection[a] + projection[b]) / 2
                        add = (sharp >= span * support
                               and max(lo, hi) < sharp * PANEL_LINE_SHARP)
                if add:
                    bands.append({"from": a, "to": b, "thick": thick,
                                  "support": sharp / span})
            index = b + 1
        else:
            index += 1
    return bands


def thick_runs(projection, frm, to, span, support=None, min_thick=None, max_thick=None):
    if support is None:
        support = PANEL_THICK_LINE_SUPPORT
    if min_thick is None:
        min_thick = PANEL_THICK_LINE_MIN
    if max_thick is None:
        max_thick = PANEL_THICK_LINE_MAX
    runs = []
    i = frm
    while i <= to:
        if projection[i] >= span * support:
            a = i
            while i <= to and projection[i] >= span * support:
                i += 1
            b = i - 1
            thick = b - a + 1
            if min_thick <= thick <= max_thick:
                has_lo = a - 1 >= frm
                has_hi = b + 1 <= to
                lo = projection[a - 1] if has_lo else 0
                hi = projection[b + 1] if has_hi else 0
                peak = min(projection[a], projection[b])
                if ((not has_lo or lo > 0) and (not has_hi or hi > 0)
                        and min(lo, hi) < peak * PANEL_THICK_LINE_SHARP):
                    total = sum(projection[a:b + 1])
                    runs.append({"from": a, "to": b, "thick": thick,
                                 "support": total / (thick * span)})
        else:
            i += 1
    return runs


def mean_in(projection, frm, to, span):
    if to < frm or span < 1:
        return 0.0
    return sum(projection[frm:to + 1]) / ((to - frm + 1) * span)


def background_band_ok(data, axis, pos, span0, span1, thick):
    """Best of the band's two sides: how much of it is paper."""
    h, w = data.shape
    best = 0.0
    for side in (-1, 1):
        start = pos + side * (thick // 2 + 2)
        hits = total = 0
        if axis == "h":
            for y in range(max(0, start - 2), min(h - 1, start + 2) + 1):
                for x in range(span0, span1 + 1):
                    total += 1
                    if not data[y][x]:
                        hits += 1
        else:
            for x in range(max(0, start - 2), min(w - 1, start + 2) + 1):
                for y in range(span0, span1 + 1):
                    total += 1
                    if not data[y][x]:
                        hits += 1
        if total:
            best = max(best, hits / total)
    return best


def splittable(ctx, ax0, ay0, ax1, ay1, bx0, by0, bx1, by1):
    def fits(x0, y0, x1, y1):
        w, h = x1 - x0 + 1, y1 - y0 + 1
        return w >= ctx.min_side and h >= ctx.min_side and w * h >= ctx.min_area
    return fits(ax0, ay0, ax1, ay1) and fits(bx0, by0, bx1, by1)


def shear_edge_strip(ctx, axis, split, left, top, right, bottom):
    if axis == "cols":
        if left == 0 and split + 1 <= ctx.w * PANEL_LINE_EDGE_STRIP:
            return True
        if right == ctx.w - 1 and right - split <= ctx.w * PANEL_LINE_EDGE_STRIP:
            return True
    else:
        if top == 0 and split + 1 <= ctx.h * PANEL_LINE_EDGE_STRIP:
            return True
        if bottom == ctx.h - 1 and bottom - split <= ctx.h * PANEL_LINE_EDGE_STRIP:
            return True
    return False


def inside_frame(ctx, x0, x1, y0, y1, axis):
    for body in ctx.bodies:
        if body["sides"] < PANEL_LINE_FRAME_SIDES:
            continue
        bx0, bx1 = body["x"], body["x"] + body["w"] - 1
        by0, by1 = body["y"], body["y"] + body["h"] - 1
        if axis == "rows":
            if not (by0 < y0 and by1 > y1):
                continue
            if min(bx1, x1) < max(bx0, x0):
                continue
            if min(y0 - by0, by1 - y1) > body["h"] * PANEL_LINE_FRAME_MARGIN:
                return body
        else:
            if not (bx0 < x0 and bx1 > x1):
                continue
            if min(by1, y1) < max(by0, y0):
                continue
            if min(x0 - bx0, bx1 - x1) > body["w"] * PANEL_LINE_FRAME_MARGIN:
                return body
    return None


def edge_strip(ctx, axis, frm, to, left, top, right, bottom):
    if axis == "cols":
        if left == 0 and frm <= ctx.w * PANEL_LINE_EDGE_STRIP:
            return True
        if right == ctx.w - 1 and right - to <= ctx.w * PANEL_LINE_EDGE_STRIP:
            return True
    else:
        if top == 0 and frm <= ctx.h * PANEL_LINE_EDGE_STRIP:
            return True
        if bottom == ctx.h - 1 and bottom - to <= ctx.h * PANEL_LINE_EDGE_STRIP:
            return True
    return False


def body_covers_region(ctx, left, top, right, bottom):
    for b in ctx.bodies:
        if (b["x"] <= left and b["x"] + b["w"] - 1 >= right
                and b["y"] <= top and b["y"] + b["h"] - 1 >= bottom):
            return True
    return False


def line_in_outer_body(ctx, left, top, right, bottom):
    for b in ctx.bodies:
        if (b["sides"] < PANEL_LINE_FRAME_SIDES
                and b["x"] <= left and b["x"] + b["w"] - 1 >= right
                and b["y"] <= top and b["y"] + b["h"] - 1 >= bottom
                and (b["x"] < left or b["x"] + b["w"] - 1 > right
                     or b["y"] < top or b["y"] + b["h"] - 1 > bottom)):
            return True
    return False


def line_band_dark(ctx, axis, a, b, lo, hi):
    band = ctx.luma[a:b + 1, lo:hi + 1] if axis == "rows" else \
        ctx.luma[lo:hi + 1, a:b + 1]
    mean = float(band.mean()) if band.size else float(ctx.bg)
    return abs(mean - ctx.bg) >= ctx.bg * PANEL_LINE_DARK_CONTRAST


def line_beside_gutter(projection, a, b, frm, to, span):
    def clear(s0, s1):
        if s0 < frm or s1 > to:
            return 0.0
        ink = sum(projection[s0:s1 + 1])
        return 1 - ink / (span * (s1 - s0 + 1))

    def peak(s0, s1):
        best = 0
        for i in range(max(frm, s0), min(to, s1) + 1):
            if projection[i] > best:
                best = projection[i]
        return best

    need = span * PANEL_LINE_GUTTER_PAIR
    left = (clear(a - 2, a - 1) >= PANEL_LINE_GUTTER_CLEAR
            and peak(a - 5, a - 3) >= need)
    right = (clear(b + 1, b + 2) >= PANEL_LINE_GUTTER_CLEAR
             and peak(b + 3, b + 5) >= need)
    return left or right


def line_through_body_ok(projection, a, b, left, top, right, bottom, axis, covered):
    if not covered:
        return False
    if axis == "rows":
        return line_beside_gutter(projection, a, b, top, bottom, right - left + 1)
    return line_beside_gutter(projection, a, b, left, right, bottom - top + 1)


def near_occluded_line(a, b, lines):
    for line in lines:
        if line["to"] < a:
            gap = a - line["to"] - 1
        elif line["from"] > b:
            gap = line["from"] - b - 1
        else:
            gap = 0
        if 0 <= gap <= PANEL_OCCLUDED_LINE_NEAR and line["thick"] >= 2:
            return True
    return False


def occluded_band_stats(data, axis, a, b, left, top, right, bottom):
    if axis == "rows":
        occ = data[a:b + 1, left:right + 1].any(axis=0)
    else:
        occ = data[top:bottom + 1, a:b + 1].any(axis=1)
    length = len(occ)
    clear = int((~occ).sum())
    if clear == 0:
        return None
    max_run = run = 0
    for hit in occ:
        if hit:
            run += 1
            if run > max_run:
                max_run = run
        else:
            run = 0
    first = int(np.argmax(~occ))
    last = length - 1 - int(np.argmax((~occ)[::-1]))
    return clear / length, max_run, first, length - 1 - last


def find_occluded_band(data, axis, projection, left, top, right, bottom, ctx):
    width, height = right - left + 1, bottom - top + 1
    rows = axis == "rows"
    frm, to = (top, bottom) if rows else (left, right)
    span = width if rows else height
    lines = line_bands(projection, frm, to, span, PANEL_OCCLUDED_LINE_SUPPORT)
    cap = span * PANEL_OCCLUDED_GUTTER_INK
    best = None
    start = None
    for i in range(frm, to + 1):
        if projection[i] <= cap:
            if start is None:
                start = i
        else:
            if start is not None:
                finish = i - 1
                thick = finish - start + 1
                if (start > frm and finish < to
                        and 2 <= thick <= PANEL_OCCLUDED_GUTTER_MAX_THICK
                        and near_occluded_line(start, finish, lines)
                        and (best is None or thick > best[2])):
                    stats = occluded_band_stats(data, axis, start, finish,
                                                left, top, right, bottom)
                    ok = stats is not None
                    if ok:
                        cover, max_run, edge0, edge1 = stats
                        ok = (cover >= PANEL_OCCLUDED_COVER
                              and max_run <= span * PANEL_OCCLUDED_GAP_FRAC
                              and edge0 <= span * PANEL_OCCLUDED_ANCHOR_FRAC
                              and edge1 <= span * PANEL_OCCLUDED_ANCHOR_FRAC
                              and sum_in(projection, start, finish)
                              <= span * thick * PANEL_OCCLUDED_MEAN_INK)
                    if ok:
                        if rows:
                            ok = (not inside_frame(ctx, left, right, start, finish, "rows")
                                  and not edge_strip(ctx, "rows", start, finish,
                                                     left, top, right, bottom)
                                  and splittable(ctx, left, top, right, start - 1,
                                                 left, finish + 1, right, bottom)
                                  and min(mean_in(projection, top, start - 1, width),
                                          mean_in(projection, finish + 1, bottom, width))
                                  >= PANEL_OCCLUDED_CHILD_INK)
                        else:
                            ok = (not inside_frame(ctx, start, finish, top, bottom, "cols")
                                  and not edge_strip(ctx, "cols", start, finish,
                                                     left, top, right, bottom)
                                  and splittable(ctx, left, top, start - 1, bottom,
                                                 finish + 1, top, right, bottom)
                                  and min(mean_in(projection, left, start - 1, height),
                                          mean_in(projection, finish + 1, right, height))
                                  >= PANEL_OCCLUDED_CHILD_INK)
                    if ok:
                        best = (start, finish, thick)
            start = None
    return best


def find_occluded_gutter(data, left, top, right, bottom, ctx):
    row = find_occluded_band(data, "rows", ctx.rows, left, top, right, bottom, ctx)
    col = find_occluded_band(data, "cols", ctx.cols, left, top, right, bottom, ctx)
    if row and (not col or row[2] >= col[2]):
        return "rows", row[0], row[1]
    if col:
        return "cols", col[0], col[1]
    return None


def strip_edge_bars(data, dark):
    h, w = data.shape
    lw = 0
    while lw < w and dark_column(data, dark, lw, 0, h - 1):
        lw += 1
    rw = 0
    while rw < w and dark_column(data, dark, w - 1 - rw, 0, h - 1):
        rw += 1
    th = 0
    while th < h and dark_row(data, dark, th, 0, w - 1):
        th += 1
    bh = 0
    while bh < h and dark_row(data, dark, h - 1 - bh, 0, w - 1):
        bh += 1
    if lw >= PANEL_EDGE_BAR_MIN or rw >= PANEL_EDGE_BAR_MIN or th >= PANEL_EDGE_BAR_MIN or bh >= PANEL_EDGE_BAR_MIN:
        if lw:
            data[:, :lw] = 0
        if rw:
            data[:, w - rw:] = 0
        if th:
            data[:th, :] = 0
        if bh:
            data[h - bh:, :] = 0
        return lw, rw, th, bh
    return None


def dark_column(data, dark, x, top, bottom):
    dark_count = 0
    for y in range(top, bottom + 1):
        if not data[y][x]:
            return False
        if dark[y][x]:
            dark_count += 1
    return dark_count >= (bottom - top + 1) * PANEL_EDGE_BAR_DARK


def dark_row(data, dark, y, left, right):
    dark_count = 0
    for x in range(left, right + 1):
        if not data[y][x]:
            return False
        if dark[y][x]:
            dark_count += 1
    return dark_count >= (right - left + 1) * PANEL_EDGE_BAR_DARK


def trim_edge_bars(data, dark, left, top, right, bottom):
    h, w = data.shape
    changed = False
    if left == 0:
        k = 0
        while k < right - left and dark_column(data, dark, k, top, bottom):
            k += 1
        if k >= PANEL_EDGE_BAR_MIN:
            left, changed = k, True
    if right == w - 1:
        k = 0
        while k < right - left and dark_column(
                data, dark, w - 1 - k, top, bottom):
            k += 1
        if k >= PANEL_EDGE_BAR_MIN:
            right, changed = w - 1 - k, True
    if top == 0:
        k = 0
        while k < bottom - top and dark_row(data, dark, top + k, left, right):
            k += 1
        if k >= PANEL_EDGE_BAR_MIN:
            top, changed = k, True
    if bottom == h - 1:
        k = 0
        while k < bottom - top and dark_row(
                data, dark, h - 1 - k, left, right):
            k += 1
        if k >= PANEL_EDGE_BAR_MIN:
            bottom, changed = h - 1 - k, True
    if changed:
        return left, top, right, bottom
    return None


def page_has_hatching(data):
    """Several sharp full-span strokes mean an illustration with speed lines."""
    h, w = data.shape
    rows = data.sum(axis=1).tolist()
    cols = data.sum(axis=0).tolist()
    count = (len(line_bands(rows, 0, h - 1, w, PANEL_HATCH_LINE_SUPPORT))
             + len(line_bands(cols, 0, w - 1, h, PANEL_HATCH_LINE_SUPPORT)))
    if count >= PANEL_HATCH_BANDS:
        return True
    thin = thick = 0
    for bands in (line_bands(rows, 0, h - 1, w, PANEL_HATCH_WIDE_SUPPORT),
                  line_bands(cols, 0, w - 1, h, PANEL_HATCH_WIDE_SUPPORT)):
        for band in bands:
            if band["thick"] == 1:
                thin += 1
            elif band["thick"] >= 3:
                thick += 1
    return thin >= PANEL_HATCH_WIDE_THIN and thick >= PANEL_HATCH_WIDE_THICK


def try_slopes(data, left, top, right, bottom, ctx, slope, edges=None):
    """All viable sheared gutters for one slope: the split is the middle of
    each empty run the sheared projection found."""
    width = right - left + 1
    height = bottom - top + 1
    step = ctx.shear_step
    ratio = ctx.ink_ratio if SHEAR_LOOSE else PANEL_SHEAR_INK_RATIO
    out = []
    project_cols_sheared(data, left, top, right, bottom, slope, ctx.cols, step,
                         edges)
    ymid = (top + bottom) // 2
    for g in collect_gutters(ctx.cols, left, right, height / step,
                             ratio, ctx.min_gutter):
        split = (g[0] + g[1]) // 2
        if left < split < right:
            a = split + slope * (top - ymid)
            b = split + slope * (bottom - ymid)
            if left <= a <= right and left <= b <= right:
                out.append(("cols", split, g[2]))
    project_rows_sheared(data, left, top, right, bottom, slope, ctx.rows, step,
                         edges)
    xmid = (left + right) // 2
    for g in collect_gutters(ctx.rows, top, bottom, width / step,
                             ratio, ctx.min_gutter):
        split = (g[0] + g[1]) // 2
        if top < split < bottom:
            a = split + slope * (left - xmid)
            b = split + slope * (right - xmid)
            if top <= a <= bottom and top <= b <= bottom:
                out.append(("rows", split, g[2]))
    return out


def refine_sheared_split(data, left, top, right, bottom, axis, split, slope):
    """The separator's line, measured from the pixels instead of taken from the
    ladder. Mirrors meguru/panel.lua's refineShearedSplit.

    Returns (split, slope) for the fitted line, None when the measurement cannot
    serve, or (False, None) when the fitted line lands on the region's own edge.
    """
    rows = axis == "rows"
    if rows:
        frm, to, lo_bound, hi_bound = left, right, top, bottom
        mid = (left + right) // 2
    else:
        frm, to, lo_bound, hi_bound = top, bottom, left, right
        mid = (top + bottom) // 2

    def inked(along, across):
        return bool(data[across][along] if rows else data[along][across])

    xs, ys = [], []
    for along in range(frm, to + 1):
        across = int(math.floor(split + slope * (along - mid) + 0.5))
        if lo_bound <= across <= hi_bound and not inked(along, across):
            lo = hi = across
            while lo - 1 >= lo_bound and not inked(along, lo - 1):
                lo -= 1
            while hi + 1 <= hi_bound and not inked(along, hi + 1):
                hi += 1
            if lo > lo_bound and hi < hi_bound:
                xs.append(along)
                ys.append((lo + hi) / 2.0)
    count = len(xs)
    need = max(PANEL_SHEAR_FIT_MIN_SAMPLES,
               int((to - frm + 1) * PANEL_SHEAR_FIT_MIN_FRAC))
    if count < need:
        return None, None
    mx = sum(xs) / count
    my = sum(ys) / count
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None, None
    b = num / den
    a = my - b * mx
    if abs(b) > PANEL_SHEAR_FIT_SLOPE_MAX:
        return None, None
    residual = math.sqrt(sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys)) / count)
    if residual > PANEL_SHEAR_FIT_MAX_RESIDUAL:
        return None, None
    if abs(b - slope) <= PANEL_SHEAR_REFINE_EPS:
        return None, None
    refined = int(math.floor(a + b * mid + 0.5))
    if refined <= lo_bound or refined >= hi_bound:
        return False, None
    return refined, b


def collect_chain_slopes(data, left, top, right, bottom, axis, out):
    """Long thin background corridors hold the slope the ladder cannot see."""
    if axis == "cols":
        along_lo, along_hi = top, bottom
        across_lo, across_hi = left, right
    else:
        along_lo, along_hi = left, right
        across_lo, across_hi = top, bottom
    along_span = along_hi - along_lo + 1
    across_span = across_hi - across_lo + 1
    max_w = max(2, int(across_span * PANEL_CHAIN_GAP_FRAC))
    min_len = max(PANEL_SHEAR_FIT_MIN_SAMPLES,
                  int(along_span * PANEL_CHAIN_MIN_FRAC))
    gap = PANEL_CHAIN_BREAK_LINES
    tol = 1
    active = []
    all_chains = []
    for t in range(along_lo, along_hi + 1):
        runs = []
        seen_ink = False
        run_start = None
        for p in range(across_lo, across_hi + 1):
            cell = data[t][p] if axis == "cols" else data[p][t]
            if cell == 1:
                if seen_ink and run_start is not None:
                    if p - run_start <= max_w:
                        runs.append((run_start, p - 1))
                run_start = None
                seen_ink = True
            elif seen_ink and run_start is None:
                run_start = p
        matched = []
        an = len(active)
        ai = 0
        for rlo, rhi in runs:
            while ai < an and active[ai]["hi"] < rlo - tol:
                ai += 1
            rc = (rlo + rhi) / 2.0
            best = None
            bestd = None
            scan = ai
            while scan < an and active[scan]["lo"] <= rhi + tol:
                c = active[scan]
                if c["used"] != t and c["hi"] >= rlo - tol:
                    d = abs((c["lo"] + c["hi"]) / 2.0 - rc)
                    if best is None or d < bestd:
                        best, bestd = c, d
                scan += 1
            c = best
            if c is not None:
                c["used"] = t
                c["last_t"] = t
                c["lo"], c["hi"] = rlo, rhi
                c["n"] += 1
                c["st"] += t
                c["sx"] += rc
                c["stt"] += t * t
                c["stx"] += t * rc
                c["sxx"] += rc * rc
            else:
                c = {"used": t, "last_t": t, "lo": rlo, "hi": rhi, "n": 1,
                     "st": t, "sx": rc, "stt": t * t, "stx": t * rc,
                     "sxx": rc * rc}
                all_chains.append(c)
            matched.append(c)
        unmatched = [c for c in active
                     if c["used"] != t and t - c["last_t"] <= gap]
        merged = []
        mi = ui = 0
        while mi < len(matched) or ui < len(unmatched):
            if ui >= len(unmatched) or (mi < len(matched)
                    and matched[mi]["lo"] <= unmatched[ui]["lo"]):
                merged.append(matched[mi])
                mi += 1
            else:
                merged.append(unmatched[ui])
                ui += 1
        active = merged
    for c in all_chains:
        n = c["n"]
        if n >= min_len:
            den = n * c["stt"] - c["st"] * c["st"]
            if den > 0:
                b = (n * c["stx"] - c["st"] * c["sx"]) / den
                if abs(b) <= PANEL_SHEAR_FIT_SLOPE_MAX:
                    a = (c["sx"] - b * c["st"]) / n
                    sse = c["sxx"] - a * c["sx"] - b * c["stx"]
                    rms = math.sqrt(sse / n) if sse > 0 else 0.0
                    if rms <= PANEL_CHAIN_MAX_RESIDUAL:
                        out.append({"slope": b, "length": n})


def chain_slopes(data, left, top, right, bottom):
    found = []
    collect_chain_slopes(data, left, top, right, bottom, "cols", found)
    collect_chain_slopes(data, left, top, right, bottom, "rows", found)
    found.sort(key=lambda item: item["length"], reverse=True)
    slopes = []
    for item in found:
        duplicate = any(abs(slope - item["slope"]) <= PANEL_CHAIN_SLOPE_DEDUP
                        for slope in slopes)
        if not duplicate:
            slopes.append(item["slope"])
            if len(slopes) >= PANEL_CHAIN_MAX_SLOPES:
                break
    return slopes


def find_sheared_split(data, left, top, right, bottom, ctx, edges=None):
    """Score every viable sheared candidate, not the first the ladder meets."""
    original_hint = ctx.slope_hint
    slopes = []
    if original_hint is not None:
        slopes.append(original_hint)
    slopes.extend(s for s in PANEL_SHEAR_SLOPES if s != original_hint)
    best = None

    def evaluate_slopes(to_try):
        nonlocal best
        for slope in to_try:
            for axis, split, glen in try_slopes(data, left, top, right, bottom,
                                                ctx, slope, edges):
                if (glen < PANEL_SHEAR_MIN_GUTTER
                        and abs(slope) > PANEL_SHEAR_STEEP_SLOPE):
                    continue
                if axis == "cols":
                    ok = splittable(ctx, left, top, split, bottom,
                                    split + 1, top, right, bottom)
                else:
                    ok = splittable(ctx, left, top, right, split,
                                    left, split + 1, right, bottom)
                if not ok:
                    continue
                if NOFIT:
                    refined, fitted = None, None
                else:
                    refined, fitted = refine_sheared_split(data, left, top, right,
                                                           bottom, axis, split, slope)
                if refined is False:
                    continue
                usplit = refined if refined is not None else split
                uslope = fitted if fitted is not None else slope
                if shear_edge_strip(ctx, axis, usplit, left, top, right, bottom):
                    continue
                if axis == "cols":
                    a_len, b_len = usplit - left + 1, right - usplit
                else:
                    a_len, b_len = usplit - top + 1, bottom - usplit
                balance = min(a_len, b_len)
                hint = original_hint if original_hint is not None else uslope
                score = (glen, balance, -abs(uslope - hint))
                if best is None or score > best[0]:
                    best = (score, axis, usplit, uslope)

    evaluate_slopes(slopes)
    if best is None:
        tried = set(slopes)
        extra = []
        for slope in chain_slopes(data, left, top, right, bottom):
            if slope not in tried:
                tried.add(slope)
                extra.append(slope)
        evaluate_slopes(extra)
    if best is None:
        return None
    _, axis, split, slope = best
    ctx.slope_hint = slope
    return axis, split


def tight_bounds(data, x0, y0, x1, y1, el, er, et, ebo):
    la, lb = el
    ra, rb = er
    ta, tb = et
    ba, bb = ebo
    nl, nr, nt, nb = x1, x0, y1, y0
    ink = 0
    for y in range(y0, y1 + 1):
        row = data[y]
        for x in range(x0, x1 + 1):
            if (row[x] and x >= la + lb * y and x <= ra + rb * y
                    and y >= ta + tb * x and y <= ba + bb * x):
                ink += 1
                if x < nl:
                    nl = x
                if x > nr:
                    nr = x
                if y < nt:
                    nt = y
                if y > nb:
                    nb = y
    if ink == 0:
        return None
    return nl, nt, nr, nb, ink


def leaf_small_ink(mask, width, x0, y0, x1, y1):
    count = 0
    for y in range(y0, y1 + 1):
        count += int(mask[y * width + x0:y * width + x1 + 1].sum())
    return count


def sum_in(projection, frm, to):
    return sum(projection[frm:to + 1])


def child_body(ctx, x0, y0, x1, y1, caption):
    for b in ctx.bodies:
        ix0, iy0 = max(x0, b["x"]), max(y0, b["y"])
        ix1 = min(x1, b["x"] + b["w"] - 1)
        iy1 = min(y1, b["y"] + b["h"] - 1)
        if (ix1 >= ix0 and iy1 >= iy0
                and b["sides"] >= 3
                and (ix1 - ix0 + 1) * (iy1 - iy0 + 1)
                >= b["w"] * b["h"] * 0.6):
            if not caption:
                return True
            long_side, short_side = max(b["w"], b["h"]), min(b["w"], b["h"])
            if long_side < short_side * 2.5:
                return True
    return False


def child_has_panel_body(ctx, x0, y0, x1, y1):
    return child_body(ctx, x0, y0, x1, y1, False)


def child_has_caption_body(ctx, x0, y0, x1, y1):
    return child_body(ctx, x0, y0, x1, y1, True)


def line_child_is_text(ctx, x0, y0, x1, y1, ink, region_area):
    area = (x1 - x0 + 1) * (y1 - y0 + 1)
    if (ink > 0 and area < region_area * PANEL_TEXT_CHILD_AREA_FRAC
            and leaf_small_ink(ctx.small_mask, ctx.w, x0, y0, x1, y1)
            >= ink * PANEL_TEXT_CHILD_FRAC
            and not child_has_panel_body(ctx, x0, y0, x1, y1)):
        return True
    return False


def straight_child_is_text(ctx, x0, y0, x1, y1, ink, region_area):
    area = (x1 - x0 + 1) * (y1 - y0 + 1)
    if (ink > 0 and area < region_area * PANEL_TEXT_CHILD_AREA_FRAC
            and leaf_small_ink(ctx.small_mask, ctx.w, x0, y0, x1, y1)
            >= ink * PANEL_STRAIGHT_TEXT_FRAC):
        return True
    return False


def rect_child_is_text(data, ctx, x0, y0, x1, y1, region_area):
    area = (x1 - x0 + 1) * (y1 - y0 + 1)
    if (area >= region_area * PANEL_TEXT_CHILD_AREA_FRAC
            or child_has_panel_body(ctx, x0, y0, x1, y1)):
        return False
    region = data[y0:y1 + 1, x0:x1 + 1]
    mask = ctx.small_mask.reshape(data.shape)[y0:y1 + 1, x0:x1 + 1]
    ink = int(region.sum())
    small = int(mask[region.astype(bool)].sum())
    return ink > 0 and small >= ink * PANEL_TEXT_CHILD_FRAC


def emit_leaf(x0, y0, x1, y1, ink, ctx, out, edges):
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if w < ctx.min_side or h < ctx.min_side or w * h < ctx.min_area:
        return
    long_side, short_side = (w, h) if w >= h else (h, w)
    if long_side >= short_side * PANEL_SLIVER_ASPECT and ink < ctx.sliver_ink:
        return
    if (ink > 0 and w * h * 2 < ctx.w * ctx.h
            and leaf_small_ink(ctx.small_mask, ctx.w, x0, y0, x1, y1)
            >= ink * PANEL_TEXT_LEAF_FRAC
            and not child_has_caption_body(ctx, x0, y0, x1, y1)):
        return
    out.append((x0, y0, w, h, ink, edges))


def has_long_ink_line(data):
    """Longest contiguous ink run across or down the map reaches a border."""
    h, w = data.shape
    row_need = int(w * PANEL_TEXT_BORDER_FRAC)
    col_need = int(h * PANEL_TEXT_BORDER_FRAC)
    for y in range(h):
        row = data[y]
        run = 0
        for x in range(w):
            if row[x]:
                run += 1
                if run >= row_need:
                    return True
            else:
                run = 0
    for x in range(w):
        run = 0
        for y in range(h):
            if data[y, x]:
                run += 1
                if run >= col_need:
                    return True
            else:
                run = 0
    return False


TRACE = False
NOCLIP = False
NOVETO = False
SHEAR_DEPTH = 'all'
# True: give the sheared projection the straight cut's ink ratio instead of
# PANEL_SHEAR_INK_RATIO. That is the comparison that found the bug
# PANEL_SHEAR_INK_RATIO was split out for; it is an experiment, not a behaviour.
SHEAR_LOOSE = False


def _t(depth, *a):
    if TRACE:
        print("  " * depth + "| " + " ".join(str(v) for v in a))


def inside_side_frames(data, left, right, top, bottom, row_start, row_stop):
    """A side frame crossing an empty row marks panel interior white, not a gap."""
    h, w = data.shape

    def has_line(direction):
        for d in range(1, 9):
            x = left - d if direction < 0 else right + d
            if 0 <= x < w:
                if all(data[y][x] for y in range(row_start, row_stop + 1)):
                    count = sum(1 for y in range(top, bottom + 1) if data[y][x])
                    if count >= (bottom - top + 1) * 0.75:
                        return True
        return False

    return has_line(-1) and has_line(1)


def shear_gap_wide(data, axis, split, slope, left, top, right, bottom):
    """A cut through broad whitespace is artwork white, not a panel gutter."""
    across = axis == "cols"
    mid = (top + bottom) // 2 if across else (left + right) // 2
    first, last = (top, bottom) if across else (left, right)
    lo_bound, hi_bound = (left, right) if across else (top, bottom)
    limit = max(2, int((hi_bound - lo_bound + 1) * PANEL_SHEAR_GAP_FRAC))
    empty = 0
    wide = 0
    for along in range(first, last + 1):
        at = int(np.floor(split + slope * (along - mid) + 0.5))
        if at < lo_bound or at > hi_bound:
            continue
        cell = data[along, at] if across else data[at, along]
        if cell:
            continue
        lo = hi = at
        if across:
            while lo > lo_bound and not data[along, lo - 1]:
                lo -= 1
            while hi < hi_bound and not data[along, hi + 1]:
                hi += 1
        else:
            while lo > lo_bound and not data[lo - 1, along]:
                lo -= 1
            while hi < hi_bound and not data[hi + 1, along]:
                hi += 1
        empty += 1
        if hi - lo + 1 > limit:
            wide += 1
    return empty > 0 and wide * 2 > empty


def cut(data, x0, y0, x1, y1, edges, depth, ctx, out):
    if x1 < x0 or y1 < y0 or len(out) >= PANEL_MAX_PANELS:
        return
    project(data, x0, y0, x1, y1, ctx.rows, ctx.cols, edges)
    top, bottom = trim_range(ctx.rows, y0, y1)
    left, right = trim_range(ctx.cols, x0, x1)
    if bottom < top or right < left:
        return
    bars = trim_edge_bars(data, ctx.dark, left, top, right, bottom)
    if bars:
        left, top, right, bottom = bars
        project(data, left, top, right, bottom, ctx.rows, ctx.cols, edges)
        top, bottom = trim_range(ctx.rows, top, bottom)
        left, right = trim_range(ctx.cols, left, right)
    region_ink = sum(ctx.rows[top:bottom + 1])
    el = edges["l"] if left == x0 else (left, 0.0)
    er = edges["r"] if right == x1 else (right, 0.0)
    et = edges["t"] if top == y0 else (top, 0.0)
    ebo = edges["bo"] if bottom == y1 else (bottom, 0.0)
    _t(depth, f"cut d{depth} region {x0},{y0}..{x1},{y1} trimmed {left},{top}..{right},{bottom}")
    if depth < PANEL_MAX_DEPTH:
        width, height = right - left + 1, bottom - top + 1
        if ctx.thick_found:
            row, col = (None, None, 0), (None, None, 0)
        else:
            row = find_widest_gutter(ctx.rows, top, bottom, width,
                                     ctx.ink_ratio, ctx.min_gutter)
            col = find_widest_gutter(ctx.cols, left, right, height,
                                     ctx.ink_ratio, ctx.min_gutter)
        row_len, col_len = row[2], col[2]
        # A row of a panel's own drawing that happens to be empty across the region
        # is the one thing a projection cannot tell from a separator, so the bodies
        # say it instead: a split whose band runs through a framed body's box is
        # refused, and the region is that panel rather than two of them.
        straight_sides = PANEL_DARK_VETO_SIDES if ctx.dark_bg else None
        row_hit = blocked(ctx, left, right, row[0], row[1], "rows",
                          straight_sides) if row_len > 0 else None
        col_hit = blocked(ctx, col[0], col[1], top, bottom, "cols",
                          straight_sides) if col_len > 0 else None
        if row_hit:
            ctx.vetoes += 1
            _t(depth, f"  veto rows {row[0]}..{row[1]} runs through body "
                      f"{row_hit['x']},{row_hit['y']} {row_hit['w']}x{row_hit['h']}")
        if col_hit:
            ctx.vetoes += 1
            _t(depth, f"  veto cols {col[0]}..{col[1]} runs through body "
                      f"{col_hit['x']},{col_hit['y']} {col_hit['w']}x{col_hit['h']}")
        row_ok = row_len > 0 and not row_hit
        col_ok = col_len > 0 and not col_hit
        region_area = width * height
        if row_ok and inside_side_frames(data, left, right, top, bottom,
                                         row[0], row[1]):
            row_ok = False
        if (col_ok
                and not child_has_panel_body(ctx, left, top, col[0] - 1, bottom)
                and not child_has_panel_body(ctx, col[1] + 1, top, right, bottom)
                and (straight_child_is_text(ctx, left, top, col[0] - 1, bottom,
                        sum_in(ctx.cols, left, col[0] - 1), region_area)
                    or straight_child_is_text(ctx, col[1] + 1, top, right, bottom,
                        sum_in(ctx.cols, col[1] + 1, right), region_area))):
            col_ok = False
        _t(depth, f"  straight rows={row[0]}..{row[1]} len={row_len}"
                  f"  cols={col[0]}..{col[1]} len={col_len}")
        if row_ok and (not col_ok or row_len >= col_len):
            cut(data, left, top, right, row[0] - 1,
                {"l": el, "r": er, "t": et, "bo": (row[0] - 1, 0.0)}, depth + 1, ctx, out)
            cut(data, left, row[1] + 1, right, bottom,
                {"l": el, "r": er, "t": (row[1] + 1, 0.0), "bo": ebo}, depth + 1, ctx, out)
            return
        elif col_ok:
            cut(data, left, top, col[0] - 1, bottom,
                {"l": el, "r": (col[0] - 1, 0.0), "t": et, "bo": ebo}, depth + 1, ctx, out)
            cut(data, col[1] + 1, top, right, bottom,
                {"l": (col[1] + 1, 0.0), "r": er, "t": et, "bo": ebo}, depth + 1, ctx, out)
            return
        # A vetoed straight band still leaves the slant to be tried.
        if not row_ok and not col_ok and not ctx.thick_found and depth <= (
                (0 if SHEAR_DEPTH == 'root' else PANEL_SHEAR_MAX_DEPTH)
                ) and (min_in_range(ctx.cols, left, right) <= height * PANEL_SHEAR_TRIGGER
                       or min_in_range(ctx.rows, top, bottom) <= width * PANEL_SHEAR_TRIGGER):
            ctx.shear_searches += 1
            r = find_sheared_split(data, left, top, right, bottom, ctx, edges)
            _t(depth, f"  shear -> {r}")
            if r:
                axis, split = r
                slope = ctx.slope_hint
                if axis == "rows":
                    project_rows_sheared(data, left, top, right, bottom, slope,
                                         ctx.rows, ctx.shear_step, edges)
                    span = (right - left + 1) / ctx.shear_step
                    child_ink = min(
                        mean_in(ctx.rows, top, split - 1, span),
                        mean_in(ctx.rows, split + 1, bottom, span))
                else:
                    project_cols_sheared(data, left, top, right, bottom, slope,
                                         ctx.cols, ctx.shear_step, edges)
                    span = (bottom - top + 1) / ctx.shear_step
                    child_ink = min(
                        mean_in(ctx.cols, left, split - 1, span),
                        mean_in(ctx.cols, split + 1, right, span))
                if child_ink < PANEL_SHEAR_CHILD_INK or shear_gap_wide(
                        data, axis, split, slope, left, top, right, bottom):
                    r = None
            if r:
                axis, split = r
                region_area = width * height
                if axis == "cols":
                    veto_text = (
                        rect_child_is_text(data, ctx, left, top, split, bottom, region_area)
                        or rect_child_is_text(data, ctx, split + 1, top, right, bottom,
                                              region_area))
                else:
                    veto_text = (
                        rect_child_is_text(data, ctx, left, top, right, split, region_area)
                        or rect_child_is_text(data, ctx, left, split + 1, right, bottom,
                                              region_area))
                if veto_text:
                    r = None
            if r:
                axis, split = r
                slope = ctx.slope_hint
                # The band the line sweeps, which is what has to be clear of a body.
                if axis == "cols":
                    ymid = (top + bottom) // 2
                    an, ax = sorted((split + slope * (top - ymid),
                                     split + slope * (bottom - ymid)))
                    hit = blocked(ctx, int(np.floor(an)), int(np.ceil(ax)), top, bottom, "cols")
                else:
                    xmid = (left + right) // 2
                    an, ax = sorted((split + slope * (left - xmid),
                                     split + slope * (right - xmid)))
                    hit = blocked(ctx, left, right, int(np.floor(an)), int(np.ceil(ax)), "rows")
                if hit:
                    ctx.vetoes += 1
                    _t(depth, f"  veto shear {axis} {split} runs through body "
                              f"{hit['x']},{hit['y']} {hit['w']}x{hit['h']}")
                else:
                    ctx.shear_splits += 1
                    if axis == "cols":
                        ymid = (top + bottom) // 2
                        line = (split - slope * ymid, slope)
                        cut(data, left, top, split, bottom,
                            {"l": el, "r": line, "t": et, "bo": ebo}, depth + 1, ctx, out)
                        cut(data, split + 1, top, right, bottom,
                            {"l": line, "r": er, "t": et, "bo": ebo}, depth + 1, ctx, out)
                    else:
                        xmid = (left + right) // 2
                        line = (split - slope * xmid, slope)
                        cut(data, left, top, right, split,
                            {"l": el, "r": er, "t": et, "bo": line}, depth + 1, ctx, out)
                        cut(data, left, split + 1, right, bottom,
                            {"l": el, "r": er, "t": line, "bo": ebo}, depth + 1, ctx, out)
                    return
        if not row_ok and not col_ok and not ctx.disable_lines:
            # The failed sheared search overwrote the shared projections.
            project(data, left, top, right, bottom, ctx.rows, ctx.cols, edges)
            def hatch_keep(bands):
                keep = []
                for b in bands:
                    close = 0
                    for o in bands:
                        if o is b:
                            continue
                        gap = (o["from"] - b["to"] - 1 if o["from"] > b["to"]
                               else (b["from"] - o["to"] - 1 if o["to"] < b["from"] else 0))
                        if 0 <= gap <= PANEL_HATCH_GAP:
                            close += 1
                    if close < 2:
                        keep.append(b)
                return keep

            region = (left, top, right, bottom)
            thick_row = None
            for band in thick_runs(ctx.rows, top, bottom, width):
                if blocked(ctx, left, right, band["from"], band["to"], "rows",
                           region=region):
                    continue
                if inside_frame(ctx, left, right, band["from"], band["to"], "rows"):
                    continue
                if edge_strip(ctx, "rows", band["from"], band["to"],
                              left, top, right, bottom):
                    continue
                if not splittable(ctx, left, top, right, band["from"] - 1,
                                  left, band["to"] + 1, right, bottom):
                    continue
                if min(mean_in(ctx.rows, top, band["from"] - 1, width),
                       mean_in(ctx.rows, band["to"] + 1, bottom, width)) < PANEL_LINE_CHILD_INK:
                    continue
                if thick_row is None or band["support"] > thick_row["support"]:
                    thick_row = band
            thick_col = None
            for band in thick_runs(ctx.cols, left, right, height):
                if blocked(ctx, band["from"], band["to"], top, bottom, "cols",
                           region=region):
                    continue
                if inside_frame(ctx, band["from"], band["to"], top, bottom, "cols"):
                    continue
                if edge_strip(ctx, "cols", band["from"], band["to"],
                              left, top, right, bottom):
                    continue
                if not splittable(ctx, left, top, band["from"] - 1, bottom,
                                  band["to"] + 1, top, right, bottom):
                    continue
                if min(mean_in(ctx.cols, left, band["from"] - 1, height),
                       mean_in(ctx.cols, band["to"] + 1, right, height)) < PANEL_LINE_CHILD_INK:
                    continue
                if thick_col is None or band["support"] > thick_col["support"]:
                    thick_col = band
            if thick_row or thick_col:
                prev_thick_found = ctx.thick_found
                ctx.thick_found = True
                if thick_row and (not thick_col or thick_row["support"] >= thick_col["support"]):
                    ctx.lines += 1
                    _t(depth, f"  thick rows {thick_row['from']}..{thick_row['to']}")
                    cut(data, left, top, right, thick_row["from"] - 1,
                        {"l": el, "r": er, "t": et, "bo": (thick_row["from"] - 1, 0.0)},
                        depth + 1, ctx, out)
                    cut(data, left, thick_row["to"] + 1, right, bottom,
                        {"l": el, "r": er, "t": (thick_row["to"] + 1, 0.0), "bo": ebo},
                        depth + 1, ctx, out)
                    ctx.thick_found = prev_thick_found
                    return
                ctx.lines += 1
                _t(depth, f"  thick cols {thick_col['from']}..{thick_col['to']}")
                cut(data, left, top, thick_col["from"] - 1, bottom,
                    {"l": el, "r": (thick_col["from"] - 1, 0.0), "t": et, "bo": ebo},
                    depth + 1, ctx, out)
                cut(data, thick_col["to"] + 1, top, right, bottom,
                    {"l": (thick_col["to"] + 1, 0.0), "r": er, "t": et, "bo": ebo},
                    depth + 1, ctx, out)
                ctx.thick_found = prev_thick_found
                return

            outer_body = line_in_outer_body(ctx, left, top, right, bottom)
            covered_region = body_covers_region(ctx, left, top, right, bottom)
            line_row = None
            for band in hatch_keep(line_bands(ctx.rows, top, bottom, width,
                                              PANEL_LINE_SUPPORT, True)):
                if band["thick"] > PANEL_LINE_THIN_MAX:
                    continue
                if not (not outer_body
                        or line_band_dark(ctx, "rows", band["from"], band["to"],
                                          left, right)):
                    continue
                if not line_through_body_ok(ctx.rows, band["from"], band["to"],
                                            left, top, right, bottom, "rows",
                                            covered_region):
                    if blocked(ctx, left, right, band["from"], band["to"], "rows",
                               PANEL_LINE_VETO_SIDES):
                        continue
                    if inside_frame(ctx, left, right, band["from"], band["to"], "rows"):
                        continue
                if edge_strip(ctx, "rows", band["from"], band["to"],
                              left, top, right, bottom):
                    continue
                if not splittable(ctx, left, top, right, band["from"] - 1,
                                  left, band["to"] + 1, right, bottom):
                    continue
                if min(mean_in(ctx.rows, top, band["from"] - 1, width),
                       mean_in(ctx.rows, band["to"] + 1, bottom, width)) < PANEL_LINE_CHILD_INK:
                    continue
                pos = (band["from"] + band["to"]) // 2
                if background_band_ok(data, "h", pos, left, right,
                                      band["thick"]) < PANEL_LINE_LIGHT:
                    continue
                region_area = width * height
                if line_child_is_text(ctx, left, top, right, band["from"] - 1,
                                      sum_in(ctx.rows, top, band["from"] - 1),
                                      region_area):
                    continue
                if line_child_is_text(ctx, left, band["to"] + 1, right, bottom,
                                      sum_in(ctx.rows, band["to"] + 1, bottom),
                                      region_area):
                    continue
                if line_row is None or band["support"] > line_row["support"]:
                    line_row = band
            line_col = None
            for band in hatch_keep(line_bands(ctx.cols, left, right, height,
                                              PANEL_LINE_SUPPORT, True)):
                if band["thick"] > PANEL_LINE_THIN_MAX:
                    continue
                if not (not outer_body
                        or line_band_dark(ctx, "cols", band["from"], band["to"],
                                          top, bottom)):
                    continue
                if not line_through_body_ok(ctx.cols, band["from"], band["to"],
                                            left, top, right, bottom, "cols",
                                            covered_region):
                    if blocked(ctx, band["from"], band["to"], top, bottom, "cols",
                               PANEL_LINE_VETO_SIDES):
                        continue
                    if inside_frame(ctx, band["from"], band["to"], top, bottom, "cols"):
                        continue
                if edge_strip(ctx, "cols", band["from"], band["to"],
                              left, top, right, bottom):
                    continue
                if not splittable(ctx, left, top, band["from"] - 1, bottom,
                                  band["to"] + 1, top, right, bottom):
                    continue
                if min(mean_in(ctx.cols, left, band["from"] - 1, height),
                       mean_in(ctx.cols, band["to"] + 1, right, height)) < PANEL_LINE_CHILD_INK:
                    continue
                pos = (band["from"] + band["to"]) // 2
                if background_band_ok(data, "v", pos, top, bottom,
                                      band["thick"]) < PANEL_LINE_LIGHT:
                    continue
                region_area = width * height
                if line_child_is_text(ctx, left, top, band["from"] - 1, bottom,
                                      sum_in(ctx.cols, left, band["from"] - 1),
                                      region_area):
                    continue
                if line_child_is_text(ctx, band["to"] + 1, top, right, bottom,
                                      sum_in(ctx.cols, band["to"] + 1, right),
                                      region_area):
                    continue
                if line_col is None or band["support"] > line_col["support"]:
                    line_col = band
            if (not ctx.thick_found and line_row
                    and (not line_col or line_row["support"] >= line_col["support"])):
                ctx.lines += 1
                _t(depth, f"  line rows {line_row['from']}..{line_row['to']}")
                cut(data, left, top, right, line_row["from"] - 1,
                    {"l": el, "r": er, "t": et, "bo": (line_row["from"] - 1, 0.0)},
                    depth + 1, ctx, out)
                cut(data, left, line_row["to"] + 1, right, bottom,
                    {"l": el, "r": er, "t": (line_row["to"] + 1, 0.0), "bo": ebo},
                    depth + 1, ctx, out)
                return
            if not ctx.thick_found and line_col:
                ctx.lines += 1
                _t(depth, f"  line cols {line_col['from']}..{line_col['to']}")
                cut(data, left, top, line_col["from"] - 1, bottom,
                    {"l": el, "r": (line_col["from"] - 1, 0.0), "t": et, "bo": ebo},
                    depth + 1, ctx, out)
                cut(data, line_col["to"] + 1, top, right, bottom,
                    {"l": (line_col["to"] + 1, 0.0), "r": er, "t": et, "bo": ebo},
                    depth + 1, ctx, out)
                return
            if not ctx.thick_found and depth <= PANEL_OCCLUDED_MAX_DEPTH:
                occ = find_occluded_gutter(data, left, top, right, bottom, ctx)
                if occ:
                    axis, frm, to = occ
                    if axis == "rows":
                        cut(data, left, top, right, frm - 1,
                            {"l": el, "r": er, "t": et, "bo": (frm - 1, 0.0)},
                            depth + 1, ctx, out)
                        cut(data, left, to + 1, right, bottom,
                            {"l": el, "r": er, "t": (to + 1, 0.0), "bo": ebo},
                            depth + 1, ctx, out)
                        return
                    cut(data, left, top, frm - 1, bottom,
                        {"l": el, "r": (frm - 1, 0.0), "t": et, "bo": ebo},
                        depth + 1, ctx, out)
                    cut(data, to + 1, top, right, bottom,
                        {"l": (to + 1, 0.0), "r": er, "t": et, "bo": ebo},
                        depth + 1, ctx, out)
                    return
    if any(abs(edge[1]) > 1e-9 for edge in (el, er, et, ebo)):
        tight = tight_bounds(data, left, top, right, bottom, el, er, et, ebo)
        if tight is not None:
            nl, nt, nr, nb, tink = tight
            if nl != left:
                left, el = nl, (nl, 0.0)
            if nr != right:
                right, er = nr, (nr, 0.0)
            if nt != top:
                top, et = nt, (nt, 0.0)
            if nb != bottom:
                bottom, ebo = nb, (nb, 0.0)
            region_ink = tink
    _t(depth, f"  EMIT {left},{top} {right-left+1}x{bottom-top+1} ink={region_ink}")
    emit_leaf(left, top, right, bottom, region_ink, ctx, out,
              {"l": el, "r": er, "t": et, "bo": ebo})


def detect(path):
    im = Image.open(path)
    im.load()
    native_w, native_h = im.size
    scale = min(1.0, PANEL_SCAN_WIDTH / native_w,
                (PANEL_SCAN_MAX_CELLS / (native_w * native_h)) ** 0.5)
    sw = max(2, int(native_w * scale + 0.5))
    sh = max(2, int(native_h * scale + 0.5))
    scan = im if scale >= 1 else im.resize((sw, sh), Image.BILINEAR)
    L = luma_array(scan)
    bg = background_for(L)
    data = build_ink_map(L, bg)
    ink = int(data.sum())
    print(f"native {native_w}x{native_h}  scan {sw}x{sh}  bg={bg}  "
          f"ink={ink} ({100.0*ink/(sw*sh):.1f}%)")
    dark = L <= PANEL_EDGE_BAR_LUMA
    bars = strip_edge_bars(data, dark)
    if bars:
        print(f"edge bars l={bars[0]} r={bars[1]} t={bars[2]} b={bars[3]}")

    ctx = Ctx(sw, sh)
    ctx.dark = dark
    ctx.luma = L
    ctx.bg = bg
    ctx.dark_bg = bg < PANEL_DARK_BG_LUMA
    ctx.ink_ratio = (PANEL_DARK_GUTTER_INK_RATIO if ctx.dark_bg
                     else PANEL_GUTTER_INK_RATIO)
    ctx.sliver_ink = int(ink * PANEL_SLIVER_INK_FRAC)
    ctx.disable_lines = page_has_hatching(data)
    print(f"min_side={ctx.min_side} min_area={ctx.min_area} "
          f"min_gutter={ctx.min_gutter} sliver_ink={ctx.sliver_ink}")
    bodies, small_ink, small_mask = collect_bodies(
        data, PANEL_BODY_MIN_SIDE_FRAC, sw * sh * PANEL_BODY_MIN_AREA_FRAC)
    ctx.small_mask = small_mask
    if NOVETO:
        bodies = []
    text_page = (ink > 0 and small_ink >= ink * PANEL_TEXT_INK_FRAC
                 and (small_ink >= ink * PANEL_TEXT_BORDER_SMALL_FRAC
                      or not has_long_ink_line(data)))
    sparse_page = (ink > 0 and ink < sw * sh * PANEL_SPARSE_INK_FRAC
                   and not has_long_ink_line(data))
    dark_splash = False
    if bg < PANEL_BG_MID_LO:
        for b in bodies:
            if (PANEL_BODY_FRAME_MIN <= b["sides"] < PANEL_DARK_SPLASH_SIDES
                    and b["w"] >= sw * PANEL_DARK_SPLASH_COVER
                    and b["h"] >= sh * PANEL_DARK_SPLASH_COVER):
                dark_splash = True
                break
    ctx.bodies = [b for b in bodies if b["sides"] >= PANEL_BODY_FRAME_MIN]
    print(f"bodies {len(bodies)} -> framed {len(ctx.bodies)}"
          + ("".join(f"\n    body {b['x']},{b['y']} {b['w']}x{b['h']} sides={b['sides']}"
                     for b in bodies if b["sides"] >= PANEL_BODY_FRAME_MIN)))
    cells = []
    global TRACE
    TRACE = True
    root_edges = {"l": (0.0, 0.0), "r": (float(sw - 1), 0.0),
                  "t": (0.0, 0.0), "bo": (float(sh - 1), 0.0)}
    if text_page or sparse_page or dark_splash:
        emit_leaf(0, 0, sw - 1, sh - 1, ink, ctx, cells, root_edges)
    else:
        cut(data, 0, 0, sw - 1, sh - 1, root_edges, 0, ctx, cells)
    TRACE = False
    print(f"cut -> {len(cells)} leaves, shear {ctx.shear_splits}/{ctx.shear_searches}"
          f", vetoed candidates {ctx.vetoes}")

    sx, sy = native_w / sw, native_h / sh
    dark = bg < PANEL_DARK_BG_LUMA

    def frame_cells(x0, y0, x1, y1):
        """PANEL_DARK_FRAME_CELLS when that strip is background all along, else 0.
        The mirror of frameCells() in meguru/panel.lua."""
        if x0 < 0 or y0 < 0 or x1 > sw - 1 or y1 > sh - 1:
            return 0
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if data[y][x]:
                    return 0
        return PANEL_DARK_FRAME_CELLS if dark else 0

    def planes_for(c):
        """Cells -> the four half-planes in native page coordinates, exactly as
        segment() builds them, the dark page's frame included."""
        e = c[5]
        n = PANEL_DARK_FRAME_CELLS
        fl = frame_cells(c[0] - n, c[1], c[0] - 1, c[1] + c[3] - 1)
        fr = frame_cells(c[0] + c[2], c[1], c[0] + c[2] + n - 1, c[1] + c[3] - 1)
        ft = frame_cells(c[0], c[1] - n, c[0] + c[2] - 1, c[1] - 1)
        fb = frame_cells(c[0], c[1] + c[3], c[0] + c[2] - 1, c[1] + c[3] + n - 1)
        x0n, x1n = c[0] * sx, (c[0] + c[2] - 1) * sx
        y0n, y1n = c[1] * sy, (c[1] + c[3] - 1) * sy
        l = ((e["l"][0] - fl) * sx, e["l"][1] * sx / sy)
        r = ((e["r"][0] + 1 + fr) * sx, e["r"][1] * sx / sy)
        t = ((e["t"][0] - ft) * sy, e["t"][1] * sy / sx)
        bo = ((e["bo"][0] + 1 + fb) * sy, e["bo"][1] * sy / sx)
        left = max(0.0, min(l[0] + l[1] * y0n, l[0] + l[1] * y1n))
        right = min(float(native_w), max(r[0] + r[1] * y0n, r[0] + r[1] * y1n))
        top = max(0.0, min(t[0] + t[1] * x0n, t[0] + t[1] * x1n))
        bottom = min(float(native_h), max(bo[0] + bo[1] * x0n, bo[0] + bo[1] * x1n))
        return [(left, top, right, bottom),
                [(-1.0, l[1], l[0]), (1.0, -r[1], -r[0]),
                 (t[1], -1.0, t[0]), (-bo[1], 1.0, -bo[0])]]

    def measure_edge(box, kind, a, b):
        """What the per-line measurement finds for one edge of this crop, so the cut's
        slope can be compared with the page's own. `a`/`b` are the edge in native page
        coordinates: `x = a + b*y` for "l"/"r", `y = a + b*x` for "t"/"bo".

        Walks the trough in *cells* (that is the ink map's own space) and reports the
        slope in native pixels per pixel, which is the same thing the plane's `b` is.
        """
        vertical = kind in ("l", "r")
        # the native span the edge runs over, and the native span it may be found in
        along0 = box[1] if vertical else box[0]
        along1 = box[3] if vertical else box[2]
        across0 = box[0] if vertical else box[1]
        across1 = box[2] if vertical else box[3]
        step = sy if vertical else sx
        xs, ys = [], []
        for along in np.arange(along0 + step, along1 - step, step):
            across = a + b * along
            if not (across0 + step < across < across1 - step):
                continue
            # the cell the line sits in, and the trough walked along the other axis
            ca = int(along / (sy if vertical else sx))
            cb = int(across / (sx if vertical else sy))
            if not (0 <= ca < (sh if vertical else sw) and 0 <= cb < (sw if vertical else sh)):
                continue
            cell = data[ca][cb] if vertical else data[cb][ca]
            if cell:
                continue
            limit_lo, limit_hi = (0, sw - 1) if vertical else (0, sh - 1)
            lo, hi = cb, cb
            while lo - 1 >= limit_lo and not (data[ca][lo - 1] if vertical else data[lo - 1][ca]):
                lo -= 1
            while hi + 1 <= limit_hi and not (data[ca][hi + 1] if vertical else data[hi + 1][ca]):
                hi += 1
            if lo == limit_lo or hi == limit_hi:      # ran to the page's edge: a margin
                continue
            mid_cells = (lo + hi) / 2.0
            mid_native = mid_cells * (sx if vertical else sy)
            xs.append(along)
            ys.append(mid_native)
        if len(xs) < 8:
            return None
        xs = np.array(xs, dtype=float)
        ys = np.array(ys, dtype=float)
        mx, my = xs.mean(), ys.mean()
        den = float(((xs - mx) ** 2).sum())
        if den == 0:
            return None
        m = float(((xs - mx) * (ys - my)).sum()) / den
        c = my - m * mx
        rms = float(np.sqrt(((ys - (c + m * xs)) ** 2).mean()))
        return m, rms, len(xs)

    def show(tag, lst):
        for i, c in enumerate(lst):
            box, p = planes_for(c)
            print(f"  {tag}[{i}] cells {c[0]},{c[1]} {c[2]}x{c[3]} ink={c[4]} "
                  f"({100.0*c[4]/(c[2]*c[3]):.1f}%)  "
                  f"page x{100.0*c[0]/sw:.1f}%..{100.0*(c[0]+c[2])/sw:.1f}% "
                  f"y{100.0*c[1]/sh:.1f}%..{100.0*(c[1]+c[3])/sh:.1f}%")
            print("        crop %.0f,%.0f %.0fx%.0f  edge slopes"
                  "  l%+.3f r%+.3f t%+.3f b%+.3f"
                  % (box[0], box[1], box[2] - box[0], box[3] - box[1],
                     p[0][1], p[1][1], p[2][0], p[3][0]))
            # Each slanted edge against the page's own measurement of it: the cut's slope,
            # the slope measured from the ink map around that same line, and how far apart
            # the two put the edge at the crop's two ends. This is the number a reader sees
            # as "the mask is not parallel to the panel's cut".
            for kind, (pa, pb, pc) in zip(("l", "r", "t", "bo"), p):
                if kind in ("l", "r"):
                    a, b = (pc, pb) if kind == "l" else (-pc, -pb)
                    half = (box[3] - box[1]) / 2.0
                else:
                    a, b = (pc, pa) if kind == "t" else (-pc, -pa)
                    half = (box[2] - box[0]) / 2.0
                if abs(b) < 1e-9:
                    continue
                got = measure_edge(box, kind, a, b)
                if not got:
                    print("        line %-2s cut %+.4f  map: no trough found" % (kind, b))
                    continue
                m, rms, n = got
                ends = abs(b - m) * half
                print("        line %-2s cut %+.4f  map %+.4f (n=%d rms %.2f)  ends %+.1f px  %s"
                      % (kind, b, m, n, rms, ends, "ok" if ends < 2 else "OFF"))
    show("raw", cells)

    kept = []
    for i, c in enumerate(cells):
        dropped = False
        for j, o in enumerate(cells):
            if (j != i and o[2] * o[3] > c[2] * c[3]
                    and c[0] >= o[0] and c[1] >= o[1]
                    and c[0] + c[2] <= o[0] + o[2]
                    and c[1] + c[3] <= o[1] + o[3]):
                dropped = True
                print(f"  -> raw[{i}] lies inside raw[{j}]; dropped")
                break
        if not dropped:
            kept.append(c)
    print(f"containment filter -> {len(kept)}")
    show("kept", kept)


if __name__ == "__main__":
    # Slots, not positions: every flag is named, so they can be given in any
    # order and none of them can be "present but empty". The old parsing read
    # sys.argv[4] whenever a third argument existed, which crashed on
    # `... noclip` and silently ignored the word it was documented to read.
    args = sys.argv[2:]
    unknown = [a for a in args
               if a not in ("noclip", "root", "all", "loose", "noveto", "nofit")]
    if unknown:
        raise SystemExit("unknown argument(s): %s\n"
                         "usage: panelprobe.py <image> [noclip] [root|all] [loose] [noveto] [nofit]"
                         % " ".join(unknown))
    NOCLIP = "noclip" in args
    NOVETO = "noveto" in args
    if "root" in args:
        SHEAR_DEPTH = "root"
    elif "all" in args:
        SHEAR_DEPTH = "all"
    SHEAR_LOOSE = "loose" in args
    NOFIT = "nofit" in args
    detect(sys.argv[1])
