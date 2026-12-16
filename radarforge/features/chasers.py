"""Storm chasers: live Spotter Network positions (free for non-commercial use), and the chasers you follow.

Followed chasers (settings "followed_chasers", by their Spotter Network name) get a gold ring and their name at any
zoom, and show even with the chaser layer off: following someone is enough to see them."""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timezone

import requests
from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPen, QPolygonF

from ..data.aws import friendly_error
from ..products.geometry import aeqd_forward
from ..render.fonts import ui_font
from ..render.picture_cache import PictureCache
from . import feeds

UA = {"User-Agent": "RadarForge (NEXRAD viewer; github.com/LibexiL/RadarForge)"}


def chaser_color(t, now) -> tuple:
    """Cyan: updated in the last 15 minutes, amber: within the hour, grey: older."""
    age = (now - t).total_seconds() if t is not None else 1e9
    return (79, 227, 255) if age < 900 else (255, 195, 90) if age < 3600 else (154, 160, 171)


def _age(t, now):
    if t is None:
        return "time not given"
    m = int((now - t).total_seconds() // 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h {m % 60} min ago"


class ChasersOverlay(QObject):
    changed = Signal()
    status = Signal(str)

    def __init__(self, settings, is_live, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.is_live = is_live            # callable: True while showing live data
        self.chasers: list = []
        self.updated = 0.0
        self._busy = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(60_000)         # the feed refreshes every minute
        self._pic = PictureCache(self.changed.emit)

    def layer_on(self):
        return bool(self.settings["overlays"].get("chasers", False))

    def followed(self) -> list:
        return [n for n in (self.settings["followed_chasers"] or []) if isinstance(n, str)]

    def is_followed(self, name) -> bool:
        return name in self.followed()

    def enabled(self):
        """Fetching: the chaser layer is on, or someone is followed."""
        return self.layer_on() or bool(self.followed())

    def follow(self, name, on=True):
        names = self.followed()
        if on and name not in names:
            names.append(name)
        elif not on and name in names:
            names.remove(name)
        else:
            return
        self.settings["followed_chasers"] = names
        self.settings.save()
        self.changed.emit()
        if on:
            self.refresh(force=True)

    def find(self, name):
        """The newest position of a chaser in the feed (None: not reporting now)."""
        return next((c for c in self.chasers if c["name"] == name), None)

    def refresh(self, force=False):
        if self._busy or not self.enabled() or not self.is_live():
            return
        if not force and time.time() - self.updated < 50:
            return
        self._busy = True
        # followed chasers may not be among the "active reporters": then the whole list, and the active list too
        # when only active reporters are wanted on the map
        active_only = bool(self.settings["chasers_active_only"])
        urls = [feeds.SN_POSITIONS_ALL] if self.followed() or not active_only else []
        if active_only and self.layer_on():
            urls.append(feeds.SN_POSITIONS_ACTIVE)

        def work():
            try:
                got = {}
                for url in urls:
                    r = requests.get(url, headers=UA, timeout=20)
                    r.raise_for_status()
                    got[url] = feeds.parse_chasers(r.text)
                if active_only and feeds.SN_POSITIONS_ACTIVE in got:
                    active = {c["name"] for c in got[feeds.SN_POSITIONS_ACTIVE]}
                    pool = got.get(feeds.SN_POSITIONS_ALL, got[feeds.SN_POSITIONS_ACTIVE])
                    for c in pool:
                        c["active"] = c["name"] in active
                    if feeds.SN_POSITIONS_ALL not in got:
                        pool = got[feeds.SN_POSITIONS_ACTIVE]
                else:
                    pool = got.get(feeds.SN_POSITIONS_ALL) or got.get(feeds.SN_POSITIONS_ACTIVE) or []
                    for c in pool:
                        c["active"] = True
                self.chasers = pool
                self.updated = time.time()
                self.status.emit(f"Storm chasers: {sum(1 for c in pool if c.get('active', True))}")
            except Exception as exc:
                self.status.emit(f"Storm chasers unavailable – {friendly_error(exc)}")
            finally:
                self._busy = False
                self.changed.emit()
        threading.Thread(target=work, daemon=True).start()

    def _visible(self):
        return self.enabled() and self.is_live()

    def _shown(self, c, follow, layer=None) -> bool:
        """On the map: followed chasers always; the rest when the layer is on (active reporters only, if set)."""
        if c["name"] in follow:
            return True
        return (self.layer_on() if layer is None else layer) and c.get("active", True)

    def _xy(self, c, view):
        if c.get("_p") != (view.lat0, view.lon0):
            x, y = aeqd_forward(c["lat"], c["lon"], view.lat0, view.lon0)
            c["xy"] = (float(x), float(y))
            c["_p"] = (view.lat0, view.lon0)
        return c["xy"]

    def paint(self, painter, vt, panel, view):
        """Drawn once into a picture and reused until the positions come in again or a minute passes (the
        colours show how old each position is)."""
        if not self._visible() or not self.chasers:
            return
        now = datetime.now(timezone.utc)
        key = (id(self.chasers), len(self.chasers), tuple(sorted(self.followed())), self.layer_on(),
               bool(self.settings["chaser_names"]), int(now.timestamp() // 60), view.lat0, view.lon0)
        self._pic.paint(painter, vt, key, lambda p, big: self._draw(p, big, view, now))

    def _draw(self, painter, vt, view, now):
        x0, y0, x1, y1 = vt.world_bounds(pad=12.0 / max(vt.scale, 1e-3))
        small = vt.km_across > 1600
        names = bool(self.settings["chaser_names"]) and vt.km_across < 600
        font = ui_font(8, True)
        follow = set(self.followed())
        gold = QColor(255, 206, 64)
        # followed chasers last, so they're on top
        layer = self.layer_on()
        for c in sorted(list(self.chasers), key=lambda c: c["name"] in follow):
            if not self._shown(c, follow, layer):
                continue
            x, y = self._xy(c, view)
            if not (x0 <= x <= x1 and y0 <= y <= y1):
                continue
            sx, sy = vt.to_screen(x, y)
            mine = c["name"] in follow
            if mine:
                painter.setPen(QPen(QColor(0, 0, 0, 200), 4.2))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QPointF(sx, sy), 13, 13)
                painter.setPen(QPen(gold, 2.4))
                painter.drawEllipse(QPointF(sx, sy), 13, 13)
            col = QColor(*chaser_color(c["time"], now))
            h = c["heading"]
            painter.setPen(QPen(QColor(0, 0, 0), 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(col)
            if h is not None and not small:
                a = math.radians(h)

                def pt(ang, ln):
                    return QPointF(sx + math.sin(ang) * ln, sy - math.cos(ang) * ln)
                painter.drawPolygon(QPolygonF([pt(a, 10), pt(a + math.radians(140), 8), pt(a + math.pi, 3.5),
                                               pt(a - math.radians(140), 8)]))
            else:
                r = 3.0 if small else 5.0
                painter.drawEllipse(QPointF(sx, sy), r, r)
            if mine:
                view._halo_text(painter, sx + 16, sy + 4, c["name"], gold, font)
            elif names:
                view._halo_text(painter, sx + 11, sy + 4, c["label"], QColor(232, 238, 245), font)

    def chaser_at(self, x, y, tol):
        """The chaser drawn nearest (x, y) km, within the tolerance, or None."""
        if not self._visible():
            return None
        best, bd = None, tol * 1.3
        follow = set(self.followed())
        layer = self.layer_on()
        for c in list(self.chasers):
            if "xy" not in c or not self._shown(c, follow, layer):
                continue
            d = math.hypot(c["xy"][0] - x, c["xy"][1] - y)
            if d < bd:
                best, bd = c, d
        return best

    @staticmethod
    def motion_text(c, now) -> str:
        h = c["heading"]
        return (f"Driving {feeds.compass(h)} ({h:.0f}°)" if h is not None else "Stationary") + \
            f" · position {_age(c['time'], now)}"

    def hover(self, x, y, tol):
        best = self.chaser_at(x, y, tol)
        if best is None:
            return None
        now = datetime.now(timezone.utc)
        lines = [f"Storm chaser: {best['name']}" + ("  ★ following" if self.is_followed(best["name"]) else ""),
                 self.motion_text(best, now)]
        lines += [f"{k}: {v}" for k, v in best["info"]]
        lines.append("Spotter Network · click for details" +
                     ("" if self.is_followed(best["name"]) else " and to follow them"))
        return "\n".join(lines)
