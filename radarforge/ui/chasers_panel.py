"""The Chasers panel: the storm chasers you follow (Spotter Network), where each one is and how fresh that is,
with Go to, Keep centred and Unfollow, and a box to follow anyone in the feed by name."""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import (QCompleter, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

from ..features import feeds
from ..features.chasers import chaser_color
from ..products.geometry import aeqd_forward
from .panels import _hint, _swatch

UNIT_KM = {"km": 1.0, "mi": 1.609344, "nm": 1.852}


def place_text(maps, x, y, units="mi") -> str:
    """'8 mi SW of Norman' (from the nearest town of 1,000 or more on the map), '' when there's none near."""
    xy = getattr(maps, "city_xy", None)
    if xy is None or len(xy) == 0:
        return ""
    import numpy as np
    pop = getattr(maps, "city_pop", None)
    d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
    if pop is not None:
        d = np.where(np.asarray(pop) >= 1000, d, np.inf)
    i = int(np.argmin(d))
    if not np.isfinite(d[i]) or d[i] > 80:
        return ""
    name = str(maps.city_name[i])
    km = float(d[i])
    if km < 1.5:
        return f"in {name}"
    bearing = (math.degrees(math.atan2(x - xy[i, 0], y - xy[i, 1])) + 360) % 360      # from the town
    return f"{km / UNIT_KM.get(units, 1.609344):.0f} {units} {feeds.compass(bearing)} of {name}"


class ChasersPanel(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        lay.addWidget(_hint("The storm chasers you follow (Spotter Network). They're ringed in gold on the map, "
                            "with their name, even when the chaser layer is off. Click any chaser on the map to "
                            "follow them, or type a name below."))
        add = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Follow a chaser by name…")
        self.names_model = QStringListModel(self)
        comp = QCompleter(self.names_model, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.name.setCompleter(comp)
        self.name.returnPressed.connect(self._add)
        add.addWidget(self.name, 1)
        self.add_btn = QPushButton("Follow")
        self.add_btn.clicked.connect(self._add)
        add.addWidget(self.add_btn)
        lay.addLayout(add)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.itemDoubleClicked.connect(lambda _it: self._go())
        self.list.currentRowChanged.connect(lambda _r: self._buttons())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.go_btn = QPushButton("Go to")
        self.go_btn.setToolTip("Centre the map on them (double-click does too)")
        self.go_btn.clicked.connect(self._go)
        self.keep_btn = QPushButton("Keep centred")
        self.keep_btn.setCheckable(True)
        self.keep_btn.setToolTip("Keep the map centred on them as their position updates (live data)")
        self.keep_btn.toggled.connect(self._keep)
        self.drop_btn = QPushButton("Unfollow")
        self.drop_btn.clicked.connect(self._drop)
        for b in (self.go_btn, self.keep_btn, self.drop_btn):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setProperty("role", "hint")
        lay.addWidget(self.note)
        main.chasers.changed.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------------ list
    def _selected(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def refresh(self):
        ch = self.main.chasers
        self.names_model.setStringList(sorted({c["name"] for c in ch.chasers}))
        names = ch.followed()
        keep = self.main.settings["chaser_keep_centred"] or ""
        cur = self._selected()
        self.list.blockSignals(True)
        self.list.clear()
        now = datetime.now(timezone.utc)
        view = self.main.view
        units = self.main.settings["distance_units"] or "mi"
        me = self.main.settings["my_location"]
        for name in names:
            c = ch.find(name)
            if c is None:
                text = f"{name}\nNot reporting a position right now"
                rgb = (110, 114, 122)
            else:
                x, y = aeqd_forward(c["lat"], c["lon"], view.lat0, view.lon0)
                where = place_text(view.maps, float(x), float(y), units)
                bits = [ch.motion_text(c, now)]
                if where:
                    bits.append(where)
                if isinstance(me, (list, tuple)) and len(me) == 2:
                    dx, dy = aeqd_forward(c["lat"], c["lon"], me[0], me[1])
                    bits.append(f"{math.hypot(float(dx), float(dy)) / UNIT_KM.get(units, 1.609344):.0f} {units} "
                                f"from you")
                text = name + ("  ·  centred" if name == keep else "") + "\n" + " · ".join(bits)
                rgb = chaser_color(c["time"], now)
            it = QListWidgetItem(_swatch(rgb, 12), text)
            it.setData(Qt.UserRole, name)
            it.setToolTip(text)
            self.list.addItem(it)
        rows = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
        self.list.setCurrentRow(rows.index(cur) if cur in rows else (0 if rows else -1))
        self.list.blockSignals(False)
        if not names:
            self.note.setText("No one followed yet.")
        elif not self.main.chasers.is_live():
            self.note.setText("Positions come in while RadarForge shows live data.")
        else:
            age = (time.time() - ch.updated) if ch.updated else None
            self.note.setText("Spotter Network positions, checked every minute" +
                              (f" (last {int(age)} s ago)." if age is not None and age < 600 else "."))
        self._buttons()
        self._follow_centred()

    def _buttons(self):
        name = self._selected()
        c = self.main.chasers.find(name) if name else None
        self.go_btn.setEnabled(c is not None)
        self.drop_btn.setEnabled(name is not None)
        self.keep_btn.blockSignals(True)
        self.keep_btn.setEnabled(name is not None)
        self.keep_btn.setChecked(bool(name) and name == (self.main.settings["chaser_keep_centred"] or ""))
        self.keep_btn.blockSignals(False)

    # ------------------------------------------------------------------ actions
    def _add(self):
        name = self.name.text().strip()
        if not name:
            return
        known = {c["name"].lower(): c["name"] for c in self.main.chasers.chasers}
        name = known.get(name.lower(), name)          # the feed's own spelling, when they're in it
        self.main.chasers.follow(name, True)
        self.name.clear()
        self.refresh()
        rows = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
        if name in rows:
            self.list.setCurrentRow(rows.index(name))
        if name.lower() not in known and self.main.chasers.chasers:
            self.main._status_msg(f"{name} isn't in the chaser feed right now: they'll show when they report")

    def _go(self, name=None):
        name = name or self._selected()
        c = self.main.chasers.find(name) if name else None
        if c is None:
            return
        view = self.main.view
        x, y = aeqd_forward(c["lat"], c["lon"], view.lat0, view.lon0)
        view.set_view(float(x), float(y), max(view.scale, 4.0))

    def _keep(self, on):
        name = self._selected()
        self.main.settings["chaser_keep_centred"] = name if (on and name) else ""
        self.main.settings.save()
        self.refresh()
        if on:
            self._go(name)

    def _drop(self):
        name = self._selected()
        if not name:
            return
        if (self.main.settings["chaser_keep_centred"] or "") == name:
            self.main.settings["chaser_keep_centred"] = ""
        self.main.chasers.follow(name, False)
        self.refresh()

    def _follow_centred(self):
        """Keep centred: the map follows that chaser's newest position (live data)."""
        name = self.main.settings["chaser_keep_centred"] or ""
        if not name or not self.main.chasers.is_live():
            return
        c = self.main.chasers.find(name)
        if c is None or c.get("_centred") == (c["lat"], c["lon"]):
            return
        c["_centred"] = (c["lat"], c["lon"])
        view = self.main.view
        x, y = aeqd_forward(c["lat"], c["lon"], view.lat0, view.lon0)
        view.set_view(float(x), float(y), view.scale)
