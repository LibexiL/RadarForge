import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timedelta, timezone

import numpy as np

from radarforge.features import warnings as W


def _alert(event, ring, variant=None, **kw):
    now = datetime.now(timezone.utc)
    a = W.Alert(event, [np.asarray(ring, float)], event.upper(), now - timedelta(minutes=5),
                now + timedelta(minutes=30), "Norman OK", "Cleveland, OK", [], event, variant, **kw)
    a.xy = [np.asarray(ring, float)]
    return a


def _overlay(alerts):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from radarforge.config import Settings
    st = Settings.__new__(Settings)
    st.data = {"overlays": {"warnings": True, "watches": True, "reports": True}, "warning_types": {},
               "report_types": {}, "warning_lines": {}, "warning_colors": {}, "warning_flash_s": 8}
    st.path = None
    o = W.WarningsOverlay(st, lambda: {})
    o._timer.stop()
    o.alerts, o.reports, o.mode, o.frame_time = alerts, [], "live", None
    o._ver += 1
    return o


def test_facts_and_motion():
    facts = W.live_facts({"maxHailSize": ["2.75"], "tornadoDetection": ["RADAR INDICATED"],
                          "maxWindGust": ["70 MPH"], "VTEC": ["x"]})
    assert ("Hail", "2.75 in") in facts and ("Tornado", "Radar indicated") in facts and ("Wind gusts", "70 mph") in facts
    assert W.storm_motion("2026-05-06T23:47:00-00:00...storm...229DEG...35KT...36.6,-97.31") == (229, 35)
    assert W.storm_motion("") is None
    js = {"report": {"text": "TORNADO WARNING..."}, "svs": [{"text": "SVS 1"}, {"text": "SVS 2"}]}
    txt = W.warning_text(js)
    assert txt.index("TORNADO WARNING") < txt.index("SVS 1") < txt.index("SVS 2")


def test_alerts_under_a_point():
    tor = _alert("Tornado Warning", [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], "TOR")
    watch = _alert("Tornado Watch", [(-50, -50), (50, -50), (50, 50), (-50, 50), (-50, -50)], "TOA")
    o = _overlay([watch, tor])
    assert o.alerts_at(5, 5, 0.5) == [tor, watch]                    # inside both: the warning first
    assert o.alerts_at(30, 30, 0.5) == [watch]
    assert o.alerts_at(5, 5, 0.5, inside=False) == []                # hover: only on an outline
    assert o.alerts_at(10.2, 5, 0.5, inside=False) == [tor]
    assert "Click the outline" in o.hover(10.2, 5, 0.5)
    assert o.hover(5, 5, 0.5) is None
    o.settings.data["overlays"]["watches"] = False                   # hidden: not clickable either
    assert o.alerts_at(30, 30, 0.5) == []


def test_panel_titles_and_text():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from radarforge.ui import info_panel as IP
    a = _alert("Tornado Warning", [(0, 0), (1, 0), (1, 1), (0, 0)], "TORP",
               info=dict(description="A TORNADO...", instruction="TAKE COVER NOW!", headline="PDS",
                         facts=[("Tornado", "Observed")], motion=(250, 20)))
    assert IP.alert_title(a) == "Tornado Warning – PDS"
    assert IP.alert_title(_alert("Tornado Emergency", [(0, 0), (1, 0), (1, 1)], "TORE")) == "Tornado Emergency"
    assert IP.compass(250 + 180) == "ENE" and IP.compass(0) == "N"

    from PySide6.QtWidgets import QWidget
    main = QWidget()                                  # with just what the panel uses
    main.warnings = _overlay([a])
    main.warnings.selected_uid = None
    main.warnings.color = lambda al: (255, 0, 255)
    main.view = type("V", (), {"update": lambda self: None})()
    p = IP.InfoPanel(main)
    p.show_items([dict(kind="alert", obj=a), dict(kind="report", obj=dict(kind="hail", magnitude="1.75 INCH",
                                                                           where="Moore, OK", remark="Golf balls"))])
    body = p.body.toPlainText()
    assert "TAKE COVER NOW!" in body and "toward the ENE at 23 mph" in body and "Observed" in body
    assert p.list.isVisible() and main.warnings.selected_uid == a.uid       # the warning is highlighted
    p.list.setCurrentRow(1)
    assert "Golf balls" in p.body.toPlainText() and p.windowTitle() == "Hail report (1.75 INCH)"
    assert main.warnings.selected_uid is None
    p.close()


def test_hover_summary_lists_reports_inside():
    tor = _alert("Tornado Warning", [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], "TORR",
                 info=dict(facts=[("Hail", "2.75 in")], motion=(250, 20)))
    o = _overlay([tor])
    o.reports = [dict(kind="tornado", xy=(5, 5), time=None), dict(kind="hail", magnitude="1.75 INCH", xy=(6, 6), time=None),
                 dict(kind="hail", magnitude="1.00 INCH", xy=(4, 4), time=None), dict(kind="hail", xy=(50, 50), time=None)]
    txt = o.summary(tor)
    assert txt.splitlines()[0] == "Tornado Warning – Reported"
    assert "Hail: 2.75 in" in txt and "Moving ENE at 23 mph" in txt
    assert "Storm reports inside: 2 hail (largest 1.75 in), 1 tornado" in txt


def test_links_are_clickable():
    from radarforge.ui.info_panel import linkify
    h = linkify("Web: https://example.com/a, b <x> www.chase.tv/live.")
    assert '<a href="https://example.com/a">https://example.com/a</a>,' in h
    assert '<a href="https://www.chase.tv/live">www.chase.tv/live</a>.' in h and "&lt;x&gt;" in h


def test_hover_box_waits_then_follows():
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from radarforge.render.glview import RadarView
    v = RadarView()
    v._set_hover("Tornado Warning", QPointF(10, 10))
    assert v._hover_box is None and v._hover_timer.isActive()          # waits for the mouse to rest
    v._show_hover_box()
    assert v._hover_box[0] == "Tornado Warning"
    v._set_hover("Severe Thunderstorm Warning", QPointF(30, 10))      # moving to another: at once
    assert v._hover_box[0] == "Severe Thunderstorm Warning" and v._hover_box[1].x() == 30
    v.hide_hover()
    assert v._hover_box is None and not v._hover_timer.isActive()


def test_hail_values_the_radar_did_not_compute_are_left_blank():
    import os
    from radarforge.data.level3 import read_level3
    path = os.path.join(os.path.dirname(__file__), "data", "KOUN_SDUS64_NHITLX_201305202016")
    hail = [g for g in read_level3(path).graphics if g["kind"] == "hail"]
    assert hail and all(g["posh"] is None or g["posh"] >= 0 for g in hail)
    assert any(g["posh"] is None for g in hail)                  # the -999s in the file
