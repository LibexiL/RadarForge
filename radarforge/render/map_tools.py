"""The map's mouse tools: 3-D boxes, cross-section and measure lines, the storm track cone and the pen.

(Part of the map view, RadarView in glview.py.)"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

from ..features import feeds, stormcone
from ..products.geometry import aeqd_forward, aeqd_inverse


class MapToolsMixin:
    """Mixed into RadarView."""

    def set_box(self, box):
        self.box3d = box
        self.update()

    def _tool_cursor(self):
        return Qt.CrossCursor if self.tool in ("box3d", "xsection", "measure", "track", "pen") else Qt.ArrowCursor

    def set_tool(self, tool):
        self.tool = tool
        self.setCursor(self._tool_cursor())

    def _draw_box(self, painter, vt, box, live):
        x0, y0, x1, y1 = box
        a = QPointF(*vt.to_screen(min(x0, x1), max(y0, y1)))
        b = QPointF(*vt.to_screen(max(x0, x1), min(y0, y1)))
        r = QRectF(a, b)
        painter.setBrush(QColor(80, 200, 255, 35 if live else 20))
        painter.setPen(QPen(QColor(0, 0, 0, 200), 3.5))
        painter.drawRect(r)
        painter.setPen(QPen(QColor(90, 210, 255), 1.8, Qt.DashLine if live else Qt.SolidLine))
        painter.drawRect(r)
        unit = {"nm": 1.852, "km": 1.0, "mi": 1.609344}[self.distance_units]
        txt = f"3-D  {abs(x1 - x0) / unit:.0f} × {abs(y1 - y0) / unit:.0f} {self.distance_units}"
        self._halo_text(painter, r.left() + 4, r.top() - 5, txt, QColor(120, 220, 255), self.font_label)

    def _paint_boxes(self, painter, vt):
        if self.box3d is not None:
            self._draw_box(painter, vt, self.box3d, False)

    def _draw_line(self, painter, vt, label, x0, y0, x1, y1, color):
        a = QPointF(*vt.to_screen(x0, y0))
        b = QPointF(*vt.to_screen(x1, y1))
        painter.setPen(QPen(QColor(0, 0, 0, 200), 4))
        painter.drawLine(a, b)
        painter.setPen(QPen(color, 2))
        painter.drawLine(a, b)
        painter.setBrush(color)
        painter.drawEllipse(a, 3, 3)
        painter.drawEllipse(b, 3, 3)
        dist = math.hypot(x1 - x0, y1 - y0)
        unit = {"nm": 1.852, "km": 1.0, "mi": 1.609344}[self.distance_units]
        brg = (math.degrees(math.atan2(x1 - x0, y1 - y0)) + 360) % 360
        txt = f"{dist / unit:.1f} {self.distance_units} @ {brg:03.0f}°"
        if label == "xsection":
            txt = "A → B  " + txt
        self._halo_text(painter, (a.x() + b.x()) / 2 + 6, (a.y() + b.y()) / 2 - 6, txt, color, self.font_label)

    def _paint_lines(self, painter, vt):
        for line in self.persistent_lines:
            self._draw_line(painter, vt, *line)

    # ------------------------------------------------------------------ storm track
    def _track_update(self):
        t = self.track
        if t is not None:
            maps = self.maps
            cone = self._track_cone()
            t["etas"] = cone.towns(getattr(maps, "city_xy", None), getattr(maps, "city_pop", None),
                                   getattr(maps, "city_name", None), min_pop=2000) if cone is not None else []
        self.trackChanged.emit()
        self.update_cursor()

    def set_track(self, a, b=None):
        """Places the storm at a (km); b defaults to where the storm motion takes it."""
        if b is None:
            b = self.track_default_fn(a[0], a[1], self.track_minutes) if self.track_default_fn else (a[0] + 30, a[1] + 15)
        start = self.track_time_fn() if self.track_time_fn else None
        self.track = {"a": tuple(a), "b": tuple(b), "start": start or datetime.now(timezone.utc), "etas": []}
        self._track_update()

    def set_track_minutes(self, m):
        t = self.track
        if t is not None and self.track_minutes > 0:
            f = m / self.track_minutes
            ax, ay = t["a"]
            t["b"] = (ax + (t["b"][0] - ax) * f, ay + (t["b"][1] - ay) * f)
        self.track_minutes = m
        self._track_update()

    def clear_track(self):
        if self.track is not None:
            self.track = None
            self._track_update()

    def track_motion(self):
        """(km/h, heading degrees) of the track, or None."""
        t = self.track
        if t is None:
            return None
        dx, dy = t["b"][0] - t["a"][0], t["b"][1] - t["a"][1]
        d = math.hypot(dx, dy)
        if d < 0.05:
            return None
        return d / (self.track_minutes / 60.0), (math.degrees(math.atan2(dx, dy)) + 360) % 360

    def _track_handle(self, pos):
        t = self.track
        i = self.panel_at(pos)
        if t is None or i < 0:
            return None
        vt = self.transform(self.panels[i])
        for name in ("b", "a"):
            sx, sy = vt.to_screen(*t[name])
            if math.hypot(sx - pos.x(), sy - pos.y()) < 11:
                return name
        return None

    def _track_cone(self):
        """The hand-placed track as a cone (from the storm at A, moving to B in track_minutes)."""
        t = self.track
        if t is None or self.track_minutes <= 0:
            return None
        ax, ay = t["a"]
        u = (t["b"][0] - ax) / self.track_minutes
        v = (t["b"][1] - ay) / self.track_minutes
        if math.hypot(u, v) < 1e-4:
            return None
        step = feeds.tick_minutes(self.track_minutes)
        mk = list(range(step, self.track_minutes, step)) + [self.track_minutes]
        return stormcone.Cone(ax, ay, u, v, self.track_minutes, mk)

    def _paint_track(self, painter, vt):
        t = self.track
        if t is None:
            return
        yellow = QColor(255, 210, 60)
        ax, ay = vt.to_screen(*t["a"])
        bx, by = vt.to_screen(*t["b"])
        start = t["start"]
        font = self.font_label
        cone = self._track_cone()
        if cone is not None:
            stormcone.paint(painter, vt.to_screen, cone, start, feeds.local_hm, self._halo_text, font,
                            edge=yellow)
        for name, mins, x, y in t["etas"]:
            sx, sy = vt.to_screen(x, y)
            painter.setPen(QPen(yellow, 1.8))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(sx, sy), 5.5, 5.5)
            self._halo_text(painter, sx - 14, sy + 17, feeds.local_hm(start + timedelta(minutes=mins)).split(" ")[0],
                            yellow, font)
        painter.setPen(QPen(QColor(0, 0, 0), 1.5))
        painter.setBrush(QColor(255, 255, 255))
        painter.drawEllipse(QPointF(ax, ay), 6, 6)
        painter.setBrush(yellow)
        painter.drawEllipse(QPointF(bx, by), 5, 5)

    # ---------------------------------------------------------------- the pen
    def _pen_commit(self):
        pts, self._pen_live = self._pen_live, None
        if not pts:
            return
        if len(pts) == 1:                                   # a click: a dot
            pts = pts + [(pts[0][0] + 0.01, pts[0][1])]
        xs = np.array([p[0] for p in pts])
        ys = np.array([p[1] for p in pts])
        lat, lon = aeqd_inverse(xs, ys, self.lat0, self.lon0)
        self.pen_strokes.append({"c": self.pen_color, "w": float(self.pen_width),
                                 "p": [[round(float(a), 5), round(float(b), 5)] for a, b in zip(lat, lon)]})
        self.penChanged.emit()
        self.update()

    def pen_undo(self) -> bool:
        if not self.pen_strokes:
            return False
        self.pen_strokes.pop()
        self.penChanged.emit()
        self.update()
        return True

    def pen_clear(self):
        if self.pen_strokes:
            self.pen_strokes = []
            self.penChanged.emit()
            self.update()

    def _pen_points(self, st):
        key = (id(st), self.lat0, self.lon0)
        km = self._pen_km.get(key)
        if km is None:
            if len(self._pen_km) > 4000:
                self._pen_km.clear()
            p = np.asarray(st["p"], np.float64)
            x, y = aeqd_forward(p[:, 0], p[:, 1], self.lat0, self.lon0)
            km = self._pen_km[key] = list(zip(x.tolist(), y.tolist()))
        return km

    def _pen_path(self, vt, pts):
        path = QPainterPath()
        sp = [vt.to_screen(x, y) for x, y in pts]
        path.moveTo(*sp[0])
        for k in range(1, len(sp)):
            x, y = sp[k]
            if k + 1 < len(sp):                          # smoothed through the midpoints
                nx, ny = sp[k + 1]
                path.quadTo(QPointF(x, y), QPointF((x + nx) / 2, (y + ny) / 2))
            else:
                path.lineTo(x, y)
        return path

    def _paint_pen(self, painter, vt):
        if not self.pen_strokes and not self._pen_live:
            return
        painter.setBrush(Qt.NoBrush)
        items = [(self._pen_points(st), QColor(st.get("c", "#ffd400")), float(st.get("w", 3.5)))
                 for st in self.pen_strokes if len(st.get("p") or ()) >= 2]
        if self._pen_live:
            live = self._pen_live if len(self._pen_live) > 1 else self._pen_live * 2
            items.append((live, QColor(self.pen_color), float(self.pen_width)))
        for pts, col, w in items:
            path = self._pen_path(vt, pts)
            painter.setPen(QPen(QColor(0, 0, 0, 150), w + 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.drawPath(path)
            painter.setPen(QPen(col, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.drawPath(path)

    def _paint_live_tools(self, painter, vt):
        self._paint_pen(painter, vt)
        self._paint_track(painter, vt)
        if self._line is not None:
            tool, x0, y0, x1, y1 = self._line
            self._draw_line(painter, vt, tool, x0, y0, x1, y1, QColor(255, 255, 255))
        if self._boxdrag is not None:
            self._draw_box(painter, vt, self._boxdrag, True)
