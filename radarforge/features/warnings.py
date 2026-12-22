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
from ..render.picture_cache import PictureCache
from . import feeds
from .warning_shapes import (_inside, carry_geometry, clip_polygon, clip_runs, draw_line, merged_outline,
                             near_edge, outline_runs, points_in_ring, qpath, ring_boxes, snap)
from .warning_styles import (AREA_EVENTS, BASE_CODE, CLASSIC_PRESET, default_line, EVENT_GROUP, FILTERS,
                             hex_rgb, LINE_KINDS, line_style, NWS_COLORS, nws_line, NWS_PRESET,
                             STORM_WATCHES, STYLES, VARIANT, variant_of, VARIANTS, warning_color)
from .warnings_feed import (Alert, alert_title, event_key, fetch_alert_history, fetch_archive_alerts,
                            fetch_iem_active, fetch_live_alerts, fetch_live_json, fetch_lsr, fetch_sn_reports,
                            fetch_warning_text, FilterRejected, iem_active, live_facts, merge_alerts,
                            parse_iem_sbw, parse_live_alerts, storm_motion, time_left, URGENT_EVENTS,
                            URGENT_SET, warning_text)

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
    group = feeds.REPORT_KINDS.get(r.get("kind", "other"), feeds.REPORT_KINDS["other"])[3]
    return bool((settings["report_types"] or {}).get(group, group != "other"))


class WarningsOverlay(QObject):
    changed = Signal()                # the alerts or reports changed
    redraw = Signal()                 # only the map needs painting again (a flash frame, a settled picture)
    status = Signal(str)
    _flashStart = Signal()

    def __init__(self, settings, county_polys_fn, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.county_polys_fn = county_polys_fn
        self.alerts: list = []
        self.history: list = []
        self.reports: list = []
        self.mode = "live"
        self.archive_time = None
        self._last_fetch = 0.0
        self._busy = False
        self._report_key = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(self.FULL_S * 1000)
        self._full: list = []
        self._fast = None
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
        self._area_pic = PictureCache(self.redraw.emit)       # the county-based alerts, drawn once
        self._flash_pic = PictureCache(self.redraw.emit)      # ... and the glow of new ones, faded in and out
        self._poly_pic = PictureCache(self.redraw.emit)       # the storm-based warnings that aren't flashing
        self._sig = None
        self._hit_memo = (None, [])
        from ..config import CACHE_DIR
        from .zones import ZoneShapes
        self._zones = ZoneShapes(CACHE_DIR / "zones", on_loaded=self._zones_loaded)
        self._full_js = self._fast_js = None
        self._report_fail = None
        self._hist_fail = None
        self._rep_pic = PictureCache(self.redraw.emit)        # the storm reports, drawn once
        self._hist_span = None
        self._hist_at = 0.0
        self._hist_busy = False
        self._hist_gen = 0
        self._ver = 0
        self._shown = (None, None)
        self._known: dict = {}
        self._flash: dict = {}
        self._flash_timer = QTimer(self)
        self._flash_timer.setInterval(60)
        self._flash_timer.timeout.connect(self._flash_tick)
        self._flashStart.connect(self._flash_timer.start)

    FULL_S = 60                       # every warning, watch and advisory
    FAST_S = 10
    IEM_S = 15                        # ... and from Iowa State's live feed

    def set_live(self):
        if self.mode != "live":
            self._known.clear()
            self._last_fetch = 0.0
            self._seeded = False
            self._fast, self._iem = None, []
            self._fast_js = None
        self.mode = "live"
        self.refresh(force=True)
        self._fast_poll()
        self._iem_poll()

    def _want_live_warnings(self):
        ov = self.settings["overlays"]
        return self.mode == "live" and (ov.get("warnings", True) or ov.get("watches", True))

    def _combine(self) -> bool:
        with self._merge_lock:
            alerts = merge_alerts(self._full, self._fast, self._iem if self.settings["warnings_iem"] else [],
                                  fast_newer=self._fast_at >= self._full_at)
            sig = tuple((a.uid, a.variant, a.expires, a.hover, sum(len(r) for r in a.rings)) for a in alerts)
            first = not self._seeded
            if not first and sig == self._sig:
                return False                  # the same alerts again: nothing to redo
            self._sig = sig
            self._note_new(alerts, first)
            self._seeded = True
            carry_geometry(self.alerts, alerts)
            self.alerts = alerts
            self._ver += 1
            return True

    def _zones_loaded(self):
        """New zone outlines arrived: redo the alerts that were waiting for them."""
        if self.mode != "live":
            return
        polys = self.county_polys_fn()
        if self._full_js is not None:
            self._full = parse_live_alerts(self._full_js, polys, self._zones.rings_for)
        if self._fast_js is not None:
            self._fast = parse_live_alerts(self._fast_js, polys, self._zones.rings_for)
        if self._combine():
            self.changed.emit()

    def _fast_poll(self):
        if self._fast_busy or not self._fast_ok or not self._want_live_warnings() or not self._full_at:
            return
        self._fast_busy = True

        def work():
            try:
                t = time.time()
                js = fetch_live_json(URGENT_EVENTS, self._sess["fast"])
                if self.mode == "live":
                    if js is not self._fast_js or self._fast is None:
                        self._fast = parse_live_alerts(js, self.county_polys_fn(), self._zones.rings_for)
                        self._fast_js = js
                    self._fast_at = t
                    if self._combine():
                        self.changed.emit()
            except FilterRejected:
                self._fast_ok = False
            except Exception:
                pass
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
                    if self._combine():
                        self.changed.emit()
            except Exception:
                pass
            finally:
                self._iem_busy = False
        threading.Thread(target=work, daemon=True).start()

    def set_archive_time(self, t: datetime):
        self.mode = "archive"
        if self.archive_time is None or abs((t - self.archive_time).total_seconds()) >= 120:
            self.archive_time = t
            self.refresh(force=True)
        if self._span is None or not (self._span[0] - timedelta(hours=6) <= t <= self._span[1] + timedelta(hours=6)):
            self.set_span(t, t, t)

    # ---------------------------------------------------------------- warnings at the scan's time
    HISTORY_REFRESH_S = 150

    def set_span(self, start, end, latest):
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
        failed = self._hist_fail
        if not force and self.mode != "live" and failed is not None and failed[0] == (start, end) and \
                time.time() - failed[1] < 60:
            return
        start0, end0 = start, end
        if end - start > timedelta(hours=24):
            start = end - timedelta(hours=24)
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
                self._hist_fail = ((start0, end0), time.time())
                self.status.emit(f"Earlier warnings unavailable – {friendly_error(exc)} (the newest are shown)")
                self._hist_at = time.time() - self.HISTORY_REFRESH_S + 60      # try again in a minute
            finally:
                self._hist_busy = False
                self.changed.emit()
        threading.Thread(target=work, daemon=True).start()

    def forget_history(self):
        self._hist_gen += 1
        self.history = []
        self._hist_span = None
        self._span = None
        self._ver += 1

    def shown_alerts(self) -> list:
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
        self.redraw.emit()

    def flashing(self, a):
        f = self._flash.get(event_key(a.key)) if self._flash else None
        if f is None:
            return None
        now = time.time()
        if now >= f[1]:
            return None
        return 0.5 + 0.5 * math.cos((now - f[0]) * 2 * math.pi * 1.4)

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
            dirty = False
            try:
                if want_w and mode == "live":
                    t_start = time.time()
                    js = fetch_live_json(session=self._sess["full"])
                    if js is not self._full_js:                 # unchanged since last time: nothing to parse
                        self._full = parse_live_alerts(js, self.county_polys_fn(), self._zones.rings_for)
                        self._full_js = js
                    self._full_at = t_start
                    dirty = self._combine()
                    self._last_fetch = time.time()
                    if self._fast is None:
                        self._fast_poll_soon = True
                elif want_w and self.alerts:
                    self.alerts = []
                    self._sig = None
                    self._ver += 1
                    dirty = True
                if want_r:
                    hours = int(self.settings["report_hours"] or 3)
                    if mode == "live":
                        end = datetime.now(timezone.utc)
                        start = end - timedelta(hours=hours)
                    else:
                        start, end = t - timedelta(hours=2), t + timedelta(minutes=30)
                    key = (mode, start.strftime("%Y%m%d%H"), hours)
                    failed = self._report_fail
                    if mode != "live" and failed is not None and failed[0] == key and time.time() - failed[1] < 60:
                        pass
                    elif key != self._report_key or mode == "live":
                        try:
                            reps = fetch_lsr(start, end)
                        except Exception:
                            self._report_fail = (key, time.time())
                            raise
                        if mode == "live" and self.settings["spotter_reports"]:
                            try:
                                reps += [r for r in fetch_sn_reports() if r["time"] is None or r["time"] >= start]
                            except Exception as exc:
                                print("Spotter Network reports:", exc)
                        self.reports = reps
                        self._report_key = key
                        dirty = True
                n = len(self.alerts) if mode == "live" else len(self.shown_alerts())
                self.status.emit(f"Warnings: {n} {'active' if mode == 'live' else 'at this time'}" +
                                 (f", {len(self.reports)} reports" if want_r else ""))
            except Exception as exc:
                self.status.emit(f"Warnings unavailable – {friendly_error(exc)} (retrying)")
            finally:
                self._busy = False
                if dirty or not self._seeded:
                    self.changed.emit()
                if getattr(self, "_fast_poll_soon", False):
                    self._fast_poll_soon = False
                    self._fast_poll()
                    self._iem_poll()
        threading.Thread(target=work, daemon=True).start()
        if self.mode == "live":
            self._ensure_history()

    # ---------------------------------------------------------------- drawing
    def _xy(self, a, lat0, lon0):
        if a._proj != (lat0, lon0):
            a.xy = [np.stack(aeqd_forward(r[:, 1], r[:, 0], lat0, lon0), 1) for r in a.rings]
            a._proj = (lat0, lon0)
        return a.xy

    selected_uid = None

    def color(self, a) -> tuple:
        if isinstance(a, str):
            return warning_color(self.settings, a)
        return line_style(self.settings, a.variant)[0]

    def visible(self, a) -> bool:
        ov = self.settings["overlays"]
        if a.event in STORM_WATCHES:
            return bool(ov.get("watches", True))
        if not ov.get("warnings", True):
            return False
        return bool((self.settings["warning_types"] or {}).get(EVENT_GROUP.get(a.event, "OTH"), True))

    def _in_time(self, a) -> bool:
        return True

    def active_alerts(self):
        return self.shown_alerts()

    def paint(self, painter, vt, panel, view):
        ov = self.settings["overlays"]
        sel = self.selected_uid
        sel_key = sel.split("@")[0] if sel and "@" in sel else None
        shown = [a for a in self.shown_alerts() if self.visible(a)]
        areas = [a for a in shown if a.event in AREA_EVENTS or a.event in STORM_WATCHES]
        if areas:
            self._paint_area_layer(painter, vt, view, areas, sel, sel_key)
        polys = [a for a in shown if not (a.event in AREA_EVENTS or a.event in STORM_WATCHES)]
        if polys:
            live = {id(a) for a in polys if self.flashing(a) is not None} if self._flash else set()
            steady = [a for a in polys if id(a) not in live]
            if steady:
                key = (view.lat0, view.lon0, self._style_sig(),
                       tuple((a.uid, a.variant, len(a.rings), sum(len(r) for r in a.rings)) for a in steady))
                self._poly_pic.paint(painter, vt, key, lambda p, big: self._paint_polys(p, big, view, steady))
            self._paint_polys(painter, vt, view, [a for a in polys if id(a) in live], live=True)
            chosen = [a for a in polys if a.uid == sel or (sel_key is not None and a.key == sel_key)]
            if chosen:
                self._paint_polys(painter, vt, view, chosen, selected=True)
        if ov.get("reports", False):
            reps = self.visible_reports()
            if reps:
                now = datetime.now(timezone.utc)
                live_min = int(now.timestamp() // 60) if self.mode == "live" else None
                key = (hash(tuple(id(r) for r in reps)), len(reps), self.mode, live_min,
                       int(self.settings["report_hours"] or 3), view.lat0, view.lon0)
                self._rep_pic.paint(painter, vt, key, lambda p, big: self._draw_reports(p, big, view, reps, now))

    def _paint_polys(self, painter, vt, view, alerts, live=False, selected=False):
        x0, y0, x1, y1 = vt.world_bounds(pad=10)
        for a in alerts:
            pulse = self.flashing(a) if live else None
            _rgb, _w, fill, _pri = a.style
            rgb, width, kind = line_style(self.settings, a.variant)
            for xy in self._xy(a, view.lat0, view.lon0):
                if xy[:, 0].max() < x0 or xy[:, 0].min() > x1 or xy[:, 1].max() < y0 or xy[:, 1].min() > y1:
                    continue
                sx, sy = vt.to_screen(xy[:, 0], xy[:, 1])
                poly = QPolygonF([QPointF(a_, b_) for a_, b_ in zip(sx.tolist(), sy.tolist())])
                if selected:
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(QColor(255, 255, 255), width + 1.5, Qt.DashLine))
                    painter.drawPolygon(poly)
                    continue
                if fill:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(*rgb, fill))
                    painter.drawPolygon(poly)
                painter.setBrush(Qt.NoBrush)
                if pulse is not None:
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
                draw_line(painter, poly, rgb, width, kind, halo=not a.event.endswith("Watch"))

    def _draw_reports(self, painter, vt, view, reps, now):
        x0, y0, x1, y1 = vt.world_bounds(pad=10)
        window = max(2, int(self.settings["report_hours"] or 3)) * 3600.0
        f1, f2 = ui_font(8, True), ui_font(6, True)
        # oldest first, so the newest end up on top
        for r in sorted(reps, key=lambda r: r["time"] or now):
            if "xy" not in r or r.get("_p") != (view.lat0, view.lon0):
                x, y = aeqd_forward(r["lat"], r["lon"], view.lat0, view.lon0)
                r["xy"] = (float(x), float(y))
                r["_p"] = (view.lat0, view.lon0)
            if not (x0 <= r["xy"][0] <= x1 and y0 <= r["xy"][1] <= y1):
                continue
            sx, sy = vt.to_screen(*r["xy"])
            letter, rgb, _label, _g = feeds.REPORT_KINDS.get(r.get("kind", "other"), feeds.REPORT_KINDS["other"])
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
        xys = self._xy(a, view.lat0, view.lon0)
        g = a._path if isinstance(a._path, dict) and a._path.get("proj") == (view.lat0, view.lon0) else None
        if g is None:
            g = {"proj": (view.lat0, view.lon0), "runs": merged_outline(xys), "levels": {}}
            pts = np.concatenate(xys) if xys else np.zeros((0, 2))
            g["bbox"] = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()) if len(pts) else None
            a._path = g
        lvl = int(math.floor(math.log2(max(0.5 / max(scale, 1e-6), 1e-3))))
        geo = g["levels"].get(lvl)
        if geo is None:
            tol = 2.0 ** lvl
            geo = {"fills": [snap(xy, tol * 2) for xy in xys], "lines": [snap(r, tol) for r in g["runs"]],
                   "paths": None}
            if len(g["levels"]) > 6:
                g["levels"].clear()
            g["levels"][lvl] = geo
        return g["bbox"], geo

    def _area_paths(self, geo, bbox, box):
        """Paths for an alert, cut down to the box when it reaches outside it."""
        if bbox[0] >= box[0] and bbox[2] <= box[2] and bbox[1] >= box[1] and bbox[3] <= box[3]:
            if geo["paths"] is None:
                geo["paths"] = (qpath(geo["fills"], close=True), qpath(geo["lines"]))
            return geo["paths"]
        fills = [c for c in (clip_polygon(f, box) for f in geo["fills"]) if len(c) >= 3]
        return qpath(fills, close=True), qpath(clip_runs(geo["lines"], box))

    def _paint_area(self, painter, vt, view, a, selected, glow_only=False):
        from PySide6.QtGui import QPainter as _QP
        from PySide6.QtGui import QTransform
        bbox, geo = self._area_geometry(view, a, vt.scale)
        if bbox is None:
            return
        box = vt.world_bounds(pad=16.0 / vt.scale)
        if bbox[2] < box[0] or bbox[0] > box[2] or bbox[3] < box[1] or bbox[1] > box[3]:
            return
        fill_path, line_path = self._area_paths(geo, bbox, box)
        rgb, width, _kind = line_style(self.settings, a.variant)
        _rgb, _w, fill, _pri = a.style
        if glow_only:
            fill = self.FLASH_FILL
        painter.save()
        painter.setTransform(QTransform(vt.scale, 0, 0, -vt.scale, vt.ox - vt.cx * vt.scale, vt.oy + vt.cy * vt.scale),
                             True)
        painter.setRenderHint(_QP.Antialiasing, False)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*rgb, int(min(255, fill))))
        painter.drawPath(fill_path)
        painter.setBrush(Qt.NoBrush)
        if glow_only:
            painter.restore()
            return
        storm_watch = a.event in STORM_WATCHES                 # tornado and severe watches: a plain outline
        for w, col, aa in (() if storm_watch else ((width + 2.0, QColor(0, 0, 0, 150), False),)) + \
                ((width, QColor(*rgb), True),):
            painter.setRenderHint(_QP.Antialiasing, aa)
            dash = a.event.endswith("Watch") and not storm_watch
            pen = QPen(col, w, Qt.DashLine if dash else Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawPath(line_path)
        if selected:
            pen = QPen(QColor(255, 255, 255), width + 1.5, Qt.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawPath(line_path)
        painter.restore()

    FLASH_FILL = 70                    # the extra fill a new alert pulses with

    def _paint_area_layer(self, painter, vt, view, areas, sel, sel_key):
        base = (view.lat0, view.lon0, self._style_sig())
        key = base + (tuple((a.uid, a.variant, len(a.rings), sum(len(x) for x in a.rings)) for a in areas), sel,
                      sel_key)

        def draw(p, big):
            for a in areas:
                self._paint_area(p, big, view, a, a.uid == sel or (sel_key is not None and a.key == sel_key))
        self._area_pic.paint(painter, vt, key, draw)
        flashing = [a for a in areas if self.flashing(a) is not None] if self._flash else []
        if flashing:
            # drawn once, then faded in and out: a flash frame is a single image
            pulse = 0.5 + 0.5 * math.cos(time.time() * 2 * math.pi * 1.4)

            def glow(p, big):
                for a in flashing:
                    self._paint_area(p, big, view, a, False, glow_only=True)
            painter.save()
            painter.setOpacity(pulse)
            self._flash_pic.paint(painter, vt, base + (tuple(a.uid for a in flashing),), glow)
            painter.restore()

    def _style_sig(self):
        s = self.settings
        try:
            return hash((repr(s["warning_lines"]), repr(s["warning_colors"])))
        except Exception:
            return 0

    def visible_reports(self):
        t = self.frame_time
        key = (id(self.reports), len(self.reports), t, self.mode, repr(self.settings["report_types"]))
        memo = self.__dict__.get("_vis_reports")
        if memo is not None and memo[0] == key:
            return memo[1]
        out = self._filter_reports(t)
        self._vis_reports = (key, out)
        return out

    def _filter_reports(self, t):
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

    @staticmethod
    def _hit_boxes(a):
        h = a._hit
        if h is None or h[0] is not a.xy:
            boxes = ring_boxes(a.xy)
            bb = (boxes[:, 0].min(), boxes[:, 1].min(), boxes[:, 2].max(), boxes[:, 3].max()) if len(boxes) \
                else (np.inf, np.inf, -np.inf, -np.inf)
            h = a._hit = (a.xy, boxes, bb)
        return h[1], h[2]

    def alerts_at(self, x, y, tol, inside=True):
        shown = self.shown_alerts()
        ov = self.settings["overlays"]
        memo_key = (x, y, tol, inside, self._ver, id(shown), shown[0]._proj if shown else None,
                    ov.get("warnings", True), ov.get("watches", True),
                    tuple(sorted((self.settings["warning_types"] or {}).items())))
        if self._hit_memo[0] == memo_key:                 # the cursor check and the hover ask the same
            return list(self._hit_memo[1])
        hits = []
        for a in shown:
            if a.xy is None or not self.visible(a):
                continue
            boxes, bb = self._hit_boxes(a)
            if x < bb[0] - tol or x > bb[2] + tol or y < bb[1] - tol or y > bb[3] + tol:
                continue
            near = np.flatnonzero((boxes[:, 0] - tol <= x) & (boxes[:, 2] + tol >= x) &
                                  (boxes[:, 1] - tol <= y) & (boxes[:, 3] + tol >= y))
            if any(near_edge(x, y, a.xy[i], tol) or (inside and _inside(x, y, a.xy[i])) for i in near):
                hits.append(a)
        hits.sort(key=lambda a: -a.style[3])
        self._hit_memo = (memo_key, hits)
        return list(hits)

    def now(self):
        if self.mode == "live" or self.frame_time is None:
            return datetime.now(timezone.utc)
        return self.frame_time

    def reports_in(self, a) -> list:
        """The storm reports on the map that are inside an alert."""
        if not self.settings["overlays"].get("reports", False) or a.xy is None:
            return []
        reps = [r for r in self.visible_reports() if "xy" in r]
        if not reps:
            return []
        pts = np.array([r["xy"] for r in reps], np.float64)
        inside = np.zeros(len(reps), bool)
        boxes, _bb = self._hit_boxes(a)
        for xy, (bx0, by0, bx1, by1) in zip(a.xy, boxes):
            m = ~inside & (pts[:, 0] >= bx0) & (pts[:, 0] <= bx1) & (pts[:, 1] >= by0) & (pts[:, 1] <= by1)
            if m.any():
                inside[m] |= points_in_ring(pts[m, 0], pts[m, 1], xy)
        return [r for r, k in zip(reps, inside) if k]

    @staticmethod
    def reports_text(reps) -> str:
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
        hits = self.alerts_at(x, y, tol * 1.5, inside=False)
        return self.summary(hits[0]) if hits else None
