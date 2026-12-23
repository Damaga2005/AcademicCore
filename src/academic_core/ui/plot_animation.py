# SPDX-License-Identifier: MIT
"""Play / pause / step controller for animated SignalsLab plots.

SIG-GAP-01, §19.3 "animaciones con reproducción, pausa y paso a paso"
(2026-12-18). The controller only owns a frame index and a timer; what a
frame looks like is decided by the callback (for the convolution, the
engine's ``conv_view.convolution_frames`` reshaped by
``signals_curve_specs.convolution_animation_specs``).
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal


class FrameAnimator(QObject):
    """Frame index 0 … n_frames−1 with play (timer), pause and step.

    Playback stops on the last frame (no wrap-around); ``play`` from the
    last frame restarts at 0. ``frame_changed`` is emitted on every change
    and ``state_changed`` with True/False when playback starts/stops.
    """

    frame_changed = Signal(int)
    state_changed = Signal(bool)

    def __init__(self, on_frame: Callable[[int], None] | None = None, interval_ms: int = 400,
                 parent: QObject | None = None):
        super().__init__(parent)
        self.n_frames = 0
        self.index = 0
        self._timer = QTimer(self)
        self._timer.setInterval(int(interval_ms))
        self._timer.timeout.connect(self._tick)
        if on_frame is not None:
            self.frame_changed.connect(on_frame)

    @property
    def playing(self) -> bool:
        return self._timer.isActive()

    def set_frame_count(self, n: int) -> None:
        self.pause()
        self.n_frames = max(0, int(n))
        self.index = 0
        if self.n_frames:
            self.frame_changed.emit(0)

    def go_to(self, i: int) -> None:
        if not self.n_frames:
            return
        i = max(0, min(int(i), self.n_frames - 1))
        if i != self.index:
            self.index = i
        self.frame_changed.emit(self.index)

    def step(self, delta: int = 1) -> None:
        self.pause()
        self.go_to(self.index + delta)

    def play(self) -> None:
        if self.n_frames < 2 or self.playing:
            return
        if self.index >= self.n_frames - 1:
            self.go_to(0)
        self._timer.start()
        self.state_changed.emit(True)

    def pause(self) -> None:
        if self.playing:
            self._timer.stop()
            self.state_changed.emit(False)

    def toggle(self) -> None:
        self.pause() if self.playing else self.play()

    def _tick(self) -> None:
        if self.index >= self.n_frames - 1:
            self.pause()
            return
        self.go_to(self.index + 1)
        if self.index >= self.n_frames - 1:
            self.pause()


class AnimationControls:
    """Back / play-pause / forward buttons and a frame label driving a
    :class:`FrameAnimator` (no pictographs: text buttons, accessible names)."""

    def __init__(self, purpose: str, on_frame, interval_ms: int = 400, parent=None):
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton

        self.row = QHBoxLayout()
        self.back = QPushButton("Paso atrás")
        self.play = QPushButton("Reproducir")
        self.fwd = QPushButton("Paso adelante")
        for b in (self.back, self.play, self.fwd):
            b.setAccessibleName(f"{b.text()} ({purpose})")
            self.row.addWidget(b)
        self.label = QLabel("")
        self.label.setAccessibleName(f"Fotograma ({purpose})")
        self.row.addWidget(self.label, 1)
        self.animator = FrameAnimator(on_frame, interval_ms=interval_ms, parent=parent)
        self.animator.state_changed.connect(
            lambda playing: (self.play.setText("Pausa" if playing else "Reproducir"),
                             self.play.setAccessibleName(f"{'Pausa' if playing else 'Reproducir'} ({purpose})")))
        self.play.clicked.connect(self.animator.toggle)
        self.back.clicked.connect(lambda: self.animator.step(-1))
        self.fwd.clicked.connect(lambda: self.animator.step(1))
