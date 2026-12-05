"""Storm track cones: where a storm is headed over the next hour, as a widening fan with a line and a clock
time every quarter hour, the towns inside it with their arrival times, and how to draw it.

Used for the automatic tracks (the NWS storm-cell tracking product, NST: each cell's forecast positions) and
for the storm track the user places by hand. Positions are km east / north of the radar; times are minutes
from the scan."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

HALF_ANGLE = 20.0        # degrees each side of the motion: how far a storm's path can wander in an hour
START_KM = 3.0           # half-width of the cone at the storm itself
STRONG_DBZ = 50.0        # storms at least this strong get a cone; weaker cells just a thin track
MIN_KMH = 8.0            # slower than this, a storm has no meaningful direction: no cone
MARK_MIN = 15            # a cross line every quarter hour
FIRST_MARK_MIN = 6       # the first one at least this far ahead (one at +2 min would sit on the storm)
SPAN_MIN = 66            # the cone ends at the last quarter hour within this


def motion(fcst) -> tuple | None:
    """(u, v) km per minute from NST forecast positions 15 minutes apart (the first is the storm now)."""
    if not fcst or len(fcst) < 2:
        return None
    (x0, y0), (x1, y1) = fcst[0], fcst[-1]
    mins = MARK_MIN * (len(fcst) - 1)
    return (x1 - x0) / mins, (y1 - y0) / mins


def speed_kmh(u, v) -> float:
    return math.hypot(u, v) * 60.0


def heading(u, v) -> float:
    """Direction of travel, degrees clockwise from north."""
    return (math.degrees(math.atan2(u, v)) + 360.0) % 360.0


def compass(deg: float) -> str:
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((deg % 360) / 45.0 + 0.5) % 8]


def speed_text(kmh: float, units: str = "mi") -> str:
    """'25 mph' / '22 kt' / '40 km/h', following the distance units."""
    if units == "nm":
        return f"{kmh / 1.852:.0f} kt"
    if units == "km":
        return f"{kmh:.0f} km/h"
    return f"{kmh / 1.609344:.0f} mph"


def marks(start: datetime) -> list:
    """Minutes from [start] to each quarter hour on the clock the cone marks (about the next hour)."""
    first = start + timedelta(minutes=FIRST_MARK_MIN)
    q = first.replace(second=0, microsecond=0)
    q += timedelta(minutes=(-q.minute) % MARK_MIN)
    if q < first:
        q += timedelta(minutes=MARK_MIN)
    out = []
    while (q - start).total_seconds() <= SPAN_MIN * 60:
        out.append((q - start).total_seconds() / 60.0)
        q += timedelta(minutes=MARK_MIN)
    return out


def half_width(s_km: float) -> float:
    return START_KM + s_km * math.tan(math.radians(HALF_ANGLE))


class Cone:
    """The fan for a storm at (x0, y0) moving (u, v) km/min, out to [minutes]."""

    def __init__(self, x0, y0, u, v, minutes: float, mark_minutes=()):
        self.x0, self.y0, self.u, self.v = float(x0), float(y0), float(u), float(v)
        self.minutes = float(minutes)
        sp = math.hypot(u, v)
        self.kmpm = sp
        self.dx, self.dy = (u / sp, v / sp) if sp > 0 else (0.0, 1.0)
        self.length = sp * self.minutes
        self.mark_minutes = [m for m in mark_minutes if 0 < m <= self.minutes + 1e-6]

    def at(self, s, t):
        """The point s km along the track and t km to its left."""
        return (self.x0 + self.dx * s - self.dy * t, self.y0 + self.dy * s + self.dx * t)

    def outline(self, arc_steps: int = 18) -> list:
        """Closed outline: down the left edge, round the far arc (centred on the storm), back up the right."""
        L = self.length
        w = half_width(L)
        R = math.hypot(L, w)
        a = math.atan2(w, L)
        pts = [self.at(0, START_KM)]
        for k in range(arc_steps + 1):
            ang = a - 2 * a * k / arc_steps            # left corner -> right corner
            pts.append(self.at(R * math.cos(ang), R * math.sin(ang)))
        pts.append(self.at(0, -START_KM))
        return pts

    def chords(self) -> list:
        """(minutes, left end, right end, centre) of the cross line at each mark (the last is the far arc)."""
        out = []
        for m in self.mark_minutes:
            s = self.kmpm * m
            if s >= self.length - 1e-6:                  # the far end: on the arc, centred
                w = half_width(self.length)
                R = math.hypot(self.length, w)
                out.append((m, None, None, self.at(R, 0)))
                continue
            w = half_width(s)
            out.append((m, self.at(s, w), self.at(s, -w), self.at(s, 0)))
        return out

    def end(self):
        return self.at(math.hypot(self.length, half_width(self.length)), 0)

    def contains(self, x, y) -> bool:
        qx, qy = x - self.x0, y - self.y0
        s = qx * self.dx + qy * self.dy
        t = -qx * self.dy + qy * self.dx
        return 0 <= s and math.hypot(s, t) <= math.hypot(self.length, half_width(self.length)) and \
            abs(t) <= half_width(s)

    def near_centre(self, x, y, tol_km) -> bool:
        """Whether (x, y) is within tol_km of the centre line (what a click on a cone has to hit, so the warning
        it usually sits in can still be clicked everywhere else)."""
        qx, qy = x - self.x0, y - self.y0
        L = math.hypot(self.length, half_width(self.length))
        s = min(max(qx * self.dx + qy * self.dy, 0.0), L)
        return math.hypot(qx - self.dx * s, qy - self.dy * s) <= tol_km

    def towns(self, city_xy, city_pop, city_name, min_pop: int = 1000, limit: int = 12) -> list:
        """Towns inside the cone: [(name, minutes, x, y)] soonest first, each name once."""
        if city_xy is None or len(city_xy) == 0 or self.kmpm <= 0:
            return []
        import numpy as np
        px = city_xy[:, 0] - self.x0
        py = city_xy[:, 1] - self.y0
        s = px * self.dx + py * self.dy
        t = -px * self.dy + py * self.dx
        ok = (s >= 0) & (np.hypot(s, t) <= math.hypot(self.length, half_width(self.length))) & \
             (np.abs(t) <= START_KM + s * math.tan(math.radians(HALF_ANGLE)))
        if city_pop is not None:
            ok &= np.asarray(city_pop) >= min_pop
        rows = sorted((float(s[i]) / self.kmpm, int(i)) for i in np.nonzero(ok)[0])
        out, seen = [], set()
        for m, i in rows:
            name = str(city_name[i])
            if name in seen:
                continue
            seen.add(name)
            out.append((name, m, float(city_xy[i, 0]), float(city_xy[i, 1])))
            if len(out) >= limit:
                break
        return out


def cone_for(x0, y0, uv, start: datetime) -> Cone | None:
    """The cone for a storm now at (x0, y0) moving uv (km/min), with quarter-hour marks from [start]."""
    if uv is None or speed_kmh(*uv) < MIN_KMH:
        return None
    mk = marks(start)
    if not mk:
        return None
    return Cone(x0, y0, uv[0], uv[1], mk[-1], mk)


# --------------------------------------------------------------------------- drawing (Qt)
def paint(painter, to_screen, cone: Cone, start: datetime, label_fn, halo_text, font, edge=None, fill=None,
          labels: bool = True):
    """Draws [cone]: its outline, the centre line, a cross line and a clock time every quarter hour.
    to_screen(x, y) -> (sx, sy); label_fn(datetime) -> '2:30 PM'; halo_text(painter, x, y, text, colour, font)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QFontMetricsF, QPen, QPolygonF

    edge = edge or QColor(255, 255, 255)
    halo = QColor(0, 0, 0, 170)

    def P(xy):
        return QPointF(*to_screen(*xy))
    poly = QPolygonF([P(p) for p in cone.outline()])
    if fill is not None:                       # (an outline by default: the radar shows through)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(poly)
    painter.setBrush(Qt.NoBrush)

    def line(a, b, w):
        painter.setPen(QPen(halo, w + 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawLine(a, b)
        painter.setPen(QPen(edge, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawLine(a, b)
    painter.setPen(QPen(halo, 3.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawPolygon(poly)
    painter.setPen(QPen(edge, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawPolygon(poly)
    a, b = P((cone.x0, cone.y0)), P(cone.end())
    line(a, b, 1.8)
    span = math.hypot(b.x() - a.x(), b.y() - a.y())
    chords = cone.chords()
    # times where there's room: every mark, every other one (always the last), or just the last
    gap = span / max(1, len(chords))
    every = 1 if gap >= 46 else 2 if gap >= 24 else len(chords)
    fm = QFontMetricsF(font)
    for k, (m, left, right, centre) in enumerate(chords):
        if left is not None:
            line(P(left), P(right), 1.4)
        if labels and span > 40 and (len(chords) - 1 - k) % every == 0:
            c = P(centre)
            txt = label_fn(start + timedelta(minutes=m))
            halo_text(painter, c.x() - fm.horizontalAdvance(txt) / 2, c.y() - 5, txt, edge, font)
