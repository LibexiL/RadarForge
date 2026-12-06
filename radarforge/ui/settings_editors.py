"""The settings dialog's editors: colour and font pickers, the map style editor, warning line styles and the
theme editor (used by settings_dialog.py)."""
from __future__ import annotations

import copy

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import themes
from ..features.warnings import (
    LINE_KINDS,
    VARIANT,
    default_line,
    hex_rgb,
)


def _hint(text):
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setProperty("role", "hint")
    return lab


def _title(text):
    lab = QLabel(text)
    lab.setProperty("role", "title")
    return lab


def _line():
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setProperty("role", "line")
    return f


def _page(title, subtitle=""):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(22, 18, 22, 18)
    lay.setSpacing(10)
    lay.addWidget(_title(title))
    if subtitle:
        lay.addWidget(_hint(subtitle))
    lay.addWidget(_line())
    return w, lay


def _form():
    f = QFormLayout()
    f.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
    f.setHorizontalSpacing(14)
    f.setVerticalSpacing(9)
    return f


class _ColorButton(QToolButton):
    def __init__(self, hex_color, on_change, alpha=True):
        super().__init__()
        self.on_change = on_change
        self.alpha = alpha
        self.setFixedSize(46, 24)
        self.set_hex(hex_color)
        self.clicked.connect(self._pick)

    def set_hex(self, hex_color):
        self.hex = themes.to_hex(themes.parse_color(hex_color))
        pm = QPixmap(38, 16)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        # checkerboard so transparency is visible
        for x in range(0, 38, 6):
            for y in range(0, 16, 6):
                p.fillRect(x, y, 6, 6, QColor(200, 200, 200) if (x + y) // 6 % 2 else QColor(140, 140, 140))
        p.fillRect(0, 0, 38, 16, themes.qcolor(self.hex))
        p.end()
        self.setIcon(QIcon(pm))
        self.setIconSize(QSize(38, 16))
        self.setToolTip(self.hex)

    def _pick(self):
        opts = QColorDialog.ShowAlphaChannel if self.alpha else QColorDialog.ColorDialogOption(0)
        c = QColorDialog.getColor(themes.qcolor(self.hex), self, "Choose colour", opts)
        if c.isValid():
            self.set_hex(themes.to_hex((c.red(), c.green(), c.blue(), c.alpha() if self.alpha else 255)))
            self.on_change()


class FontRow(QWidget):
    """Font family (blank = the interface font), size and bold."""

    def __init__(self, font: dict, on_change):
        super().__init__()
        from PySide6.QtWidgets import QFontComboBox
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.family = QFontComboBox()
        self.family.setEditable(False)
        self.family.setMaximumWidth(200)
        self.default = QCheckBox("Interface font")
        self.size = QSpinBox()
        self.size.setRange(6, 24)
        self.size.setSuffix(" pt")
        self.bold = QCheckBox("Bold")
        lay.addWidget(self.default)
        lay.addWidget(self.family, 1)
        lay.addWidget(self.size)
        lay.addWidget(self.bold)
        self.set_font(font)
        self.default.toggled.connect(lambda on: self.family.setEnabled(not on))
        for sig in (self.family.currentFontChanged, self.size.valueChanged, self.bold.toggled, self.default.toggled):
            sig.connect(lambda *_: on_change())

    def set_font(self, font: dict):
        from PySide6.QtGui import QFont, QGuiApplication
        for w in (self.family, self.size, self.bold, self.default):
            w.blockSignals(True)
        fam = font.get("family") or ""
        self.default.setChecked(not fam)
        self.family.setEnabled(bool(fam))
        self.family.setCurrentFont(QFont(fam) if fam else QGuiApplication.font())
        self.size.setValue(int(font.get("size", 9)))
        self.bold.setChecked(bool(font.get("bold")))
        for w in (self.family, self.size, self.bold, self.default):
            w.blockSignals(False)

    def value(self) -> dict:
        return {"family": "" if self.default.isChecked() else self.family.currentFont().family(),
                "size": self.size.value(), "bold": self.bold.isChecked()}


class MapStyleEditor(QWidget):
    """The map part of a theme people change most: roads, borders, radar sites, cities and their fonts."""
    COLORS = [("Roads", [("roads", "Interstates"), ("roads2", "Highways")]),
              ("Borders", [("states", "State / province lines"), ("counties", "County lines"),
                           ("countries", "Country and coast lines")]),
              ("Radar sites", [("site_88d", "WSR-88D markers"), ("site_tdwr", "TDWR markers"),
                               ("site_current", "Current radar"), ("site_text", "Site labels")]),
              ("Cities", [("city_text", "City labels"), ("city_dot", "City dots")])]
    WIDTHS = {"roads": "Interstates", "roads2": "Highways", "states": "State lines", "counties": "County lines"}

    def __init__(self, on_change):
        super().__init__()
        self.on_change = on_change
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        self.buttons, self.widths, self.fonts = {}, {}, {}
        form = _form()                  # one form so every row lines up
        lay.addLayout(form)

        def heading(text):
            lab = QLabel(text)
            lab.setProperty("role", "section")
            form.addRow(lab)
        for title, roles in self.COLORS:
            heading(title)
            for key, label in roles:
                row = QHBoxLayout()
                b = _ColorButton("#ffffff", self._changed)
                self.buttons[key] = b
                row.addWidget(b)
                if key in self.WIDTHS:
                    sp = QDoubleSpinBox()
                    sp.setRange(0.3, 6.0)
                    sp.setSingleStep(0.1)
                    sp.setDecimals(1)
                    sp.setSuffix(" px wide")
                    sp.valueChanged.connect(self._changed)
                    self.widths[key] = sp
                    row.addWidget(sp)
                row.addStretch(1)
                form.addRow(label, row)
        heading("Fonts")
        for key, label in themes.FONT_ROLES:
            fr = FontRow(themes.DEFAULT["fonts"][key], self._changed)
            self.fonts[key] = fr
            form.addRow(label, fr)
        lay.addStretch(1)

    def load(self, theme):
        t = themes.normalize(theme)
        self._loading = True
        for key, b in self.buttons.items():
            b.set_hex(t["map"][key])
        for key, sp in self.widths.items():
            sp.setValue(float(t["widths"][key]))
        for key, fr in self.fonts.items():
            fr.set_font(t["fonts"][key])
        self._loading = False

    def apply_to(self, theme):
        t = copy.deepcopy(themes.normalize(theme))
        for key, b in self.buttons.items():
            t["map"][key] = b.hex
        for key, sp in self.widths.items():
            t["widths"][key] = sp.value()
        for key, fr in self.fonts.items():
            t["fonts"][key] = fr.value()
        return t

    def _changed(self, *_):
        if not self._loading:
            self.on_change()


def _paint_line(p, rect, line):
    """Draws a warning line sample (colour, width, style) across rect."""
    from PySide6.QtCore import QLineF, QPointF

    from ..features.warnings import draw_line
    p.fillRect(rect, QColor(16, 17, 22))
    y = rect.center().y()
    seg = QLineF(QPointF(rect.left() + 6, y), QPointF(rect.right() - 6, y))
    draw_line(p, (seg,), hex_rgb(line["color"]), float(line["width"]), line["kind"], halo=False)


class _LineButton(QToolButton):
    """A clickable warning line sample."""
    def __init__(self, line):
        super().__init__()
        self.setFixedSize(92, 28)
        self.set_line(line)

    def set_line(self, line):
        self.line = dict(line)
        pm = QPixmap(80, 18)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _paint_line(p, pm.rect(), self.line)
        p.end()
        self.setIcon(QIcon(pm))
        self.setIconSize(QSize(80, 18))


class WarningLineDialog(QDialog):
    """Edit one warning line: colour, width and style, with a live sample."""
    KIND_LABELS = {"solid": "Solid", "center": "Black centre line", "double": "Double"}

    def __init__(self, code, line, parent=None):
        super().__init__(parent)
        _c, ev, label, _d, _p = VARIANT[code]
        self.code = code
        self.line = dict(line)
        self.setWindowTitle(f"{code} – {label.replace(' - ', ' – ')}")
        lay = QVBoxLayout(self)
        self.sample = QLabel()
        self.sample.setFixedHeight(40)
        self.sample.setMinimumWidth(320)
        lay.addWidget(self.sample)
        f = _form()
        self.color_btn = _ColorButton(self.line["color"], self._changed, alpha=False)
        f.addRow("Colour", self.color_btn)
        self.width = QDoubleSpinBox()
        self.width.setRange(0.5, 12.0)
        self.width.setSingleStep(0.5)
        self.width.setDecimals(1)
        self.width.setSuffix(" px")
        self.width.setValue(float(self.line["width"]))
        self.width.valueChanged.connect(self._changed)
        f.addRow("Width", self.width)
        self.kind = QComboBox()
        for k in LINE_KINDS:
            self.kind.addItem(self.KIND_LABELS[k], k)
        self.kind.setCurrentIndex(LINE_KINDS.index(self.line["kind"]) if self.line["kind"] in LINE_KINDS else 0)
        self.kind.currentIndexChanged.connect(self._changed)
        f.addRow("Style", self.kind)
        lay.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        bb.button(QDialogButtonBox.RestoreDefaults).setText("Default")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self._default)
        lay.addWidget(bb)
        self._changed()

    def _default(self):
        c, w, k = default_line(self.code)
        self.color_btn.set_hex(c)
        self.width.setValue(w)
        self.kind.setCurrentIndex(LINE_KINDS.index(k))
        self._changed()

    def _changed(self, *_):
        self.line = {"color": self.color_btn.hex[:7], "width": self.width.value(), "kind": self.kind.currentData()}
        pm = QPixmap(max(320, self.sample.width()), 40)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _paint_line(p, pm.rect(), self.line)
        p.end()
        self.sample.setPixmap(pm)


class ThemeEditor(QDialog):
    """Edit every colour of a theme with a live preview in the main window."""

    def __init__(self, theme, main, parent=None):
        super().__init__(parent)
        self.main = main
        self.theme = themes.clean(theme)
        self.setWindowTitle(f"Edit theme – {self.theme['name']}")
        self.resize(560, 680)
        lay = QVBoxLayout(self)
        top = _form()
        self.name = QLineEdit(self.theme["name"])
        self.author = QLineEdit(self.theme.get("author", ""))
        self.author.setPlaceholderText("optional")
        self.dark = QCheckBox("Dark theme")
        self.dark.setChecked(self.theme["dark"])
        top.addRow("Name", self.name)
        top.addRow("Author", self.author)
        top.addRow("", self.dark)
        lay.addLayout(top)
        lay.addWidget(_hint("Changes show in the main window as you make them. Click a colour to change it; "
                            "colours can be partly transparent."))
        inner = QWidget()
        grid = QVBoxLayout(inner)
        grid.setContentsMargins(4, 4, 4, 4)
        self.buttons = {}
        for part, roles, heading in (("ui", themes.UI_ROLES, "Interface"), ("map", themes.MAP_ROLES, "Map")):
            lab = QLabel(heading)
            lab.setProperty("role", "section")
            grid.addWidget(lab)
            form = _form()
            for key, label in roles:
                b = _ColorButton(self.theme[part][key], self._changed)
                self.buttons[(part, key)] = b
                form.addRow(label, b)
            grid.addLayout(form)
        lab = QLabel("Line widths")
        lab.setProperty("role", "section")
        grid.addWidget(lab)
        form = _form()
        self.widths = {}
        for key, label in themes.WIDTH_ROLES:
            sp = QDoubleSpinBox()
            sp.setRange(0.3, 6.0)
            sp.setSingleStep(0.1)
            sp.setDecimals(1)
            sp.setSuffix(" px")
            sp.setValue(float(self.theme["widths"][key]))
            sp.valueChanged.connect(self._changed)
            self.widths[key] = sp
            form.addRow(label, sp)
        grid.addLayout(form)
        lab = QLabel("Map fonts")
        lab.setProperty("role", "section")
        grid.addWidget(lab)
        form = _form()
        self.font_rows = {}
        for key, label in themes.FONT_ROLES:
            fr = FontRow(self.theme["fonts"][key], self._changed)
            self.font_rows[key] = fr
            form.addRow(label, fr)
        grid.addLayout(form)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(inner)
        lay.addWidget(sa, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._changed()

    def _collect(self):
        t = copy.deepcopy(self.theme)
        t["name"] = self.name.text().strip() or self.theme["name"]
        t["author"] = self.author.text().strip()
        t["dark"] = self.dark.isChecked()
        for (part, key), b in self.buttons.items():
            t[part][key] = b.hex
        for key, sp in self.widths.items():
            t["widths"][key] = sp.value()
        for key, fr in getattr(self, "font_rows", {}).items():
            t["fonts"][key] = fr.value()
        return t

    def _changed(self, *_):
        if self.main is not None and hasattr(self, "font_rows"):
            self.main.preview_theme(self._collect())

    def _save(self):
        t = self._collect()
        builtin = {x["name"] for x in themes.builtin_themes()}
        if t["name"] in builtin:
            QMessageBox.information(self, "Theme name", "That name belongs to a built-in theme. Pick another name.")
            return
        self.theme = t
        self.accept()
