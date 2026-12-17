from __future__ import annotations


def ui_font(point_size: float, bold: bool = False):
    from PySide6.QtGui import QFont, QGuiApplication
    f = QFont(QGuiApplication.font()) if QGuiApplication.instance() is not None else QFont()
    f.setStyleHint(QFont.SansSerif)
    f.setPointSizeF(point_size)
    f.setBold(bold)
    return f
