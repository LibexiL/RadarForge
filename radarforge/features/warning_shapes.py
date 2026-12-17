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
            a.xy, a._proj, a._path = o.xy, o._proj, o._path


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


def merged_outline(rings):
    try:
        path = qpath([snap(r, 0.1) for r in rings], close=True).simplified()
        out = []
        for poly in path.toSubpathPolygons():
            n = poly.size()
            if n >= 2:
                out.append(np.array([(poly.at(i).x(), poly.at(i).y()) for i in range(n)], np.float64))
        return out
    except Exception:
        return outline_runs(rings)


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
    j = len(xs) - 1
    c = False
    for i in range(len(xs)):
        if ((ys[i] > y) != (ys[j] > y)) and (x < (xs[j] - xs[i]) * (y - ys[i]) / (ys[j] - ys[i] + 1e-12) + xs[i]):
            c = not c
        j = i
    return c
