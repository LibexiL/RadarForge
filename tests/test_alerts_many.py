import json
import threading

import numpy as np
import pytest

from radarforge.features import warning_shapes as WS
from radarforge.features import warnings_feed as WF
from radarforge.features import zones as Z

SQUARE = [[-150.0, 61.0], [-149.0, 61.0], [-149.0, 62.0], [-150.0, 62.0], [-150.0, 61.0]]
NEXT = [[-149.0, 61.0], [-148.0, 61.0], [-148.0, 62.0], [-149.0, 62.0], [-149.0, 61.0]]      # shares an edge


def _wavy(edge):
    """A shared border with lots of detail, as zone files have."""
    t = np.linspace(0, 1, 2000)
    return np.c_[np.full_like(t, edge) + 0.01 * np.sin(t * 90), 61.0 + t]


class FakeResp:
    def __init__(self, js, status=200):
        self._js, self.status_code = js, status
        self.content = json.dumps(js).encode()

    def json(self):
        return self._js

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, zones):
        self.zones, self.asked = zones, []
        self.lock = threading.Lock()

    def get(self, url, **_k):
        with self.lock:
            self.asked.append(url)
        g = self.zones.get(url.rsplit("/", 1)[-1])
        return FakeResp({"type": "Feature", "geometry": g}) if g else FakeResp({}, 404)


def test_zone_outlines_keep_shared_borders_identical():
    border = _wavy(-149.0)
    left = np.vstack([[[-150.0, 61.0]], border, [[-150.0, 62.0]]])
    right = np.vstack([border[::-1], [[-148.0, 61.0]], [[-148.0, 62.0]]])
    a = Z.rings_of({"type": "Polygon", "coordinates": [left.tolist()]})[0]
    b = Z.rings_of({"type": "Polygon", "coordinates": [right.tolist()]})[0]
    assert len(a) < len(left)                                      # simplified ...
    sa = {tuple(np.round(p, 6)) for p in a}
    sb = {tuple(np.round(p, 6)) for p in b}
    shared = sa & sb
    assert len(shared) > 100                                       # ... the same way on both sides of the border
    path = WS.qpath([a, b], close=True).simplified()               # so they merge without slivers
    assert len(path.toSubpathPolygons()) == 1


def test_only_nws_zone_links_are_fetched():
    assert Z.zone_id("https://api.weather.gov/zones/forecast/AKZ808") == "forecast_AKZ808"
    assert Z.zone_id("https://api.weather.gov/zones/marine/PKZ410") == "marine_PKZ410"
    assert Z.zone_id("https://api.weather.gov/zones/county/AKC020") is None        # counties come from the map
    assert Z.zone_id("https://example.com/zones/forecast/AKZ808") is None
    assert Z.zone_id("https://api.weather.gov/zones/forecast/AKZ808/../x") is None


def test_zone_shapes_fetch_once_then_come_from_disk(tmp_path):
    sess = FakeSession({"AKZ101": {"type": "Polygon", "coordinates": [SQUARE]},
                        "AKZ102": {"type": "Polygon", "coordinates": [NEXT]}})
    done = threading.Event()
    calls = []
    zs = Z.ZoneShapes(tmp_path, on_loaded=lambda: (calls.append(1), done.set()), session=sess)
    urls = ["https://api.weather.gov/zones/forecast/AKZ101", "https://api.weather.gov/zones/forecast/AKZ102"]
    assert zs.rings_for(urls) is None                              # not yet: fetched in the background
    assert done.wait(10)
    zs._pool.shutdown(wait=True)
    assert calls == [1]                                            # one notice for the burst
    rings = zs.rings_for(urls)
    assert rings is not None and len(rings) == 2
    assert sorted(sess.asked) == sorted(urls)
    again = Z.ZoneShapes(tmp_path, session=FakeSession({}))        # a new run: from disk, no requests
    assert again.rings_for(urls) is not None and again._session.asked == []
    assert zs.rings_for(urls + ["https://api.weather.gov/zones/county/AKC020"]) is None


def test_failed_zones_fall_back_to_counties_and_arent_hammered(tmp_path):
    sess = FakeSession({})
    zs = Z.ZoneShapes(tmp_path, session=sess)
    url = "https://api.weather.gov/zones/forecast/AKZ999"
    assert zs.rings_for([url]) is None
    zs._pool.shutdown(wait=True)
    zs._pool = type(zs._pool)(max_workers=1)
    assert zs.rings_for([url]) is None and len(sess.asked) == 1    # not asked again within the hour


def _alert_json(zones=None, same=("002020",)):
    return {"features": [{"geometry": None, "properties": {
        "event": "Winter Storm Warning", "id": "w1", "sent": "2026-12-21T20:00:00Z", "expires": "2026-12-23T06:00:00Z",
        "senderName": "NWS Anchorage AK", "parameters": {}, "geocode": {"SAME": list(same)},
        "affectedZones": zones or []}}]}


def test_zone_alerts_use_the_zones_when_known_and_counties_until_then():
    county = np.array([[-152.0, 60.0], [-147.0, 60.0], [-147.0, 63.0], [-152.0, 63.0]])
    polys = {2020: [county]}
    urls = ["https://api.weather.gov/zones/forecast/AKZ101"]
    waiting = WF.parse_live_alerts(_alert_json(urls), polys, lambda u: None)
    assert len(waiting) == 1 and np.allclose(waiting[0].rings[0], county)
    zoned = WF.parse_live_alerts(_alert_json(urls), polys, lambda u: [np.array(SQUARE)])
    assert np.allclose(zoned[0].rings[0], SQUARE)


def test_unchanged_feeds_come_back_as_the_same_object(monkeypatch):
    js = _alert_json()
    monkeypatch.setattr(WF.requests, "get", lambda *a, **k: FakeResp(js))
    WF._LAST_RAW.clear()
    first = WF.fetch_live_json()
    assert WF.fetch_live_json() is first
    js2 = _alert_json(same=("002090",))
    monkeypatch.setattr(WF.requests, "get", lambda *a, **k: FakeResp(js2))
    assert WF.fetch_live_json() is not first


def test_new_alert_types_are_kept():
    js = {"features": [{"geometry": {"type": "Polygon", "coordinates": [SQUARE]}, "properties": {
        "event": ev, "id": ev, "sent": "2026-12-21T20:00:00Z", "expires": "2026-12-22T20:00:00Z", "parameters": {}}}
        for ev in ("Freeze Watch", "Heavy Freezing Spray Warning", "Avalanche Warning", "Typhoon Warning",
                   "Freezing Fog Advisory")]}
    got = WF.parse_live_alerts(js, {})
    assert sorted(a.event for a in got) == sorted(f["properties"]["event"] for f in js["features"])
    assert {a.variant for a in got} == {"FZA", "UPW", "AVW", "TYW", "ZFY"}


def test_clipping_keeps_exactly_the_part_on_screen():
    a = np.linspace(0, 2 * np.pi, 300, endpoint=False)
    r = 50 + 30 * np.sin(7 * a)
    poly = np.c_[r * np.cos(a), r * np.sin(a)]
    box = (-20, -70, 60, 10)
    cp = WS.clip_polygon(poly, box)
    assert len(cp) and (cp[:, 0] >= box[0] - 1e-9).all() and (cp[:, 0] <= box[2] + 1e-9).all()
    assert (cp[:, 1] >= box[1] - 1e-9).all() and (cp[:, 1] <= box[3] + 1e-9).all()
    rng = np.random.default_rng(1)
    px, py = rng.uniform(box[0], box[2], 4000), rng.uniform(box[1], box[3], 4000)
    assert (WS.points_in_ring(px, py, poly) == WS.points_in_ring(px, py, cp)).mean() > 0.995
    assert len(WS.clip_polygon(poly, (200, 200, 300, 300))) == 0
    assert WS.clip_polygon(poly, (-200, -200, 200, 200)).shape == poly.shape
    runs = WS.clip_runs([np.vstack([poly, poly[:1]])], box)
    assert runs and all(len(rn) >= 2 for rn in runs) and sum(len(rn) for rn in runs) < len(poly)


def test_fast_hit_tests_agree_with_the_simple_ones():
    rng = np.random.default_rng(4)
    for _ in range(20):
        n = rng.integers(5, 60)
        ang = np.sort(rng.uniform(0, 2 * np.pi, n))
        rad = rng.uniform(5, 20, n)
        poly = np.c_[rad * np.cos(ang), rad * np.sin(ang)] + rng.uniform(-10, 10, 2)
        x, y = rng.uniform(-30, 30, 300), rng.uniform(-30, 30, 300)
        slow = []
        for xi, yi in zip(x, y):
            xs, ys = poly[:, 0], poly[:, 1]
            j, c = len(xs) - 1, False
            for i in range(len(xs)):
                if ((ys[i] > yi) != (ys[j] > yi)) and (xi < (xs[j] - xs[i]) * (yi - ys[i]) / (ys[j] - ys[i] + 1e-12)
                                                       + xs[i]):
                    c = not c
                j = i
            slow.append(c)
        assert (WS.points_in_ring(x, y, poly) == np.array(slow)).all()
        assert all(WS._inside(xi, yi, poly) == s for xi, yi, s in zip(x[:40], y[:40], slow[:40]))


@pytest.fixture
def overlay(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from radarforge import config
    from radarforge.features.warnings import WarningsOverlay
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    return WarningsOverlay(config.Settings(tmp_path / "settings.json"), lambda: {})


def test_the_same_alerts_again_change_nothing(overlay):
    ring = np.array(SQUARE)
    a = WF.Alert("Winter Storm Warning", [ring], "h", None, None, uid="u1")
    overlay._full = [a]
    assert overlay._combine() is True
    ver = overlay._ver
    overlay._full = [WF.Alert("Winter Storm Warning", [ring], "h", None, None, uid="u1")]
    assert overlay._combine() is False and overlay._ver == ver
    overlay._full = [WF.Alert("Winter Storm Warning", [ring, ring + 1], "h", None, None, uid="u1")]  # zones came in
    assert overlay._combine() is True


def test_flash_frames_only_redraw(overlay):
    got = {"changed": 0, "redraw": 0}
    overlay.changed.connect(lambda: got.__setitem__("changed", got["changed"] + 1))
    overlay.redraw.connect(lambda: got.__setitem__("redraw", got["redraw"] + 1))
    overlay._flash = {("X", "WS", "W", 1): (0.0, 1e12)}
    overlay._flash_tick()
    assert got == {"changed": 0, "redraw": 1}


def test_merged_outlines_drop_slivers_between_counties():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    left = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])
    right = np.array([[10.05, 0.0], [20.0, 0.0], [20.0, 10.0], [10.05, 10.0]])    # a 50 m gap between them
    island = np.array([[30.0, 3.0], [30.8, 3.0], [30.8, 4.0], [30.0, 4.0]])         # small, but real
    runs = WS.merged_outline([left, right, island])
    widths = []
    for p in runs:
        area = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
        widths.append(area)
    assert len(runs) == 2 and min(widths) > 0.5                    # the island stays; no 50 m sliver
