"""Toolbar, timeline bar, menus, status bar and keyboard shortcuts.

Where things live (one home per topic):
  File      data in (files, archive) and pictures out (export), settings
  View      how the radar is drawn: layout, smoothing, dealiasing, Σ trail, colour bars, theme, panels
  Radar     which radar and when: radars, favourites, live / archive, frames, tilts, storm motion
  Layers    everything drawn on the map, grouped: warnings & SPC, weather data, Level III, map
  Tools     mouse tools and storm analysis
  Location  my location, saved places and their alerts
  Panels    side and tool panels
  Help      shortcuts, the radar guide, learn mode, component check, about
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QKeyCombination, QObject, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QMenu, QMessageBox, QProgressBar, QSizePolicy,
                               QSlider, QToolBar, QToolButton, QWidget)

from .. import __version__, themes
from ..features import feeds
from ..features import models as models_mod

LAYOUT_NAMES = {1: "1 panel", 2: "2 panels side by side", 3: "3 panels side by side", 4: "4 panels (2 × 2)",
                5: "5 panels (3 over 2)", 6: "6 panels (3 × 2)"}
LOOP_FPS = (2, 4, 6, 8, 10, 15)
LOOP_FRAMES = (6, 10, 12, 15, 20, 24, 30, 36, 48, 60)    # 10 is the default (1.14)


class _Arrows(QObject):
    """Application-wide arrow keys: ← → step through the scans, ↑ ↓ through the tilts."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.KeyPress:
            return False
        key = ev.key()
        if key not in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) or ev.modifiers() & ~Qt.KeypadModifier:
            return False
        from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox, QLineEdit,
                                       QMenu, QPlainTextEdit, QTextEdit)
        w = self.win
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return False
        fw = QApplication.focusWidget()
        if fw is not None:
            if fw.window() is not w:
                return False                                   # a dialog or a floating panel's own window
            if isinstance(fw, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QAbstractItemView, QComboBox, QMenu)):
                return False
            if isinstance(fw.parent(), (QAbstractItemView, QComboBox)):
                return False
        elif QApplication.activeWindow() is not w:
            return False
        if key == Qt.Key_Left:
            w.step_frame(-1)
        elif key == Qt.Key_Right:
            w.step_frame(1)
        elif key == Qt.Key_Up:
            w.step_tilt(1)
        else:
            w.step_tilt(-1)
        return True


class MenusMixin:
    """Part of MainWindow: toolbar, timeline bar, menus, status bar and keyboard shortcuts."""

    # ------------------------------------------------------------------ helpers
    def _tb_button(self, tb, action, text_beside=True):
        tb.addAction(action)
        w = tb.widgetForAction(action)
        if isinstance(w, QToolButton):
            w.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if text_beside else Qt.ToolButtonIconOnly)
        return w

    # ---------------------------------------------------------------- the pen
    PEN_COLORS = (("Yellow", "#ffd400"), ("Red", "#ff3b30"), ("White", "#ffffff"), ("Cyan", "#4fd8ff"),
                  ("Pink", "#ff4fd8"), ("Green", "#4cd964"))
    PEN_WIDTHS = (("Thin", 2.5), ("Medium", 3.5), ("Thick", 6.0))

    def _pen_menu(self):
        """The pen's colours, widths, undo and clear (the arrow beside its button)."""
        from PySide6.QtGui import QColor, QIcon, QPixmap
        m = QMenu(self)
        colors = QActionGroup(m)
        for name, hexc in self.PEN_COLORS:
            pm = QPixmap(14, 14)
            pm.fill(QColor(hexc))
            a = m.addAction(QIcon(pm), name)
            a.setCheckable(True)
            a.setChecked(self.settings["pen_color"].lower() == hexc)
            a.triggered.connect(lambda _=False, c=hexc: self._pen_set(color=c))
            colors.addAction(a)
        m.addSeparator()
        widths = QActionGroup(m)
        for name, w in self.PEN_WIDTHS:
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(abs(float(self.settings["pen_width"]) - w) < 0.01)
            a.triggered.connect(lambda _=False, w=w: self._pen_set(width=w))
            widths.addAction(a)
        m.addSeparator()
        self._pen_undo_act = m.addAction("Undo last drawing\tCtrl+Z", self._pen_undo)
        self._pen_clear_act = m.addAction("Clear all drawings", self.view.pen_clear)
        m.aboutToShow.connect(self._pen_menu_state)
        return m

    def _pen_menu_state(self):
        on = bool(self.view.pen_strokes)
        self._pen_undo_act.setEnabled(on)
        self._pen_clear_act.setEnabled(on)

    def _pen_set(self, color=None, width=None):
        if color is not None:
            self.settings["pen_color"] = self.view.pen_color = color
        if width is not None:
            self.settings["pen_width"] = self.view.pen_width = float(width)
        self.set_tool("pen")

    def _pen_undo(self):
        if not self.view.pen_undo():
            self._status_msg("Nothing to undo")

    def _pen_changed(self):
        self.settings["pen_strokes"] = list(self.view.pen_strokes)
        self.settings.save()

    def _iconize(self, target, name):
        """Give an action / button a themed icon (re-tinted when the theme changes)."""
        from . import icons
        target.setIcon(icons.icon(name))
        self._icon_targets.append((target, name))
        return target

    def _act(self, menu, text, fn, shortcut=None, checkable=False, checked=False, icon=None, tip=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if checkable:
            a.setCheckable(True)
            a.setChecked(checked)
            a.toggled.connect(fn)
        else:
            a.triggered.connect(fn)
        if icon:
            self._iconize(a, icon)
        if tip:
            a.setToolTip(tip)
            a.setStatusTip(tip)
        menu.addAction(a)
        return a

    @staticmethod
    def _header(menu, text):
        """A small bold caption between menu groups (Fusion draws addSection() as a bare line)."""
        if menu.actions():
            menu.addSeparator()
        a = menu.addAction(text.replace("&", "&&"))      # a caption, not a mnemonic
        f = a.font()
        f.setBold(True)
        f.setPointSizeF(max(7.0, f.pointSizeF() * 0.9))
        a.setFont(f)
        a.setEnabled(False)
        return a

    def _submenu(self, menu, title, icon=None):
        sub = menu.addMenu(title)
        if icon:
            self._iconize(sub.menuAction(), icon)
        return sub

    def _radio(self, menu, items, current, fn, optional=False):
        """Radio items [(value, label)] calling fn(value); returns the actions (value in .data())."""
        grp = QActionGroup(self)
        if optional:
            grp.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        acts = []
        for value, label in items:
            a = QAction(label, self, checkable=True)
            a.setData(value)
            a.setChecked(value == current)
            a.triggered.connect(lambda _=False, v=value: fn(v))
            grp.addAction(a)
            if menu is not None:
                menu.addAction(a)
            acts.append(a)
        return acts

    def _show_menu_checks(self):
        """Fusion draws an on/off item's icon *instead of* its tick, so its state can't be seen in a menu.
        Those items keep their icon on the toolbar and show the tick in menus."""
        seen = {}                        # id -> action: holding the wrapper keeps its id from being reused

        def walk(menu):
            for a in menu.actions():
                if id(a) in seen:
                    continue
                seen[id(a)] = a
                if a.menu() is not None:
                    walk(a.menu())
                elif a.isCheckable():                # (toolbar icons are only set once the theme applies)
                    a.setIconVisibleInMenu(False)
        for a in self.menuBar().actions():
            if a.menu() is not None:
                walk(a.menu())

    @staticmethod
    def _sync_radio(acts, value):
        """Tick the radio item whose value matches (none when nothing matches, for optional groups).
        (The items act on triggered, so setChecked here only updates what mirrors them: the panel chips.)"""
        for a in acts:
            on = a.data() == value
            if a.isChecked() != on:
                a.setChecked(on)

    def _overlay_act(self, menu, key, label, icon=None, tip=None):
        self.overlay_acts[key] = self._act(menu, label, lambda checked, k=key: self._toggle_overlay(k, checked),
                                           None, checkable=True,
                                           checked=bool(self.settings["overlays"].get(key, False)), icon=icon,
                                           tip=tip)
        return self.overlay_acts[key]

    # ------------------------------------------------------------------ toolbar
    def _build_toolbar(self):
        tb = _TrayToolBar("Main", self)
        tb.setObjectName("main_toolbar")
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.setIconSize(QSize(16, 16))
        tb.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.addToolBar(tb)
        self.main_tb = tb
        self._icon_targets = []           # (action or button, icon name) re-tinted when the theme changes
        # ≡: every menu (the menu bar itself is hidden: the map gets the room)
        self.menu_btn = QToolButton()
        self.menu_btn.setToolTip("Menu: File, View, Radar, Models, Layers, Tools, Panels, Help (F10)")
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.menu_btn.setProperty("role", "menubtn")
        self._icon_targets.append((self.menu_btn, "menu"))
        tb.addWidget(self.menu_btn)
        # the tools down the left of the map
        self.rail = QToolBar("Tools", self)
        self.rail.setObjectName("tool_rail")
        self.rail.setOrientation(Qt.Vertical)
        self.rail.setMovable(False)
        self.rail.setFloatable(False)
        self.rail.setIconSize(QSize(20, 20))
        self.rail.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.addToolBar(Qt.LeftToolBarArea, self.rail)
        self._build_view_switch(tb)       # [Radar] [Models]

        # radar + data source
        self.site_btn = QToolButton()
        self.site_btn.setText(self.settings["site"])
        self.site_btn.setToolTip("Choose radar (Ctrl+R) – or click a radar square on the map")
        self.site_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.site_btn.clicked.connect(self.choose_site)
        f = self.site_btn.font()
        f.setBold(True)
        self.site_btn.setFont(f)
        self._site_btn_act = tb.addWidget(self.site_btn)
        self._icon_targets.append((self.site_btn, "radar"))
        tb.addSeparator()
        self.live_act = QAction("Live", self, checkable=True)
        self.live_act.setToolTip("Real-time data from AWS (Level II chunks + Level III). F5 reloads it.")
        self.live_act.toggled.connect(self._toggle_live)
        self._icon_targets.append((self.live_act, "live"))
        self.archive_act = QAction("Archive…", self)
        self.archive_act.setToolTip("Load past data from the AWS archive (Ctrl+A)")
        self.archive_act.triggered.connect(self.open_archive)
        self._icon_targets.append((self.archive_act, "archive"))
        self.open_act = QAction("Open files…", self)
        self.open_act.setToolTip("Open Level II / Level III files (Ctrl+O)")
        self.open_act.triggered.connect(self.open_files)
        self._icon_targets.append((self.open_act, "open"))
        # one button for where the data comes from: shows "Live" / "Archive" / "Files", its menu switches
        self.source_btn = QToolButton()
        self.source_btn.setPopupMode(QToolButton.InstantPopup)
        self.source_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.source_btn.setProperty("role", "source")
        self.source_btn.setToolTip("Where the radar data comes from: live, the archive, or files")
        sm = QMenu(self.source_btn)
        sm.addAction(self.live_act)
        sm.addAction(self.archive_act)
        sm.addAction(self.open_act)
        self.source_btn.setMenu(sm)
        tb.addWidget(self.source_btn)
        self._sync_source_btn()
        tb.addSeparator()

        # layout: one button with a menu (the six layouts used to take six buttons)
        self.layout_group = QActionGroup(self)
        cur = int(self.settings["layout"])
        layout_menu = QMenu(self)
        for n in range(1, 7):
            # "\t1" shows the key in menus; the keys themselves are window shortcuts (see _shortcuts)
            act = QAction(f"{LAYOUT_NAMES[n]}\t{n}", self, checkable=True)
            act.setToolTip(f"{LAYOUT_NAMES[n]} ({n})")
            act.setData(n)
            act.setChecked(n == cur)
            act.triggered.connect(lambda _=False, n=n: self.set_layout(n))
            self.layout_group.addAction(act)
            layout_menu.addAction(act)
            self._icon_targets.append((act, f"layout{n}"))
        self.layout_btn = QToolButton()
        self.layout_btn.setMenu(layout_menu)
        self.layout_btn.setPopupMode(QToolButton.InstantPopup)
        self.layout_btn.setToolTip("Panel layout (keys 1 … 6)")
        tb.addWidget(self.layout_btn)
        self._update_layout_btn()
        tb.addSeparator()

        # tilt
        down = QAction("Lower tilt", self)
        down.setToolTip("Lower tilt (Down)")
        down.triggered.connect(lambda: self.step_tilt(-1))
        self._tb_button(tb, down, text_beside=False)
        self._icon_targets.append((down, "down"))
        self.tilt_combo = QComboBox()
        self.tilt_combo.setMinimumContentsLength(7)
        self.tilt_combo.setToolTip("Elevation angle (↑ / ↓)")
        self.tilt_combo.activated.connect(self._tilt_chosen)
        self._tilt_combo_act = tb.addWidget(self.tilt_combo)
        up = QAction("Higher tilt", self)
        up.setToolTip("Higher tilt (Up)")
        up.triggered.connect(lambda: self.step_tilt(1))
        self._tb_button(tb, up, text_beside=False)
        self._icon_targets.append((up, "up"))
        self.tilt_down_act, self.tilt_up_act = down, up
        tb.addSeparator()

        # mouse tools
        self.tool_group = QActionGroup(self)
        for tool, text, tip, ic in (("pan", "Pan", "Pan / zoom (P)", "pan"),
                                    ("xsection", "X-Section", "Cross section: drag a line across a storm (X)",
                                     "xsection"),
                                    ("measure", "Measure", "Drag to measure distance / bearing (M)", "measure"),
                                    ("track", "Track", "Storm track: click a storm, then drag the yellow end of its cone to "
                                     "where it's going – shows when it reaches the towns ahead (T)", "track"),
                                    ("pen", "Pen", "Pen: draw on the map (N) – the arrow beside it picks the colour "
                                     "and width; Ctrl+Z undoes the last drawing", "pen"),
                                    ("box3d", "3D", "Drag a box around a storm to see it in 3-D (B)", "box3d")):
            act = QAction(text, self, checkable=True)
            act.setToolTip(tip)
            act.setData(tool)
            act.setChecked(tool == "pan")
            act.triggered.connect(lambda _=False, t=tool: self.set_tool(t))
            self.tool_group.addAction(act)
            btn = self._tb_button(self.rail, act, text_beside=False)
            self._icon_targets.append((act, ic))
            if tool == "pen" and isinstance(btn, QToolButton):
                btn.setMenu(self._pen_menu())
                btn.setPopupMode(QToolButton.MenuButtonPopup)
        self.rail.addSeparator()
        self.sm_act = QAction("", self)
        self.sm_act.triggered.connect(self.edit_storm_motion)
        self._tb_button(self.rail, self.sm_act, text_beside=False)
        self._icon_targets.append((self.sm_act, "motion"))
        self._update_sm_label()
        self.rail.addSeparator()

        # display switches (GR2Analyst-style): smoothing, velocity dealiasing, max-value trail
        self.smooth_act = QAction("Smoothing", self, checkable=True)
        self.smooth_act.setChecked(bool(self.settings["gpu_smooth"]))
        self.smooth_act.setShortcut(QKeySequence("S"))
        self.smooth_act.setToolTip("Smoothing on / off (S)")
        self.smooth_act.toggled.connect(self._toggle_smooth)
        self.dealias_act = QAction("Dealias velocity", self, checkable=True)
        self.dealias_act.setChecked(bool(self.settings["dealias_velocity"]))
        self.dealias_act.setShortcut(QKeySequence("D"))
        self.dealias_act.setToolTip("Dealias velocity (D): unfold aliased velocities in the velocity and "
                                    "storm-relative panels (Level II and Level III)")
        self.dealias_act.toggled.connect(self._toggle_dealias)
        self.trail_act = QAction("Max value trail", self, checkable=True)
        self.trail_act.setChecked(bool(self.settings["trail_mode"]))
        self.trail_act.setShortcut(QKeySequence("Ctrl+T"))
        self.trail_act.setToolTip("Σ Max value trail (Ctrl+T): every panel shows the highest value seen at each "
                                  "spot over the loop up to the frame shown – hail swaths, rotation tracks, "
                                  "strongest winds (CC shows its lowest: debris trails)")
        self.trail_act.toggled.connect(self._toggle_trail)
        for a, ic in ((self.smooth_act, "smooth"), (self.dealias_act, "dealias"), (self.trail_act, "trail")):
            self._tb_button(self.rail, a, text_beside=False)
            self._icon_targets.append((a, ic))
        self._build_models_toolbar(tb)    # model / run / area pickers (shown in the Models view)

        # panel switches live in the menu bar's free right-hand corner, so they're never pushed off a
        # narrow window: [Quick] [Side panel] (Quick is added once the panels exist)
        self.side_act = QAction("Drawer", self, checkable=True)
        self.side_act.setToolTip("Open / fold away the drawer at the right (F9)")
        self.side_act.setShortcut(QKeySequence("F9"))
        self.side_act.triggered.connect(self.toggle_side_panel)
        self.addAction(self.side_act)
        self.side_btn = QToolButton()
        self.side_btn.setDefaultAction(self.side_act)
        self.side_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.side_btn.setAutoRaise(True)
        self.side_btn.setIconSize(QSize(16, 16))
        self.corner = QWidget()
        cl = QHBoxLayout(self.corner)
        cl.setContentsMargins(0, 0, 4, 0)
        cl.setSpacing(2)
        cl.addWidget(self.side_btn)
        self.menuBar().setCornerWidget(self.corner, Qt.TopRightCorner)
        self._icon_targets.append((self.side_act, "side"))

    def _update_layout_btn(self):
        from . import icons
        n = int(self.settings["layout"])
        if getattr(self, "layout_btn", None) is not None:
            self.layout_btn.setIcon(icons.icon(f"layout{n}"))
            self.layout_btn.setToolTip(f"Panel layout: {LAYOUT_NAMES.get(n, n)} (keys 1 … 6)")

    def _sync_source_btn(self):
        """The data-source button's words and icon follow the mode (called every second, cheaply)."""
        b = getattr(self, "source_btn", None)
        if b is None:
            return
        mode = getattr(getattr(self, "data", None), "mode", "")
        if self.live_act.isChecked() or mode == "live":
            text, ic = "Live", "live"
        elif mode == "archive":
            text, ic = "Archive", "archive"
        elif mode == "files":
            text, ic = "Files", "open"
        elif getattr(getattr(self, "data", None), "frames", None):
            text, ic = "Files", "open"
        else:
            text, ic = "Data", "open"
        if b.text() != text:
            from . import icons
            b.setText(text)
            b.setIcon(icons.icon(ic))
            b.setProperty("live", text == "Live")
            b.style().unpolish(b)
            b.style().polish(b)

    def _fit_toolbar(self):
        """Narrow windows: first drop the words beside the toolbar icons, then shorten the radar and storm
        motion buttons (tooltips still say what everything is), so every button stays visible instead of
        disappearing into the overflow arrow."""
        tb = getattr(self, "main_tb", None)
        if tb is None:
            return
        acts = [self.live_act, self.archive_act, self.open_act] + list(self.tool_group.actions())
        wids = [w for w in (tb.widgetForAction(a) for a in acts) if isinstance(w, QToolButton)]
        sm = tb.widgetForAction(self.sm_act)
        labels = getattr(self, "_site_label", (self.site_btn.text(), self.site_btn.text()))

        chips = getattr(self, "_wbar_chips", [])

        def apply(level):
            for w in wids:
                w.setToolButtonStyle(Qt.ToolButtonIconOnly if level >= 1 else Qt.ToolButtonTextBesideIcon)
            if isinstance(sm, QToolButton):
                sm.setToolButtonStyle(Qt.ToolButtonIconOnly if level >= 2 else Qt.ToolButtonTextBesideIcon)
            self.site_btn.setText(labels[0] if level >= 2 else labels[1])
            # the warning toggles: full names, then short codes, then just the coloured dots
            for b, full, short in chips:
                b.setText(full if level < 2 else short)
                b.setToolButtonStyle(Qt.ToolButtonIconOnly if level >= 4 else Qt.ToolButtonTextBesideIcon)
                b.setToolTip(f"{full}: show on the map and in the Warnings panel")
            wb = getattr(self, "wbar", None)
            if wb is not None:                          # the warning switches: just the dots when it's tight
                wb.set_compact(level >= 3)
            for _a, vb in getattr(self, "view_btns", {}).values():      # Radar / Models: just the icons
                vb.setToolButtonStyle(Qt.ToolButtonIconOnly if level >= 3 else Qt.ToolButtonTextBesideIcon)

        def need():
            items = [w for w in (tb.widgetForAction(a) for a in tb.actions() if a.isVisible()) if w is not None]
            m = tb.contentsMargins()
            sp = tb.layout().spacing() if tb.layout() is not None else 4
            return sum(w.sizeHint().width() for w in items) + sp * len(items) + m.left() + m.right() + 16

        level = 4
        for lv in (0, 1, 2, 3, 4):
            apply(lv)
            if need() <= tb.width():
                level = lv
                break
        if level != getattr(self, "_tb_level", None):
            self._tb_level = level
            tb.layout().invalidate()
            tb.updateGeometry()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit_toolbar()

    # ------------------------------------------------------------------ timeline (bottom)
    def _build_timeline(self):
        """Frame / loop controls: the left part of the one bar along the bottom (the status bar, see
        _build_status)."""
        tb = _FullToolBar("Timeline", self)
        tb.setObjectName("timeline_toolbar")
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.setIconSize(QSize(14, 14))
        self.timeline_tb = tb
        for name, tip, fn in (("first", "First frame (Home)", lambda: self.goto_frame(0)),
                              ("prev", "Previous frame (Left)", lambda: self.step_frame(-1))):
            act = QAction(tip, self)
            act.setToolTip(tip)
            act.triggered.connect(fn)
            self._tb_button(tb, act, text_beside=False)
            self._icon_targets.append((act, name))
        self.play_act = QAction("Play", self)
        self.play_act.setToolTip("Play / pause loop (Space)")
        self.play_act.triggered.connect(self.toggle_play)
        self._tb_button(tb, self.play_act, text_beside=False)
        self._icon_targets.append((self.play_act, "play"))
        for name, tip, fn in (("next", "Next frame (Right)", lambda: self.step_frame(1)),
                              ("last", "Latest frame (End)", lambda: self.goto_frame(len(self.data.frames) - 1))):
            act = QAction(tip, self)
            act.setToolTip(tip)
            act.triggered.connect(fn)
            self._tb_button(tb, act, text_beside=False)
            self._icon_targets.append((act, name))
        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.setMinimumWidth(90)
        self.frame_slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.frame_slider.setToolTip("Drag to scrub through the loaded frames")
        self.frame_slider.valueChanged.connect(self._slider_moved)
        tb.addWidget(self.frame_slider)
        self.time_label = QLabel(" --:--:--Z ")
        self.time_label.setMinimumWidth(196)
        self.time_label.setAlignment(Qt.AlignCenter)
        f = self.time_label.font()
        f.setBold(True)
        self.time_label.setFont(f)
        tb.addWidget(self.time_label)
        tb.addSeparator()
        # loop speed and length, one click away (GR's animation settings)
        self.fps_btn = QToolButton()
        self.fps_btn.setPopupMode(QToolButton.InstantPopup)
        self.fps_btn.setToolTip("Loop speed")
        menu = QMenu(self)
        self.fps_acts = self._radio(menu, [(v, f"{v} frames per second") for v in LOOP_FPS],
                                    int(round(float(self.settings["loop_fps"] or 6))), self.set_loop_fps, optional=True)
        self.fps_btn.setMenu(menu)
        tb.addWidget(self.fps_btn)
        self.frames_btn = QToolButton()
        self.frames_btn.setPopupMode(QToolButton.InstantPopup)
        self.frames_btn.setToolTip("How many frames a radar's loop loads (10 unless you pick more) – "
                                   "archive loads what you pick")
        menu = QMenu(self)
        self.frames_acts = self._radio(menu, [(v, f"{v} frames") for v in LOOP_FRAMES],
                                       int(self.settings["loop_frames"] or 10), self.set_loop_frames, optional=True)
        menu.addSeparator()
        menu.addAction("Other number…", self._ask_loop_frames)
        self.frames_btn.setMenu(menu)
        self._frames_btn_act = tb.addWidget(self.frames_btn)
        self._update_loop_buttons()

    def _update_loop_buttons(self):
        fps = float(self.settings["loop_fps"] or 6)
        self.fps_btn.setText(f"{fps:g} fps")
        self.frames_btn.setText(f"{int(self.settings['loop_frames'] or 10)} frames")
        self._sync_radio(self.fps_acts, int(round(fps)))
        self._sync_radio(self.frames_acts, int(self.settings["loop_frames"] or 10))

    def set_loop_fps(self, fps):
        self.settings["loop_fps"] = float(fps)
        self.settings.save()
        if self.playing:
            self.play_timer.setInterval(int(1000 / max(0.5, float(fps))))
        self._update_loop_buttons()

    def _ask_loop_frames(self):
        from PySide6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(self, "Loop length", "Frames to load for each radar (1–60).\n"
                                    "More frames take longer to load and use more memory.",
                                    int(self.settings["loop_frames"] or 10), 1, 60)
        if ok:
            self.set_loop_frames(n)

    def set_loop_frames(self, n):
        self.settings["loop_frames"] = int(n)
        self.settings.save()
        self._update_loop_buttons()
        from ..data.frames import VOLUMES, volume_capacity
        VOLUMES.capacity = volume_capacity(self.settings)
        if self.data.mode == "live":
            self.data.loop_length_changed()     # shorter: trimmed now; longer: the older volumes load now
        self._status_msg(f"Loop length: {n} frames" + (" (live)" if self.data.mode == "live" else ""))

    # ------------------------------------------------------------------ menus
    def _build_menus(self):
        mb = self.menuBar()
        self.overlay_acts = {}
        self._menu_file(mb.addMenu("&File"))
        self._menu_view(mb.addMenu("&View"))
        self._menu_radar(mb.addMenu("&Radar"))
        self._menu_models(mb.addMenu("&Models"))
        self._menu_layers(mb.addMenu("&Layers"))
        self._menu_tools(mb.addMenu("&Tools"))
        self.panels_menu = mb.addMenu("&Panels")
        self._menu_help(mb.addMenu("&Help"))

    def _menu_file(self, m):
        m.addAction(self.open_act)
        self.open_act.setText("Open radar files…")
        self.open_act.setIconText("Open")              # the toolbar keeps the short words
        self.open_act.setShortcut(QKeySequence("Ctrl+O"))
        m.addAction(self.archive_act)
        self.archive_act.setText("Open past data (archive)…")
        self.archive_act.setIconText("Archive")
        self.archive_act.setShortcut(QKeySequence("Ctrl+A"))
        m.addSeparator()
        ex = self._submenu(m, "Export", "image")
        self._act(ex, "Save image…", self.save_image, "Ctrl+S", icon="save")
        self._act(ex, "Save image with legend and details…", self.save_image_annotated, "Ctrl+Shift+S")
        self._act(ex, "Copy image", self.copy_image, "Ctrl+Shift+C")
        ex.addSeparator()
        self._act(ex, "Export loop (GIF / MP4)…", self.export_loop, "Ctrl+E", icon="film")
        ex.addSeparator()
        self._act(ex, "Briefing view…", self.open_briefing, "Ctrl+B")
        m.addSeparator()
        self._act(m, "Settings…", self.open_settings, "Ctrl+,", icon="settings")
        m.addSeparator()
        self._act(m, "Quit", self.close, "Ctrl+Q")

    def _menu_view(self, m):
        lay = self._submenu(m, "Panel layout", "layout4")
        for a in self.layout_group.actions():
            lay.addAction(a)
        self._header(m, "Radar display")
        m.addAction(self.smooth_act)
        m.addAction(self.dealias_act)
        m.addAction(self.trail_act)
        vf = m.addMenu("Velocity noise filter")
        self.vf_group = QActionGroup(self)
        for lvl, label in ((0, "Off (raw data)"), (1, "Normal"), (2, "Aggressive")):
            a = QAction(label, self, checkable=True)
            a.setData(lvl)
            a.setChecked(int(self.settings["velocity_filter"]) == lvl)
            a.triggered.connect(lambda _=False, lv=lvl: self.set_velocity_filter(lv))
            self.vf_group.addAction(a)
            vf.addAction(a)
        self._act(m, "Colour tables…", lambda: self.open_settings("Colour tables"), None, icon="palette",
                  tip="Load GR-style .pal colour tables for any product")
        self._header(m, "Screen")
        self.legend_act = self._act(m, "Colour bars", self._toggle_legend, None, checkable=True,
                                    checked=bool(self.settings["show_legend"]))
        self.link_act = self._act(m, "Linked cursor", self._toggle_link, None, checkable=True,
                                  checked=bool(self.settings["cursor_link"]))
        self.hover_act = self._act(m, "Hover details", self._toggle_hover_text, None, checkable=True,
                                   checked=bool(self.settings["hover_text"]),
                                   tip="Show warning, storm and layer details when the mouse rests on them")
        self.theme_menu = self._submenu(m, "Theme", "theme")
        self.theme_menu.aboutToShow.connect(self._fill_theme_menu)
        self._act(m, "Map colours && fonts…", lambda: self.open_settings("Map style"), None)
        m.addSeparator()
        self._act(m, "Reset view", self.reset_view, "Home")
        self._act(m, "Full screen", lambda: self.showNormal() if self.isFullScreen() else self.showFullScreen(),
                  "F11")

    def _menu_radar(self, m):
        self._header(m, "Radar")
        self._act(m, "Choose radar…", self.choose_site, "Ctrl+R", icon="radar")
        self.fav_menu = self._submenu(m, "Favourite radars", "star")
        self.fav_menu.aboutToShow.connect(self._fill_fav_menu)
        self._act(m, "Add / remove this radar as a favourite", self.toggle_favorite, "Ctrl+D")
        self._header(m, "Data")
        m.addAction(self.live_act)
        self.live_act.setText("Live data")
        self.live_act.setIconText("Live")
        self._act(m, "Reload live data", self.reload_live, "F5", icon="refresh",
                  tip="Start the live feed for this radar again")
        self.source_menu = self._submenu(m, "Live data source", "live")
        self.source_menu.aboutToShow.connect(self._fill_source_menu)
        m.addAction(self.archive_act)
        m.addAction(self.open_act)
        self._header(m, "Loop & tilt")
        ll = self._submenu(m, "Loop length", "film")
        for a in self.frames_acts:
            ll.addAction(a)
        ll.addSeparator()
        ll.addAction("Other number…", self._ask_loop_frames)
        fr = self._submenu(m, "Frames", "play")
        self._act(fr, "Play / pause loop", self.toggle_play, None).setToolTip("Space")
        self._act(fr, "Previous frame", lambda: self.step_frame(-1), None)
        self._act(fr, "Next frame", lambda: self.step_frame(1), None)
        self._act(fr, "First frame", lambda: self.goto_frame(0), None)
        self._act(fr, "Latest frame", lambda: self.goto_frame(len(self.data.frames) - 1), None)
        tl = self._submenu(m, "Tilt", "up")
        self._act(tl, "Higher tilt", lambda: self.step_tilt(1), None)
        self._act(tl, "Lower tilt", lambda: self.step_tilt(-1), None)
        self._act(tl, "Lowest tilt", lambda: self.set_tilt_elev(0.0), None)

    def _menu_layers(self, m):
        """Grouped like the side panels: presets, the three weather panels (Severe, Winter, Tropical), then the
        Layers panel's general groups."""
        self._header(m, "Presets")
        self._menu_presets(m)
        self._header(m, "Weather")
        sev = self._submenu(m, "Severe", "warning")
        self.wtype_acts = getattr(self, "wtype_acts", {})
        for key, label in (("TOR", "Tornado warnings"), ("SVR", "Severe thunderstorm warnings"),
                           ("FFW", "Flash flood warnings"),
                           ("OTH", "Other warnings (marine, extreme wind, snow squall, dust, statements)")):
            self.wtype_acts[key] = self._act(sev, label, lambda on, k=key: self.set_warning_type(k, on), None,
                                             checkable=True,
                                             checked=bool((self.settings["warning_types"] or {}).get(key, True)))
        sev.addSeparator()
        rp = self._submenu(sev, "Storm reports && chasers", "target")
        self._overlay_act(rp, "reports", "Local storm reports")
        hours = rp.addMenu("Storm reports: show the last")
        self.rep_hours_group = QActionGroup(self)
        for h in (1, 3, 6, 12, 24):
            a = QAction(f"{h} hour" + ("s" if h > 1 else ""), self, checkable=True)
            a.setData(h)
            a.setChecked(int(self.settings["report_hours"] or 3) == h)
            a.triggered.connect(lambda _=False, h=h: self.set_report_hours(h))
            self.rep_hours_group.addAction(a)
            hours.addAction(a)
        types = rp.addMenu("Storm reports: types")
        self.rep_type_acts = {}
        for g, label in feeds.REPORT_GROUPS:
            on = bool((self.settings["report_types"] or {}).get(g, g != "other"))
            self.rep_type_acts[g] = self._act(types, label + (" (snow, sleet, ice)" if g == "winter" else
                                                              " (rain, cold…)" if g == "other" else ""),
                                              lambda checked, g=g: self.set_report_type(g, checked), None,
                                              checkable=True, checked=on)
        self.sn_rep_act = self._act(rp, "Include Spotter Network reports", self._toggle_sn_reports, None,
                                    checkable=True, checked=bool(self.settings["spotter_reports"]))
        rp.addSeparator()
        self._overlay_act(rp, "chasers", "Storm chasers (Spotter Network)")
        self.chaser_acts = self._radio(rp, [(False, "Chasers: everyone"),
                                            (True, "Chasers: active reporters only (5+ reports in a year)")],
                                       bool(self.settings["chasers_active_only"]), self._set_chasers_active)
        self.chaser_names_act = self._act(rp, "Chaser names (zoomed in)", self._toggle_chaser_names, None,
                                          checkable=True, checked=bool(self.settings["chaser_names"]))
        self._act(rp, "Chasers I follow…", lambda: self.show_panel("chasers"), None, icon="target",
                  tip="The storm chasers you follow: where they are, go to them, keep the map on one")
        spc = self._submenu(sev, "Storm Prediction Center", "flag")
        self._overlay_act(spc, "spc_outlook", "Convective outlook")
        self._overlay_act(spc, "spc_mcd", "Mesoscale discussions")
        self._menu_spc_days(spc)
        sev.addSeparator()
        for key, label in (("storm_tracks", "Storm tracks (Level III NST)"), ("hail", "Hail index (Level III NHI)")):
            self._overlay_act(sev, key, label)
        self._overlay_act(sev, "storm_flags", "Storm flags (rotation, debris, hail)", icon="flag")
        sev.addSeparator()
        self._act(sev, "Severe model maps (CAPE, helicity, shear, STP)",
                  lambda: self.open_model_set(["cape_ml", "srh01", "shear06", "stp"], "hrrr"), None, icon="models")
        self._act(sev, "Severe panel", lambda: self.show_panel("severe"), None)
        win = self._submenu(m, "Winter", "snow")
        self._menu_winter(win)
        # (it was alone in a "Radar overlays" submenu: the rain / snow line aloft, so here)
        self._overlay_act(win, "melting_layer", "Melting layer (Level III N0M)")
        win.addSeparator()
        self._act(win, "Winter model maps (type, snow, ice, temperature)",
                  lambda: self.open_model_set(["ptype", "snow10", "frzr", "t2m"]), None, icon="models")
        self._act(win, "Winter panel", lambda: self.show_panel("winter"), None)
        tro = self._submenu(m, "Tropical", "hurricane")
        self._menu_tropical(tro)
        tro.addSeparator()
        self._act(tro, "Tropical model maps (GFS)",
                  lambda: self.open_model_set(["mslp", "wind10", "pwat", "qpf"], "gfs", "Atlantic tropics"), None,
                  icon="models")
        self._header(m, "Any weather")
        w = self._submenu(m, "Warnings", "warning")
        self._overlay_act(w, "warnings", "NWS warnings")
        self._overlay_act(w, "watches", "Tornado && severe thunderstorm watches")
        w.addSeparator()
        self._act(w, "Refresh warnings now", lambda: self.warnings.refresh(force=True), None, icon="refresh")
        sat = self._submenu(m, "Satellite, MRMS && observations", "satellite")
        self._menu_data_layers(sat)
        mp = self._submenu(m, "Map", "layers")
        self.cities_act = self._act(mp, "City labels", self._toggle_cities, None, checkable=True,
                                    checked=bool(self.settings["map_layers"].get("cities", True)))
        self.sites_act = self._act(mp, "Radar sites", self._toggle_sites, None, checkable=True,
                                   checked=bool(self.settings["map_layers"].get("radar_sites", True)))
        self.tdwr_act = self._act(mp, "Include TDWR sites", self._toggle_tdwr, None, checkable=True,
                                  checked=bool(self.settings["map_layers"].get("tdwr_sites", False)))
        self.rings_act = self._act(mp, "Range rings", self._toggle_rings, None, checkable=True,
                                   checked=bool(self.settings["map_layers"].get("range_rings", False)))
        mp.addSeparator()
        self.layer_acts = {}
        from ..render.maps import LAYER_STYLE
        for name, (label, *_rest) in LAYER_STYLE.items():
            on = bool(self.settings["map_layers"].get(name, True))
            self.view.map_visible[name] = on
            self.layer_acts[name] = self._act(mp, label, lambda checked, n=name: self._toggle_layer(n, checked),
                                              None, checkable=True, checked=on)
        mp.addSeparator()
        self.maps_under_act = self._act(mp, "Map lines under the radar", self._toggle_maps_under, None,
                                        checkable=True, checked=bool(self.settings["maps_under_radar"]))
        self.maps_under_act.setToolTip("Roads, borders and lakes beneath the radar data, so echoes cover them "
                                       "(off: drawn on top)")
        self._act(mp, "Map colours && fonts…", lambda: self.open_settings("Map style"), None)
        m.addSeparator()
        self._act(m, "Placefiles…", self.open_placefiles, "Ctrl+P")
        self._act(m, "Layers panel", lambda: self.show_panel("quick"), None, icon="quick")

    def _menu_models(self, m):
        self._act(m, "Models view", lambda: self.set_view_mode("models"), None, icon="models",
                  tip="HRRR, NAM, RAP and GFS forecast maps (F6 switches between Radar and Models)")
        self._act(m, "Radar view", lambda: self.set_view_mode("radar"), None, icon="radar")
        self._header(m, "Model")
        self.model_acts = self._radio(m, [(mid, md.name) for mid, md in models_mod.MODELS.items()],
                                      self.settings["model_id"] or "hrrr",
                                      lambda mid: (self.set_view_mode("models"), self.models.set_model(mid)))
        self._header(m, "Area")
        area = self._submenu(m, "Jump to a region", "layers")
        self._act(area, "Around the radar", lambda: (self.set_view_mode("models"), self.set_model_region("radar")), None)
        for name in models_mod.REGIONS:
            self._act(area, name, lambda _=False, n=name: (self.set_view_mode("models"), self.set_model_region(n)), None)
        self._header(m, "Run")
        self._act(m, "Newest run", lambda: (self.models.set_run(None), self.models.refresh_runs()), None, icon="refresh")
        self._act(m, "Next forecast hour", lambda: self.models_step(1), None)
        self._act(m, "Previous forecast hour", lambda: self.models_step(-1), None)
        m.addSeparator()
        self._act(m, "Models panel (fields and what they mean)", lambda: self.show_panel("models"), None)

    def _menu_tools(self, m):
        self._header(m, "Mouse tools")
        for a in self.tool_group.actions():
            m.addAction(a)
        self._act(m, "Undo last drawing  (Ctrl+Z)", self._pen_undo, None)
        self._act(m, "Clear all drawings", self.view.pen_clear, None)
        self._header(m, "Storm analysis")
        self._act(m, "Storm motion…", self.edit_storm_motion, None, icon="motion",
                  tip="The storm motion used for storm-relative velocity and the track tool")
        self._menu_storm_tools(m)
        self._act(m, "Storm cell table", lambda: self.show_panel("cells"), None)
        self._act(m, "Level III storm table (text)", self.show_storm_table, None)
        self._header(m, "My location && places")
        self._menu_location(m)

    def _menu_location(self, m):
        self._act(m, "Search places…", self.focus_search, "Ctrl+F")
        self._act(m, "Go to my location", self.go_to_my_location, "Ctrl+L", icon="pin")
        self._act(m, "Set my location…", self.set_my_location_dialog, None)
        self._act(m, "Remove my location", lambda: self.set_my_location(None, None), None)
        self.warn_loc_act = self._act(m, "Alert me when a warning covers my location", self._toggle_warn_loc, None,
                                      checkable=True, checked=bool(self.settings["warn_at_location"]))
        self._act(m, "Saved locations && alerts…", lambda: self.open_locations(), "Ctrl+Shift+L", icon="star")
        self._act(m, "Save the map centre as a location…",
                  lambda: self.save_location_here(*self.view.world_to_latlon(self.view.cx, self.view.cy)), None)
        self._act(m, "Test the alert sound", lambda: self.notifier.play(), None)

    def _menu_help(self, m):
        self._act(m, "Getting started…", self.show_welcome, None, icon="info",
                  tip="A one-page tour of the basics")
        self._act(m, "Keyboard shortcuts", self.show_shortcuts, "F1", icon="keyboard")
        self._menu_help_extras(m)
        self._act(m, "Check optional components…", self.show_component_check, None,
                  tip="Lightning files, MRMS decoding, alert sounds, MP4 export and soundings")
        m.addSeparator()
        self._act(m, "Check for updates…", lambda: self.show_update_dialog(check=True), None, icon="refresh",
                  tip="See whether a newer RadarForge is out, and install it")
        self._act(m, "About RadarForge", self.show_about, None, icon="info")

    def _fill_source_menu(self):
        """NOAA on AWS or one of the polling servers (Settings → Loop & live)."""
        m = self.source_menu
        m.clear()
        grp = QActionGroup(m)
        cur = self.settings["l2_source"] or "aws"
        items = [("NOAA on AWS (default)", "aws")] + [
            (x.get("name") or x.get("url"), x.get("url")) for x in (self.settings["polling_servers"] or [])
            if isinstance(x, dict) and x.get("url")]
        for text, url in items:
            a = m.addAction(text)
            a.setCheckable(True)
            a.setChecked(url == cur)
            grp.addAction(a)
            a.triggered.connect(lambda _=False, u=url: self.set_l2_source(u))
        m.addSeparator()
        m.addAction("Polling servers…", lambda: self.open_settings("Loop & live"))

    def set_l2_source(self, url):
        if (self.settings["l2_source"] or "aws") == url:
            return
        self.settings["l2_source"] = url
        self.settings.save()
        if self.data.mode == "live":
            self.reload_live()
        else:
            self._status_msg("Live data will come from " + ("NOAA on AWS" if url == "aws" else url.split("@")[-1]))

    def _fill_theme_menu(self):
        m = self.theme_menu
        m.clear()
        grp = QActionGroup(m)
        cur = self.settings["theme"]
        for t in themes.all_themes():
            a = m.addAction(t["name"])
            a.setCheckable(True)
            a.setChecked(t["name"] == cur)
            grp.addAction(a)
            a.triggered.connect(lambda _=False, n=t["name"]: self.apply_theme(n))
        m.addSeparator()
        m.addAction("Manage themes…", lambda: self.open_settings("Themes"))

    # ------------------------------------------------------------------ status bar
    def _build_status(self):
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        sb.addWidget(self.timeline_tb, 5)          # loop controls and messages share one bar; the controls
        self.readout = _ElideLabel("")             # never shrink (_FullToolBar), the texts shorten with … instead
        self.readout.setMaximumWidth(16777215)
        sb.addWidget(self.readout, 2)
        self.prog = QProgressBar()
        self.prog.setMaximumWidth(140)
        self.prog.setVisible(False)
        sb.addPermanentWidget(self.prog)
        self.track_lbl = QLabel("")
        self.track_lbl.setStyleSheet("color:#ffd23c;font-weight:bold;")
        self.track_lbl.setVisible(False)
        sb.addPermanentWidget(self.track_lbl)
        self.status_lbl = _ElideLabel("")
        self.status_lbl.setMaximumWidth(460)
        self.status_lbl.setMinimumWidth(110)
        sb.addPermanentWidget(self.status_lbl)
        self.data_lbl = QLabel("")             # LIVE · 25 s ago / ARCHIVE / FILES
        self.data_lbl.setToolTip("How fresh the data on screen is")
        sb.addPermanentWidget(self.data_lbl)
        self.gl_warn = QLabel("⚠ Software OpenGL")
        self.gl_warn.setStyleSheet("color:#ffb347;font-weight:bold;")
        self.gl_warn.setVisible(False)
        sb.addPermanentWidget(self.gl_warn)

    # ------------------------------------------------------------------ keys
    def _shortcuts(self):
        def sc(key, fn):
            s = QShortcut(QKeySequence(key), self)
            s.setContext(Qt.WindowShortcut)
            s.activated.connect(fn)
        sc(Qt.Key_Left, lambda: self.step_frame(-1))
        sc(Qt.Key_Right, lambda: self.step_frame(1))
        sc(Qt.Key_Up, lambda: self.step_tilt(1))
        sc(Qt.Key_Down, lambda: self.step_tilt(-1))
        # the arrows work wherever the keyboard focus is (a drawer page, the timeline, a chip…), not only
        # over the map: anything that would otherwise scroll or move with them hands them over, except
        # text boxes, number boxes, lists and open menus
        from PySide6.QtWidgets import QApplication
        QApplication.instance().installEventFilter(_Arrows(self))
        sc(Qt.Key_Space, self.toggle_play)
        sc(Qt.Key_End, lambda: self.goto_frame(len(self.data.frames) - 1))
        sc("P", lambda: self.set_tool("pan"))
        sc("X", lambda: self.set_tool("xsection"))
        sc("M", lambda: self.set_tool("measure"))
        sc("B", lambda: self.set_tool("box3d"))
        sc("T", lambda: self.set_tool("track"))
        sc("N", lambda: self.set_tool("pen"))
        sc("Ctrl+Z", self._pen_undo)
        sc(Qt.Key_Escape, self._escape)
        # 1 … 6 panels: the number keys, the number pad, and Alt+number as before
        for n in range(1, 7):
            keypad = QKeySequence(QKeyCombination(Qt.KeypadModifier, Qt.Key(Qt.Key_0 + n)))
            for key in (QKeySequence(str(n)), keypad, QKeySequence(f"Alt+{n}")):
                sc(key, lambda n=n: self.set_layout(n))

    def show_welcome(self):
        from .welcome import WelcomeDialog
        WelcomeDialog(self).exec()

    def show_shortcuts(self):
        rows = [
            ("Frames", [("← / →", "previous / next frame"), ("Space", "play / pause the loop"),
                        ("End", "latest frame")]),
            ("Tilts & layout", [("↑ / ↓", "tilt up / down"), ("1 … 6", "1–6 panels (also on the number pad, or Alt+1 … Alt+6)")]),
            ("Mouse tools", [("P", "pan / zoom"), ("X", "cross section (drag a line)"), ("M", "measure"), ("N", "pen (Ctrl+Z undoes)"),
                             ("T", "storm track (click a storm, drag the arrowhead)"),
                             ("B", "3-D (drag a box around a storm)"), ("Esc", "back to pan; again: clear measure / track"),
                             ("Shift+drag", "quick measure")]),
            ("Display", [("S", "smoothing on / off"), ("D", "dealias velocity on / off"),
                         ("Ctrl+T", "Σ max value trail on / off")]),
            ("Map", [("wheel / drag", "zoom / pan"), ("double-click", "centre here"), ("Home", "reset view"),
                     ("right-click", "product, colour table, sounding, storm tools, nearest radar")]),
            ("Views", [("F6", "switch between the Radar and Models views"),
                       ("← / → (Models)", "previous / next forecast hour; Space plays them")]),
            ("Window", [("F8", "Layers"), ("F9", "open / fold away the drawer"), ("F10", "the menu"), ("F11", "full screen"),
                        ("F1", "this list")]),
            ("Data & files", [("F5", "reload live data"), ("Ctrl+O", "open files"), ("Ctrl+A", "archive"),
                              ("Ctrl+R", "choose radar"), ("Ctrl+D", "add / remove favourite radar"),
                              ("Ctrl+F", "search places (towns, roads, addresses)"),
                              ("Ctrl+L", "go to my location"), ("Ctrl+Shift+L", "saved locations & alerts"),
                              ("Ctrl+P", "placefiles"), ("Ctrl+S", "save image"), ("Ctrl+Shift+C", "copy image"),
                              ("Ctrl+E", "export loop"), ("Ctrl+B", "briefing view"), ("Ctrl+,", "settings")]),
        ]
        html = "<table cellspacing='0' cellpadding='3'>"
        for title, items in rows:
            html += f"<tr><td colspan='2'><br><b>{title}</b></td></tr>"
            html += "".join(f"<tr><td style='padding-right:18px'><code>{k}</code></td><td>{v}</td></tr>"
                            for k, v in items)
        html += "</table><p>Drag a panel's tab to move it; drop zones show where it will go.</p>"
        QMessageBox.information(self, "Keyboard shortcuts", html)

    def show_component_check(self):
        from ..app import check_components
        rows = check_components()
        html = "<table cellspacing='0' cellpadding='4'>" + "".join(
            f"<tr><td>{'✅' if ok else '❌'}</td><td><b>{name}</b></td><td>{msg}</td></tr>" for name, ok, msg in rows)
        html += "</table>"
        if not all(ok for _n, ok, _m in rows):
            html += "<p>Running the installer again usually fixes a missing part.</p>"
        QMessageBox.information(self, "Optional components", html)

    def show_about(self):
        QMessageBox.about(self, "About RadarForge", (
            f"<b>RadarForge {__version__}</b> – NEXRAD Level II / III viewer<br><br>"
            "Data: NOAA NEXRAD on AWS (Unidata buckets), NWS API alerts, Iowa Environmental Mesonet archives, "
            "storm reports, SPC products, GOES satellite pictures, surface observations and model soundings; "
            "NOAA MRMS and GOES GLM lightning on AWS; storm chasers and spotter reports from Spotter Network "
            "(non-commercial use); street cameras from Caltrans, state 511 systems and Windy.<br>"
            "Maps: US Census county boundaries, Natural Earth, GeoNames.<br>"
            "Level III decoding and sounding maths by MetPy.<br><br>"
            f"OpenGL: {self.view.gl_info}"))


class _FullToolBar(QToolBar):
    """A toolbar that is never squeezed below its contents (in the bottom bar: the loop controls keep their room
    and the messages beside them give way)."""

    def minimumSizeHint(self):
        return self.sizeHint()


class _ElideLabel(QLabel):
    """A one-line label that shortens its text with … when there isn't room (the whole text in its tooltip)."""

    def __init__(self, text=""):
        super().__init__()
        self._full = ""
        self.setMinimumWidth(30)
        self.setText(text)

    def setText(self, text):
        self._full = str(text or "")
        self.setToolTip(self._full if len(self._full) > 40 else "")
        self._fit()

    def text(self):
        return self._full

    def sizeHint(self):
        h = super().sizeHint()
        return QSize(min(self.fontMetrics().horizontalAdvance(self._full) + 14, self.maximumWidth()), h.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def _fit(self):
        w = max(10, self.width() - 12)
        QLabel.setText(self, self.fontMetrics().elidedText(self._full, Qt.ElideRight, w))
        self.updateGeometry()


class _TrayToolBar(QToolBar):
    """The main toolbar: each group of buttons (between separators) sits on its own faint rounded tray, so the
    toolbar reads as a few tidy groups instead of a long row of icons. The separators themselves are just gaps."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPalette
        runs, cur = [], []
        for a in self.actions():
            if not a.isVisible():
                continue
            if a.isSeparator():
                runs.append(cur)
                cur = []
                continue
            w = self.widgetForAction(a)
            if w is None or not w.isVisible():
                continue
            if w.property("tray") is False or not isinstance(w, (QToolButton, QComboBox)):
                runs.append(cur)
                cur = []
                continue
            cur.append(w)
        runs.append(cur)
        text = self.palette().color(QPalette.WindowText)
        fill = QColor(text)
        fill.setAlpha(10)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        for run in runs:
            if len(run) < 2:
                continue
            r = run[0].geometry()
            for w in run[1:]:
                r = r.united(w.geometry())
            p.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        p.end()
