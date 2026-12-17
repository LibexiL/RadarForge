from __future__ import annotations

import time
import weakref
from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, QTimer
from PySide6.QtGui import QImage, QPainter


class GrownTransform:
    def __init__(self, vt, mx, my):
        self._vt, self._mx, self._my = vt, mx, my

    def __getattr__(self, name):
        return getattr(self._vt, name)

    def world_bounds(self, pad=0.0):
        x0, y0, x1, y1 = self._vt.world_bounds(pad)
        dx, dy = self._mx / self._vt.scale, self._my / self._vt.scale
        return x0 - dx, y0 - dy, x1 + dx, y1 + dy


class PictureCache:
    MARGIN = 0.25
    SETTLE_S = 0.18
    SLOTS = 6
    IDLE_S = 20.0
                                  # a full-screen image and a half...
    OFF_S = 120.0
    _all: "weakref.WeakSet" = weakref.WeakSet()
    _swept = 0.0
    _seq = 0
    MAX_STRETCH = 3.0

    def __init__(self, redraw):
        self._redraw = redraw
        self._slots: OrderedDict = OrderedDict()
        self._settle_pending = False
        self.renders = 0
        PictureCache._all.add(self)

    def clear(self):
        self._slots.clear()

    def paint(self, painter, vt, key, draw):
        now = time.monotonic()
        if now - PictureCache._swept > 5.0:
            PictureCache.sweep(now)
        r = vt.rect
        dev = painter.device()
        dpr = dev.devicePixelRatioF() if hasattr(dev, "devicePixelRatioF") else 1.0
        W, H = r.width(), r.height()
        slot = (round(r.x()), round(r.y()), round(W), round(H))
        static = (dpr, key)
        mx, my = W * self.MARGIN, H * self.MARGIN
        e = self._slots.get(slot)
        if e is not None and e["static"] == static:
            self._slots.move_to_end(slot)
            e["used"] = now
            e["seq"] = PictureCache._next_seq()
            if abs(vt.scale - e["seen_scale"]) > 1e-9:
                e["seen_scale"] = vt.scale
                e["scale_changed"] = now
            k = vt.scale / e["scale"]
            left = r.x() + W / 2 + (e["cx"] - vt.cx) * vt.scale - (mx + W / 2) * k
            top = r.y() + H / 2 - (e["cy"] - vt.cy) * vt.scale - (my + H / 2) * k
            target = QRectF(left, top, (W + 2 * mx) * k, (H + 2 * my) * k)
            if target.contains(r):
                if abs(k - 1.0) < 1e-6:
                    painter.drawImage(QPointF(round(left * dpr) / dpr, round(top * dpr) / dpr), e["img"])
                    return
                if now - e["scale_changed"] < self.SETTLE_S and 1 / self.MAX_STRETCH <= k <= self.MAX_STRETCH:
                    painter.save()
                    painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
                    painter.drawImage(target, e["img"])
                    painter.restore()
                    self._settle_later()
                    return
        img = QImage(max(1, int((W + 2 * mx) * dpr)), max(1, int((H + 2 * my) * dpr)),
                     QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.translate(mx - r.x(), my - r.y())
        try:
            draw(p, GrownTransform(vt, mx, my))
        finally:
            p.end()
        self.renders += 1
        self._slots[slot] = {"static": static, "scale": vt.scale, "seen_scale": vt.scale, "cx": vt.cx, "cy": vt.cy,
                             "img": img, "scale_changed": 0.0, "used": now, "seq": PictureCache._next_seq()}
        self._slots.move_to_end(slot)
        while len(self._slots) > self.SLOTS:
            self._slots.popitem(last=False)
        painter.drawImage(QPointF(r.x() - mx, r.y() - my), img)

    @classmethod
    def sweep(cls, now=None):
        now = time.monotonic() if now is None else now
        cls._swept = now
        for pc in list(cls._all):
            if not pc._slots:
                continue
            newest = max(e.get("seq", 0) for e in pc._slots.values())
            for k, e in list(pc._slots.items()):
                idle = now - e.get("used", now)
                if idle > cls.OFF_S or (idle > cls.IDLE_S and e.get("seq", 0) < newest):
                    pc._slots.pop(k, None)

    @classmethod
    def _next_seq(cls):
        cls._seq += 1
        return cls._seq

    def _settle_later(self):
        if self._settle_pending:
            return
        self._settle_pending = True

        def settle():
            self._settle_pending = False
            self._redraw()
        QTimer.singleShot(int(self.SETTLE_S * 1000) + 20, settle)
