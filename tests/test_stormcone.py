"""Storm track cones: quarter-hour marks, the fan's shape, towns inside it, NST motion."""
from datetime import datetime, timezone

import numpy as np

from radarforge.features import stormcone as sc


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def test_marks_on_the_quarter_hours():
    m = sc.marks(utc(2026, 12, 5, 19, 16))
    assert m == [14.0, 29.0, 44.0, 59.0]                      # 19:30, 19:45, 20:00, 20:15
    m = sc.marks(utc(2026, 12, 5, 19, 28))                    # 19:30 is too close: from 19:45
    assert m[0] == 17.0 and m[-1] <= sc.SPAN_MIN


def test_motion_speed_heading():
    uv = sc.motion([(0.0, 0.0), (5.0, 5.0), (10.0, 10.0)])    # 14.1 km in 30 min, to the NE
    assert abs(sc.speed_kmh(*uv) - 28.28) < 0.1
    assert abs(sc.heading(*uv) - 45.0) < 1e-6 and sc.compass(sc.heading(*uv)) == "NE"
    assert sc.motion([(0, 0)]) is None
    assert sc.speed_text(40.2336, "mi") == "25 mph" and sc.speed_text(37.04, "nm") == "20 kt"


def test_cone_shape_and_towns():
    cone = sc.cone_for(0.0, 0.0, (0.0, 0.5), utc(2026, 12, 5, 19, 16))   # due north, 30 km/h
    assert cone is not None and abs(cone.length - 0.5 * 59) < 1e-6
    assert cone.contains(0, 10) and cone.contains(4, 20) and not cone.contains(15, 10)
    assert not cone.contains(0, -2) and not cone.contains(0, 40)
    assert cone.near_centre(0.5, 15, 1.0) and not cone.near_centre(5, 15, 1.0)
    ch = cone.chords()
    assert len(ch) == 4 and ch[-1][1] is None                 # the last mark is the far arc
    xy = np.array([[0.0, 10.0], [8.0, 25.0], [15.0, 10.0], [0.0, -5.0], [0.5, 12.0]])
    towns = cone.towns(xy, np.array([5000, 5000, 5000, 5000, 500]), np.array(["A", "B", "C", "D", "tiny"]))
    assert [t[0] for t in towns] == ["A", "B"] and abs(towns[0][1] - 20.0) < 1e-6
    assert sc.cone_for(0, 0, (0.0, 0.05), utc(2026, 12, 5, 19, 16)) is None   # 3 km/h: no direction
