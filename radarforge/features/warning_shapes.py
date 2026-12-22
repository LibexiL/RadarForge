from __future__ import annotations


import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen, QPolygonF


def draw_line(painter, shape, rgb, width, kind, halo=True):
    poly = isinstance(shape, QPolygonF)
    draw = painter.drawPolygon if poly else painter.drawLine
    args = (shape,) if poly else shape
    if poly:
        painter.setBrush(Qt.NoBrush)
    if halo:
        painter.setPen(QPen(QColor(0, 0, 0, 220), width + 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        draw(*args)
    painter.setPen(QPen(QColor(*rgb), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    draw(*args)
    inner = {"center": 0.25, "double": 0.46}.get(kind, 0.0) * width
    if inner > 0:
        painter.setPen(QPen(QColor(0, 0, 0), max(1.0, inner), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        draw(*args)


# --------------------------------------------------------------------------- county-based alerts, drawn fast
def carry_geometry(old, new):
    prev = {a.uid: a for a in old or () if a.xy is not None}
    for a in new:
        o = prev.get(a.uid)
        if o is None or o is a or a.xy is not None or len(o.rings) != len(a.rings):
            continue
        if all(r1 is r2 or (r1.shape == r2.shape and np.array_equal(r1, r2)) for r1, r2 in zip(o.rings, a.rings)):
            a.xy, a._proj, a._path, a._hit = o.xy, o._proj, o._path, o._hit


def qpath(polylines, close=False, winding=True):
    import struct

    from PySide6.QtCore import QByteArray, QDataStream
    from PySide6.QtGui import QPainterPath
    parts = [np.asarray(pl, np.float64) for pl in polylines if len(pl) >= 2]
    if close:
        parts = [np.vstack([pl, pl[:1]]) if (pl[0] != pl[-1]).any() else pl for pl in parts]
    path = QPainterPath()
    if not parts:
        return path
    n = sum(len(pl) for pl in parts)
    rec = np.empty(n, dtype=[("c", ">i4"), ("x", ">f8"), ("y", ">f8")])
    xy = np.concatenate(parts)
    rec["x"], rec["y"] = xy[:, 0], xy[:, 1]
    rec["c"] = 1                                          # LineTo ...
    starts = np.cumsum([0] + [len(pl) for pl in parts[:-1]])
    rec["c"][starts] = 0                                  # ... MoveTo at each part's start
    data = struct.pack(">i", n) + rec.tobytes() + struct.pack(">ii", 0, 1 if winding else 0)
    QDataStream(QByteArray(data)) >> path
    return path


def snap(pl, tol):
    if tol <= 0 or len(pl) < 3:
        return pl
    q = np.round(np.asarray(pl, np.float64) / tol)
    keep = np.r_[True, (q[1:] != q[:-1]).any(axis=1)]
    return q[keep] * tol


def outline_runs(rings):
    rings = [np.asarray(r, np.float64) for r in rings if len(r) >= 3]
    if not rings:
        return []
    a = np.concatenate([r for r in rings])
    b = np.concatenate([np.roll(r, -1, axis=0) for r in rings])
    qa = np.round(a * 1000.0).astype(np.int64)
    qb = np.round(b * 1000.0).astype(np.int64)
    swap = (qa[:, 0] > qb[:, 0]) | ((qa[:, 0] == qb[:, 0]) & (qa[:, 1] > qb[:, 1]))
    lo = np.where(swap[:, None], qb, qa)
    hi = np.where(swap[:, None], qa, qb)
    keys = np.c_[lo, hi]
    degenerate = (qa == qb).all(axis=1)
    _u, inv, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    outer = (counts[inv.ravel()] == 1) & ~degenerate
    runs = []
    k = 0
    for r in rings:
        n = len(r)
        o = outer[k:k + n]
        k += n
        if not o.any():
            continue
        if o.all():
            runs.append(np.vstack([r, r[:1]]))
            continue
        start = int(np.argmin(o))
        idx = (np.arange(n) + start) % n
        oo = o[idx]
        i = 0
        while i < n:
            if not oo[i]:
                i += 1
                continue
            j = i
            while j < n and oo[j]:
                j += 1
            pts = r[idx[i:j]]
            end = r[(idx[j - 1] + 1) % n]
            runs.append(np.vstack([pts, end[None, :]]))
            i = j
    return runs


SLIVER_KM = 0.2          # gaps between neighbouring counties in the map data are thinner than this


def merged_outline(rings):
    try:
        path = qpath([snap(r, 0.1) for r in rings], close=True).simplified()
        out = []
        for poly in path.toSubpathPolygons():
            n = poly.size()
            if n < 2:
                continue
            p = np.array([(poly.at(i).x(), poly.at(i).y()) for i in range(n)], np.float64)
            area = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
            perimeter = np.hypot(*np.diff(np.vstack([p, p[:1]]), axis=0).T).sum()
            if 2.0 * area / max(perimeter, 1e-9) >= SLIVER_KM:      # mean width: drops the slivers between counties
                out.append(p)
        return out
    except Exception:
        return outline_runs(rings)


def clip_polygon(poly, box):
    """Sutherland–Hodgman: the part of a closed ring inside an axis-aligned box (for fills)."""
    P = np.asarray(poly, np.float64)
    x0, y0, x1, y1 = box
    for axis, val, ge in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        if len(P) < 3:
            return P[:0]
        c = P[:, axis]
        ins = c >= val if ge else c <= val
        if ins.all():
            continue
        if not ins.any():
            return P[:0]
        b = np.roll(P, -1, axis=0)
        inb = np.roll(ins, -1)
        d = b[:, axis] - c
        t = np.where(d != 0, (val - c) / np.where(d != 0, d, 1.0), 0.0)
        out = np.empty((len(P), 2, 2))
        out[:, 0] = P + (b - P) * t[:, None]          # where the edge crosses the line
        out[:, 1] = b
        P = out[np.stack([ins != inb, inb], 1)]
    return P


def clip_runs(runs, box):
    """The pieces of polylines that cross a box (for outlines)."""
    x0, y0, x1, y1 = box
    out = []
    for r in runs:
        if len(r) < 2:
            continue
        rx, ry = r[:, 0], r[:, 1]
        lo_x, hi_x, lo_y, hi_y = rx.min(), rx.max(), ry.min(), ry.max()
        if hi_x < x0 or lo_x > x1 or hi_y < y0 or lo_y > y1:
            continue
        if lo_x >= x0 and hi_x <= x1 and lo_y >= y0 and hi_y <= y1:
            out.append(r)
            continue
        ax, bx, ay, by = rx[:-1], rx[1:], ry[:-1], ry[1:]
        keep = ~((np.maximum(ax, bx) < x0) | (np.minimum(ax, bx) > x1) |
                 (np.maximum(ay, by) < y0) | (np.minimum(ay, by) > y1))
        idx = np.flatnonzero(keep)
        if not len(idx):
            continue
        for g in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
            out.append(r[g[0]:g[-1] + 2])
    return out


def ring_boxes(rings):
    if not rings:
        return np.zeros((0, 4))
    return np.array([(r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()) for r in rings], np.float64)


def points_in_ring(px, py, poly):
    """Even-odd test of many points against one ring, vectorised."""
    px = np.asarray(px, np.float64)
    py = np.asarray(py, np.float64)
    xs, ys = poly[:, 0], poly[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    inside = np.zeros(px.shape, bool)
    for k in range(0, len(xs), 4096):                 # bounded memory for long rings
        xi, yi, xk, yk = xs[k:k + 4096], ys[k:k + 4096], xj[k:k + 4096], yj[k:k + 4096]
        crosses = (yi[None, :] > py[:, None]) != (yk[None, :] > py[:, None])
        xint = (xk - xi)[None, :] * (py[:, None] - yi[None, :]) / ((yk - yi)[None, :] + 1e-12) + xi[None, :]
        inside ^= (np.count_nonzero(crosses & (px[:, None] < xint), axis=1) % 2).astype(bool)
    return inside


def near_edge(x, y, poly, tol) -> bool:
    xs, ys = poly[:, 0], poly[:, 1]
    if len(xs) < 2 or x < xs.min() - tol or x > xs.max() + tol or y < ys.min() - tol or y > ys.max() + tol:
        return False
    a = poly
    b = np.roll(poly, -1, axis=0)
    ab = b - a
    ap = np.array([x, y]) - a
    den = (ab * ab).sum(1)
    t = np.clip((ap * ab).sum(1) / np.where(den > 0, den, 1.0), 0.0, 1.0)
    d = ap - ab * t[:, None]
    return bool(((d * d).sum(1)).min() <= tol * tol)


def _inside(x, y, poly):
    xs, ys = poly[:, 0], poly[:, 1]
    if x < xs.min() or x > xs.max() or y < ys.min() or y > ys.max():
        return False
    return bool(points_in_ring(np.array([x]), np.array([y]), poly)[0])
