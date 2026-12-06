"""The hover box: what's under the mouse, as text with small pictures.

(Part of the map view, RadarView in glview.py.)"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QTextDocument

from .view_common import HOVER_MAX_W


class MapHoverMixin:
    """Mixed into RadarView."""

    def _set_hover(self, text, pos):
        """Show [text] by the mouse once it has rested on it (straight away when moving from one thing
        to another while a box is showing); None hides it."""
        if not text:
            self._hover_timer.stop()
            self._hover_pending = None
            if self._hover_box is not None:
                self._hover_box = None
                self.update_cursor()
            return
        if self._hover_box is not None:
            self._hover_box = (text, pos)            # follows the mouse (and switches text at once)
            return
        if self._hover_pending is None or self._hover_pending[0] != text:
            self._hover_timer.start()                # something new: wait for the mouse to rest on it
        self._hover_pending = (text, pos)

    def _show_hover_box(self):
        if self._hover_pending is not None:
            self._hover_box, self._hover_pending = self._hover_pending, None
            self.update_cursor()

    def hide_hover(self):
        self._set_hover(None, None)

    def _hover_document(self, text):
        col = self.colors["label_text"].name()
        key = (text, col, self.font_label.key())
        if self._hover_doc is not None and self._hover_doc[0] == key:
            return self._hover_doc[1]
        import html as _html
        lines = text.split("\n")
        if len(lines) > 18:
            lines = lines[:17] + ["…"]
        body = f"<b>{_html.escape(lines[0])}</b>" + "".join("<br>" + _html.escape(l) for l in lines[1:])
        doc = QTextDocument()
        doc.setDocumentMargin(0)
        doc.setDefaultFont(self.font_label)
        doc.setHtml(f"<div style='color:{col}'>{body}</div>")
        doc.setTextWidth(-1)
        if doc.idealWidth() > HOVER_MAX_W:
            doc.setTextWidth(HOVER_MAX_W)
        self._hover_doc = (key, doc)
        return doc

    def _hover_image(self, text):
        """The hover box drawn once into an image with the raster engine. Rich text drawn straight onto the
        OpenGL surface comes out smeared on some Windows drivers; an image draws the same everywhere."""
        dpr = self.devicePixelRatioF()
        key = (text, dpr, self.colors["label_bg"].rgba(), self.colors["panel_border"].rgba())
        cached = getattr(self, "_hover_img", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        doc = self._hover_document(text)
        w = min(doc.idealWidth(), HOVER_MAX_W) + 16
        h = doc.size().height() + 12
        img = QImage(max(1, int(round(w * dpr))) + 1, max(1, int(round(h * dpr))) + 1,
                     QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        bg = QColor(self.colors["label_bg"])
        bg.setAlpha(max(bg.alpha(), 228))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setPen(QPen(self.colors["panel_border"], 1))
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 5, 5)
        p.translate(8, 6)
        doc.drawContents(p)
        p.end()
        self._hover_img = (key, img)
        return img

    def _paint_hover_box(self, painter):
        text, pos = self._hover_box
        img = self._hover_image(text)
        dpr = img.devicePixelRatio() or 1.0
        w, h = img.width() / dpr, img.height() / dpr
        W, H = self.width(), self.height()
        x = pos.x() + 16 if pos.x() + 16 + w <= W - 2 else pos.x() - 12 - w
        y = pos.y() + 20 if pos.y() + 20 + h <= H - 2 else pos.y() - 10 - h
        x, y = max(2.0, min(x, W - w - 2)), max(2.0, min(y, H - h - 2))
        painter.drawImage(QPointF(round(x), round(y)), img)
