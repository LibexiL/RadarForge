"""Each panel's chrome: its title badge and colour bar.

(Part of the map view, RadarView in glview.py.)"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter

from .view_common import LEGEND_H


class MapChromeMixin:
    """Mixed into RadarView."""

    def _header_width(self, p):
        fm = QFontMetricsF(self.font_header)
        return min(fm.horizontalAdvance(p.header or p.product) + 14, p.rect.width() - 8)

    def _badge(self, text, font, w, h, radius, align, pad=7):
        """A rounded label (map panel title, readout, message) drawn once into an image and reused. (Text drawn
        straight onto the OpenGL surface can come out with jumbled letters on some drivers when the desktop is
        scaled; an image always looks right.)"""
        dpr = self.devicePixelRatioF()
        key = ("badge", text, font.key(), int(w), int(h), radius, int(align), dpr,
               self.colors["label_bg"].rgba(), self.colors["label_text"].rgba())
        cache = self._legend_cache
        img = cache.get(key)
        if img is not None:
            return img
        if len(cache) > 400:
            for k in [k for k in cache if isinstance(k, tuple) and k and k[0] == "badge"]:
                del cache[k]
        W, H = max(1, int(round(w))), max(1, int(round(h)))
        img = QImage(max(1, int(W * dpr)), max(1, int(H * dpr)), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing, True)
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        qp.setPen(Qt.NoPen)
        qp.setBrush(self.colors["label_bg"])
        qp.drawRoundedRect(QRectF(0, 0, W, H), radius, radius)
        qp.setPen(self.colors["label_text"])
        qp.setFont(font)
        fm = QFontMetricsF(font)
        if align & Qt.AlignLeft:
            r = QRectF(pad, 0, W - pad - 4, H)
        else:
            r = QRectF(0, 0, W, H)
        qp.drawText(r, align | Qt.AlignVCenter, fm.elidedText(text, Qt.ElideRight, r.width()))
        qp.end()
        cache[key] = img
        return img

    def _paint_header(self, painter, p):
        fm = QFontMetricsF(self.font_header)
        text = p.header or p.product
        img = self._badge(text, self.font_header, self._header_width(p), fm.height() + 7, 6, Qt.AlignLeft)
        painter.drawImage(QPointF(round(p.rect.left() + 6), round(p.rect.top() + 6)), img)
        if p.message:
            fm2 = QFontMetricsF(self.font_label)
            mw = fm2.horizontalAdvance(p.message) + 20
            img = self._badge(p.message, self.font_label, mw, 28, 5, Qt.AlignCenter)
            painter.drawImage(QPointF(round(p.rect.center().x() - mw / 2), round(p.rect.center().y() - 14)), img)

    def _legend_image(self, ct, width):
        """The whole colour bar (background, gradient, ticks, units) as one cached image."""
        dpr = self.devicePixelRatioF()
        key = (id(ct), int(width), dpr)
        hit = self._legend_cache.get(key)
        if hit is not None and hit[0] is ct:
            return hit[1]
        W, H = int(width), LEGEND_H
        img = QImage(max(1, int(W * dpr)), max(1, int(H * dpr)), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing, True)
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        qp.setPen(Qt.NoPen)
        qp.setBrush(self.colors["label_bg"])
        qp.drawRoundedRect(QRectF(0, 0, W, H), 4, 4)
        text = self.colors["label_text"]
        qp.setFont(self.font_small)
        fm = QFontMetricsF(self.font_small)
        units = (ct.units or "").strip()
        uw = fm.horizontalAdvance(units) + 8 if units else 0
        bx0, bx1, by, bh = 10.0, W - 10.0 - uw, 5.0, 11.0
        bw = bx1 - bx0
        if units:
            qp.setPen(text)
            qp.drawText(QRectF(bx1 + 4, by - 2, uw, bh + 4), Qt.AlignLeft | Qt.AlignVCenter, units)
        stops = ct.legend_stops(10)
        if ct.labels:
            n = max(1, len(stops))
            cw = bw / n
            for i, (_v, rgba, label) in enumerate(stops):
                qp.setPen(Qt.NoPen)
                qp.setBrush(QColor(*rgba))
                qp.drawRect(QRectF(bx0 + i * cw, by, cw - 1, bh))
                qp.setPen(text)
                qp.drawText(QRectF(bx0 + i * cw, by + bh + 1, cw, 13), Qt.AlignCenter,
                            fm.elidedText((label or "").split(" ")[0], Qt.ElideRight, cw))
        elif bw > 20:
            lo, hi = ct.vmin, ct.vmax
            n = max(20, int(bw))
            vals = lo + (np.arange(n) + 0.5) / n * (hi - lo)
            cols = np.ascontiguousarray(ct.color_at(vals)[None, :, :])
            strip = QImage(cols.data, n, 1, 4 * n, QImage.Format_RGBA8888).copy()
            qp.drawImage(QRectF(bx0, by, bw, bh), strip)
            qp.setPen(text)
            dec = ct.decimals if ct.decimals is not None else (0 if (hi - lo) > 20 else 1 if (hi - lo) > 2 else 2)
            last_x = -1e9
            for v, _rgba, _l in stops:
                if v < lo or v > hi:
                    continue
                tx = bx0 + (v - lo) / (hi - lo) * bw
                if tx - last_x < 28:
                    continue
                last_x = tx
                qp.drawLine(QPointF(tx, by + bh), QPointF(tx, by + bh + 3))
                qp.drawText(QRectF(tx - 20, by + bh + 2, 40, 12), Qt.AlignCenter, f"{v:.{dec}f}")
        qp.end()
        if len(self._legend_cache) > 64:
            self._legend_cache.clear()
        self._legend_cache[key] = (ct, img)
        return img

    def _paint_legend(self, painter, p):
        r = p.rect
        width = r.width() - 12
        if width < 100:
            return
        img = self._legend_image(p.palette, width)
        painter.drawImage(QPointF(round(r.left() + 6), round(r.bottom() - LEGEND_H - 5)), img)
