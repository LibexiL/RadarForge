"""NWS warnings/watches (live: api.weather.gov, archive: IEM) and local storm reports."""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import requests
from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPen, QPolygonF

from ..data.aws import friendly_error
from ..products.geometry import aeqd_forward
from ..render.fonts import ui_font
from . import feeds
from .warning_shapes import (_Grown, _inside, carry_geometry, draw_line, merged_outline, near_edge,
                             outline_runs, qpath, snap)
from .warning_styles import (AREA_EVENTS, BASE_CODE, CLASSIC_PRESET, default_line, EVENT_GROUP, FILTERS,
                             hex_rgb, LINE_KINDS, line_style, NWS_COLORS, nws_line, NWS_PRESET,
                             STORM_WATCHES, STYLES, VARIANT, variant_of, VARIANTS, warning_color)
from .warnings_feed import (Alert, alert_title, event_key, fetch_alert_history, fetch_archive_alerts,
                            fetch_iem_active, fetch_live_alerts, fetch_lsr, fetch_sn_reports,
                            fetch_warning_text, FilterRejected, iem_active, live_facts, merge_alerts,
                            parse_iem_sbw, parse_live_alerts, storm_motion, time_left, URGENT_EVENTS,
                            URGENT_SET, warning_text)

# What other parts of the app use from here. The warnings code is split over warning_styles.py (kinds, colours,
# line styles), warnings_feed.py (fetching and parsing) and warning_shapes.py (outlines); this module is the
# map overlay and the one place the rest of the app imports from.
__all__ = [
    "Alert", "alert_title", "AREA_EVENTS", "BASE_CODE", "carry_geometry", "CLASSIC_PRESET", "default_line",
    "draw_line", "EVENT_GROUP", "event_key", "fetch_alert_history", "fetch_archive_alerts", "fetch_iem_active",
    "fetch_live_alerts", "fetch_lsr", "fetch_sn_reports", "fetch_warning_text", "FilterRejected", "FILTERS",
    "hex_rgb", "iem_active", "LINE_KINDS", "line_style", "live_facts", "merge_alerts", "merged_outline",
    "near_edge", "NWS_COLORS", "nws_line", "NWS_PRESET", "outline_runs", "parse_iem_sbw", "parse_live_alerts",
    "qpath", "report_on", "snap", "storm_motion", "STORM_WATCHES", "STYLES", "time_left", "URGENT_EVENTS",
    "URGENT_SET", "VARIANT", "variant_of", "VARIANTS", "warning_color", "warning_text", "WarningsOverlay"
]


def report_on(settings, r) -> bool:
    """Whether a storm report's type is switched on (Map -> Storm report options)."""
    group = feeds.REPORT_KINDS.get(r.get("kind", "other"), feeds.REPORT_KINDS["other"])[3]
    return bool((settings["report_types"] or {}).get(group, group != "other"))


class WarningsOverlay(QObject):
    changed = Signal()
    status = Signal(str)
    _flashStart = Signal()            # (from the fetch thread: starts the flash animation on the UI thread)

    def __init__(self, settings, county_polys_fn, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.county_polys_fn = county_polys_fn
        self.alerts: list = []            # live: what's in force right now (NWS)
        self.history: list = []           # every warning polygon over the loop's span, each with its time (IEM)
        self.reports: list = []
        self.mode = "live"
        self.archive_time = None
        self._last_fetch = 0.0
        self._busy = False
        self._report_key = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(self.FULL_S * 1000)
        # the urgent warnings are checked much more often, from two sources, whichever has a warning first
        self._full: list = []
        self._fast = None                 # urgent warnings from the quick check (None: none yet)
        self._iem: list = []
        self._full_at = self._fast_at = 0.0
        self._fast_ok = True              # api.weather.gov takes the event filter
        self._fast_busy = self._iem_busy = False
        self._seeded = False
        self._sess = {k: requests.Session() for k in ("full", "fast", "iem")}      # (connections kept open)
        self._fast_timer = QTimer(self)
        self._fast_timer.timeout.connect(self._fast_poll)
        self._fast_timer.start(self.FAST_S * 1000)
        self._iem_timer = QTimer(self)
        self._iem_timer.timeout.connect(self._iem_poll)
        self._iem_timer.start(self.IEM_S * 1000)
        self._merge_lock = threading.Lock()
        self.frame_time = None            # the scan on screen
        self.latest_time = None           # the newest scan of the loop
        self.center = (35.0, -97.0)
        self._span = None                 # (start, end) the loop covers
        self._hist_span = None            # (start, end) self.history covers
        self._hist_at = 0.0               # when it was fetched
        self._hist_busy = False
        self._hist_gen = 0
        self._ver = 0                     # bumps whenever alerts or history change (for the cache below)
        self._shown = (None, None)        # ((frame_time, ver, latest, mode), alerts) last worked out
        # new warnings flash for a few seconds when they first appear (and when one is upgraded, e.g. a tornado
        # warning becoming "observed")
        self._known: dict = {}            # event key -> priority seen (live)
        self._flash: dict = {}            # event key -> (start, end) epoch seconds
        self._flash_timer = QTimer(self)
        self._flash_timer.setInterval(60)
        self._flash_timer.timeout.connect(self._flash_tick)
        self._flashStart.connect(self._flash_timer.start)

    FULL_S = 60                       # every warning, watch and advisory
    FAST_S = 10                       # the urgent ones (tornado, severe, flash flood…) from api.weather.gov
    IEM_S = 15                        # ... and from Iowa State's live feed

    def set_live(self):
        if self.mode != "live":
            self._known.clear()               # (what's in force now isn't "new" just because we came back)
            self._last_fetch = 0.0
            self._seeded = False
            self._fast, self._iem = None, []
        self.mode = "live"
        self.refresh(force=True)
        self._fast_poll()
        self._iem_poll()

    def _want_live_warnings(self):
        ov = self.settings["overlays"]
        return self.mode == "live" and (ov.get("warnings", True) or ov.get("watches", True))

    def _combine(self):
        """Merge the live sources into self.alerts (any thread)."""
        with self._merge_lock:
            alerts = merge_alerts(self._full, self._fast, self._iem if self.settings["warnings_iem"] else [],
                                  fast_newer=self._fast_at >= self._full_at)
            first = not self._seeded
            self._note_new(alerts, first)
            self._seeded = True
            carry_geometry(self.alerts, alerts)
            self.alerts = alerts
            self._ver += 1

    def _fast_poll(self):
        if self._fast_busy or not self._fast_ok or not self._want_live_warnings() or not self._full_at:
            return
        self._fast_busy = True

        def work():
            try:
                t = time.time()
                fast = fetch_live_alerts(self.county_polys_fn(), URGENT_EVENTS, self._sess["fast"])
                if self.mode == "live":
                    self._fast, self._fast_at = fast, t
                    self._combine()
                    self.changed.emit()
            except FilterRejected:
                self._fast_ok = False                    # (the full list once a minute still has them)
            except Exception:
                pass                                     # (the next check is seconds away)
            finally:
                self._fast_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _iem_poll(self):
        if self._iem_busy or not self.settings["warnings_iem"] or not self._want_live_warnings() \
                or not self._full_at:
            return
        self._iem_busy = True

        def work():
            try:
                iem = fetch_iem_active(self._sess["iem"])
                if self.mode == "live":
                    self._iem = iem
                    self._combine()
                    self.changed.emit()
            except Exception:
                pass
            finally:
                self._iem_busy = False
        threading.Thread(target=work, daemon=True).start()

    def set_archive_time(self, t: datetime):
        """Archive / files: the scan on screen (storm reports follow it; the warnings come from the history)."""
        self.mode = "archive"
        if self.archive_time is None or abs((t - self.archive_time).total_seconds()) >= 120:
            self.archive_time = t
            self.refresh(force=True)
        if self._span is None or not (self._span[0] - timedelta(hours=6) <= t <= self._span[1] + timedelta(hours=6)):
            self.set_span(t, t, t)            # (a time far from the loop's: at least this scan's warnings)

    # ---------------------------------------------------------------- warnings at the scan's time
    HISTORY_REFRESH_S = 150           # live: the recent end of the history is fetched again this often

    def set_span(self, start, end, latest):
        """The loop covers start … end (its newest scan: latest). The warnings of that whole span are fetched
        once (and their recent end again every few minutes in live mode)."""
        if start is None or end is None:
            return
        self._span = (start, end)
        if latest != self.latest_time:
            self.latest_time = latest
            self._ver += 1
        self._ensure_history()

    def _ensure_history(self, force=False):
        if self._span is None or self._hist_busy:
            return
        ov = self.settings["overlays"]
        if not (ov.get("warnings", True) or ov.get("watches", True)):
            return
        start, end = self._span
        start = start - timedelta(minutes=2)
        if self.mode == "live":
            end = datetime.now(timezone.utc)
        hs = self._hist_span
        covered = hs is not None and hs[0] <= start and (hs[1] >= end - timedelta(seconds=30) if self.mode != "live"
                                                         else time.time() - self._hist_at < self.HISTORY_REFRESH_S)
        if covered and not force:
            return
        if end - start > timedelta(hours=24):
            start = end - timedelta(hours=24)     # (a loop is never that long; don't ask for days of warnings)
        self._hist_busy = True
        gen = self._hist_gen

        def work():
            try:
                hist = fetch_alert_history(start, end + timedelta(minutes=1))
                if gen == self._hist_gen:
                    hist.sort(key=lambda a: a.style[3])
                    self.history = hist
                    self._hist_span = (start, end)
                    self._hist_at = time.time()
                    self._ver += 1
            except Exception as exc:
                self.status.emit(f"Earlier warnings unavailable – {friendly_error(exc)} (the newest are shown)")
                self._hist_at = time.time() - self.HISTORY_REFRESH_S + 60      # try again in a minute
            finally:
                self._hist_busy = False
                self.changed.emit()
        threading.Thread(target=work, daemon=True).start()

    def forget_history(self):
        """Another radar's or another time's loop: the history starts again."""
        self._hist_gen += 1
        self.history = []
        self._hist_span = None
        self._span = None
        self._ver += 1

    def shown_alerts(self) -> list:
        """The warnings and watches in force at the scan on screen. The newest live scan shows what's in force
        now; an earlier scan (or any archive scan) the polygons of its own time."""
        t = self.frame_time
        key = (t, self._ver, self.latest_time, self.mode, id(self.alerts), id(self.history))
        if self._shown[0] == key:
            return self._shown[1]
        live = self.mode == "live"
        if live and (t is None or self.latest_time is None or t >= self.latest_time - timedelta(seconds=1)):
            out = list(self.alerts)
        elif t is None:
            out = []
        else:
            out, seen = [], set()
            for a in list(self.history):
                b, e = a.valid
                if b is not None and e is not None and b <= t < e:
                    out.append(a)
                    seen.add(event_key(a.key))
            if live:
                # in force now and already then, but not in the archive yet (it is a few minutes behind)
                for a in list(self.alerts):
                    b, e = a.valid
                    if event_key(a.key) in seen or (b is not None and b > t) or (e is not None and e < t):
                        continue
                    out.append(a)
            out.sort(key=lambda a: a.style[3])
        self._shown = (key, out)
        return out

    # ---------------------------------------------------------------- new warnings flash
    def _note_new(self, alerts, first):
        """Flash warnings that weren't there before (or were upgraded to a higher threat), live only."""
        secs = float(self.settings["warning_flash_s"] or 0)
        now = time.time()
        known = {}
        for a in alerts:
            if a.event.endswith(("Watch", "Statement")):
                continue
            k = event_key(a.key)
            pri = a.style[3]
            known[k] = max(pri, known.get(k, 0))
            old = self._known.get(k)
            if first or secs <= 0:
                continue
            fresh = a.issued is None or (datetime.now(timezone.utc) - a.issued).total_seconds() < 20 * 60
            if (old is None and fresh) or (old is not None and pri > old):
                self._flash[k] = (now, now + secs)
        self._known = known
        if self._flash:
            self._flashStart.emit()

    def _flash_tick(self):
        now = time.time()
        self._flash = {k: v for k, v in self._flash.items() if v[1] > now}
        if not self._flash:
            self._flash_timer.stop()
        self.changed.emit()                                     # (redraws the map)

    def flashing(self, a):
        """0 … 1 how bright a flashing warning's pulse is right now, or None."""
        f = self._flash.get(event_key(a.key)) if self._flash else None
        if f is None:
            return None
        now = time.time()
        if now >= f[1]:
            return None
        return 0.5 + 0.5 * math.cos((now - f[0]) * 2 * math.pi * 1.4)        # 1.4 pulses a second

    def refresh(self, force=False):
        ov = self.settings["overlays"]
        want_w = ov.get("warnings", True) or ov.get("watches", True)
        want_r = ov.get("reports", False)
        if self._busy or not (want_w or want_r):
            return
        if not force and self.mode == "archive":
            return
        self._busy = True
        mode, t = self.mode, self.archive_time

        def work():
            try:
                if want_w and mode == "live":
                    t_start = time.time()
                    full = fetch_live_alerts(self.county_polys_fn(), session=self._sess["full"])
                    self._full, self._full_at = full, t_start
                    self._combine()
                    self._last_fetch = time.time()
                    if self._fast is None:
                        self._fast_poll_soon = True
                elif want_w and self.alerts:
                    self.alerts = []                # (archive: the warnings come from the history)
                    self._ver += 1
                if want_r:
                    hours = int(self.settings["report_hours"] or 3)
                    if mode == "live":
                        end = datetime.now(timezone.utc)
                        start = end - timedelta(hours=hours)
                    else:
                        start, end = t - timedelta(hours=2), t + timedelta(minutes=30)
                    key = (mode, start.strftime("%Y%m%d%H"), hours)
                    if key != self._report_key or mode == "live":
                        reps = fetch_lsr(start, end)
                        if mode == "live" and self.settings["spotter_reports"]:
                            try:
                                reps += [r for r in fetch_sn_reports() if r["time"] is None or r["time"] >= start]
                            except Exception as exc:
                                print("Spotter Network reports:", exc)
                        self.reports = reps
                        self._report_key = key
                n = len(self.alerts) if mode == "live" else len(self.shown_alerts())
                self.status.emit(f"Warnings: {n} {'active' if mode == 'live' else 'at this time'}" +
                                 (f", {len(self.reports)} reports" if want_r else ""))
            except Exception as exc:
                self.status.emit(f"Warnings unavailable – {friendly_error(exc)} (retrying)")
            finally:
                self._busy = False
                self.changed.emit()
                if getattr(self, "_fast_poll_soon", False):
                    self._fast_poll_soon = False
                    self._fast_poll()                    # (the quick checks start once the full list is in)
                    self._iem_poll()
        threading.Thread(target=work, daemon=True).start()
        if self.mode == "live":
            self._ensure_history()            # (its recent end, every few minutes)

    # ---------------------------------------------------------------- drawing
    def _xy(self, a, lat0, lon0):
        if a._proj != (lat0, lon0):
            a.xy = [np.stack(aeqd_forward(r[:, 1], r[:, 0], lat0, lon0), 1) for r in a.rings]
            a._proj = (lat0, lon0)
        return a.xy

    selected_uid = None

    def color(self, a) -> tuple:
        """Line colour of an alert (or of an event / code name)."""
        if isinstance(a, str):
            return warning_color(self.settings, a)
        return line_style(self.settings, a.variant)[0]

    def visible(self, a) -> bool:
        """Whether an alert's type is switched on (Map menu and the Warnings panel buttons)."""
        ov = self.settings["overlays"]
        if a.event in STORM_WATCHES:
            return bool(ov.get("watches", True))
        if not ov.get("warnings", True):
            return False
        return bool((self.settings["warning_types"] or {}).get(EVENT_GROUP.get(a.event, "OTH"), True))

    def _in_time(self, a) -> bool:
        return True                           # (shown_alerts() is already the scan's own time)

    def active_alerts(self):
        """The warnings in force at the scan on screen (see shown_alerts)."""
        return self.shown_alerts()

    def paint(self, painter, vt, panel, view):
        ov = self.settings["overlays"]
        x0, y0, x1, y1 = vt.world_bounds(pad=10)
        sel = self.selected_uid
        sel_key = sel.split("@")[0] if sel and "@" in sel else None
        shown = [a for a in self.shown_alerts() if self.visible(a)]
        areas = [a for a in shown if a.event in AREA_EVENTS]
        if areas:
            self._paint_area_layer(painter, vt, view, areas, sel, sel_key)
        for a in shown:
            if a.event in AREA_EVENTS:
                continue
            is_watch = a.event.endswith("Watch")
            pulse = self.flashing(a)
            _rgb, _w, fill, _pri = a.style
            rgb, width, kind = line_style(self.settings, a.variant)
            for xy in self._xy(a, view.lat0, view.lon0):
                if xy[:, 0].max() < x0 or xy[:, 0].min() > x1 or xy[:, 1].max() < y0 or xy[:, 1].min() > y1:
                    continue
                sx, sy = vt.to_screen(xy[:, 0], xy[:, 1])
                poly = QPolygonF([QPointF(a_, b_) for a_, b_ in zip(sx.tolist(), sy.tolist())])
                if fill:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(*rgb, fill))
                    painter.drawPolygon(poly)
                painter.setBrush(Qt.NoBrush)
                if pulse is not None:
                    # newly issued: a glowing, pulsing band around it and a light wash inside
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(*rgb, int(25 + 70 * pulse)))
                    painter.drawPolygon(poly)
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(QColor(*rgb, int(60 + 150 * pulse)), width + 4 + 8 * pulse, Qt.SolidLine,
                                        Qt.RoundCap, Qt.RoundJoin))
                    painter.drawPolygon(poly)
                    painter.setPen(QPen(QColor(255, 255, 255, int(200 * pulse)), width + 1.5, Qt.SolidLine,
                                        Qt.RoundCap, Qt.RoundJoin))
                    painter.drawPolygon(poly)
                draw_line(painter, poly, rgb, width, kind, halo=not is_watch)
                if a.uid == sel or (sel_key is not None and a.key == sel_key):
                    painter.setPen(QPen(QColor(255, 255, 255), width + 1.5, Qt.DashLine))
                    painter.drawPolygon(poly)
        if ov.get("reports", False):
            now = datetime.now(timezone.utc)
            window = max(2, int(self.settings["report_hours"] or 3)) * 3600.0
            f1, f2 = ui_font(8, True), ui_font(6, True)
            # oldest first, so the newest end up on top
            for r in sorted(self.visible_reports(), key=lambda r: r["time"] or now):
                if "xy" not in r or r.get("_p") != (view.lat0, view.lon0):
                    x, y = aeqd_forward(r["lat"], r["lon"], view.lat0, view.lon0)
                    r["xy"] = (float(x), float(y))
                    r["_p"] = (view.lat0, view.lon0)
                if not (x0 <= r["xy"][0] <= x1 and y0 <= r["xy"][1] <= y1):
                    continue
                sx, sy = vt.to_screen(*r["xy"])
                letter, rgb, _label, _g = feeds.REPORT_KINDS.get(r.get("kind", "other"), feeds.REPORT_KINDS["other"])
                # live reports fade with age: full colour for the first hour, about half at the end of the window
                alpha = 255
                if self.mode == "live" and r["time"] is not None:
                    age = (now - r["time"]).total_seconds()
                    if age > 3600:
                        alpha = int(255 * max(0.45, 1 - 0.55 * (age - 3600) / max(1.0, window - 3600)))
                rad = 8 if len(letter) > 1 else 7
                painter.setPen(QPen(QColor(0, 0, 0, alpha), 1))
                painter.setBrush(QColor(*rgb, alpha))
                painter.drawEllipse(QPointF(sx, sy), rad, rad)
                painter.setFont(f2 if len(letter) > 1 else f1)
                painter.setPen(QColor(0, 0, 0, alpha))
                painter.drawText(int(sx - rad), int(sy - rad), 2 * rad, 2 * rad, Qt.AlignCenter, letter)
                inches = feeds.snow_inches(r)
                if inches is not None and vt.km_across < 900:
                    view._halo_text(painter, sx + rad + 2, sy + 4, f"{inches:g}″", QColor(190, 215, 255), f1)

    def _area_geometry(self, view, a, scale):
        """(fill path, outline path) for a county-based alert at this zoom, cached on the alert: the outline
        is its outer edge only, and both carry no more detail than the screen can show."""
        xys = self._xy(a, view.lat0, view.lon0)
        g = a._path if isinstance(a._path, dict) and a._path.get("proj") == (view.lat0, view.lon0) else None
        if g is None:
            g = {"proj": (view.lat0, view.lon0), "runs": merged_outline(xys), "levels": {}}
            pts = np.concatenate(xys) if xys else np.zeros((0, 2))
            g["bbox"] = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()) if len(pts) else None
            a._path = g
        # detail: about half a pixel for the outline, a pixel for the fill (its edge is under the outline)
        lvl = int(math.floor(math.log2(max(0.5 / max(scale, 1e-6), 1e-3))))
        geo = g["levels"].get(lvl)
        if geo is None:
            tol = 2.0 ** lvl
            fill = qpath([snap(xy, tol * 2) for xy in xys], close=True)
            line = qpath([snap(r, tol) for r in g["runs"]])
            geo = (fill, line)
            if len(g["levels"]) > 6:
                g["levels"].clear()
            g["levels"][lvl] = geo
        return g["bbox"], geo

    def _paint_area(self, painter, vt, view, a, selected, pulse=None):
        """A county / zone based alert (winter storm, hurricane…): its counties shaded as one area, one outline."""
        from PySide6.QtGui import QPainter as _QP
        from PySide6.QtGui import QTransform
        bbox, (fill_path, line_path) = self._area_geometry(view, a, vt.scale)
        if bbox is None:
            return
        x0, y0, x1, y1 = vt.world_bounds(pad=10)
        if bbox[2] < x0 or bbox[0] > x1 or bbox[3] < y0 or bbox[1] > y1:
            return
        rgb, width, _kind = line_style(self.settings, a.variant)
        _rgb, _w, fill, _pri = a.style
        painter.save()
        painter.setTransform(QTransform(vt.scale, 0, 0, -vt.scale, vt.ox - vt.cx * vt.scale, vt.oy + vt.cy * vt.scale),
                             True)
        painter.setRenderHint(_QP.Antialiasing, False)        # (the fill's edge is under the outline anyway)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*rgb, int(min(255, fill + (60 * pulse if pulse is not None else 0)))))
        painter.drawPath(fill_path)
        painter.setBrush(Qt.NoBrush)
        for w, col, aa in ((width + 2.0, QColor(0, 0, 0, 150), False), (width, QColor(*rgb), True)):
            painter.setRenderHint(_QP.Antialiasing, aa)        # (the dark halo needn't be smooth: it's quicker)
            pen = QPen(col, w, Qt.DashLine if a.event.endswith("Watch") else Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawPath(line_path)
        if selected:
            pen = QPen(QColor(255, 255, 255), width + 1.5, Qt.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawPath(line_path)
        painter.restore()

    AREA_MARGIN = 0.25                # the area picture reaches this far past each side of the view (panning)
    AREA_SETTLE_S = 0.18              # zooming: the stretched picture is redrawn sharp once zooming pauses

    def _paint_area_layer(self, painter, vt, view, areas, sel, sel_key):
        """All the county-based alerts as one picture, a little bigger than the view. A loop playing or the
        map redrawing for any other reason just stamps it; panning slides it; zooming stretches it until
        zooming pauses, then it's drawn again (a winter outbreak covers hundreds of counties)."""
        from PySide6.QtCore import QRectF, QTimer
        from PySide6.QtGui import QImage
        from PySide6.QtGui import QPainter as _QP
        r = vt.rect
        dev = painter.device()
        dpr = dev.devicePixelRatioF() if hasattr(dev, "devicePixelRatioF") else 1.0
        flashing = [a for a in areas if self.flashing(a) is not None]
        steady = [a for a in areas if a not in flashing]
        caches = self.__dict__.setdefault("_area_caches", {})
        slot = (round(r.x()), round(r.y()))
        static = (round(r.width()), round(r.height()), dpr, view.lat0, view.lon0,
                  tuple((a.uid, a.variant, len(a.rings), sum(len(x) for x in a.rings)) for a in steady), sel,
                  sel_key, self._style_sig())
        e = caches.get(slot)
        now = time.monotonic()
        W, H = r.width(), r.height()
        mx, my = W * self.AREA_MARGIN, H * self.AREA_MARGIN
        if steady:
            if e is not None and e["static"] == static:
                if abs(vt.scale - e.get("seen_scale", e["scale"])) > 1e-9:
                    e["seen_scale"] = vt.scale
                    e["scale_changed"] = now
                k = vt.scale / e["scale"]
                left = r.x() + W / 2 + (e["cx"] - vt.cx) * vt.scale - (mx + W / 2) * k
                top = r.y() + H / 2 - (e["cy"] - vt.cy) * vt.scale - (my + H / 2) * k
                target = QRectF(left, top, (W + 2 * mx) * k, (H + 2 * my) * k)
                covers = target.contains(r)
                if abs(k - 1.0) < 1e-6 and covers:
                    painter.drawImage(target.topLeft(), e["img"])            # (the usual case: just stamp it)
                    e = "done"
                elif covers and now - e.get("scale_changed", 0) < self.AREA_SETTLE_S:
                    painter.save()
                    painter.setRenderHint(_QP.SmoothPixmapTransform, False)
                    painter.drawImage(target, e["img"])                       # zooming: stretched for now
                    painter.restore()
                    if not getattr(self, "_area_settle_pending", False):
                        self._area_settle_pending = True

                        def settle():
                            self._area_settle_pending = False
                            self.changed.emit()
                        QTimer.singleShot(int(self.AREA_SETTLE_S * 1000) + 20, settle)
                    e = "done"
            if e != "done":
                img = QImage(max(1, int((W + 2 * mx) * dpr)), max(1, int((H + 2 * my) * dpr)),
                             QImage.Format_ARGB32_Premultiplied)
                img.setDevicePixelRatio(dpr)
                img.fill(0)
                p = _QP(img)
                p.setRenderHint(_QP.Antialiasing, True)
                p.translate(mx - r.x(), my - r.y())
                big = _Grown(vt, mx, my)
                for a in steady:
                    self._paint_area(p, big, view, a, a.uid == sel or (sel_key is not None and a.key == sel_key))
                p.end()
                caches[slot] = {"static": static, "scale": vt.scale, "seen_scale": vt.scale, "cx": vt.cx,
                                "cy": vt.cy, "img": img, "scale_changed": 0.0}
                painter.drawImage(QRectF(r.x() - mx, r.y() - my, W + 2 * mx, H + 2 * my).topLeft(), img)
        for a in flashing:
            self._paint_area(painter, vt, view, a, a.uid == sel or (sel_key is not None and a.key == sel_key),
                             self.flashing(a))

    def _style_sig(self):
        """What the area picture depends on in the settings (line styles and colours)."""
        s = self.settings
        try:
            return hash((repr(s["warning_lines"]), repr(s["warning_colors"])))
        except Exception:
            return 0

    def visible_reports(self):
        """Reports drawn now: types switched on, and (archive) near the frame's time."""
        t = self.frame_time
        out = []
        for r in list(self.reports):
            if not report_on(self.settings, r):
                continue
            if self.mode == "archive" and t is not None and r["time"] is not None:
                if not (t - timedelta(minutes=60) <= r["time"] <= t + timedelta(minutes=5)):
                    continue
            out.append(r)
        return out

    def report_at(self, x, y, tol):
        if not self.settings["overlays"].get("reports", False):
            return None
        for r in self.visible_reports():
            if "xy" in r and math.hypot(r["xy"][0] - x, r["xy"][1] - y) < tol * 1.2:
                return r
        return None

    def alerts_at(self, x, y, tol, inside=True):
        """The drawn alerts under a point (inside them, or [inside]=False: only on their outline), most
        important first."""
        hits = []
        for a in self.shown_alerts():
            # only what is drawn: a hidden watch (or warning type) must not answer
            if a.xy is None or not self.visible(a):
                continue
            if any(near_edge(x, y, xy, tol) or (inside and _inside(x, y, xy)) for xy in a.xy):
                hits.append(a)
        hits.sort(key=lambda a: -a.style[3])
        return hits

    def now(self):
        """The time warnings are shown for: now (live), or the frame's time (archive)."""
        if self.mode == "live" or self.frame_time is None:
            return datetime.now(timezone.utc)
        return self.frame_time

    def reports_in(self, a) -> list:
        """The storm reports on the map that are inside an alert."""
        if not self.settings["overlays"].get("reports", False) or a.xy is None:
            return []
        return [r for r in self.visible_reports() if "xy" in r and any(_inside(*r["xy"], xy) for xy in a.xy)]

    @staticmethod
    def reports_text(reps) -> str:
        """'2 tornado, 3 hail (largest 1.75 in)'."""
        counts = {}
        for r in reps:
            name = feeds.REPORT_KINDS.get(r.get("kind", "other"), feeds.REPORT_KINDS["other"])[2].lower()
            counts[name] = counts.get(name, 0) + 1
        parts = [f"{n} {k}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]
        sizes = []
        for r in reps:
            if r.get("kind") == "hail":
                try:
                    sizes.append(float(str(r.get("magnitude") or "").split()[0]))
                except (ValueError, IndexError):
                    pass
        if sizes:
            parts = [p + (f" (largest {max(sizes):g} in)" if p.endswith(" hail") else "") for p in parts]
        return ", ".join(parts)

    def summary(self, a) -> str:
        """The short text for the hover box: what it is, when it ends, its tags, motion and reports inside."""
        info = a.info or {}
        lines = [alert_title(a)]
        if info.get("headline"):
            lines.append(info["headline"].capitalize())
        when = []
        if a.office:
            when.append(a.office if a.office.startswith(("NWS", "Storm")) else "NWS " + a.office)
        if a.expires:
            when.append(f"until {feeds.local_hm(a.expires)} ({time_left(a.expires, self.now())})")
        if when:
            lines.append(" · ".join(when))
        facts = info.get("facts") or []
        if facts:
            lines.append(" · ".join(f"{k}: {v}" for k, v in facts))
        mot = info.get("motion")
        if mot:
            lines.append(f"Moving {feeds.compass(mot[0] + 180)} at {round(mot[1] * 1.15078)} mph")
        reps = self.reports_in(a)
        if reps:
            lines.append("Storm reports inside: " + self.reports_text(reps))
        what = "watch" if a.event.endswith("Watch") else "statement" if a.event.endswith("Statement") else "warning"
        lines.append(f"Click the outline for the full {what}")
        return "\n".join(lines)

    def hover(self, x, y, tol):
        r = self.report_at(x, y, tol)
        if r is not None:
            return r["hover"] + "\n(click for details)"
        # only on the outline, so the text doesn't cover the storm while you look inside the box
        hits = self.alerts_at(x, y, tol * 1.5, inside=False)
        return self.summary(hits[0]) if hits else None
