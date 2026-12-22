from __future__ import annotations

import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

# NWS forecast, fire and marine zones: what most winter and coastal alerts are issued for. Counties
# come from the map data instead.
ZONE_URL = re.compile(r"^https://api\.weather\.gov/zones/(forecast|public|fire|marine|coastal|offshore)/"
                      r"([A-Z]{2}[ZC]\d{3})$")
GRID_DEG = 0.001                     # ~100 m: shared borders between zones stay identical
KEEP_DAYS = 90                       # zones change a few times a year
RETRY_S = 3600.0
UA = {"User-Agent": "RadarForge/1.0 (NEXRAD viewer)", "Accept": "application/geo+json"}


def zone_id(url: str):
    m = ZONE_URL.match(str(url or "").strip())
    return f"{m.group(1)}_{m.group(2)}" if m else None


def simplify(ring, grid=GRID_DEG):
    """Snap to a fine grid and drop repeats. Neighbouring zones snap the same way, so they still meet."""
    q = np.round(np.asarray(ring, np.float64)[:, :2] / grid)
    keep = np.r_[True, (q[1:] != q[:-1]).any(axis=1)]
    q = q[keep]
    if len(q) > 1 and (q[0] == q[-1]).all():
        q = q[:-1]
    return (q * grid) if len(q) >= 3 else None


def rings_of(geometry) -> list:
    if not isinstance(geometry, dict):
        return []
    t, c = geometry.get("type"), geometry.get("coordinates") or []
    if t == "GeometryCollection":
        return [r for g in geometry.get("geometries") or [] for r in rings_of(g)]
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    out = []
    for poly in polys:
        try:
            r = simplify(np.asarray(poly[0], np.float64))
        except (IndexError, TypeError, ValueError):
            continue
        if r is not None and np.isfinite(r).all():
            out.append(r)
    return out


class ZoneShapes:
    def __init__(self, folder: Path | None, on_loaded=None, session=None, workers=4):
        self.folder = Path(folder) if folder else None
        self.on_loaded = on_loaded
        self._mem: dict = {}
        self._failed: dict = {}
        self._pending: set = set()
        self._fresh = False                # loaded since on_loaded was last called
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="rf-zones")
        self._session = session

    def _path(self, zid):
        return self.folder / f"{zid}.npz" if self.folder else None

    def _from_disk(self, zid):
        p = self._path(zid)
        try:
            if p is None or not p.exists() or time.time() - p.stat().st_mtime > KEEP_DAYS * 86400:
                return None
            with np.load(p) as z:
                pts, starts = z["pts"].astype(np.float64), z["starts"]
            return [pts[a:b] for a, b in zip(starts[:-1], starts[1:])]
        except Exception:
            return None

    def _to_disk(self, zid, rings):
        p = self._path(zid)
        if p is None or not rings:
            return
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            starts = np.cumsum([0] + [len(r) for r in rings])
            tmp = p.with_name(p.stem + ".part.npz")
            np.savez_compressed(tmp, pts=np.concatenate(rings).astype(np.float64), starts=starts)
            tmp.replace(p)
        except OSError:
            pass

    def cached(self, url):
        zid = zone_id(url)
        if zid is None:
            return None
        with self._lock:
            r = self._mem.get(zid)
        if r is None:
            r = self._from_disk(zid)
            if r is not None:
                with self._lock:
                    self._mem[zid] = r
        return r

    def rings_for(self, urls) -> list | None:
        """Every zone's outline, or None while any is still missing (they're fetched meanwhile)."""
        urls = list(urls or ())
        if not urls or not all(zone_id(u) for u in urls):
            return None                    # county-based, or a kind of area this doesn't know: counties
        out, missing = [], []
        for u in urls:
            r = self.cached(u)
            if r is None:
                missing.append(u)
            else:
                out.extend(r)
        if missing:
            self.fetch(missing)
            return None
        return out or None

    def fetch(self, urls):
        now = time.time()
        with self._lock:
            todo = []
            for u in urls:
                zid = zone_id(u)
                if zid is None or zid in self._pending or zid in self._mem or now - self._failed.get(zid, 0) < RETRY_S:
                    continue
                self._pending.add(zid)
                todo.append((zid, u))
        for zid, u in todo:
            self._pool.submit(self._load, zid, u)

    def _load(self, zid, url):
        ok = False
        try:
            import requests
            r = (self._session or requests).get(url, headers=UA, timeout=30)
            if r.status_code == 200:
                rings = rings_of((r.json() or {}).get("geometry"))
                if rings:
                    self._to_disk(zid, rings)
                    with self._lock:
                        self._mem[zid] = rings
                        self._fresh = True
                    ok = True
        except Exception:
            ok = False
        finally:
            with self._lock:
                self._pending.discard(zid)
                if not ok:
                    self._failed[zid] = time.time()
                tell = not self._pending and self._fresh
                if tell:
                    self._fresh = False
        if tell and self.on_loaded is not None:
            self.on_loaded()                       # once per burst of zones
