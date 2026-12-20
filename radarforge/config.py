from __future__ import annotations

import copy
import json
import os
import sys
import threading
from pathlib import Path

APP_NAME = "RadarForge"


def _dirs():
    home = Path.home()
    if sys.platform == "win32":
        roaming = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return roaming / APP_NAME, local / APP_NAME / "cache"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME, home / "Library" / "Caches" / APP_NAME
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    cache = Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")
    return config / "radarforge", cache / "radarforge"


CONFIG_DIR, CACHE_DIR = _dirs()
PALETTE_USER_DIR = CONFIG_DIR / "palettes"
PLACEFILE_CACHE = CACHE_DIR / "placefiles"
LOG_FILE = CACHE_DIR / "radarforge.log"

DEFAULTS = {
    "site": "KTLX",
    "layout": 4,
    "panels": ["REF", "VEL", "CC", "ZDR", "SRV", "KDP"],
    "tilt": 0,
    "smoothing": False,
    "storm_motion_dir": 240.0,   # degrees the storm is moving FROM
    "storm_motion_kts": 30.0,
    "srv_use_dealiased": True,
    "freezing_level_ft": 13000.0,   # ft MSL
    "minus20_level_ft": 22000.0,    # ft MSL
    "palette_overrides": {},        # product id -> .pal path
    "placefiles": [],               # [{url, enabled, title}]
    "map_layers": {"states": True, "counties": True, "roads": True, "cities": True,
                   "lakes": True, "countries": True, "range_rings": False},
    "overlays": {"warnings": True, "watches": True, "storm_tracks": True, "hail": False, "melting_layer": False, "reports": False,
                 "chasers": False, "spc_outlook": False, "spc_mcd": False,
                 "satellite": False, "mrms": False, "lightning": False, "lightning_density": False,
                 "surface_obs": False, "storm_flags": False, "cameras": False,
                 "freezing_line": False, "snowfall": False, "tropical": False, "tropical_wind": True,
                 "tropical_spaghetti": False, "tropical_outlook": False, "buoys": False},
    "warning_types": {"TOR": True, "SVR": True, "FFW": True, "OTH": True, "WIN": True, "TRO": True},   # watches:
    "warning_colors": {},
    "warning_lines": {},
    "go_to_nearest_radar": True,
    "warning_flash_s": 8,
    "report_hours": 3,
    "report_types": {"tornado": True, "hail": True, "wind": True, "flood": True, "winter": True, "other": False},
    "spotter_reports": True,
    "chasers_active_only": False,
    "chaser_names": True,
    "favorite_sites": [],
    "my_location": None,
    "warnings_iem": True,
    "warn_at_location": True,
    "notified_warnings": {},
    "track_minutes": 60,
    "pen_color": "#ffd400",
    "pen_width": 3.5,
    "pen_strokes": [],
    "followed_chasers": [],
    "chaser_keep_centred": "",
    "spc_outlook_day": 1,
    "spc_outlook_product": "cat",
    "satellite_channel": "ir",
    "satellite_opacity": 0.85,
    "satellite_enhance": True,     # colour-enhanced infrared / water vapour
    "satellite_sector": "conus",
    "mrms_product": "rot60",       # see features/mrms.py PRODUCTS
    "mrms_opacity": 0.8,
    "ltg_density_product": "ltg5",
    "lightning_minutes": 10,       # GLM flashes: how many minutes back
    "saved_locations": None,
    "alert_sound": "chime",        # chime | siren | beep | none
    "alert_volume": 0.8,
    "learn_mode": False,           # plain-language explanations in the Inspector
    "dealias_velocity": False,
    "trail_mode": False,
    "warnings_in_view": False,
    "show_welcome": False,
    "hints_seen": [],
    "model_id": "hrrr",            # hrrr | nam | rap | gfs
    "model_run": "",
    "model_fh": 0,                 # forecast hour shown
    "model_fields": ["refc", "cape_sb", "srh01", "stp", "shear06", "td2m"],   # one field per panel
    "model_region": "CONUS",
    "model_opacity": 0.9,
    "snowfall_hours": 24,
    "tropical_models": ["OFCL", "AVNO", "HFAI", "HFBI", "CMC", "NVGM", "UKX", "TVCN", "CLP5"],   # spaghetti aids
    "layer_preset": "",
    "ptype_prev": "REF",
    "quick_collapsed": ["overlays", "satellite", "display"],
    "workspace_version": 0,
    "camera_caltrans": True,
    "camera_facing": True,
    "camera_keys": {},
    "loop_frames": 10,
    "loop_fps": 6.0,
    "loop_dwell": 1.5,             # extra seconds on the last frame
    "live_poll_seconds": 8,
    "l2_source": "aws",
    "polling_servers": [{"name": "Iowa State (IEM)",
                         "url": "https://mesonet-nexrad.agron.iastate.edu/level2/raw/"}],
    "distance_units": "nm",       # nm | km | mi
    "height_units": "kft",        # kft | km
    "volume_cache": 4,            # decoded Level II volumes held in RAM
    "image_cache_mb": 300,
    "window_geometry": None,
    "workspace": None,
    "theme": "RadarForge Dark",
    "start_live": True,
    "show_legend": True,
    "view": None,                 # {cx, cy, scale}
    "gpu_smooth": True,
    "velocity_filter": 1,          # 0 off, 1 normal, 2 aggressive
    "settings_version": 6,
    "invert_scroll": False,
    "cursor_link": True,
    "hover_text": True,
    "maps_under_radar": True,
    "l3_poll_products": ["NST", "NHI"],
    "xsection_top_kft": 60.0,
    "volume3d_levels": [30.0, 50.0, 65.0],
    "volume3d": {},
    "gl_platform": None,
    "gl_format": None,
    "scene_cache": True,
    "update_check": True,
    "update_last_check": 0,       # epoch s of the last automatic check
    "update_checked_by": "",
    "update_latest": "",
    "update_skip": "",            # a release the user chose to skip
}


_SAVE_LOCK = threading.Lock()
_BAD = object()
_SAME = object()


_LIST_ITEMS = {
    "placefiles": lambda x: isinstance(x, dict) and isinstance(x.get("url"), str),
    "polling_servers": lambda x: isinstance(x, dict) and isinstance(x.get("url"), str),
    "pen_strokes": lambda x: isinstance(x, dict) and isinstance(x.get("p"), list),
    "favorite_sites": lambda x: isinstance(x, str),
    "followed_chasers": lambda x: isinstance(x, str),
    "hints_seen": lambda x: isinstance(x, str),
}


def _list_items(key, dflt, v: list) -> list:
    ok = _LIST_ITEMS.get(key)
    if ok is None and isinstance(dflt, list) and dflt:
        t = (int, float) if isinstance(dflt[0], (int, float)) and not isinstance(dflt[0], bool) else type(dflt[0])
        ok = (lambda x: isinstance(x, t) and not isinstance(x, bool)) if t == (int, float) else \
             (lambda x: isinstance(x, t))
    return [x for x in v if ok(x)] if ok is not None else v


def _coerce(dflt, v):
    import math
    if dflt is None:
        return _SAME
    if isinstance(dflt, bool):
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)) and math.isfinite(v):
            return bool(v)
        if isinstance(v, str) and v.strip().lower() in ("true", "yes", "on", "1", "false", "no", "off", "0"):
            return v.strip().lower() in ("true", "yes", "on", "1")
        return _BAD
    if isinstance(dflt, (int, float)):
        if isinstance(v, bool) or v is None:
            return _BAD
        if isinstance(v, (int, float)):
            return v if math.isfinite(v) else _BAD
        if isinstance(v, str):
            try:
                f = float(v)
            except ValueError:
                return _BAD
            if not math.isfinite(f):
                return _BAD
            return int(f) if isinstance(dflt, int) and f.is_integer() else f
        return _BAD
    for t in (str, list, dict):
        if isinstance(dflt, t):
            return v if isinstance(v, t) else _BAD
    return _SAME

class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or (CONFIG_DIR / "settings.json")
        self.fresh = False
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        user_version = DEFAULTS["settings_version"]      # fresh installs start on the current defaults
        try:
            with open(self.path, encoding="utf-8") as fh:
                user = json.load(fh)
            if not isinstance(user, dict):
                raise ValueError("not a settings object")
            try:
                user_version = int(user.get("settings_version") or 1)
            except (TypeError, ValueError):
                user_version = 1
            for k, v in user.items():
                dflt = DEFAULTS.get(k)
                if isinstance(v, dict) and isinstance(self.data.get(k), dict):
                    sub = dflt if isinstance(dflt, dict) else {}
                    for k2, v2 in v.items():
                        c = _coerce(sub.get(k2), v2)
                        if c is not _BAD:
                            self.data[k][k2] = v2 if c is _SAME else c
                else:
                    c = _coerce(dflt, v)
                    if c is not _BAD:
                        c = v if c is _SAME else c
                        if isinstance(c, list):
                            c = _list_items(k, dflt, c)
                        self.data[k] = c
        except FileNotFoundError:
            self.fresh = True
            self.data["show_welcome"] = True
        except Exception as exc:  # corrupt file: keep defaults
            print("settings: could not read", self.path, exc)
        if self.data.get("theme") == "GR Classic":
            self.data["theme"] = "Graphite"
        if user_version < 2:
            self.data["gpu_smooth"] = True
            self.data["settings_version"] = 2
        if user_version < 3:
            if int(self.data.get("image_cache_mb") or 600) == 600:
                self.data["image_cache_mb"] = 300
            self.data["settings_version"] = 3
        if user_version < 4:
            try:
                if int(self.data.get("loop_frames") or 12) == 12:
                    self.data["loop_frames"] = 10
            except (TypeError, ValueError):
                self.data["loop_frames"] = 10
            self.data["settings_version"] = 4
        if user_version < 5:
            self.data["quick_collapsed"] = list(DEFAULTS["quick_collapsed"])
            self.data["settings_version"] = 5
        if user_version < 6:
            try:
                if int(self.data.get("live_poll_seconds") or 15) == 15:
                    self.data["live_poll_seconds"] = 8
            except (TypeError, ValueError):
                self.data["live_poll_seconds"] = 8
            self.data["settings_version"] = 6

    def save(self):
        with _SAVE_LOCK:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                for attempt in range(3):
                    try:
                        text = json.dumps(self.data, indent=2)
                        break
                    except RuntimeError:
                        if attempt == 2:
                            raise
                tmp = self.path.with_name(f"{self.path.stem}.{os.getpid()}.{threading.get_ident()}.tmp")
                with open(tmp, "w", encoding="utf-8") as fh:
                    fh.write(text)
                os.replace(tmp, self.path)
            except Exception as exc:
                print("settings: could not save", exc)

    def __getitem__(self, k):
        return self.data.get(k, DEFAULTS.get(k))

    def __setitem__(self, k, v):
        self.data[k] = v

    def get(self, k, default=None):
        return self.data.get(k, default)


def ensure_dirs():
    for d in (CONFIG_DIR, CACHE_DIR, PALETTE_USER_DIR, PLACEFILE_CACHE):
        d.mkdir(parents=True, exist_ok=True)
