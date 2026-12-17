"""1.33.0: map layers drawn once and reused (freezing line, placefiles, lightning, reports...), the freezing line
following the loop's hour, one HRRR download per grid, and failed archive downloads not retried every scan."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from radarforge.render.glview import ViewTransform
from radarforge.render.picture_cache import PictureCache


@pytest.fixture(scope="module", autouse=True)
def app():
    return QApplication.instance() or QApplication([])


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def _paint(pic, vt, key, draw, w=400, h=300):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    try:
        pic.paint(p, vt, key, draw)
    finally:
        p.end()
    return img


# --------------------------------------------------------------------------- the picture cache
def test_picture_is_stamped_slid_stretched_and_redrawn():
    redraws = []
    pic = PictureCache(lambda: redraws.append(1))
    calls = []

    def draw(p, big):
        calls.append(big.world_bounds())
    rect = QRectF(0, 0, 400, 300)
    vt = ViewTransform(rect, 0.0, 0.0, 2.0)
    _paint(pic, vt, "k", draw)
    assert len(calls) == 1
    x0, y0, x1, y1 = calls[0]                     # drawn a quarter of the view past each side
    assert (x1 - x0) == pytest.approx(400 * 1.5 / 2.0) and (y1 - y0) == pytest.approx(300 * 1.5 / 2.0)
    _paint(pic, vt, "k", draw)                     # the same view again (a loop playing): stamped
    _paint(pic, ViewTransform(rect, 20.0, -10.0, 2.0), "k", draw)       # panned 40 px: slid, not drawn
    assert len(calls) == 1
    _paint(pic, ViewTransform(rect, 200.0, 0.0, 2.0), "k", draw)        # panned past the margin: drawn
    assert len(calls) == 2
    _paint(pic, ViewTransform(rect, 200.0, 0.0, 2.0), "other", draw)    # what it shows changed: drawn
    assert len(calls) == 3
    _paint(pic, ViewTransform(rect, 200.0, 0.0, 2.4), "other", draw)    # zooming: stretched for now
    assert len(calls) == 3
    time.sleep(PictureCache.SETTLE_S + 0.05)
    QApplication.processEvents()
    assert redraws                                 # asked for the map to be drawn again once zooming paused
    _paint(pic, ViewTransform(rect, 200.0, 0.0, 2.4), "other", draw)
    assert len(calls) == 4                         # ... and then drawn sharp
    _paint(pic, ViewTransform(rect, 200.0, 0.0, 20.0), "other", draw)   # a big jump in zoom: drawn at once
    assert len(calls) == 5


def test_panels_of_different_sizes_keep_their_own_pictures():
    pic = PictureCache(lambda: None)
    n = []

    def draw(p, big):
        n.append(1)
    a = ViewTransform(QRectF(0, 0, 400, 300), 0.0, 0.0, 2.0)
    b = ViewTransform(QRectF(0, 0, 200, 300), 0.0, 0.0, 2.0)
    for _ in range(3):
        _paint(pic, a, "k", draw)
        _paint(pic, b, "k", draw, w=200)
    assert len(n) == 2                             # (one slot for both used to make them redraw each other)


# --------------------------------------------------------------------------- the freezing line
def _grid(center, t, offset=0.0):
    from radarforge.features.winter import SurfaceGrid
    n = 120
    y = np.linspace(1, -1, n)[:, None] * np.ones((1, n))
    t2f = (32.0 + 20.0 * y + offset).astype(np.float32)      # 32 °F across the middle (shifted by offset)
    return SurfaceGrid(np.zeros((n, n), np.int8), t2f, t, 480.0, center, f"HRRR test {offset}")


class _View:
    lat0, lon0 = 35.3, -97.3

    def __init__(self):
        from PySide6.QtGui import QFont
        self.font_small = QFont()
        self.texts = []

    def _halo_text(self, painter, x, y, text, color=None, font=None):
        self.texts.append(text)


def test_freezing_lines_simplified_for_the_zoom():
    from radarforge.features import winter
    g = _grid((35.3, -97.3), utc(2026, 12, 16, 18))
    lines = winter.freezing_lines(g)
    raw = lines.lods[0][2]
    assert len(raw) == 1 and abs(raw[0][0][:, 1]).max() < 10        # one line, along y = 0 km
    assert lines.for_scale(100.0)[0] == 0.0                         # zoomed right in: every point
    assert lines.for_scale(0.5)[0] == 0.6                           # zoomed out: simplified
    assert len(lines.lods[-1][2][0][0]) < len(raw[0][0])


def test_freezing_line_follows_the_loop_hour_and_is_drawn_once(monkeypatch):
    from radarforge.features import winter
    s = {"overlays": {"freezing_line": True}}
    view = _View()
    t = {"now": utc(2026, 12, 16, 18, 10)}
    fetched = []

    def fake(lat0, lon0, when, wait=True):
        key = winter.grid_key(lat0, lon0, when)
        fetched.append(key[2])
        g = _grid((lat0, lon0), key[2], offset=key[2].hour - 18)
        with winter._LOCK:
            winter._GRIDS[key] = g
        return g
    monkeypatch.setattr(winter, "surface_grid", fake)
    winter._GRIDS.clear()
    ov = winter.FreezingLineOverlay(s, view, lambda: t["now"])

    def run_jobs():
        for _name, fn, _period in ov.jobs():
            fn()
    run_jobs()
    g18 = ov.grid
    assert g18 is not None and g18.valid.hour == 18 and fetched == [g18.valid]
    t["now"] = utc(2026, 12, 16, 18, 50)                             # the loop reaches the next hour
    run_jobs()
    assert ov.grid.valid.hour == 19
    t["now"] = utc(2026, 12, 16, 18, 12)                             # ... and comes round again
    assert ov.jobs() == [] and ov.grid is g18                        # already here: no download, no wait
    assert len(fetched) == 2
    vt = ViewTransform(QRectF(0, 0, 400, 300), 0.0, 0.0, 0.5)
    for _ in range(3):
        img = QImage(400, 300, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        ov.paint(p, vt, None, view)
        p.end()
    assert ov._pic.renders == 1                                      # drawn once, then stamped
    assert img.pixelColor(200, 150).alpha() > 0 or img.pixelColor(200, 149).alpha() > 0   # the line, mid-view


def test_one_hrrr_download_per_grid(monkeypatch):
    from radarforge.features import winter
    calls = []
    gate = threading.Event()

    def slow_fetch(lat0, lon0, t, key, hour):
        calls.append(key)
        gate.wait(5)
        g = _grid((lat0, lon0), hour)
        with winter._LOCK:
            winter._GRIDS[key] = g
        return g
    monkeypatch.setattr(winter, "_fetch_surface_grid", slow_fetch)
    winter._GRIDS.clear()
    winter._FAILED.clear()
    t = utc(2026, 12, 16, 18)
    out = []
    threads = [threading.Thread(target=lambda: out.append(winter.surface_grid(35.0, -97.0, t))) for _ in range(4)]
    for th in threads:
        th.start()
    time.sleep(0.3)
    gate.set()
    for th in threads:
        th.join(5)
    assert len(calls) == 1                         # the freezing line and every scan's PTYPE asked at once
    assert len(out) == 4 and all(g is out[0] for g in out)


# --------------------------------------------------------------------------- placefiles
PF = """Title: test
Threshold: 999
Color: 255 0 0
Line: 2, 0, "near"
 35.30, -97.30
 35.40, -97.20
End:
Threshold: 50
Line: 2, 0, "only zoomed in"
 35.31, -97.31
 35.35, -97.25
End:
Threshold: 999
TimeRange: 2026-12-16T18:00:00Z 2026-12-16T18:30:00Z
Line: 2, 0, "early"
 35.32, -97.32
 35.36, -97.26
End:
TimeRange: 2026-12-16T18:30:00Z 2026-12-16T19:00:00Z
Line: 2, 0, "late"
 35.33, -97.33
 35.37, -97.27
End:
"""


def test_placefile_picks_the_same_items_and_draws_once(monkeypatch):
    from radarforge.features import placefile as pfm

    class S(dict):
        def save(self):
            pass
    s = S(placefiles=[{"url": "test://pf", "enabled": True, "below": False}])
    m = pfm.PlacefileManager(s)
    pf = pfm.parse_placefile(PF, "test://pf")
    assert [it.hover for it in pf.items] == ["near", "only zoomed in", "early", "late"]
    m.files["test://pf"] = pf
    view = _View()

    def shown(km_across, t):
        m.frame_time = t
        vt = ViewTransform(QRectF(0, 0, 400, 300), 0.0, 0.0, 400 / km_across)
        return [it.hover for _pf, it in m._visible_items(vt, view)]
    assert shown(500, None) == ["near", "early", "late"]                   # zoomed out: threshold 50 nm hides one
    assert shown(60, None) == ["near", "only zoomed in", "early", "late"]
    assert shown(60, utc(2026, 12, 16, 18, 10)) == ["near", "only zoomed in", "early"]
    assert shown(60, utc(2026, 12, 16, 18, 40)) == ["near", "only zoomed in", "late"]
    draws = []
    real = m._draw
    monkeypatch.setattr(m, "_draw", lambda *a: (draws.append(1), real(*a)))
    vt = ViewTransform(QRectF(0, 0, 400, 300), 0.0, 0.0, 400 / 60)

    def paint(t):
        m.frame_time = t
        img = QImage(400, 300, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        m.paint(p, vt, None, view)
        p.end()
    paint(utc(2026, 12, 16, 18, 10))
    paint(utc(2026, 12, 16, 18, 20))              # another scan, the same items apply: stamped
    assert len(draws) == 1
    paint(utc(2026, 12, 16, 18, 40))              # "late" now applies instead of "early": drawn again
    assert len(draws) == 2
    assert m.hover(0.0, 0.0, 30.0) is not None    # hovering still finds the lines near the radar


# --------------------------------------------------------------------------- archive downloads that fail
def test_failed_report_and_history_downloads_are_not_retried_every_scan(monkeypatch):
    from radarforge.features import warnings as W
    calls = {"lsr": 0, "hist": 0}

    def lsr(*a, **k):
        calls["lsr"] += 1
        raise OSError("offline")

    def hist(*a, **k):
        calls["hist"] += 1
        raise OSError("offline")
    monkeypatch.setattr(W, "fetch_lsr", lsr)
    monkeypatch.setattr(W, "fetch_alert_history", hist)

    class S(dict):
        def save(self):
            pass
    s = S(overlays={"warnings": True, "watches": True, "reports": True}, report_hours=3, report_types={},
          spotter_reports=False, warning_flash_s=0, warning_lines={}, warning_colors={})
    ov = W.WarningsOverlay(s, lambda: {})
    t0 = utc(2026, 12, 16, 18, 0)

    def play():                                    # a loop's six scans, 4 minutes apart (as _show_frame does)
        for i in range(6):
            t = t0 + timedelta(minutes=4 * i)
            ov.set_archive_time(t)
            ov.set_span(t0, t0 + timedelta(minutes=20), t0 + timedelta(minutes=20))
            for _ in range(200):
                if not ov._busy and not ov._hist_busy:
                    break
                time.sleep(0.01)
    play()
    first = dict(calls)
    assert first["lsr"] == 1 and 1 <= first["hist"] <= 2      # (the first scan's own span, then the loop's)
    play()
    play()
    assert calls == first                          # not asked again for every scan while it keeps failing


def test_unused_pictures_are_let_go():
    pic = PictureCache(lambda: None)
    for w in (400, 300, 200):                      # three layouts, one after another
        _paint(pic, ViewTransform(QRectF(0, 0, w, 300), 0.0, 0.0, 2.0), "k", lambda p, big: None, w=w)
    assert len(pic._slots) == 3
    now = __import__("time").monotonic()
    PictureCache.sweep(now + PictureCache.IDLE_S + 1)
    assert len(pic._slots) == 1                    # the newest stays (coming back after a pause)
    PictureCache.sweep(now + PictureCache.OFF_S + 1)
    assert len(pic._slots) == 0                    # the layer wasn't drawn for minutes (switched off)


def test_county_based_warnings_drawn_once_then_stamped():
    from radarforge.features import warnings as W

    class S(dict):
        def save(self):
            pass
    s = S(overlays={"warnings": True, "watches": True, "reports": False}, warning_types={}, warning_lines={},
          warning_colors={}, warning_flash_s=0, report_hours=3, report_types={})
    ov = W.WarningsOverlay(s, lambda: {})
    t = utc(2026, 12, 16, 18)
    ring = np.array([(-97.6, 35.0), (-97.0, 35.0), (-97.0, 35.6), (-97.6, 35.6), (-97.6, 35.0)])
    ov.alerts = [W.Alert("Winter Storm Warning", [ring], "x", t, t + timedelta(hours=12), uid="a")]
    view = _View()
    vt = ViewTransform(QRectF(0, 0, 400, 300), 0.0, 0.0, 2.0)

    def paint():
        img = QImage(400, 300, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        ov.paint(p, vt, None, view)
        p.end()
        return img
    img = paint()
    paint()
    assert ov._area_pic.renders == 1
    assert img.pixelColor(200, 150).alpha() > 0                 # the warning's shading, around the radar
    ov.alerts = ov.alerts + [W.Alert("Winter Weather Advisory", [ring + (1.0, 0.0)], "y", t, t, uid="b")]
    paint()
    assert ov._area_pic.renders == 2                             # another alert: drawn again


# --------------------------------------------------------------------------- 1.33.1: one grid per radar
def test_the_map_and_a_scan_file_share_a_radars_grid():
    from radarforge.data.sites import get_site
    from radarforge.features import winter
    site = get_site("KTLX")
    t = utc(2026, 12, 16, 20, 10)
    file_pos = (35.33305740356445, -97.27748107910156)              # KTLX's own files
    assert (round(site.lon, 3), round(file_pos[1], 3)) == (-97.278, -97.277)    # (rounded apart, they were 2 grids)
    assert winter.grid_key(*file_pos, t) == winter.grid_key(site.lat, site.lon, t)
    assert winter.canonical(10.0, 10.0) == (10.0, 10.0)             # nowhere near a radar: left as it is


def test_ptype_images_are_remade_only_for_their_own_grid(monkeypatch):
    from radarforge.features import winter
    from radarforge.products.engine import ProductEngine

    class F:
        site, time, uid, l2_rev = "KTLX", utc(2026, 12, 16, 20, 10), 1, 0

        def level2_if_ready(self):
            return None
    winter._GRIDS.clear()
    winter._FAILED.clear()
    e = ProductEngine.__new__(ProductEngine)
    k0 = ProductEngine._key(e, F(), "PTYPE", 0)
    site = (35.33336, -97.27776)

    def put(t):
        key = winter.grid_key(*site, t)
        with winter._LOCK:
            winter._GRIDS[key] = _grid(winter.canonical(*site), key[2])
            winter.VERSION[0] += 1
    put(utc(2026, 12, 16, 22))                                       # another hour (or the freezing line's)
    assert ProductEngine._key(e, F(), "PTYPE", 0) == k0              # this scan's image stays
    put(F.time)                                                      # its own hour's grid arrives
    assert ProductEngine._key(e, F(), "PTYPE", 0) != k0              # now it's made with it


def test_line_simplification_stays_close():
    from radarforge.features.winter import _decimate
    rng = np.random.default_rng(2)
    ang = np.cumsum(rng.normal(0, 0.5, 4000))
    pts = np.cumsum(np.stack([np.cos(ang), np.sin(ang)], 1) * 1.5, axis=0)     # a wiggly 1.5 km-step line
    for tol in (0.3, 1.2, 2.4):
        q = _decimate(pts, tol)
        assert len(q) < len(pts) and (q[0] == pts[0]).all() and (q[-1] == pts[-1]).all()
        a, b = q[:-1], q[1:]
        d = b - a
        u = np.clip(((pts[:, None, :] - a[None]) * d[None]).sum(2) / ((d ** 2).sum(1)[None] + 1e-12), 0, 1)
        err = np.sqrt(((pts[:, None, :] - (a[None] + u[..., None] * d[None])) ** 2).sum(2)).min(1).max()
        assert err <= tol * 1.1
