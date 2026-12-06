"""Settings window (categories on the left) and the theme editor."""
from __future__ import annotations

import copy
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import themes
from ..features.warnings import (
    BASE_CODE,
    CLASSIC_PRESET,
    LINE_KINDS,
    NWS_PRESET,
    VARIANTS,
    default_line,
)
from ..products import catalog, colortable
from . import icons
from .settings_editors import (
    MapStyleEditor,
    ThemeEditor,
    WarningLineDialog,
    _form,
    _hint,
    _line,
    _LineButton,
    _page,
    _title,
)


def theme_preview_icon(t, w=72, h=40):
    """A little swatch picture of a theme: window, accent, map, lines."""
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    ui, mp = t["ui"], t["map"]
    p.setPen(themes.qcolor(ui["border"]))
    p.setBrush(themes.qcolor(ui["window"]))
    p.drawRoundedRect(0, 0, w - 1, h - 1, 5, 5)
    p.fillRect(1, 1, w - 2, 8, themes.qcolor(ui["header"]))
    p.fillRect(4, 3, 14, 4, themes.qcolor(ui["accent"]))
    p.fillRect(5, 12, w - 26, h - 16, themes.qcolor(mp["map_bg"]))
    p.setPen(themes.qcolor(mp["states"]))
    p.drawLine(8, h - 12, w - 26, 16)
    p.setPen(themes.qcolor(mp["counties"]))
    p.drawLine(10, 16, w - 30, h - 7)
    p.setPen(themes.qcolor(mp["roads"]))
    p.drawLine(5, h - 20, w - 24, h - 9)
    p.fillRect(w - 18, 12, 13, h - 16, themes.qcolor(ui["panel"]))
    p.fillRect(w - 16, 15, 9, 3, themes.qcolor(ui["text"]))
    p.fillRect(w - 16, 21, 7, 3, themes.qcolor(ui["dim"]))
    p.end()
    return QIcon(pm)


class SettingsDialog(QDialog):
    # how it works, then what it looks like
    PAGES = ["General", "Display", "Loop & live", "Data layers", "Alerts & warnings", "Colour tables",
             "Warning colours", "Themes", "Map style", "Performance"]
    OLD_NAMES = {"Alerts": "Alerts & warnings", "Warnings": "Warning colours", "Environment": "Display"}

    def __init__(self, settings, parent=None, page=None):
        super().__init__(parent)
        self.s = settings
        self.main = parent
        self.setWindowTitle("Settings")
        self.resize(820, 580)
        self._theme_start = settings["theme"]
        self.nav = QListWidget()
        self.nav.setProperty("role", "nav")
        self.nav.setFixedWidth(170)
        self.nav.setIconSize(QSize(18, 18))
        self.pages = QStackedWidget()
        nav_icons = {"General": "settings", "Display": "layers", "Loop & live": "play",
                     "Colour tables": "palette", "Warning colours": "warning", "Themes": "theme", "Map style": "layers",
                     "Performance": "box3d", "Data layers": "satellite", "Alerts & warnings": "pin"}
        for name in self.PAGES:
            it = QListWidgetItem(icons.icon(nav_icons.get(name, "settings")), name)
            it.setSizeHint(QSize(0, 34))
            self.nav.addItem(it)
            page_fn = {"Loop & live": "loop", "Colour tables": "colour", "Map style": "map_style",
                       "Data layers": "data_layers", "Alerts & warnings": "alerts",
                       "Warning colours": "warnings"}.get(name, name.lower())
            self.pages.addWidget(getattr(self, "_page_" + page_fn)())
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.nav)
        body.addWidget(self.pages, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 10)
        lay.addLayout(body, 1)
        row = QHBoxLayout()
        row.setContentsMargins(12, 0, 12, 0)
        row.addWidget(bb)
        lay.addLayout(row)
        page = self.OLD_NAMES.get(page, page)
        self.nav.setCurrentRow(self.PAGES.index(page) if page in self.PAGES else 0)

    # ------------------------------------------------------------------ pages
    def _page_general(self):
        w, lay = _page("General", "Units, start-up and the mouse.")
        f = _form()
        s = self.s
        self.units = QComboBox()
        self.units.addItems(["nm", "km", "mi"])
        self.units.setCurrentText(s["distance_units"])
        f.addRow("Distance units", self.units)
        self.start_live = QCheckBox("Start in live mode on the last radar used")
        self.start_live.setChecked(bool(s["start_live"]))
        f.addRow("On launch", self.start_live)
        self.invert = QCheckBox("Invert mouse-wheel zoom")
        self.invert.setChecked(bool(s["invert_scroll"]))
        f.addRow("Mouse", self.invert)
        self.hover = QCheckBox("Show pop-up text for warnings, storms and placefiles")
        self.hover.setChecked(bool(s["hover_text"]))
        f.addRow("", self.hover)
        self.link = QCheckBox("Linked cursor across panels")
        self.link.setChecked(bool(s["cursor_link"]))
        f.addRow("", self.link)
        self.upd_check = QCheckBox("Check for updates automatically (about once a day)")
        self.upd_check.setChecked(bool(s["update_check"]))
        f.addRow("Updates", self.upd_check)
        f.addRow("", _hint("Help → Check for updates… looks right away."))
        lay.addLayout(f)
        lay.addStretch(1)
        return w

    def _page_display(self):
        w, lay = _page("Display", "How radar data is drawn.")
        f = _form()
        s = self.s
        self.smooth = QCheckBox("Smooth radar data (like GR2Analyst)")
        self.smooth.setChecked(bool(s["gpu_smooth"]))
        f.addRow("Smoothing", self.smooth)
        self.vfilter = QComboBox()
        self.vfilter.addItems(["Off (raw data)", "Normal", "Aggressive"])
        self.vfilter.setCurrentIndex(int(s["velocity_filter"]))
        f.addRow("Velocity noise filter", self.vfilter)
        f.addRow("", _hint("Removes noisy velocity in weak echo. Strong storms and couplets are never filtered."))
        self.dealias = QCheckBox("Dealias velocity (unfold aliased velocities)")
        self.dealias.setChecked(bool(s["dealias_velocity"]))
        f.addRow("Velocity", self.dealias)
        self.trail = QCheckBox("Σ Max value trail (most extreme value over the loop)")
        self.trail.setChecked(bool(s["trail_mode"]))
        f.addRow("Trail", self.trail)
        self.legend = QCheckBox("Show colour bars")
        self.legend.setChecked(bool(s["show_legend"]))
        f.addRow("Panels", self.legend)
        f.addRow("", _hint("These are also on the tool rail at the left and in the drawer (Layers, F8)."))
        self.maps_under = QCheckBox("Draw roads, borders and lakes under the radar data")
        self.maps_under.setChecked(bool(s["maps_under_radar"]))
        f.addRow("Map lines", self.maps_under)
        f.addRow("", _hint("Echoes then cover the map lines. Off: the lines are drawn on top, so they show "
                           "through the storms. Also in Layers → Map."))
        # (these had a page of their own, "Environment")
        self.fz = QDoubleSpinBox()
        self.fz.setRange(0, 25000)
        self.fz.setSingleStep(500)
        self.fz.setSuffix(" ft MSL")
        self.fz.setValue(float(self.s["freezing_level_ft"]))
        self.m20 = QDoubleSpinBox()
        self.m20.setRange(0, 40000)
        self.m20.setSingleStep(500)
        self.m20.setSuffix(" ft MSL")
        self.m20.setValue(float(self.s["minus20_level_ft"]))
        f.addRow("Hail: 0 °C height", self.fz)
        f.addRow("−20 °C height", self.m20)
        f.addRow("", _hint("Used by the hail estimates (MESH, POSH). Take them from a nearby sounding or model "
                           "analysis."))
        lay.addLayout(f)
        lay.addStretch(1)
        return w

    def _page_data_layers(self):
        from ..features import mrms, satellite
        w, lay = _page("Data layers", "Satellite, lightning, MRMS and camera options. Switch the layers themselves "
                                      "on and off from the Layers menu or the drawer (Layers, F8).")
        f = _form()
        s = self.s
        self.sat_channel = QComboBox()
        for k, (_n, label) in satellite.CHANNELS.items():
            self.sat_channel.addItem(label, k)
        self.sat_channel.setCurrentIndex(max(0, self.sat_channel.findData(s["satellite_channel"])))
        f.addRow("Satellite channel", self.sat_channel)
        self.sat_enhance = QCheckBox("Colour-enhanced infrared / water vapour")
        self.sat_enhance.setChecked(bool(s["satellite_enhance"]))
        f.addRow("", self.sat_enhance)
        self.sat_opacity = QSpinBox()
        self.sat_opacity.setRange(20, 100)
        self.sat_opacity.setSuffix(" %")
        self.sat_opacity.setValue(int(round(float(s["satellite_opacity"] or 0.85) * 100)))
        f.addRow("Satellite opacity", self.sat_opacity)
        self.ltg_minutes = QComboBox()
        for v in (5, 10, 15, 30):
            self.ltg_minutes.addItem(f"Last {v} minutes", v)
        self.ltg_minutes.setCurrentIndex(max(0, self.ltg_minutes.findData(int(s["lightning_minutes"] or 10))))
        f.addRow("Lightning flashes", self.ltg_minutes)
        self.mrms_product = QComboBox()
        for k, v in mrms.PRODUCTS.items():
            self.mrms_product.addItem(v[0], k)
        self.mrms_product.setCurrentIndex(max(0, self.mrms_product.findData(s["mrms_product"])))
        f.addRow("MRMS swath", self.mrms_product)
        self.mrms_opacity = QSpinBox()
        self.mrms_opacity.setRange(20, 100)
        self.mrms_opacity.setSuffix(" %")
        self.mrms_opacity.setValue(int(round(float(s["mrms_opacity"] or 0.8) * 100)))
        f.addRow("MRMS opacity", self.mrms_opacity)
        cams = QPushButton("Camera sources && keys…")
        cams.clicked.connect(lambda: self.main.open_camera_sources() if self.main is not None else None)
        f.addRow("Street cameras", cams)
        lay.addLayout(f)
        lay.addStretch(1)
        return w

    def _page_alerts(self):
        from ..features import alerts
        w, lay = _page("Alerts & warnings", "Sounds and notifications for your saved locations (live data, while "
                                            "RadarForge is open), and how warnings behave. Each place's rules are set "
                                            "in Tools → Saved locations & alerts; warning lines on Warning colours.")
        f = _form()
        s = self.s
        self.alert_sound = QComboBox()
        for k, label in alerts.SOUNDS.items():
            self.alert_sound.addItem(label, k)
        self.alert_sound.setCurrentIndex(max(0, self.alert_sound.findData(s["alert_sound"] or "chime")))
        f.addRow("Alert sound", self.alert_sound)
        self.alert_volume = QSpinBox()
        self.alert_volume.setRange(0, 100)
        self.alert_volume.setSuffix(" %")
        self.alert_volume.setValue(int(round(float(s["alert_volume"] or 0.8) * 100)))
        f.addRow("Volume", self.alert_volume)
        test = QPushButton("Play it")

        def play():
            if self.main is not None:
                s["alert_volume"] = self.alert_volume.value() / 100.0
                self.main.notifier.play(self.alert_sound.currentData())
        test.clicked.connect(play)
        f.addRow("", test)
        self.warn_loc = QCheckBox("Alert me when a warning covers my location")
        self.warn_loc.setChecked(bool(s["warn_at_location"]))
        f.addRow("My location", self.warn_loc)
        self.warn_iem = QCheckBox("Fastest warnings: also watch Iowa State's live feed")
        self.warn_iem.setToolTip("Tornado, severe thunderstorm and flash flood warnings are checked every 10 s at "
                                 "the NWS and every 15 s at Iowa State, which reads the NWS's own text feed and is "
                                 "often a minute or more ahead of the NWS alert service. Whichever has a warning "
                                 "first puts it on the map.")
        self.warn_iem.setChecked(bool(s["warnings_iem"]))
        f.addRow("Speed", self.warn_iem)
        places = QPushButton("Saved locations && alerts…")
        places.clicked.connect(lambda: self.main.open_locations() if self.main is not None else None)
        f.addRow("Places", places)
        # (these were at the bottom of the warning colours)
        self.go_nearest = QCheckBox("Going to a warning switches to the radar nearest it")
        self.go_nearest.setChecked(bool(self.s["go_to_nearest_radar"]))
        f.addRow("Warnings", self.go_nearest)
        self.flash_s = QSpinBox()
        self.flash_s.setRange(0, 60)
        self.flash_s.setSuffix(" s")
        self.flash_s.setSpecialValueText("never")
        self.flash_s.setValue(int(self.s["warning_flash_s"] or 0))
        self.flash_s.setToolTip("Live data: a warning that has just been issued, or upgraded (e.g. a tornado warning "
                                "that becomes \"observed\"), pulses on the map this long")
        f.addRow("Flash a new warning for", self.flash_s)
        lay.addLayout(f)
        lay.addStretch(1)
        return w

    def _page_loop(self):
        w, lay = _page("Loop & live", "How many frames to keep and how fast they play. The fps and frames buttons beside "
                                       "the timeline change the same settings.")
        f = _form()
        s = self.s
        self.frames = QSpinBox()
        self.frames.setRange(1, 60)
        self.frames.setValue(int(s["loop_frames"]))
        self.frames.setToolTip("How many volumes each radar's loop loads (10 by default). More frames take "
                               "longer to load and use more memory.")
        f.addRow("Frames to load per radar", self.frames)
        self.fps = QDoubleSpinBox()
        self.fps.setRange(0.5, 30)
        self.fps.setSuffix(" frames/s")
        self.fps.setValue(float(s["loop_fps"]))
        f.addRow("Loop speed", self.fps)
        self.dwell = QDoubleSpinBox()
        self.dwell.setRange(0, 10)
        self.dwell.setSuffix(" s")
        self.dwell.setValue(float(s["loop_dwell"]))
        f.addRow("Pause on last frame", self.dwell)
        self.poll = QSpinBox()
        self.poll.setRange(5, 300)
        self.poll.setSuffix(" s")
        self.poll.setValue(int(s["live_poll_seconds"]))
        f.addRow("Check for new data every", self.poll)
        lay.addLayout(f)
        # ---- where live Level II comes from
        lay.addWidget(_title("Live Level II source"))
        lay.addWidget(_hint("NOAA's data on AWS, or a GR2Analyst-style polling server (the address you would put "
                            "in GR2Analyst under File → Configure Polling). For a subscription server put the "
                            "user name and password in the address: https://user:password@server/path/ (it is "
                            "stored in your settings file as written). Archive data always comes from AWS, and "
                            "Level III too. If the polling server can't be reached, live data comes from AWS."))
        self.servers = [dict(x) for x in (s["polling_servers"] or []) if isinstance(x, dict) and x.get("url")]
        f2 = _form()
        self.source = QComboBox()
        f2.addRow("Live data from", self.source)
        lay.addLayout(f2)
        self.server_list = QListWidget()
        self.server_list.setMaximumHeight(110)
        lay.addWidget(self.server_list)
        row = QHBoxLayout()
        for text, fn in (("Add…", self._server_add), ("Edit…", self._server_edit), ("Remove", self._server_remove),
                         ("Test", self._server_test)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.server_status = _hint("")
        lay.addWidget(self.server_status)
        self._fill_servers(s["l2_source"] or "aws")
        lay.addStretch(1)
        return w

    # ---- polling servers
    def _fill_servers(self, current=None):
        cur = current if current is not None else (self.source.currentData() or "aws")
        self.source.blockSignals(True)
        self.source.clear()
        self.source.addItem("NOAA on AWS (default)", "aws")
        for x in self.servers:
            self.source.addItem(f"{x.get('name') or x['url']}  (polling server)", x["url"])
        i = self.source.findData(cur)
        self.source.setCurrentIndex(i if i >= 0 else 0)
        self.source.blockSignals(False)
        from ..data.polling import safe_url
        self.server_list.clear()
        for x in self.servers:
            self.server_list.addItem(f"{x.get('name') or '(no name)'}  —  {safe_url(x['url'])}")

    def _server_dialog(self, server=None):
        d = QDialog(self)
        d.setWindowTitle("Polling server")
        form = QFormLayout(d)
        name = QLineEdit((server or {}).get("name", ""))
        url = QLineEdit((server or {}).get("url", "https://"))
        url.setMinimumWidth(380)
        url.setPlaceholderText("https://mesonet-nexrad.agron.iastate.edu/level2/raw/")
        form.addRow("Name", name)
        form.addRow("Address", url)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        form.addRow(bb)
        if d.exec() != QDialog.Accepted:
            return None
        u = url.text().strip()
        if not u.lower().startswith(("http://", "https://")) or len(u) < 12:
            QMessageBox.warning(self, "Polling server", "The address must start with http:// or https://")
            return None
        from urllib.parse import urlsplit
        return {"name": name.text().strip() or (urlsplit(u).hostname or u), "url": u}

    def _server_add(self):
        x = self._server_dialog()
        if x:
            self.servers.append(x)
            self._fill_servers(x["url"])

    def _server_edit(self):
        i = self.server_list.currentRow()
        if i < 0 or i >= len(self.servers):
            return
        old = self.servers[i]
        x = self._server_dialog(old)
        if x:
            was = self.source.currentData() == old["url"]
            self.servers[i] = x
            self._fill_servers(x["url"] if was else None)

    def _server_remove(self):
        i = self.server_list.currentRow()
        if 0 <= i < len(self.servers):
            gone = self.servers.pop(i)
            self._fill_servers("aws" if self.source.currentData() == gone["url"] else None)

    def _server_test(self):
        """Lists the current radar on the selected server (or the one chosen above)."""
        i = self.server_list.currentRow()
        url = self.servers[i]["url"] if 0 <= i < len(self.servers) else self.source.currentData()
        if not url or url == "aws":
            self.server_status.setText("Pick a polling server in the list to test it.")
            return
        from ..data import aws
        from ..data.polling import PollingClient, safe_url
        site = self.s["site"] or "KTLX"
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            files = PollingClient(url, site, timeout=10).list()
            if files:
                txt = (f"✓ {safe_url(url)}: {len(files)} {site} volumes, the newest from "
                       f"{files[-1].time:%Y-%m-%d %H:%M}Z.")
            else:
                txt = f"✗ {safe_url(url)} answered, but lists no {site} volumes."
        except Exception as exc:
            txt = f"✗ {safe_url(url)}: {aws.friendly_error(exc)}"
        finally:
            QApplication.restoreOverrideCursor()
        self.server_status.setText(txt)

    def _page_colour(self):
        w, lay = _page("Colour tables", "GR2Analyst / GRLevelX .pal files work directly. "
                                        "You can also drag a .pal file onto a radar panel.")
        self.ct = QTableWidget(0, 2)
        self.ct.setHorizontalHeaderLabels(["Product", "Colour table"])
        self.ct.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.ct.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.ct.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ct.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ct.verticalHeader().setVisible(False)
        self.ct.setAlternatingRowColors(True)
        self.ct.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(self.ct, 1)
        hb = QHBoxLayout()
        load = QPushButton("Load .pal for selected…")
        reset = QPushButton("Use default")
        hb.addWidget(load)
        hb.addWidget(reset)
        hb.addStretch(1)
        lay.addLayout(hb)
        load.clicked.connect(self._load_pal)
        reset.clicked.connect(self._reset_pal)
        self.ct.doubleClicked.connect(lambda _i: self._load_pal())
        self.overrides = dict(self.s["palette_overrides"])
        self._fill_ct()
        return w

    def _page_warnings(self):
        w, lay = _page("Warning colours", "Every warning type and threat level has its own line. "
                                   "Click a line to change its colour, width and style. The defaults are the "
                                   "classic colours: green flash flood, yellow severe thunderstorm, red tornado, "
                                   "magenta for a reported, PDS or emergency tornado. Higher threat levels "
                                   "also get thicker or doubled lines.")
        self.warn_lines = {}
        user = dict(self.s["warning_lines"] or {})
        legacy = dict(self.s["warning_colors"] or {})
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(5)
        for row, (code, ev, label, _d, _p) in enumerate(VARIANTS):
            color, width, kind = default_line(code)
            if BASE_CODE.get(ev) == code and legacy.get(ev):
                color = legacy[ev]
            o = user.get(code) or {}
            line = {"color": o.get("color", color), "width": float(o.get("width", width)),
                    "kind": o.get("kind", kind) if o.get("kind", kind) in LINE_KINDS else kind}
            self.warn_lines[code] = line
            btn = _LineButton(line)
            btn.setToolTip(f"Change the {label} line")
            btn.clicked.connect(lambda _c=False, c=code, b=btn: self._edit_line(c, b))
            grid.addWidget(btn, row, 0)
            cl = QLabel(code)
            cl.setStyleSheet("font-weight: bold;")
            grid.addWidget(cl, row, 1)
            grid.addWidget(QLabel(label.replace(" - ", " – ")), row, 2)
        grid.setColumnStretch(2, 1)
        self._line_buttons = {grid.itemAtPosition(r, 0).widget(): VARIANTS[r][0] for r in range(len(VARIANTS))}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setLayout(grid)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        hb = QHBoxLayout()
        classic = QPushButton("Classic colours (default)")
        classic.setToolTip("Green flash flood, yellow severe thunderstorm, red tornado, magenta reported / PDS / "
                           "emergency tornado")
        nws = QPushButton("NWS colours")
        nws.setToolTip("The National Weather Service's own colours (dark red flash flood, orange severe "
                       "thunderstorm); threat levels are told apart by the line style")
        classic.clicked.connect(lambda: self._line_preset(CLASSIC_PRESET))
        nws.clicked.connect(lambda: self._line_preset(NWS_PRESET))
        hb.addWidget(classic)
        hb.addWidget(nws)
        hb.addStretch(1)
        lay.addLayout(hb)
        lay.addWidget(_hint("Going to a warning and flashing new ones: Alerts & warnings."))
        return w

    def _edit_line(self, code, btn):
        d = WarningLineDialog(code, self.warn_lines[code], self)
        if d.exec():
            self.warn_lines[code] = d.line
            btn.set_line(d.line)

    def _line_preset(self, preset):
        for b, code in self._line_buttons.items():
            c, wdt, k = preset.get(code) or default_line(code)
            self.warn_lines[code] = {"color": c, "width": wdt, "kind": k}
            b.set_line(self.warn_lines[code])

    def _page_themes(self):
        w, lay = _page("Themes", "Pick a theme to try it right away. Themes are .rftheme files; drop one onto the "
                                 "RadarForge window, import it here, or make your own.")
        self.theme_list = QListWidget()
        self.theme_list.setIconSize(QSize(72, 40))
        self.theme_list.setSpacing(2)
        self.theme_list.currentItemChanged.connect(self._theme_selected)
        lay.addWidget(self.theme_list, 1)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        self.t_new = QPushButton("New from selected…")
        self.t_edit = QPushButton("Edit…")
        self.t_import = QPushButton("Import…")
        self.t_export = QPushButton("Export…")
        self.t_delete = QPushButton("Delete")
        self.t_folder = QPushButton("Open themes folder")
        for i, b in enumerate((self.t_new, self.t_edit, self.t_delete, self.t_import, self.t_export, self.t_folder)):
            grid.addWidget(b, i // 3, i % 3)
        lay.addLayout(grid)
        self.t_new.clicked.connect(self._theme_new)
        self.t_edit.clicked.connect(self._theme_edit)
        self.t_import.clicked.connect(self._theme_import)
        self.t_export.clicked.connect(self._theme_export)
        self.t_delete.clicked.connect(self._theme_delete)
        self.t_folder.clicked.connect(self._theme_folder)
        self._fill_themes(self.s["theme"])
        return w

    def _page_map_style(self):
        w, lay = _page("Map style", "Colours and fonts for roads, borders, radar sites and city names. They belong to "
                                    "the theme chosen on the Themes page; changing a built-in theme saves your "
                                    "version as a new theme (\"… – my map\").")
        self.map_style = MapStyleEditor(self._map_style_changed)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(self.map_style)
        lay.addWidget(sa, 1)
        row = QHBoxLayout()
        self.map_style_note = _hint("")
        row.addWidget(self.map_style_note, 1)
        reset = QPushButton("Undo my changes")
        reset.clicked.connect(lambda: self._map_style_reset())
        row.addWidget(reset)
        lay.addLayout(row)
        self._map_style_dirty = False
        self._map_style_reset(preview=False)          # opening Settings must not re-style the whole app
        return w

    def _map_style_base(self):
        t = self._current_theme() if hasattr(self, "theme_list") else None
        return themes.normalize(t or themes.find(self.s["theme"]))

    def _map_style_reset(self, preview=True):
        base = self._map_style_base()
        self.map_style.load(base)
        was_dirty, self._map_style_dirty = self._map_style_dirty, False
        self.map_style_note.setText(f"Editing the map part of “{base['name']}”.")
        if preview and was_dirty and self.main is not None:
            self.main.preview_theme(base)
            self._previewed = True

    def _map_style_changed(self):
        self._map_style_dirty = True
        base = self._map_style_base()
        t = self.map_style.apply_to(base)
        builtin = any(x["name"] == base["name"] for x in themes.builtin_themes())
        self.map_style_note.setText(f"Editing “{base['name']}”" + (" – saved as “" + base["name"] + " – my map” when "
                                                                    "you click OK." if builtin else
                                                                    " – saved when you click OK."))
        if self.main is not None:
            self.main.preview_theme(t)
            self._previewed = True

    def _save_map_style(self):
        """OK: keep the map style edits (a built-in theme becomes a user copy). Returns the theme name to use."""
        base = self._map_style_base()
        t = self.map_style.apply_to(base)
        src = self._current_theme() or {}
        if src.get("_builtin") or any(x["name"] == base["name"] for x in themes.builtin_themes()):
            t["name"] = f"{base['name']} – my map"
            themes.save_theme(t)
        else:
            themes.save_theme(t, src.get("_path"))
        return t["name"]

    def _page_performance(self):
        w, lay = _page("Performance", "Memory and drawing. The defaults suit most computers.")
        f = _form()
        s = self.s
        self.vcache = QSpinBox()
        self.vcache.setRange(1, 30)
        self.vcache.setValue(int(s["volume_cache"]))
        f.addRow("Decoded volumes kept in RAM", self.vcache)
        f.addRow("", _hint("The minimum. RadarForge keeps the whole loop decoded (compressed, about 10 MB a "
                           "volume) so it plays without stutter."))
        self.icache = QSpinBox()
        self.icache.setRange(100, 8000)
        self.icache.setSuffix(" MB")
        self.icache.setValue(int(s["image_cache_mb"]))
        f.addRow("Rendered image cache", self.icache)
        f.addRow("", _hint("Never less than the loop on screen needs (frames × panels)."))
        from ..memory import describe
        used = describe()
        if used:
            f.addRow("Memory in use", QLabel(used))
        self.scene_cache = QCheckBox("Reuse the drawn map while only the mouse moves (much faster hover)")
        self.scene_cache.setChecked(bool(s["scene_cache"]))
        f.addRow("Drawing", self.scene_cache)
        f.addRow("", _hint("Turn this off if the map or buttons stop updating with your graphics driver. "
                           "Takes effect after a restart."))
        lay.addLayout(f)
        lay.addWidget(_line())
        lay.addWidget(QLabel("<b>Graphics</b>"))
        info = getattr(getattr(self.main, "view", None), "gl_info", "") or "unknown"
        from ..gl_setup import is_software, label
        plat = s["gl_platform"]
        gl = QLabel(f"OpenGL: {info}<br>Display: {label(plat) if plat else 'automatic'}")
        gl.setWordWrap(True)
        gl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(gl)
        if is_software(info):
            lay.addWidget(_hint("⚠ This is software rendering, which is slow. Updating the graphics driver usually "
                                "fixes it."))
        redetect = QPushButton("Detect the best OpenGL setup again on next start")
        redetect.clicked.connect(self._gl_reset)
        log = QPushButton("Open log file")
        log.setToolTip("Everything RadarForge printed this session, including graphics errors")
        log.clicked.connect(self._open_log)
        row = QHBoxLayout()
        row.addWidget(redetect)
        row.addWidget(log)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)
        return w

    # ------------------------------------------------------------------ colour tables
    def _fill_ct(self):
        self.ct.setRowCount(len(catalog.PRODUCTS))
        for r, p in enumerate(catalog.PRODUCTS):
            a = QTableWidgetItem(p.name)
            a.setData(Qt.UserRole, p.id)
            self.ct.setItem(r, 0, a)
            path = self.overrides.get(p.id)
            b = QTableWidgetItem(os.path.basename(path) if path else f"default ({p.palette})")
            b.setToolTip(path or "Built-in table")
            if not path:
                b.setForeground(self.palette().placeholderText())
            self.ct.setItem(r, 1, b)

    def _load_pal(self):
        r = self.ct.currentRow()
        if r < 0:
            QMessageBox.information(self, "Colour table", "Select a product first.")
            return
        pid = self.ct.item(r, 0).data(Qt.UserRole)
        path, _ = QFileDialog.getOpenFileName(self, "Colour table", "", "Colour tables (*.pal *.txt);;All files (*)")
        if not path:
            return
        try:
            ct = colortable.load_pal(path)
            if not ct.entries:
                raise ValueError("no Color: entries found")
        except Exception as exc:
            QMessageBox.warning(self, "Colour table", f"Could not read {path}:\n{exc}")
            return
        fam, label = colortable.table_family(ct)
        if fam != catalog.get(pid).palette:
            what = colortable.FAMILY_NAMES.get(fam, fam) if fam else label
            if QMessageBox.question(self, "Colour table doesn't match",
                                    f"This table was made for {what}, not {catalog.get(pid).name}. Use it anyway?"
                                    ) != QMessageBox.Yes:
                return
        self.overrides[pid] = path
        self._fill_ct()
        self.ct.selectRow(r)

    def _reset_pal(self):
        r = self.ct.currentRow()
        if r >= 0:
            self.overrides.pop(self.ct.item(r, 0).data(Qt.UserRole), None)
            self._fill_ct()
            self.ct.selectRow(r)

    # ------------------------------------------------------------------ themes
    def _fill_themes(self, select=None):
        self.theme_list.blockSignals(True)
        self.theme_list.clear()
        self._themes = themes.all_themes()
        sel_row = 0
        for i, t in enumerate(self._themes):
            kind = "built-in" if t.get("_builtin") else "custom"
            it = QListWidgetItem(theme_preview_icon(t), f"{t['name']}\n{kind}" +
                                 (f" · by {t['author']}" if t.get("author") else ""))
            it.setData(Qt.UserRole, i)
            it.setSizeHint(QSize(0, 48))
            self.theme_list.addItem(it)
            if t["name"] == select:
                sel_row = i
        self.theme_list.setCurrentRow(sel_row)
        self.theme_list.blockSignals(False)
        self._update_theme_buttons()

    def _current_theme(self):
        it = self.theme_list.currentItem()
        return self._themes[it.data(Qt.UserRole)] if it is not None else None

    def _update_theme_buttons(self):
        t = self._current_theme()
        custom = t is not None and not t.get("_builtin")
        self.t_edit.setEnabled(custom)
        self.t_delete.setEnabled(custom)
        self.t_export.setEnabled(t is not None)

    def _theme_selected(self, *_):
        t = self._current_theme()
        self._update_theme_buttons()
        if t is not None and self.main is not None:
            self.main.apply_theme(t["name"], save=False)
            self._previewed = True
        if hasattr(self, "map_style"):
            self._map_style_reset(preview=False)          # apply_theme above already shows the theme

    def _theme_new(self):
        base = self._current_theme() or themes.find(None)
        name, ok = QInputDialog.getText(self, "New theme", "Name for the new theme:",
                                        text=f"{base['name']} (my version)")
        if not ok or not name.strip():
            return
        t = copy.deepcopy(themes.clean(base))
        t["name"] = name.strip()
        ed = ThemeEditor(t, self.main, self)
        if ed.exec():
            themes.save_theme(ed.theme)
            self._fill_themes(ed.theme["name"])
            self._theme_selected()
        else:
            self._theme_selected()

    def _theme_edit(self):
        t = self._current_theme()
        if t is None or t.get("_builtin"):
            return
        ed = ThemeEditor(themes.clean(t), self.main, self)
        if ed.exec():
            old = t.get("_path")
            new_path = themes.save_theme(ed.theme)
            if old and os.path.abspath(old) != os.path.abspath(new_path):
                try:
                    os.remove(old)
                except OSError:
                    pass
            self._fill_themes(ed.theme["name"])
        self._theme_selected()

    def _theme_import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import theme", os.path.expanduser("~"),
                                              "RadarForge themes (*.rftheme *.json);;All files (*)")
        if not path:
            return
        try:
            t = themes.import_file(path)
        except Exception as exc:
            QMessageBox.warning(self, "Import theme", f"Couldn't import {os.path.basename(path)}:\n{exc}")
            return
        self._fill_themes(t["name"])
        self._theme_selected()

    def _theme_export(self):
        t = self._current_theme()
        if t is None:
            return
        default = os.path.join(os.path.expanduser("~"), themes._slug(t["name"]) + themes.EXT)
        path, _ = QFileDialog.getSaveFileName(self, "Export theme", default, "RadarForge theme (*.rftheme)")
        if path:
            themes.save_theme(t, path)

    def _theme_delete(self):
        t = self._current_theme()
        if t is None or t.get("_builtin"):
            return
        if QMessageBox.question(self, "Delete theme", f"Delete the theme “{t['name']}”?") != QMessageBox.Yes:
            return
        themes.delete_theme(t)
        self._fill_themes(themes.DEFAULT["name"])
        self._theme_selected()

    def _theme_folder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        themes.THEME_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(themes.THEME_DIR)))

    # ------------------------------------------------------------------ misc
    def _open_log(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from ..config import LOG_FILE
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOG_FILE)))

    def _gl_reset(self):
        self.s["gl_platform"] = None
        self.s["gl_format"] = None
        self.s.save()
        QMessageBox.information(self, "OpenGL", "RadarForge will test the graphics setup again next time it starts.")

    def reject(self):
        if self.main is not None:
            if getattr(self, "_previewed", False):
                self.main.apply_theme(self._theme_start, save=False)      # undo any theme preview
        super().reject()

    def _ok(self):
        s = self.s
        s["distance_units"] = self.units.currentText()
        s["start_live"] = self.start_live.isChecked()
        s["invert_scroll"] = self.invert.isChecked()
        s["hover_text"] = self.hover.isChecked()
        s["maps_under_radar"] = self.maps_under.isChecked()
        s["cursor_link"] = self.link.isChecked()
        s["update_check"] = self.upd_check.isChecked()
        s["gpu_smooth"] = self.smooth.isChecked()
        s["velocity_filter"] = self.vfilter.currentIndex()
        s["show_legend"] = self.legend.isChecked()
        s["dealias_velocity"] = self.dealias.isChecked()
        s["trail_mode"] = self.trail.isChecked()
        s["satellite_channel"] = self.sat_channel.currentData()
        s["satellite_enhance"] = self.sat_enhance.isChecked()
        s["satellite_opacity"] = self.sat_opacity.value() / 100.0
        s["lightning_minutes"] = self.ltg_minutes.currentData()
        s["mrms_product"] = self.mrms_product.currentData()
        s["mrms_opacity"] = self.mrms_opacity.value() / 100.0
        s["alert_sound"] = self.alert_sound.currentData()
        s["alert_volume"] = self.alert_volume.value() / 100.0
        s["warn_at_location"] = self.warn_loc.isChecked()
        s["warnings_iem"] = self.warn_iem.isChecked()
        s["loop_frames"] = self.frames.value()
        s["loop_fps"] = self.fps.value()
        s["loop_dwell"] = self.dwell.value()
        s["live_poll_seconds"] = self.poll.value()
        s["polling_servers"] = self.servers
        old_source = s["l2_source"] or "aws"
        s["l2_source"] = self.source.currentData() or "aws"
        self._source_changed = s["l2_source"] != old_source
        s["freezing_level_ft"] = self.fz.value()
        s["minus20_level_ft"] = self.m20.value()
        s["palette_overrides"] = self.overrides
        lines = {}
        for code, line in self.warn_lines.items():
            c, wdt, k = default_line(code)
            if (line["color"].lower()[:7], round(line["width"], 2), line["kind"]) != (c, round(wdt, 2), k):
                lines[code] = {"color": line["color"].lower()[:7], "width": round(line["width"], 2), "kind": line["kind"]}
        s["warning_lines"] = lines
        s["warning_colors"] = {}           # 1.5.0 colours now live in warning_lines
        s["go_to_nearest_radar"] = self.go_nearest.isChecked()
        s["warning_flash_s"] = self.flash_s.value()
        s["volume_cache"] = self.vcache.value()
        s["image_cache_mb"] = self.icache.value()
        s["scene_cache"] = self.scene_cache.isChecked()
        t = self._current_theme()
        name = t["name"] if t is not None else None
        if getattr(self, "_map_style_dirty", False):
            name = self._save_map_style()
        if name is not None and self.main is not None and (getattr(self, "_previewed", False)
                                                           or name != self._theme_start):
            self.main.apply_theme(name, save=False)
        s.save()
        self.accept()
        if getattr(self, "_source_changed", False) and self.main is not None and \
                getattr(self.main.data, "mode", "") == "live":
            self.main.reload_live()


# --------------------------------------------------------------------------- #
# theme editor
# --------------------------------------------------------------------------- #
