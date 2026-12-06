"""NWS warnings and watches from the network: fetching and parsing them (live: api.weather.gov, archive and
history: IEM), the warning text, and local storm reports. The overlay that draws them is in warnings.py."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import requests

from . import feeds
from .warning_styles import AREA_EVENTS, BASE_CODE, STYLES, VARIANT, _first, variant_of

UA = {"User-Agent": "RadarForge/1.0 (NEXRAD viewer)", "Accept": "application/geo+json"}

VTEC_EVENT = {("TO", "W"): "Tornado Warning", ("SV", "W"): "Severe Thunderstorm Warning",
              ("FF", "W"): "Flash Flood Warning", ("MA", "W"): "Special Marine Warning",
              ("EW", "W"): "Extreme Wind Warning", ("SQ", "W"): "Snow Squall Warning",
              ("DS", "W"): "Dust Storm Warning", ("TO", "A"): "Tornado Watch",
              ("SV", "A"): "Severe Thunderstorm Watch", ("BZ", "W"): "Blizzard Warning",
              ("WS", "W"): "Winter Storm Warning", ("IS", "W"): "Ice Storm Warning",
              ("LE", "W"): "Lake Effect Snow Warning", ("WS", "A"): "Winter Storm Watch",
              ("WW", "Y"): "Winter Weather Advisory", ("ZR", "Y"): "Freezing Rain Advisory",
              ("EC", "W"): "Extreme Cold Warning", ("EC", "A"): "Extreme Cold Watch",
              ("CW", "Y"): "Cold Weather Advisory", ("FZ", "W"): "Freeze Warning", ("FR", "Y"): "Frost Advisory",
              ("HU", "W"): "Hurricane Warning", ("HU", "A"): "Hurricane Watch",
              ("TR", "W"): "Tropical Storm Warning", ("TR", "A"): "Tropical Storm Watch",
              ("SS", "W"): "Storm Surge Warning", ("SS", "A"): "Storm Surge Watch"}


class Alert:
    __slots__ = ("event", "rings", "hover", "issued", "expires", "style", "xy", "_proj", "office", "area",
                 "tags", "uid", "variant", "key", "action", "info", "valid", "_path")

    def __init__(self, event, rings, hover, issued, expires, office="", area="", tags=(), uid="", variant=None,
                 key="", action="", info=None):
        self.event = event
        self.variant = variant if variant in VARIANT else BASE_CODE.get(event, "SPS")
        self.rings = rings          # list of (lon, lat) arrays
        self.hover = hover
        self.issued = issued
        self.expires = expires
        rgb, width, fill, _pri = STYLES.get(event, STYLES["Special Weather Statement"])
        self.style = (rgb, width, fill, VARIANT[self.variant][4])      # priority of the variant
        self.xy = None
        self._proj = None
        self.office = office
        self.area = area
        self.tags = list(tags)
        self.uid = uid or f"{event}|{office}|{issued}"
        self.key = key or self.uid          # the same for every update of one warning (VTEC)
        self.action = action                # VTEC action: NEW, CON, EXT, CAN, EXP...
        # for the details panel: {"description", "instruction", "headline", "facts": [(label, value)],
        # "motion": (from_deg, kt) | None, "iem": {...} (archive: where its text can be downloaded)}
        self.info = info or {}
        # when this polygon applies: (from, until). Iowa State's archive has one piece per polygon (a warning's
        # update can shrink it); live alerts are valid from issue to expiry
        self.valid = (issued, expires)
        self._path = None           # (projection, QPainterPath in km): a county-based alert's merged outline

    @property
    def is_area(self):
        return self.event in AREA_EVENTS

    @property
    def variant_label(self):
        return VARIANT[self.variant][2]

    def centroid(self):
        pts = np.concatenate(self.rings)
        return float(pts[:, 1].mean()), float(pts[:, 0].mean())      # lat, lon


def _rings(geom):
    if not geom:
        return []
    t = geom.get("type")
    c = geom.get("coordinates") or []
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    out = []
    for poly in polys:                       # (each polygon's outer ring; empty or broken ones are skipped)
        try:
            ring = np.asarray(poly[0], float)
        except (IndexError, TypeError, ValueError):
            continue
        if ring.ndim == 2 and ring.shape[0] >= 3 and ring.shape[1] >= 2 and np.isfinite(ring[:, :2]).all():
            out.append(ring[:, :2])
    return out


def _t(s):
    if not s:
        return None
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)      # (a time without an offset is UTC)


# warnings that can't wait: checked on their own every few seconds (a small request), the rest once a minute
URGENT_EVENTS = ("Tornado Warning", "Severe Thunderstorm Warning", "Flash Flood Warning", "Extreme Wind Warning",
                 "Special Marine Warning", "Snow Squall Warning", "Dust Storm Warning", "Tornado Watch",
                 "Severe Thunderstorm Watch")
URGENT_SET = set(URGENT_EVENTS) | {"Tornado Emergency", "Flash Flood Emergency"}
# Iowa State's live storm-based warnings (it reads the NWS text feed directly: often a minute or more ahead of
# api.weather.gov)
IEM_SBW_PHENOMENA = {"TO", "SV", "FF", "MA", "EW", "SQ", "DS"}


class FilterRejected(Exception):
    """api.weather.gov didn't accept the event filter (then the full list is used instead)."""


def fetch_live_alerts(county_polys: dict, events=None, session=None) -> list:
    params = {"status": "actual"}
    if events:
        params["event"] = ",".join(events)
    r = (session or requests).get("https://api.weather.gov/alerts/active", params=params, headers=UA, timeout=30)
    if events and r.status_code == 400:
        raise FilterRejected(r.text[:200])
    r.raise_for_status()
    return parse_live_alerts(r.json(), county_polys)


def fetch_iem_active(session=None, now=None) -> list:
    """The storm-based warnings in force right now from Iowa State (one per warning: its newest polygon)."""
    r = (session or requests).get(IEM_SBW, headers={"User-Agent": UA["User-Agent"]}, timeout=20)
    r.raise_for_status()
    return iem_active(r.json(), now)


def iem_active(js: dict, now=None) -> list:
    now = now or datetime.now(timezone.utc)
    feats = [f for f in js.get("features", []) if (f.get("properties") or {}).get("phenomena") in IEM_SBW_PHENOMENA
             and str((f.get("properties") or {}).get("status") or "").upper() not in ("CAN", "EXP", "UPG")]
    newest = {}
    for a in parse_iem_sbw({"features": feats}):
        if a.expires is not None and a.expires <= now:
            continue
        k = event_key(a.key)
        b = a.valid[0]
        old = newest.get(k)
        if old is None or (b is not None and (old.valid[0] is None or b > old.valid[0])):
            newest[k] = a
    out = list(newest.values())
    for a in out:
        a.info["source"] = "iem"
    return out


def merge_alerts(full, fast, iem, fast_newer=True) -> list:
    """One list from the three live sources. The urgent warnings come from the quick check when it is newer than
    the full list; a warning Iowa State has but the NWS service doesn't list yet is added (and one it shows
    upgraded - a tornado warning becoming observed - takes the higher threat until the NWS catches up)."""
    if fast is not None and fast_newer:
        out = [a for a in full if a.event not in URGENT_SET] + list(fast)
    else:
        out = list(full)
    import copy
    have = {event_key(a.key): i for i, a in enumerate(out)}
    for a0 in iem or ():
        k = event_key(a0.key)
        i = have.get(k)
        a = copy.copy(a0)                    # (the source list is merged again on every check: never edited)
        a.info = dict(a0.info)
        if i is None:
            a.hover = a.hover + "\n(from Iowa State's live feed: the NWS alert service hasn't listed it yet)"
            out.append(a)
            have[k] = len(out) - 1
        elif a.style[3] > out[i].style[3]:
            nws = out[i]
            a.info = {**nws.info, **{k2: v for k2, v in a.info.items() if k2 in ("facts", "iem", "source")}}
            a.area = nws.area or a.area
            a.hover = nws.hover + f"\nUpgraded to {VARIANT[a.variant][2]} (Iowa State's live feed)"
            out[i] = a
    out.sort(key=lambda a: a.style[3])
    return out


def parse_live_alerts(js: dict, county_polys: dict) -> list:
    out = []
    for f in (js.get("features") or []) if isinstance(js, dict) else []:
        if not isinstance(f, dict):
            continue                                  # (a malformed entry: skipped, not fatal)
        p = f.get("properties") or {}
        ev = p.get("event", "")
        params = p.get("parameters") or {}
        if ev not in STYLES:
            continue
        desc = (p.get("description") or "")
        if ev == "Tornado Warning" and ("TORNADO EMERGENCY" in desc.upper() or
                                        _first(params, "tornadoDamageThreat") == "CATASTROPHIC"):
            ev = "Tornado Emergency"
        if ev == "Flash Flood Warning" and ("FLASH FLOOD EMERGENCY" in desc.upper() or
                                            _first(params, "flashFloodDamageThreat") == "CATASTROPHIC"):
            ev = "Flash Flood Emergency"
        variant = variant_of(ev, params)
        rings = _rings(f.get("geometry"))
        if not rings and (ev.endswith("Watch") or ev in AREA_EVENTS):
            for same in (p.get("geocode") or {}).get("SAME", []):
                try:
                    fips = int(same[1:])
                except ValueError:
                    continue
                for ring in county_polys.get(fips, []):
                    rings.append(np.asarray(ring, float))
        if not rings:
            continue
        tags = []
        for k in ("maxHailSize", "maxWindGust", "tornadoDetection", "thunderstormDamageThreat",
                  "tornadoDamageThreat", "flashFloodDamageThreat"):
            if params.get(k):
                tags.append(f"{k}: {', '.join(map(str, params[k]))}")
        hover = (f"{VARIANT[variant][2]} ({variant})\n{p.get('senderName', '')}\n"
                 f"Issued {(p.get('sent') or '')[:16]}  Expires {(p.get('expires') or '')[:16]}")
        if tags:
            hover += "\n" + "\n".join(tags)
        if p.get("headline"):
            hover += "\n" + p["headline"]
        short = []
        for k, lab in (("tornadoDetection", ""), ("maxHailSize", "hail "), ("maxWindGust", "wind "),
                       ("tornadoDamageThreat", ""), ("thunderstormDamageThreat", ""), ("flashFloodDamageThreat", "")):
            if params.get(k):
                short.append(f"{lab}{params[k][0]}")
        office = (p.get("senderName") or "").replace("NWS ", "")
        vt = params.get("VTEC") or []
        action, key = feeds.vtec_key(vt[0] if isinstance(vt, (list, tuple)) and vt else str(vt))
        info = dict(description=desc.strip(), instruction=(p.get("instruction") or "").strip(),
                    headline=_first(params, "NWSheadline"),
                    facts=live_facts(params), motion=storm_motion(_first(params, "eventMotionDescription")))
        out.append(Alert(ev, rings, hover, _t(p.get("sent")), _t(p.get("expires")), office,
                         p.get("areaDesc") or "", short, p.get("id") or "", variant, key, action, info))
    return out


# NWS impact tags shown in the details panel: (parameter, label, unit added when the value has none)
LIVE_FACTS = (("tornadoDetection", "Tornado", ""), ("tornadoDamageThreat", "Tornado damage threat", ""),
              ("maxHailSize", "Hail", " in"), ("hailThreat", "Hail threat", ""),
              ("maxWindGust", "Wind gusts", ""), ("windThreat", "Wind threat", ""),
              ("thunderstormDamageThreat", "Damage threat", ""), ("flashFloodDetection", "Flash flooding", ""),
              ("flashFloodDamageThreat", "Flood damage threat", ""), ("waterspoutDetection", "Waterspout", ""))


def alert_title(a) -> str:
    """'Tornado Warning – PDS', 'Severe Thunderstorm Warning – Considerable', 'Tornado Watch'…"""
    label = VARIANT[a.variant][2]
    if " - " in label:
        extra = label.split(" - ", 1)[1]
        if extra.lower() not in a.event.lower():
            return f"{a.event} – {extra}"
    return a.event


def time_left(t_end, now) -> str:
    s = (t_end - now).total_seconds()
    if s <= 0:
        return "expired"
    m = int(s // 60)
    return f"{m} min left" if m < 60 else f"{m // 60} h {m % 60:02d} min left"


def live_facts(params: dict) -> list:
    out = []
    for key, label, unit in LIVE_FACTS:
        v = params.get(key)
        v = ", ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v or "")
        v = v.strip()
        if v:
            if unit and v.replace(".", "", 1).isdigit():
                v += unit
            out.append((label, v.capitalize() if v.isupper() else v))
    return out


def storm_motion(text: str):
    """(from_deg, kt) from a VTEC motion line "TIME...MOT...LOC" (e.g. "...STORM...229DEG...35KT..."), or None."""
    import re
    m = re.search(r"(\d{1,3})DEG\.\.\.(\d{1,3})KT", text or "", re.I)
    return (int(m.group(1)) % 360, int(m.group(2))) if m else None


IEM_SBW = "https://mesonet.agron.iastate.edu/geojson/sbw.geojson"


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def fetch_archive_alerts(ts: datetime) -> list:
    """Warnings (and watches) in force at one time, from Iowa State's archive."""
    r = requests.get(IEM_SBW, params={"ts": ts.strftime("%Y-%m-%dT%H:%M:%SZ")}, headers=UA, timeout=30)
    r.raise_for_status()
    return parse_iem_sbw(r.json())


def fetch_alert_history(start: datetime, end: datetime) -> list:
    """Every warning polygon in force at some time between start and end (a loop's span), each with the time
    it applied: going through the loop then shows each scan the warnings of its own time, polygons as they were."""
    r = requests.get(IEM_SBW, params={"sts": _iso(start), "ets": _iso(end)}, headers=UA, timeout=40)
    r.raise_for_status()
    return parse_iem_sbw(r.json())


def parse_iem_sbw(js: dict) -> list:
    out = []
    for f in (js.get("features") or []) if isinstance(js, dict) else []:
        if not isinstance(f, dict):
            continue                                  # (a malformed entry: skipped, not fatal)
        p = f.get("properties") or {}
        ev = VTEC_EVENT.get((p.get("phenomena"), p.get("significance")))
        if ev is None:
            continue
        dmg = str(p.get("damagetag") or "").upper()
        if ev == "Tornado Warning" and (p.get("is_emergency") or dmg == "CATASTROPHIC"):
            ev = "Tornado Emergency"
        if ev == "Flash Flood Warning" and (p.get("is_emergency") or dmg == "CATASTROPHIC"):
            ev = "Flash Flood Emergency"
        variant = variant_of(ev, p)
        rings = _rings(f.get("geometry"))
        if not rings:
            continue
        hover = (f"{VARIANT[variant][2]} ({variant}) #{p.get('eventid')} ({p.get('wfo')})\n"
                 f"{p.get('polygon_begin', '')} → {p.get('polygon_end', '')}")
        for k in ("hailtag", "windtag", "tornadotag", "damagetag"):
            if p.get(k):
                hover += f"\n{k}: {p[k]}"
        short = [f"{k[:-3]} {p[k]}" for k in ("tornadotag", "hailtag", "windtag", "damagetag") if p.get(k)]
        facts = []
        for k, label, unit in (("tornadotag", "Tornado", ""), ("hailtag", "Hail", " in"),
                               ("windtag", "Wind gusts", " mph"), ("damagetag", "Damage threat", "")):
            v = str(p.get(k) or "").strip()
            if v:
                if unit and v.replace(".", "", 1).isdigit():
                    v += unit
                facts.append((label, v.capitalize() if v.isupper() else v))
        begin = _t(p.get("polygon_begin"))
        issue = _t(p.get("issue")) or begin
        try:
            iem = dict(wfo=str(p.get("wfo") or ""), year=issue.year, phenomena=str(p.get("phenomena") or ""),
                       significance=str(p.get("significance") or ""), etn=int(p.get("eventid")))
        except (TypeError, ValueError, AttributeError):
            iem = None
        end = _t(p.get("polygon_end"))
        expire = _t(p.get("expire")) or end
        if end is None or begin is None or end <= begin:
            end = expire                       # (the archive has the odd polygon that ends before it begins)
        key = f"{p.get('wfo')}.{p.get('phenomena')}.{p.get('significance')}.{p.get('eventid')}"
        a = Alert(ev, rings, hover, issue or begin, expire, p.get("wfo") or "", f"#{p.get('eventid')}", short,
                  f"{key}@{p.get('polygon_begin') or ''}", variant, key, str(p.get("status") or ""),
                  info=dict(facts=facts, iem=iem))
        a.valid = (begin, end)
        out.append(a)
    return out


def event_key(key: str) -> tuple:
    """A warning's identity whatever the source: ('OUN', 'TO', 'W', 42) from 'KOUN.TO.W.0042' (NWS) or
    'OUN.TO.W.42' (Iowa State). Watches are numbered nationally, so the office is left out for them."""
    try:
        office, ph, sig, etn = key.split("@")[0].split(".")[:4]
        return ("" if sig == "A" else office[-3:].upper(), ph, sig, int(etn))
    except (ValueError, AttributeError):
        return (key,)


IEM_EVENT = "https://mesonet.agron.iastate.edu/json/vtec_event.py"


def fetch_warning_text(iem: dict) -> str:
    """The warning's text and its updates (severe weather statements), from Iowa State's VTEC archive."""
    r = requests.get(IEM_EVENT, params=iem, headers={"User-Agent": UA["User-Agent"]}, timeout=20)
    r.raise_for_status()
    return warning_text(r.json())


def warning_text(js: dict) -> str:
    parts = []
    rep = js.get("report") or {}
    if rep.get("text"):
        parts.append(rep["text"].strip())
    for st in js.get("svs") or []:
        if st.get("text"):
            parts.append(st["text"].strip())
    if not parts:
        raise ValueError("no text for this warning")
    return ("\n\n" + "─" * 40 + "\n\n").join(parts)


def fetch_lsr(start: datetime, end: datetime, lat0=None, lon0=None, radius_deg=5.0) -> list:
    """NWS local storm reports between start and end (the feed covers the whole country)."""
    params = {"sts": start.strftime("%Y-%m-%dT%H:%MZ"), "ets": end.strftime("%Y-%m-%dT%H:%MZ")}
    r = requests.get(feeds.LSR_URL, params=params, headers=UA, timeout=30)
    r.raise_for_status()
    return feeds.parse_lsr(r.json())


def fetch_sn_reports() -> list:
    """Spotter Network reports (recent, live only)."""
    r = requests.get(feeds.SN_REPORTS, headers={"User-Agent": UA["User-Agent"]}, timeout=20)
    r.raise_for_status()
    return feeds.parse_sn_reports(r.text)
