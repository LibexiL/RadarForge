import pathlib
import re
from datetime import datetime, timezone

from radarforge.features import feeds
from radarforge.features import tropical as tr

ROOT = pathlib.Path(__file__).resolve().parent.parent / "radarforge"


def test_mph_is_rounded_the_way_nhc_gives_it():
    # NHC advisories: 35 kt = 40 mph, 65 = 75, 105 = 120, 115 = 130, 125 = 145, 140 = 160
    assert [tr.mph(k) for k in (35, 65, 105, 115, 125, 140)] == [40, 75, 120, 130, 145, 160]


def test_storm_motion_is_read_in_mph():
    js = {"activeStorms": [{"id": "al052026", "binNumber": "AT5", "name": "Erin", "classification": "HU",
                            "intensity": "105", "pressure": "958", "latitudeNumeric": 25.0, "longitudeNumeric": -70.0,
                            "movementDir": 300, "movementSpeed": 13, "lastUpdate": "2026-09-10T21:00:00.000Z"}]}
    s = tr.parse_current(js)[0]
    assert s.move_mph == 13 and not hasattr(s, "move_kt")


def test_systems_that_arent_tropical_cyclones_arent_called_tropical_storms():
    assert tr.cat_label(105, "HU") == "Category 3 hurricane"
    assert tr.cat_label(45, "TS") == "Tropical storm"
    assert tr.cat_label(35, "PTC") == "Tropical-storm-force winds"
    assert tr.cat_label(70, "PC") == "Hurricane-force winds"
    assert tr.cat_label(45, "STS") == "Tropical-storm-force winds"
    assert tr.cat_label(25) == "Tropical depression"


def test_cone_sizes_are_nhcs_2026_ones():
    assert tr.CONE_NM["AL"][120] == 200 and tr.CONE_NM["AL"][72] == 95 and tr.CONE_NM["AL"][12] == 25
    assert tr.CONE_NM["EP"][120] == 138 and tr.CONE_NM["CP"] is tr.CONE_NM["EP"]


def test_times_without_leading_zeros_work_everywhere():
    t = datetime(2026, 9, 10, 15, 5, tzinfo=timezone.utc)
    assert feeds.fmt_time(t, "%a %-I %p") == "Thu 3 PM"
    assert feeds.fmt_time(t.replace(hour=0), "%-I:%M %p") == "12:05 AM"
    assert feeds.fmt_time(t, "%b %-d") == "Sep 10"


def test_no_platform_specific_strftime_codes_left():
    # %-I and friends only exist in glibc: Windows' strftime refuses them
    bad = []
    for p in ROOT.rglob("*.py"):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"%-[A-Za-z]", line) and "fmt_time(" not in line and "spec.replace" not in line \
                    and "def fmt_time" not in line and '"""' not in line:
                bad.append(f"{p.relative_to(ROOT)}:{i}")
    assert not bad, bad
