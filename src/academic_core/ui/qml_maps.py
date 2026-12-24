# SPDX-License-Identifier: MIT
"""Los mapas de la UIT que usa «Balance de enlace»: si están, y descargarlos sin parar la pantalla."""

from __future__ import annotations

import threading

from PySide6.QtCore import Property, QObject, QThreadPool, Signal, Slot

from academic_core.application import aero_maps as service
from academic_core.errors import to_ui_error

from .workers import ServiceWorker


class MapStore(QObject):
    """La descarga puede durar muchos minutos: no lleva el plazo de los cálculos y se puede calcular mientras."""

    changed = Signal()
    arrived = Signal()                  # ya están todos
    _moved = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._stop: threading.Event | None = None       # distinto de None mientras descarga
        self._done, self._pending, self._error = 0, service.pending_mb(), ""
        self._moved.connect(self._advance)

    @Slot()
    def refresh(self) -> None:
        if self._stop is None and self._pending != (now := service.pending_mb()):
            self._pending = now
            self.changed.emit()

    @Slot()
    def fetch(self) -> None:
        if self._stop is not None:
            return
        self._stop, self._done, self._error, self._pending = threading.Event(), 0, "", service.pending_mb()
        said = -1

        def progress(count: int) -> None:           # en el otro hilo: solo avisa al cambiar de MB
            nonlocal said
            if count // 1_000_000 != said:
                said = count // 1_000_000
                self._moved.emit(said)
        worker = ServiceWorker(service.fetch, progress, self._stop.is_set)
        worker.signals.finished.connect(self._finished)
        worker.signals.failed.connect(self._failed)
        self.changed.emit()
        QThreadPool.globalInstance().start(worker)

    @Slot()
    def stop(self) -> None:
        if self._stop is not None:
            self._stop.set()
            self.changed.emit()

    @Slot(int)
    def _advance(self, megabytes: int) -> None:
        self._done = megabytes
        self.changed.emit()

    @Slot(object)
    def _finished(self, _whole) -> None:
        self._end("")

    @Slot(object)
    def _failed(self, exc) -> None:
        self._end(str(exc) if isinstance(exc, service.MapsMissing) else to_ui_error(exc).safe_message)

    def _end(self, error: str) -> None:
        self._stop, self._error, self._pending = None, error, service.pending_mb()
        self.changed.emit()
        if self._pending == 0:
            self.arrived.emit()

    @Property("QVariant", notify=changed)
    def state(self) -> dict:
        busy, share = self._stop is not None, min(1.0, self._done / max(1, self._pending))
        if busy and self._stop.is_set():
            text = "Parando…"
        elif busy:
            text = "Preparando los mapas…" if self._done >= self._pending else f"{self._done} de unos {self._pending} MB"
        else:
            text = ""
        return {"ready": self._pending == 0, "busy": busy, "share": share, "text": text, "error": self._error,
                "pending": self._pending, "disk": service.DISK_MB}
