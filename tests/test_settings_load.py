import json

from radarforge.config import DEFAULTS, Settings


def _load(tmp_path, data):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps(data))
    return Settings(p)


def test_normal_file_round_trips(tmp_path):
    s = _load(tmp_path, {**DEFAULTS, "loop_frames": 14, "loop_fps": 7.5, "site": "KFWS",
                         "favorite_sites": ["KTLX", "KFWS"], "overlays": {"warnings": False}})
    assert s["loop_frames"] == 14 and s["loop_fps"] == 7.5 and s["site"] == "KFWS"
    assert s["favorite_sites"] == ["KTLX", "KFWS"] and s["overlays"]["warnings"] is False
    assert s["overlays"]["watches"] == DEFAULTS["overlays"]["watches"]          # untouched keys stay


def test_wrong_types_keep_defaults(tmp_path):
    s = _load(tmp_path, {"settings_version": 6, "loop_frames": None, "loop_fps": "fast", "pen_width": "4.5",
                         "site": 5, "panels": "REF", "gpu_smooth": "no", "overlays": {"warnings": "off", "hail": 3}})
    assert s["loop_frames"] == DEFAULTS["loop_frames"] and s["loop_fps"] == DEFAULTS["loop_fps"]
    assert s["pen_width"] == 4.5                                 # numeric text becomes a number
    assert s["site"] == DEFAULTS["site"] and s["panels"] == DEFAULTS["panels"]
    assert s["gpu_smooth"] is False
    assert s["overlays"]["warnings"] is False and s["overlays"]["hail"] is True


def test_damaged_list_entries_are_dropped(tmp_path):
    s = _load(tmp_path, {"settings_version": 6, "placefiles": [None, {"url": "https://x/p.txt"}, {"name": "no url"}],
                         "favorite_sites": ["KTLX", 5, None], "panels": ["REF", None, 7, "VEL"],
                         "volume3d_levels": [30, "x", 55.5, True]})
    assert s["placefiles"] == [{"url": "https://x/p.txt"}]
    assert s["favorite_sites"] == ["KTLX"] and s["panels"] == ["REF", "VEL"]
    assert s["volume3d_levels"] == [30, 55.5]


def test_not_an_object(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("[1, 2, 3]")
    assert Settings(p)["site"] == DEFAULTS["site"]


def test_renamed_theme_is_kept(tmp_path):
    import json
    from radarforge import themes
    from radarforge.config import Settings
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"theme": "GR Classic"}))
    assert Settings(path=p)["theme"] == "Graphite"
    assert themes.find("GR Classic")["name"] == "Graphite"
