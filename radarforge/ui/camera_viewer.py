"""Camera window: live video from a street camera when it has a stream, otherwise its picture (refreshed every
minute). One camera or a few at the same spot; some have several views."""
from __future__ import annotations

import threading
from datetime import datetime

import requests
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget,
                               QVBoxLayout)

from ..features.bglayer import UA

REFRESH_MS = 60_000
STALL_MS = 25_000          # a stream that hasn't started by then is given up on, and the picture shown


class _Relay(QObject):
    done = Signal(int, object, str)      # request number, QImage or None, message


def _multimedia():
    """(QMediaPlayer, QVideoWidget) classes, or None when Qt Multimedia isn't available."""
    try:
        from PySide6.QtMultimedia import QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget
        return QMediaPlayer, QVideoWidget
    except Exception:
        return None


class CameraViewer(QDialog):
    prefer_video = True                  # live video first when a camera has it (remembered while the app runs)

    def __init__(self, main, cameras: list):
        super().__init__(main)
        self.main = main
        self.cameras = list(cameras)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(760, 540)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.pick = QComboBox()
        for c in self.cameras:
            self.pick.addItem(("🔴 " if c.has_video else "") + c.name)
        self.pick.setVisible(len(self.cameras) > 1)
        self.pick.currentIndexChanged.connect(self._camera_changed)
        top.addWidget(self.pick, 1)
        self.view_pick = QComboBox()
        self.view_pick.currentIndexChanged.connect(lambda _i: self._show())
        top.addWidget(self.view_pick)
        self.mode = QPushButton()
        self.mode.setToolTip("Switch between the camera's live video and its latest picture")
        self.mode.clicked.connect(self._toggle_mode)
        self.mode.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        top.addStretch(0 if len(self.cameras) > 1 else 1)
        top.addWidget(self.mode)
        lay.addLayout(top)

        self.stack = QStackedWidget()
        self.image = QLabel("Loading…")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumSize(320, 200)
        self.image.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.image.setStyleSheet("background:#000; color:#ccc;")
        self.stack.addWidget(self.image)
        self.player = self.video = None
        mm = _multimedia()
        if mm is not None:
            QMediaPlayer, QVideoWidget = mm
            self.video = QVideoWidget()
            self.video.setStyleSheet("background:#000;")
            self.video.setMinimumSize(320, 200)
            self.stack.addWidget(self.video)
            self.player = QMediaPlayer(self)            # no audio output: traffic cameras are silent anyway
            self.player.setVideoOutput(self.video)
            self.player.errorOccurred.connect(self._video_error)
            self.player.mediaStatusChanged.connect(self._video_status)
        lay.addWidget(self.stack, 1)

        bottom = QHBoxLayout()
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.info.setOpenExternalLinks(True)
        bottom.addWidget(self.info, 1)
        self.live_web = QPushButton("Watch live on Windy")
        self.live_web.setToolTip("This webcam has a live stream in Windy's player; opens it in your browser")
        self.live_web.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.cam().live_page)))
        bottom.addWidget(self.live_web)
        self.web = QPushButton("Open in browser")
        self.web.clicked.connect(self._open_web)
        bottom.addWidget(self.web)
        self.again = QPushButton("Refresh")
        self.again.clicked.connect(self._refresh)
        bottom.addWidget(self.again)
        lay.addLayout(bottom)

        self._pix = None
        self._note = ""
        self._req = 0
        self._video_failed = set()      # streams that wouldn't play this time
        self._video_url = ""
        self.relay = _Relay()
        self.relay.done.connect(self._loaded)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(REFRESH_MS)
        self.stall = QTimer(self)
        self.stall.setSingleShot(True)
        self.stall.timeout.connect(lambda: self._video_error(None, "the stream didn't start"))
        self._camera_changed(0)

    # ------------------------------------------------------------------ what is showing
    def cam(self):
        return self.cameras[max(0, self.pick.currentIndex())]

    def _vi(self):
        return max(0, self.view_pick.currentIndex())

    def _stream(self):
        """The live stream for the camera and view on screen, if it has one that plays here."""
        url = self.cam().video(self._vi())
        return url if url and self.player is not None and url not in self._video_failed else ""

    def _camera_changed(self, _i):
        c = self.cam()
        self.setWindowTitle(f"Camera – {c.name}")
        self.view_pick.blockSignals(True)
        self.view_pick.clear()
        for k, (label, _url) in enumerate(c.views):
            self.view_pick.addItem(("🔴 " if c.video(k) else "") + label)
        self.view_pick.setVisible(len(c.views) > 1)
        self.view_pick.blockSignals(False)
        self.web.setVisible(bool(c.page))
        self.live_web.setVisible(bool(c.live_page))
        self._show()

    def _show(self):
        """Live video when there is a stream and it's wanted, otherwise the picture."""
        url = self._stream()
        video = bool(url) and CameraViewer.prefer_video
        self.mode.setVisible(bool(url))
        self.mode.setText("🖼  Picture" if video else "▶  Live video")
        if video:
            self._play(url)
        else:
            self._stop_video()
            self.stack.setCurrentWidget(self.image)
            self.load()

    def _toggle_mode(self):
        CameraViewer.prefer_video = not CameraViewer.prefer_video
        self._show()

    def _tick(self):
        if self.stack.currentWidget() is self.image:
            self.load()

    def _refresh(self):
        if self.stack.currentWidget() is self.video and self._video_url:
            url = self._video_url
            self._stop_video()
            self._play(url)
        else:
            self.load()

    # ------------------------------------------------------------------ live video
    def _play(self, url):
        self.stack.setCurrentWidget(self.video)
        if url == self._video_url and self.player.playbackState() != self.player.PlaybackState.StoppedState:
            return
        self._video_url = url
        self.player.setSource(QUrl(url))
        self.player.play()
        self.stall.start(STALL_MS)
        self.info.setText(f"{self.cam().source} · live video · connecting…")

    def _stop_video(self):
        self.stall.stop()
        if self.player is not None and self._video_url:
            self.player.stop()
            self.player.setSource(QUrl())
        self._video_url = ""

    def _video_status(self, status):
        S = self.player.MediaStatus
        if status in (S.BufferedMedia, S.LoadedMedia) and self._video_url:
            self.stall.stop()
            c = self.cam()
            ft = c.facing_text(self._vi())
            self.info.setText(f"{c.source}{' · ' + ft if ft else ''} · 🔴 live video · "
                              f"<a href='{self._video_url}'>stream link</a>")
        elif status == S.InvalidMedia:
            self._video_error(None, "the stream couldn't be read")
        elif status == S.EndOfMedia and self._video_url:
            self._refresh()                             # a live stream that ended: start it again

    def _video_error(self, _err, msg):
        url = self._video_url
        if not url:
            return
        self._video_failed.add(url)
        self._stop_video()
        self.mode.setVisible(False)
        self._note = f"The live video wouldn't play ({msg or 'no picture came'}) – showing the latest picture. " \
                     f"<a href='{url}'>Stream link</a>"
        self.stack.setCurrentWidget(self.image)
        self.load()

    # ------------------------------------------------------------------ picture
    def load(self):
        c = self.cam()
        self._req += 1
        req = self._req
        vi = self._vi()
        cams_layer = getattr(self.main, "cameras", None)

        def work():
            try:
                cam = cams_layer.refresh_camera(c) if cams_layer is not None else c
                url = cam.views[min(vi, len(cam.views) - 1)][1]
                r = requests.get(url, headers=UA, timeout=25)
                r.raise_for_status()
                img = QImage.fromData(r.content)
                if img.isNull():
                    raise RuntimeError("the camera sent something that isn't a picture")
                self.relay.done.emit(req, img, "")
            except Exception as exc:
                self.relay.done.emit(req, None, str(exc))
        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, req, img, msg):
        if req != self._req or self.stack.currentWidget() is not self.image:
            return
        c = self.cam()
        note = self._note
        self._note = ""
        if img is None:
            self.image.setText(f"Couldn't load the picture:\n{msg}")
            self.info.setText(note or f"{c.source}")
            return
        self._pix = QPixmap.fromImage(img)
        self._fit()
        ft = c.facing_text(self._vi())
        self.info.setText(note or (
            f"{c.source}{' · ' + ft if ft else ''} · picture loaded {datetime.now():%H:%M:%S} · refreshes every minute"
            + (" · Webcams provided by <a href='https://www.windy.com/'>windy.com</a>"
               if c.source.startswith("Windy") else "")))

    def _fit(self):
        if self._pix is not None:
            self.image.setPixmap(self._pix.scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def _open_web(self):
        if self.cam().page:
            QDesktopServices.openUrl(QUrl(self.cam().page))

    def closeEvent(self, ev):
        self.timer.stop()
        self._stop_video()
        super().closeEvent(ev)
