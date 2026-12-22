from __future__ import annotations


NWS_COLORS = {
    "Tornado Warning": "#ff0000",
    "Tornado Emergency": "#ff0000",
    "Severe Thunderstorm Warning": "#ffa500",
    "Flash Flood Warning": "#8b0000",
    "Flash Flood Emergency": "#8b0000",
    "Special Marine Warning": "#ffa500",
    "Extreme Wind Warning": "#ff8c00",
    "Snow Squall Warning": "#c71585",
    "Dust Storm Warning": "#ffe4c4",
    "Special Weather Statement": "#ffe4b5",
    "Tornado Watch": "#ffff00",
    "Severe Thunderstorm Watch": "#db7093",
    "Blizzard Warning": "#ff4500",
    "Winter Storm Warning": "#ff69b4",
    "Ice Storm Warning": "#8b008b",
    "Lake Effect Snow Warning": "#008b8b",
    "Winter Storm Watch": "#4682b4",
    "Winter Weather Advisory": "#7b68ee",
    "Freezing Rain Advisory": "#da70d6",
    "Extreme Cold Warning": "#0000ff",
    "Extreme Cold Watch": "#5f9ea0",
    "Cold Weather Advisory": "#afeeee",
    "Freeze Warning": "#483d8b",
    "Freeze Watch": "#00ffff",
    "Frost Advisory": "#6495ed",
    "Freezing Fog Advisory": "#008080",
    "Freezing Spray Advisory": "#00bfff",
    "Heavy Freezing Spray Warning": "#00bfff",
    "Avalanche Warning": "#1e90ff",
    "Avalanche Watch": "#f4a460",
    "Avalanche Advisory": "#cd853f",
    "Hurricane Warning": "#dc143c",
    "Hurricane Watch": "#ff00ff",
    "Tropical Storm Warning": "#b22222",
    "Tropical Storm Watch": "#f08080",
    "Storm Surge Warning": "#b524f7",
    "Storm Surge Watch": "#db7ff7",
    "Typhoon Warning": "#dc143c",
    "Typhoon Watch": "#ff00ff",
}


def hex_rgb(text: str) -> tuple:
    """'#rrggbb' or '#rrggbbaa' -> (r, g, b)."""
    t = str(text).strip().lstrip("#")
    if len(t) not in (6, 8):
        raise ValueError(f"not a colour: {text}")
    return int(t[0:2], 16), int(t[2:4], 16), int(t[4:6], 16)


VARIANTS = [
    ("TORE", "Tornado Emergency", "Tornado - Emergency", ("#ff0000", 6.0, "double"), 14),
    ("TORP", "Tornado Warning", "Tornado - PDS", ("#ff0000", 4.0, "center"), 13),
    ("TORR", "Tornado Warning", "Tornado - Reported", ("#ff0000", 4.0, "solid"), 12),
    ("TOR", "Tornado Warning", "Tornado", ("#ff0000", 3.0, "solid"), 11),
    ("EWW", "Extreme Wind Warning", "Extreme Wind", ("#ff8c00", 3.0, "solid"), 10),
    ("FFWE", "Flash Flood Emergency", "Flash Flood - Emergency", ("#8b0000", 5.5, "double"), 9.5),
    ("SVRD", "Severe Thunderstorm Warning", "Severe Thunderstorm - Destructive", ("#ffa500", 4.0, "center"), 9),
    ("SVRC", "Severe Thunderstorm Warning", "Severe Thunderstorm - Considerable", ("#ffa500", 3.5, "solid"), 8.5),
    ("SVR", "Severe Thunderstorm Warning", "Severe Thunderstorm", ("#ffa500", 2.5, "solid"), 8),
    ("FFWC", "Flash Flood Warning", "Flash Flood - Considerable", ("#8b0000", 3.5, "solid"), 7.5),
    ("FFW", "Flash Flood Warning", "Flash Flood", ("#8b0000", 2.5, "solid"), 7),
    ("SMW", "Special Marine Warning", "Special Marine", ("#ffa500", 2.0, "solid"), 6),
    ("SQW", "Snow Squall Warning", "Snow Squall", ("#c71585", 2.5, "solid"), 6),
    ("DSW", "Dust Storm Warning", "Dust Storm", ("#ffe4c4", 2.0, "solid"), 5),
    ("SPS", "Special Weather Statement", "Special Weather Statement", ("#ffe4b5", 1.5, "solid"), 2),
    ("TOA", "Tornado Watch", "Tornado Watch", ("#ffff00", 1.5, "solid"), 1),
    ("SVA", "Severe Thunderstorm Watch", "Severe Thunderstorm Watch", ("#db7093", 1.5, "solid"), 1),
    ("HUW", "Hurricane Warning", "Hurricane Warning", ("#dc143c", 2.0, "solid"), 4.6),
    ("TYW", "Typhoon Warning", "Typhoon Warning", ("#dc143c", 2.0, "solid"), 4.6),
    ("SSW", "Storm Surge Warning", "Storm Surge Warning", ("#b524f7", 2.0, "solid"), 4.5),
    ("TRW", "Tropical Storm Warning", "Tropical Storm Warning", ("#b22222", 1.8, "solid"), 4.4),
    ("HUA", "Hurricane Watch", "Hurricane Watch", ("#ff00ff", 1.5, "solid"), 4.3),
    ("TYA", "Typhoon Watch", "Typhoon Watch", ("#ff00ff", 1.5, "solid"), 4.3),
    ("SSA", "Storm Surge Watch", "Storm Surge Watch", ("#db7ff7", 1.5, "solid"), 4.2),
    ("TRA", "Tropical Storm Watch", "Tropical Storm Watch", ("#f08080", 1.5, "solid"), 4.1),
    ("BZW", "Blizzard Warning", "Blizzard Warning", ("#ff4500", 2.0, "solid"), 3.9),
    ("ISW", "Ice Storm Warning", "Ice Storm Warning", ("#8b008b", 2.0, "solid"), 3.8),
    ("WSW", "Winter Storm Warning", "Winter Storm Warning", ("#ff69b4", 1.8, "solid"), 3.7),
    ("LEW", "Lake Effect Snow Warning", "Lake Effect Snow Warning", ("#008b8b", 1.8, "solid"), 3.6),
    ("AVW", "Avalanche Warning", "Avalanche Warning", ("#1e90ff", 1.8, "solid"), 3.5),
    ("ECW", "Extreme Cold Warning", "Extreme Cold Warning", ("#0000ff", 1.5, "solid"), 3.4),
    ("UPW", "Heavy Freezing Spray Warning", "Heavy Freezing Spray Warning", ("#00bfff", 1.5, "solid"), 3.35),
    ("WSA", "Winter Storm Watch", "Winter Storm Watch", ("#4682b4", 1.5, "solid"), 3.3),
    ("AVA", "Avalanche Watch", "Avalanche Watch", ("#f4a460", 1.5, "solid"), 3.25),
    ("ZRY", "Freezing Rain Advisory", "Freezing Rain Advisory", ("#da70d6", 1.5, "solid"), 3.2),
    ("WWY", "Winter Weather Advisory", "Winter Weather Advisory", ("#7b68ee", 1.5, "solid"), 3.1),
    ("AVY", "Avalanche Advisory", "Avalanche Advisory", ("#cd853f", 1.2, "solid"), 3.0),
    ("ECA", "Extreme Cold Watch", "Extreme Cold Watch", ("#5f9ea0", 1.2, "solid"), 2.9),
    ("CWY", "Cold Weather Advisory", "Cold Weather Advisory", ("#afeeee", 1.2, "solid"), 2.8),
    ("FZW", "Freeze Warning", "Freeze Warning", ("#483d8b", 1.2, "solid"), 2.7),
    ("FZA", "Freeze Watch", "Freeze Watch", ("#00ffff", 1.2, "solid"), 2.65),
    ("FRY", "Frost Advisory", "Frost Advisory", ("#6495ed", 1.2, "solid"), 2.6),
    ("UPY", "Freezing Spray Advisory", "Freezing Spray Advisory", ("#00bfff", 1.2, "solid"), 2.55),
    ("ZFY", "Freezing Fog Advisory", "Freezing Fog Advisory", ("#008080", 1.2, "solid"), 2.5),
]
VARIANT = {v[0]: v for v in VARIANTS}
LINE_KINDS = ("solid", "center", "double")
BASE_CODE = {"Tornado Warning": "TOR", "Tornado Emergency": "TORE", "Severe Thunderstorm Warning": "SVR",
             "Flash Flood Warning": "FFW", "Flash Flood Emergency": "FFWE", "Special Marine Warning": "SMW",
             "Extreme Wind Warning": "EWW", "Snow Squall Warning": "SQW", "Dust Storm Warning": "DSW",
             "Special Weather Statement": "SPS", "Tornado Watch": "TOA", "Severe Thunderstorm Watch": "SVA"}
BASE_CODE.update({v[1]: v[0] for v in VARIANTS if v[0] in (
    "HUW", "SSW", "TRW", "HUA", "SSA", "TRA", "TYW", "TYA", "BZW", "ISW", "WSW", "LEW", "ECW", "WSA", "ZRY", "WWY",
    "ECA", "CWY", "FZW", "FRY", "FZA", "ZFY", "UPY", "UPW", "AVW", "AVA", "AVY")})
WINTER_EVENTS = ("Blizzard Warning", "Ice Storm Warning", "Winter Storm Warning", "Lake Effect Snow Warning",
                 "Avalanche Warning", "Heavy Freezing Spray Warning", "Winter Storm Watch", "Avalanche Watch",
                 "Freezing Rain Advisory", "Winter Weather Advisory", "Avalanche Advisory", "Extreme Cold Warning",
                 "Extreme Cold Watch", "Cold Weather Advisory", "Freeze Warning", "Freeze Watch", "Frost Advisory",
                 "Freezing Spray Advisory", "Freezing Fog Advisory")
TROPICAL_EVENTS = ("Hurricane Warning", "Typhoon Warning", "Storm Surge Warning", "Tropical Storm Warning",
                   "Hurricane Watch", "Typhoon Watch", "Storm Surge Watch", "Tropical Storm Watch")
AREA_EVENTS = set(WINTER_EVENTS) | set(TROPICAL_EVENTS)
STORM_WATCHES = ("Tornado Watch", "Severe Thunderstorm Watch")

CLASSIC_PRESET = {
    "SQW": ("#8080ff", 2.5, "solid"), "SMW": ("#00e0e0", 2.0, "solid"),
    "FFW": ("#00ff00", 2.5, "solid"), "FFWC": ("#00ff00", 3.5, "solid"), "FFWE": ("#00ff00", 5.5, "double"),
    "SVR": ("#ffff00", 2.5, "solid"), "SVRC": ("#ffff00", 3.5, "solid"), "SVRD": ("#ffff00", 4.0, "center"),
    "TOR": ("#ff0000", 3.0, "solid"), "TORR": ("#ff00ff", 3.5, "solid"), "TORP": ("#ff00ff", 4.0, "center"),
    "TORE": ("#ff00ff", 6.0, "double"),
}

STYLES = {}
for _ev, _code in BASE_CODE.items():
    _c, _w, _k = VARIANT[_code][3]
    STYLES[_ev] = (hex_rgb(_c), _w, (35 if _ev.endswith("Watch") else 60) if _ev in AREA_EVENTS else
                   (45 if _ev.endswith("Watch") else 0), VARIANT[_code][4])

FILTERS = [("TOR", "Tornado", ("Tornado Warning", "Tornado Emergency")),
           ("SVR", "Severe", ("Severe Thunderstorm Warning",)),
           ("FFW", "Flood", ("Flash Flood Warning", "Flash Flood Emergency")),
           ("WIN", "Winter", WINTER_EVENTS),
           ("TRO", "Tropical", TROPICAL_EVENTS),
           ("OTH", "Other", ("Special Marine Warning", "Extreme Wind Warning", "Snow Squall Warning",
                             "Dust Storm Warning", "Special Weather Statement")),
           ("WAT", "Watches", ("Tornado Watch", "Severe Thunderstorm Watch"))]
EVENT_GROUP = {ev: key for key, _label, events in FILTERS for ev in events}


def _first(params, key):
    v = params.get(key)
    if isinstance(v, (list, tuple)):
        v = v[0] if v else ""
    return str(v or "").strip().upper()


def variant_of(event: str, params: dict) -> str:
    tor_det = _first(params, "tornadoDetection") or _first(params, "tornadotag")
    dmg = (_first(params, "tornadoDamageThreat") or _first(params, "thunderstormDamageThreat")
           or _first(params, "flashFloodDamageThreat") or _first(params, "damagetag"))
    if event == "Tornado Emergency":
        return "TORE"
    if event == "Tornado Warning":
        if dmg == "CATASTROPHIC":
            return "TORE"
        if dmg == "CONSIDERABLE" or params.get("is_pds"):
            return "TORP"
        if tor_det == "OBSERVED":
            return "TORR"
        return "TOR"
    if event == "Severe Thunderstorm Warning":
        return {"DESTRUCTIVE": "SVRD", "CONSIDERABLE": "SVRC"}.get(dmg, "SVR")
    if event == "Flash Flood Emergency":
        return "FFWE"
    if event == "Flash Flood Warning":
        return {"CATASTROPHIC": "FFWE", "CONSIDERABLE": "FFWC"}.get(dmg, "FFW")
    return BASE_CODE.get(event, "SPS")


def nws_line(code: str) -> tuple:
    return VARIANT.get(code, VARIANT["SPS"])[3]


NWS_PRESET = {code: nws_line(code) for code in VARIANT}


def default_line(code: str) -> tuple:
    return CLASSIC_PRESET.get(code) or nws_line(code)


def line_style(settings, code: str) -> tuple:
    color, width, kind = default_line(code)
    legacy = settings["warning_colors"] or {}
    ev = VARIANT.get(code, VARIANT["SPS"])[1]
    if BASE_CODE.get(ev) == code and legacy.get(ev):
        color = legacy[ev]
    o = (settings["warning_lines"] or {}).get(code) or {}
    color = o.get("color", color)
    try:
        width = float(o.get("width", width))
    except (TypeError, ValueError):
        pass
    kind = o.get("kind", kind) if o.get("kind", kind) in LINE_KINDS else kind
    try:
        rgb = hex_rgb(color)
    except ValueError:
        rgb = hex_rgb(default_line(code)[0])
    return rgb, max(0.5, min(width, 12.0)), kind


def warning_color(settings, event_or_code: str) -> tuple:
    code = event_or_code if event_or_code in VARIANT else BASE_CODE.get(event_or_code, "SPS")
    return line_style(settings, code)[0]
