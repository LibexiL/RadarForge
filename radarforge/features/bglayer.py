from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from ..data.aws import friendly_error

UA = {"User-Agent": "RadarForge (NEXRAD viewer; github.com/LibexiL/RadarForge)"}


class BackgroundLayer(QObject):
    changed = Signal()
    status = Signal(str)
    title = "Layer"

    def __init__(self, settings, parent=None, tick_ms=20_000):
        super().__init__(parent)
        self.settings = settings
        self._next: dict = {}
        self._busy: set = set()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(tick_ms)
        self.changed.connect(self._kick, Qt.QueuedConnection)

    def _kick(self):
        if not self._busy:
            self.refresh()

    def jobs(self):
        return []

    def refresh(self, force=False):
        now = time.time()
        for name, fn, period in self.jobs():
            if name in self._busy or (not force and now < self._next.get(name, 0.0)):
                continue
            self._busy.add(name)
            threading.Thread(target=self._run, args=(name, fn, period), daemon=True).start()

    def _run(self, name, fn, period):
        try:
            fn()
            self._next[name] = time.time() + period
        except Exception as exc:
            self._next[name] = time.time() + 60
            self.status.emit(f"{self.title}: {friendly_error(exc)}")
        finally:
            self._busy.discard(name)
            self.changed.emit()

    def invalidate(self, name=None):
        """Run a job (or all) at the next refresh."""
        if name is None:
            self._next.clear()
        else:
            self._next.pop(name, None)

    def busy(self):
        return bool(self._busy)
