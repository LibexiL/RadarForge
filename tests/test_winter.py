import os
from datetime import datetime, timezone

import numpy as np
import pytest

from radarforge.features import grib2, models, winter

DATA = os.path.join(os.path.dirname(__file__), "data")
BETHEL = (60.7919, -161.8764)              # PABC

# eccodes' coordinates for points of the 130 x 92, 30 km copy of the HRRR Alaska grid in the test file
ECCODES = [(0, 0, 41.612949, 185.117126), (0, 129, 51.748437, 231.195529), (91, 0, 55.527716, 156.783867),
           (91, 129, 76.194349, 243.007479), (45, 64, 60.465893, 196.298000), (30, 100, 59.628863, 217.430985)]


def _alaska_messages():
    with open(os.path.join(DATA, "alaska_polar_stereo.grib2"), "rb") as fh:
        return [grib2.decode(m) for m in grib2.messages(fh.read())]


def test_polar_stereographic_grids_match_eccodes():
    g = _alaska_messages()[0]
    assert (g.ni, g.nj) == (130, 92) and g.lcc is not None
    j = np.array([p[0] for p in ECCODES])
    i = np.array([p[1] for p in ECCODES])
    lat = np.array([p[2] for p in ECCODES])
    lon = np.array([p[3] for p in ECCODES])
    row, col = g.index(lat, lon)
    assert np.abs(row - j).max() < 1e-4 and np.abs(col - i).max() < 1e-4
    la, lo = g.latlon(j, i)
    assert np.abs(la - lat).max() < 1e-5
    assert np.abs((lo - lon + 540) % 360 - 180).max() < 1e-5
    assert abs(float(g.values[0, 0]) - 255.0) < 0.01 and abs(float(g.values[0, -1]) - 280.0) < 0.01


def test_alaska_radars_get_precipitation_type_from_hrrr_alaska(monkeypatch):
    t2, snow, rain = _alaska_messages()
    asked = []

    def get_idx(m, run, fh):
        asked.append((m.id, run, fh))
        return [models.IdxEntry(1, 0, 1, "TMP", "2 m above ground", "anl"),
                models.IdxEntry(2, 2, 3, "CSNOW", "surface", "anl"),
                models.IdxEntry(3, 4, 5, "CRAIN", "surface", "anl")]
    grids = {"TMP": t2, "CSNOW": snow, "CRAIN": rain}
    monkeypatch.setattr(winter.models, "get_idx", get_idx)
    monkeypatch.setattr(winter.models, "fetch_entries", lambda *a, **k: 0)
    monkeypatch.setattr(winter.models, "_decoded", lambda m, run, fh, e: grids[e.var])
    monkeypatch.setattr(winter, "_GRIDS", type(winter._GRIDS)())
    monkeypatch.setattr(winter, "_FAILED", {})
    monkeypatch.setattr(winter, "canonical", lambda lat, lon: (lat, lon))
    t = datetime(2026, 12, 22, 1, 40, tzinfo=timezone.utc)
    g = winter.surface_grid(*BETHEL, t)
    assert g is not None and g.source.startswith("HRRR Alaska ")
    assert {a[0] for a in asked} == {"hrrrak"} and all(run.hour % 3 == 0 for _, run, _ in asked)
    n = g.codes.shape[0]
    assert g.codes[n // 2, n // 2] == winter.SNOW                    # cold air around Bethel: snow
    assert (g.codes == winter.SNOW).mean() > 0.9
    assert 15.0 < g.t2f[n // 2, n // 2] < 30.0                     # about 268 K


def test_three_hourly_runs_are_asked_for_by_their_own_hours():
    t = datetime(2026, 12, 22, 4, 10, tzinfo=timezone.utc)
    assert [(r.hour, fh) for r, fh in winter._hours_for(t, 3)] == [(3, 1), (0, 4), (21, 7)]
    t = datetime(2026, 12, 22, 6, 0, tzinfo=timezone.utc)
    assert [(r.hour, fh) for r, fh in winter._hours_for(t, 3)] == [(3, 3), (0, 6), (6, 0)]
    assert [fh for _, fh in winter._hours_for(t)] == [1, 2, 3, 0]


@pytest.mark.parametrize("where, model", [(BETHEL, "hrrrak"), ((56.8528, -135.5292), "hrrrak"),   # Sitka
                                          ((35.3331, -97.2778), "hrrr"), ((47.1158, -124.1069), "hrrr"),
                                          ((21.8939, -159.5525), None), ((18.1156, -66.0781), None),
                                          ((13.4558, 144.8111), None)])
def test_each_radar_gets_the_model_that_covers_it(where, model):
    m, _start = winter.ptype_model(*where)
    assert (m.id if m else None) == model
    assert winter.unavailable_note(*where) == ("unavailable" if model else "not available here")


def test_hawaii_doesnt_pretend_to_have_precipitation_type(monkeypatch):
    monkeypatch.setattr(winter.models, "get_idx", lambda *a: pytest.fail("no model covers Hawaii"))
    monkeypatch.setattr(winter, "_FAILED", {})
    assert winter.surface_grid(21.8939, -159.5525, datetime(2026, 12, 22, tzinfo=timezone.utc)) is None


def _grid(t2f):
    n = t2f.shape[0]
    return winter.SurfaceGrid(np.zeros((n, n), np.int8), t2f.astype(np.float32), None, 480.0, BETHEL, "test")


def _segments(lines):
    return sum(len(items) for _tol, _l, items in lines.lods)


def test_no_freezing_line_along_the_edge_of_the_model():
    t = np.full((120, 120), 20.0)                        # all well below freezing ...
    t[:, :40] = np.nan                                   # ... and partly beyond the model's grid
    assert _segments(winter.freezing_lines(_grid(t))) == 0
    assert _segments(winter.freezing_lines(_grid(np.full((50, 50), np.nan)))) == 0


def test_a_real_freezing_line_is_still_drawn():
    t = np.tile(np.linspace(20.0, 44.0, 120), (120, 1))  # 32 °F halfway across
    t[:, :20] = np.nan
    lines = winter.freezing_lines(_grid(t))
    assert _segments(lines) > 0
    pts = lines.lods[0][2][0][0]
    cell = 960.0 / 120
    assert np.allclose(pts[:, 0], -480.0 + (59.5 + 0.5) * cell, atol=cell)    # where 32 °F is


def test_hrrr_alaska_files_are_named_as_noaa_names_them():
    m = models.MODELS["hrrrak"]
    run = datetime(2021, 7, 19, 0, tzinfo=timezone.utc)
    assert m.key(run, 6) == "hrrr.20210719/alaska/hrrr.t00z.wrfsfcf06.ak.grib2"
    assert m.prefix(run) == "hrrr.20210719/alaska/hrrr.t00z.wrfsfc"
    assert m.fh_of("hrrr.20210719/alaska/hrrr.t00z.wrfsfcf06.ak.grib2.idx") == 6
    assert m.fh_of("hrrr.20210719/conus/hrrr.t00z.wrfsfcf06.grib2.idx") == 6
    assert m.cycle_every == 3 and m.max_fh(run) == 48 and m.max_fh(run.replace(hour=3)) == 18
    assert "Alaska" in models.REGIONS and winter.ptype_model(*BETHEL)[0] is m
