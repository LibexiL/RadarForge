"""Winter weather: precipitation type on the radar, the freezing line, and NOAA's snowfall analysis.

* Precipitation type comes from the HRRR's newest forecast valid at the hour of the scan (categorical rain / snow /
  sleet / freezing rain). Its analysis hour can't be used for this: the model has made no precipitation yet at
  that point, so every type flag is off. Where the radar sees precipitation the model doesn't have, the nearest
  type the model does have (within 60 km) is used, and beyond that the 2 m wet-bulb temperature decides between
  snow and rain (snow often falls at 33-36 °F). The radar's own reflectivity is then coloured by type: the PTYPE
  product.
* The freezing line is the HRRR's 32 °F isotherm at 2 m for the hour of the scan.
* Snowfall totals are the National Operational Hydrologic Remote Sensing Center's gridded snowfall analysis
  (24 / 48 / 72 hours, updated at 00 and 12 UTC): https://www.nohrsc.noaa.gov/snowfall_v2/
"""
from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPen

from ..products.geometry import aeqd_inverse
from ..render.picture_cache import PictureCache
from . import grib2, models
from .bglayer import BackgroundLayer
from .warning_shapes import qpath

PTYPE_HALF_KM = 480.0
PTYPE_N = 480                       # 2 km cells around the radar

RAIN, SNOW, SLEET, FRZR = 0, 1, 2, 3
TYPE_NAMES = ("rain", "snow", "sleet", "freezing rain")


# --------------------------------------------------------------------------- HRRR surface analysis
class SurfaceGrid:
    """HRRR precipitation type and 2 m temperature on a square around a radar."""

    def __init__(self, codes, t2f, valid, half_km, center, source):
        self.codes = codes              # (n, n) int8: 0 rain, 1 snow, 2 sleet, 3 freezing rain, -1 none
        self.t2f = t2f                  # (n, n) float32 °F
        self.valid = valid
        self.half_km = half_km
        self.center = center
        self.source = source            # "HRRR 18Z analysis" …

    def lookup(self, x, y):
        """Type codes at world km points (radar-centred): -1 where unknown."""
        n = self.codes.shape[0]
        c = ((np.asarray(x) + self.half_km) / (2 * self.half_km) * n).astype(np.int64)
        r = ((self.half_km - np.asarray(y)) / (2 * self.half_km) * n).astype(np.int64)
        ok = (r >= 0) & (r < n) & (c >= 0) & (c < n)
        out = np.full(np.shape(c), -1, np.int8)
        out[ok] = self.codes[r[ok], c[ok]]
        return out


_GRIDS: "OrderedDict" = OrderedDict()
_LOCK = threading.Lock()
_FAILED: dict = {}
VERSION = [0]                       # bumps when a new grid arrives
GRIDS_KEPT = 48                     # ~1.2 MB each: a long loop over many hours, for a few radars (12 used to be
                                    # too few for a multi-hour loop: grids pushed out were fetched again, and again)


def _hours_for(t: datetime):
    """(run, forecast hour) candidates valid at the hour nearest t: the newest runs' forecasts first (1, 2, 3 hours
    ahead), the analysis only as a last resort (it has no precipitation types, only temperatures)."""
    h = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    return [(h - timedelta(hours=k), k) for k in (1, 2, 3, 0)]


REACH_KM = 60.0                     # how far the model's nearest precipitation type is carried to the radar's echoes
SNOW_TW_C = 1.0                     # wet-bulb temperature (°C) at or below which precipitation is taken as snow


def wet_bulb_c(t_c, td_c=None):
    """2 m wet-bulb temperature (°C) from temperature and dewpoint (Stull 2011); the temperature without a dewpoint."""
    t_c = np.asarray(t_c, np.float64)
    if td_c is None:
        return t_c.astype(np.float32)
    td_c = np.minimum(np.asarray(td_c, np.float64), t_c)

    def es(x):
        return 6.112 * np.exp(17.62 * x / (243.12 + x))
    rh = np.clip(100.0 * es(td_c) / es(t_c), 5.0, 100.0)
    tw = (t_c * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t_c + rh) - np.arctan(rh - 1.676331)
          + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)
    return np.minimum(tw, t_c).astype(np.float32)


def classify(t2_k, td2_k, flags: dict, cell_km: float):
    """Type codes on a grid from the model's 2 m temperature / dewpoint (K) and its categorical flags (0 / 1).

    Where the model has precipitation its own type counts (in rising order: rain, snow, sleet, freezing rain; a
    rain / snow mix shows as snow). Elsewhere the nearest model type within REACH_KM is used (the radar's
    precipitation and the model's rarely line up exactly), unless the air there plainly disagrees; and beyond
    that the wet-bulb temperature decides between snow and rain."""
    t2_k = np.asarray(t2_k, np.float32)
    tw = wet_bulb_c(t2_k - 273.15, None if td2_k is None else np.asarray(td2_k, np.float32) - 273.15)
    tw = np.where(np.isfinite(tw), tw, 99.0)
    codes = np.where(tw <= SNOW_TW_C, SNOW, RAIN).astype(np.int8)
    model = np.full(t2_k.shape, -1, np.int8)
    for code, name in ((RAIN, "crain"), (SNOW, "csnow"), (SLEET, "cicep"), (FRZR, "cfrzr")):
        f = flags.get(name)
        if f is not None:
            model = np.where(np.nan_to_num(np.asarray(f, np.float32)) > 0.5, np.int8(code), model)
    have = model >= 0
    if have.all():
        codes = model
    elif have.any():
        from scipy import ndimage
        dist, (ri, ci) = ndimage.distance_transform_edt(~have, return_indices=True)
        near = model[ri, ci]
        near = np.where((near != RAIN) & (tw > 3.0), np.int8(RAIN), near)      # frozen types into warm air: rain
        near = np.where((near == RAIN) & (tw < -2.0), np.int8(SNOW), near)     # rain into cold air: snow
        codes = np.where(have, model, np.where(dist * cell_km <= REACH_KM, near, codes)).astype(np.int8)
    return np.where(np.isfinite(t2_k), codes, -1).astype(np.int8)


HRRR_START = datetime(2014, 7, 30, 18, tzinfo=timezone.utc)      # the first HRRR run in NOAA's archive


def _unreachable(exc) -> bool:
    """A failure that means the model server can't be reached at all (not just a missing file)."""
    import requests
    return isinstance(exc, (requests.ConnectionError, requests.Timeout))


_CANON: dict = {}


def canonical(lat0, lon0):
    """A radar's position as the site list has it. The map is centred on the site list's position and a scan's
    file gives the same radar a few metres away (KTLX: -97.27776 and -97.27748): rounded, those were two grids,
    so the freezing line and the precipitation type each fetched their own, and every grid the freezing line
    fetched made all the precipitation-type images again."""
    k = (round(float(lat0), 4), round(float(lon0), 4))
    c = _CANON.get(k)
    if c is None:
        c = (float(lat0), float(lon0))
        try:
            from ..data.sites import haversine_km, nearest_site
            site = nearest_site(lat0, lon0, kinds=("wsr88d", "tdwr"))
            if site is not None and haversine_km(lat0, lon0, site.lat, site.lon) < 2.0:
                c = (float(site.lat), float(site.lon))
        except Exception:
            pass
        _CANON[k] = c
    return c


def grid_key(lat0, lon0, t: datetime | None):
    """Which grid a radar's scan at t (None: now) uses: (lat, lon, the hour nearest t)."""
    lat0, lon0 = canonical(lat0, lon0)
    t = (t or datetime.now(timezone.utc)).astimezone(timezone.utc)
    hour = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    return (round(lat0, 3), round(lon0, 3), hour)


def grid_token(lat0, lon0, t: datetime | None):
    """What a scan's precipitation type is made from, for its image's cache key: it changes only when that scan's
    own grid arrives (or, after a failure, when it's time to try again), so a grid for another hour or for the
    freezing line no longer makes every scan's image again."""
    key = grid_key(lat0, lon0, t)
    with _LOCK:
        g = _GRIDS.get(key)
        if g is not None:
            return ("grid", id(g))
        failed = _FAILED.get(key)
    if failed is not None and time.time() - failed < 300:
        return ("failed", failed)
    return None


def cached_grid(lat0, lon0, t: datetime | None):
    """The grid for (lat0, lon0) at t if it's already here (never downloads)."""
    key = grid_key(lat0, lon0, t)
    with _LOCK:
        g = _GRIDS.get(key)
        if g is not None:
            _GRIDS.move_to_end(key)
        return g


_INFLIGHT: dict = {}                # key -> Event: a grid being fetched (others asking for it wait for that one)


def surface_grid(lat0, lon0, t: datetime | None, wait=True):
    """The HRRR surface grid for the hour of t (None: now) around (lat0, lon0); None if it can't be had."""
    t = (t or datetime.now(timezone.utc)).astimezone(timezone.utc)
    lat0, lon0 = canonical(lat0, lon0)          # (everyone asking for a radar shares its grids)
    key = grid_key(lat0, lon0, t)
    hour = key[2]
    with _LOCK:
        g = _GRIDS.get(key)
        if g is not None:
            _GRIDS.move_to_end(key)
            return g
        if time.time() - _FAILED.get(key, 0) < 300:
            return None
        busy = _INFLIGHT.get(key)
        if busy is None and wait:
            _INFLIGHT[key] = threading.Event()
    if not wait:
        if busy is None:
            threading.Thread(target=surface_grid, args=(lat0, lon0, t), daemon=True).start()
        return None
    if busy is not None:
        # the same grid is on its way for someone else (the freezing line and every scan's precipitation type
        # ask at once): wait for that download rather than starting another
        busy.wait(120)
        with _LOCK:
            return _GRIDS.get(key)
    try:
        return _fetch_surface_grid(lat0, lon0, t, key, hour)
    finally:
        with _LOCK:
            ev = _INFLIGHT.pop(key, None)
        if ev is not None:
            ev.set()


def _fetch_surface_grid(lat0, lon0, t, key, hour):
    m = models.MODELS["hrrr"]
    last = None
    if hour < HRRR_START:                   # before the HRRR archive: nothing to ask for
        with _LOCK:
            _FAILED[key] = time.time()
        return None
    for run, fh in _hours_for(t):
        try:
            rows = models.get_idx(m, run, fh)
        except Exception as exc:
            last = exc
            if _unreachable(exc):           # offline or the server is down: the other hours won't come either
                break
            continue
        picks = {}
        for name, var in (("crain", "CRAIN"), ("csnow", "CSNOW"), ("cicep", "CICEP"), ("cfrzr", "CFRZR"),
                          ("t2", "TMP"), ("td2", "DPT")):
            lev = "2 m above ground" if var in ("TMP", "DPT") else "surface"
            e = models.find_entry(rows, var, lev, "fcst") or models.find_entry(rows, var, lev, "any")
            if e is not None:
                picks[name] = e
        if "t2" not in picks:
            continue
        try:
            models.fetch_entries(m, run, fh, list(picks.values()))     # neighbours in the file: one request
            grids = {k: models._decoded(m, run, fh, e) for k, e in picks.items()}
        except Exception as exc:
            last = exc
            continue
        g0 = grids["t2"]
        lat, lon = _square(lat0, lon0)
        rc = g0.index(lat, lon)
        r = np.rint(rc[0]).astype(np.int64)
        c = np.rint(rc[1]).astype(np.int64)
        ok = (r >= 0) & (r < g0.nj) & (c >= 0) & (c < g0.ni)

        def samp(name):
            if name not in grids:
                return None
            out = np.full(r.shape, np.nan, np.float32)
            out[ok] = grids[name].values[r[ok], c[ok]]
            return out
        t2 = samp("t2")
        flags = {k: samp(k) for k in ("crain", "csnow", "cicep", "cfrzr")}
        codes = classify(t2, samp("td2"), flags, 2 * PTYPE_HALF_KM / PTYPE_N)
        t2f = ((t2 - 273.15) * 1.8 + 32.0).astype(np.float32)
        label = f"HRRR {run:%HZ}" + (" analysis" if fh == 0 else f" +{fh} h")
        g = SurfaceGrid(codes, t2f, run + timedelta(hours=fh), PTYPE_HALF_KM, (lat0, lon0), label)
        with _LOCK:
            _GRIDS[key] = g
            while len(_GRIDS) > GRIDS_KEPT:
                _GRIDS.popitem(last=False)
            VERSION[0] += 1
        return g
    with _LOCK:
        _FAILED[key] = time.time()
    if last is not None:
        print("precipitation type:", last)
    return None


def _square(lat0, lon0, half=PTYPE_HALF_KM, n=PTYPE_N):
    step = 2 * half / n
    c = -half + step * (np.arange(n) + 0.5)
    x, y = np.meshgrid(c, c[::-1])
    return aeqd_inverse(x, y, lat0, lon0)


def ptype_values(ref, az_deg, first_gate, gate_km, elev_deg, grid: SurfaceGrid | None):
    """Reflectivity (dBZ) coded by type for the PTYPE colour table: 100 x type + dBZ (5 dBZ and up)."""
    ref = np.asarray(ref, np.float32)
    out = np.full(ref.shape, np.nan, np.float32)
    ok = np.isfinite(ref) & (ref >= 5)
    if grid is None:
        out[ok] = ref[ok]
        return out
    rng = first_gate + np.arange(ref.shape[1]) * gate_km
    s = rng * np.cos(np.radians(elev_deg))
    a = np.radians(np.asarray(az_deg, np.float64))[:, None]
    x = s[None, :] * np.sin(a)
    y = s[None, :] * np.cos(a)
    codes = grid.lookup(x, y).astype(np.float32)
    codes = np.where(codes < 0, 0, codes)
    out[ok] = 100.0 * codes[ok] + np.clip(ref[ok], 5, 99)
    return out


# --------------------------------------------------------------------------- the freezing line
LINE_LODS_KM = (0.0, 0.3, 0.6, 1.2, 2.4)    # the line simplified this much (km) for zoomed-out views


class FreezingLines:
    """The 32 °F line of one grid, in world km (radar-centred): each level of detail is [(points, bounds)]."""

    def __init__(self, lods, labels):
        self.lods = lods                # [(tolerance km, longest segment km, [(N x 2 array, (x0, y0, x1, y1))])]
        self.labels = labels            # [(x, y)]: where "32°F" goes (the middle of each long stretch)

    def for_scale(self, scale):
        """The simplest level that still looks the same at this zoom (px per km): within about half a pixel."""
        want = 0.5 / max(scale, 1e-6)
        best = self.lods[0]
        for lod in self.lods:
            if lod[0] <= want:
                best = lod
        return best


def freezing_lines(g: SurfaceGrid) -> FreezingLines:
    """The grid's 32 °F contours, made once per grid (on a worker thread) rather than while drawing."""
    from skimage import measure
    v = np.nan_to_num(g.t2f, nan=60.0)
    n = v.shape[0]
    cell = 2 * g.half_km / n
    raw = []
    for c in measure.find_contours(v, 32.0):
        if len(c) < 6:
            continue
        x = -g.half_km + (c[:, 1] + 0.5) * cell
        y = g.half_km - (c[:, 0] + 0.5) * cell
        raw.append(np.stack([x, y], 1))
    lods = []
    for tol in LINE_LODS_KM:
        items, longest = [], 0.0
        for pts in raw:
            q = pts if tol == 0 else _decimate(pts, tol)
            if len(q) < 2:
                continue
            longest = max(longest, float(np.hypot(*np.diff(q, axis=0).T).max()))
            items.append((q, (float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()),
                              float(q[:, 1].max()))))
        lods.append((tol, longest, items))
    labels = [(float(p[len(p) // 2, 0]), float(p[len(p) // 2, 1])) for p in raw if len(p) > 40]
    return FreezingLines(lods, labels)


def _decimate(pts, tol):
    """The line with the points that lie (nearly) on the way between their neighbours dropped: it stays within
    about tol (km) of the original. A few vectorised passes, each dropping every other such point: skimage's
    approximate_polygon (Douglas-Peucker, in Python) took about a second for a real grid's line, holding up the
    whole program while it ran."""
    step = tol / 2.0                       # (errors add up a little over the passes)
    for _ in range(5):
        if len(pts) < 4:
            break
        a, b, c = pts[:-2], pts[1:-1], pts[2:]
        ac, ab = c - a, b - a
        # distance from b to the segment a-c (not the whole line through them: a spike doubling back would look flat)
        u = np.clip((ab * ac).sum(1) / ((ac * ac).sum(1) + 1e-12), 0.0, 1.0)
        dist = np.hypot(*(ab - u[:, None] * ac).T)
        drop = dist < step
        drop[1::2] = False                 # never two neighbours in one pass
        if not drop.any():
            break
        pts = pts[np.concatenate([[True], ~drop, [True]])]
    return pts


def _visible_runs(pts, bounds, box):
    """The parts of a line inside box (x0, y0, x1, y1), each with one point past either end."""
    x0, y0, x1, y1 = box
    if bounds[0] >= x0 and bounds[2] <= x1 and bounds[1] >= y0 and bounds[3] <= y1:
        return [pts]
    x, y = pts[:, 0], pts[:, 1]
    inside = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
    keep = inside.copy()
    keep[1:] |= inside[:-1]
    keep[:-1] |= inside[1:]
    idx = np.flatnonzero(keep)
    if len(idx) < 2:
        return []
    return [pts[run] for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(run) >= 2]


class FreezingLineOverlay(BackgroundLayer):
    """The HRRR's 32 °F line (2 m) for the hour of the scan on screen."""
    title = "Freezing line"

    def __init__(self, settings, view, time_fn, parent=None):
        super().__init__(settings, parent)
        self.view = view
        self.time_fn = time_fn
        self.grid = None
        self.lines = None              # FreezingLines of self.grid
        self._pic = PictureCache(self.changed.emit)

    def enabled(self):
        return bool(self.settings["overlays"].get("freezing_line", False))

    def jobs(self):
        if not self.enabled():
            return []
        lat0, lon0 = self.view.lat0, self.view.lon0
        t = self.time_fn()
        want = grid_key(lat0, lon0, t)
        g = self.grid
        if g is not None and self.lines is not None and getattr(g, "_frz_key", None) == want:
            return []
        g = cached_grid(lat0, lon0, t)
        if g is not None and getattr(g, "_frz_lines", None) is not None:
            # a loop going back and forth over an hour: the other hour's line is already made
            self._set(g, want)
            self.changed.emit()
            return []

        def work():
            g2 = surface_grid(lat0, lon0, t)
            if g2 is None:
                raise RuntimeError("no HRRR temperatures for this hour yet")
            if getattr(g2, "_frz_lines", None) is None:
                g2._frz_lines = freezing_lines(g2)
            if grid_key(self.view.lat0, self.view.lon0, self.time_fn()) == want:
                self._set(g2, want)
        # (named by the hour: each hour's grid is fetched once, and a loop over two hours shows each its own)
        return [(f"frz {want}", work, 0)]

    def _set(self, g, key):
        g._frz_key = key
        self.lines = g._frz_lines
        self.grid = g

    def on_frame(self):
        if self.enabled():
            self.refresh()

    def paint(self, painter, vt, panel, view):
        g = self.grid                  # (its lines come with it: a worker swapping the grid can't mix two hours)
        lines = getattr(g, "_frz_lines", None)
        if not self.enabled() or lines is None or g.center != canonical(view.lat0, view.lon0):
            return
        ox, oy = self._offset(g, view)
        font = QFont(view.font_small)
        font.setBold(True)

        def draw(p, big):
            tol, longest, items = lines.for_scale(big.scale)
            box = big.world_bounds(pad=longest + 8.0 / big.scale)
            paths = []
            for pts, bounds in items:
                if bounds[2] < box[0] or bounds[0] > box[2] or bounds[3] < box[1] or bounds[1] > box[3]:
                    continue
                for run in _visible_runs(pts, bounds, box):
                    sx, sy = big.to_screen(run[:, 0] + ox, run[:, 1] + oy)
                    paths.append(qpath([np.stack([sx, sy], 1)]))
            p.setPen(QPen(QColor(255, 255, 255, 210), 4.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for path in paths:
                p.drawPath(path)
            p.setPen(QPen(QColor(40, 90, 255), 2.2, Qt.DashLine, Qt.RoundCap, Qt.RoundJoin))
            for path in paths:
                p.drawPath(path)
            x0, y0, x1, y1 = big.world_bounds()
            for x, y in lines.labels:
                x, y = x + ox, y + oy
                if x0 <= x <= x1 and y0 <= y <= y1:
                    sx, sy = big.to_screen(x, y)
                    view._halo_text(p, sx + 4, sy - 4, "32°F", QColor(130, 170, 255), font)
        self._pic.paint(painter, vt, (id(g), id(lines), font.key(), view.lat0, view.lon0), draw)

    @staticmethod
    def _offset(g, view):
        """Where the grid's centre is on the map, km (the site list's position vs the map's: usually 0)."""
        if g.center == (view.lat0, view.lon0):
            return 0.0, 0.0
        from ..products.geometry import aeqd_forward
        x, y = aeqd_forward(g.center[0], g.center[1], view.lat0, view.lon0)
        return float(x), float(y)

    def caption(self):
        if not self.enabled() or self.grid is None:
            return None
        return f"Freezing line · {self.grid.source}"

    def hover(self, x, y, tol):
        g = self.grid
        if not self.enabled() or g is None:
            return None
        n = g.t2f.shape[0]
        ox, oy = self._offset(g, self.view)
        x, y = x - ox, y - oy
        c = int((x + g.half_km) / (2 * g.half_km) * n)
        r = int((g.half_km - y) / (2 * g.half_km) * n)
        if not (0 <= r < n and 0 <= c < n):
            return None
        v = float(g.t2f[r, c])
        if abs(v - 32.0) > 1.0:
            return None
        return f"Freezing line (32 °F at 2 m)\n{g.source}, valid {g.valid:%H:%MZ}"


# --------------------------------------------------------------------------- snowfall analysis (NOHRSC)
NOHRSC = "https://www.nohrsc.noaa.gov/snowfall_v2/data/"
SNOW_FILE = re.compile(r"sfav2_CONUS_(\d+)h_(\d{10})(?:_grid184)?\.grb2")


def snowfall_files(month_html: str, hours: int) -> list:
    """[(valid time, file name)] of an NOHRSC month listing for one accumulation period, oldest first."""
    out = {}
    for m in SNOW_FILE.finditer(month_html):
        if int(m.group(1)) != hours:
            continue
        t = datetime.strptime(m.group(2), "%Y%m%d%H").replace(tzinfo=timezone.utc)
        name = m.group(0)
        if t not in out or "grid184" in name:            # prefer the 2.5 km NDFD-grid version
            out[t] = name
    return sorted(out.items())


class SnowfallOverlay(BackgroundLayer):
    """NOHRSC snowfall over the last 24 / 48 / 72 hours, shaded over the map."""
    title = "Snowfall"

    def __init__(self, settings, view, time_fn, parent=None):
        super().__init__(settings, parent)
        self.view = view
        self.time_fn = time_fn
        self.raster = None
        self._loaded = None

    def enabled(self):
        return bool(self.settings["overlays"].get("snowfall", False))

    def hours(self):
        h = int(self.settings["snowfall_hours"] or 24)
        return h if h in (24, 48, 72) else 24

    def jobs(self):
        if not self.enabled():
            return []
        t = (self.time_fn() or datetime.now(timezone.utc)).astimezone(timezone.utc)
        hours = self.hours()
        lat0, lon0 = self.view.lat0, self.view.lon0
        want = (hours, round(lat0, 3), round(lon0, 3), t.strftime("%Y%m%d%H") if self.time_fn() else "live")
        if want == self._loaded:
            return []

        def work():
            from ..data import aws
            files = []
            for month in sorted({t.strftime("%Y%m"), (t - timedelta(days=4)).strftime("%Y%m")}):
                r = aws.session().get(NOHRSC + month + "/", timeout=30)
                if r.status_code == 200:
                    files += snowfall_files(r.text, hours)
            files = [f for f in sorted(files) if f[0] <= t + timedelta(minutes=30)]
            if not files:
                raise RuntimeError(f"no {hours}-hour snowfall analysis found for {t:%d %b}")
            valid, name = files[-1]
            month = valid.strftime("%Y%m")
            raw = models._cached("nohrsc_" + name, lambda: aws.session().get(f"{NOHRSC}{month}/{name}",
                                                                             timeout=60).content)
            g = grib2.decode(raw)
            from . import georaster
            half, n = 700.0, 700
            lat, lon = georaster.aeqd_grid(lat0, lon0, half, n)
            v = g.sample(lat, lon, bilinear=True)
            if np.nanmax(np.nan_to_num(v, nan=0.0), initial=0.0) < 5.0:        # metres -> inches
                v = v * 39.3701
            else:
                v = v / 2.54 if np.nanmax(v) > 200 else v
            v = np.where(v >= 0.1, v, np.nan).astype(np.float32)
            img = georaster.to_qimage(georaster.colorize(v, models.SNOW_STOPS))
            ras = georaster.Raster(img, half, (lat0, lon0), valid, f"{hours}-hour snowfall", v)
            self.raster = ras
            self._loaded = want
        return [("snow", work, 1800)]

    def on_frame(self):
        if self.enabled():
            self.refresh()

    def paint(self, painter, vt, panel, view):
        r = self.raster
        if not self.enabled() or r is None or r.center != (view.lat0, view.lon0):
            return
        r.paint(painter, vt, 0.75, smooth=True)

    def caption(self):
        r = self.raster
        if not self.enabled() or r is None:
            return None
        return f"Snowfall, {r.label} to {r.time:%d %b %HZ} (NOHRSC)"

    def hover(self, x, y, tol):
        r = self.raster
        if not self.enabled() or r is None:
            return None
        v = r.value_at(x, y)
        if v is None:
            return None
        return f"Snowfall: {v:.1f} in ({r.label} to {r.time:%d %b %HZ}, NOHRSC analysis)"
