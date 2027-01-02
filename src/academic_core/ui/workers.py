# SPDX-License-Identifier: MIT
"""F15 Qt workers (F15 §32).

Expensive operations run as: worker (QThreadPool) -> application
service -> result/error -> UI thread. Widgets are NEVER touched from
a worker thread: results cross via Qt signals only.
"""

from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class WorkerSignals(QObject):
    finished = Signal(object)
    failed = Signal(object)
    _done = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._done.connect(self._release)

    @Slot(object)
    def _release(self, worker: object) -> None:
        with _CERROJO:
            _VIVOS.discard(worker)


#: workers en curso. Sin esta referencia el envoltorio Python de un worker (y el
#: de sus señales) podía recogerse mientras el hilo aún emitía: segfault en
#: ``emit`` (auditoría 2026-10-12, Virtual Lab y MathLab).
_VIVOS: set["ServiceWorker"] = set()
_CERROJO = threading.Lock()


class ServiceWorker(QRunnable):
    """Run ``fn(*args, **kwargs)`` off the UI thread (application service)."""

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.plazo_s = None               # CI-16 E10: ver `limita`
        self.detenedor = None
        # lo libera Python al acabar ``run`` (ver _VIVOS), no Qt por su cuenta
        self.setAutoDelete(False)
        with _CERROJO:
            _VIVOS.add(self)

    def limita(self, plazo_s: float | None = None, detenedor=None) -> ServiceWorker:
        """CI-16 E10 (§19.2): detener a los `plazo_s` o al cancelar `detenedor`
        (`application.plazo`). Sin llamar a esto el worker se comporta como siempre."""
        self.plazo_s, self.detenedor = plazo_s, detenedor
        return self

    def _llama(self):
        if self.plazo_s is None and self.detenedor is None:
            return self.fn(*self.args, **self.kwargs)
        from academic_core.application.plazo import ejecuta_con_plazo
        return ejecuta_con_plazo(self.fn, *self.args, plazo_s=self.plazo_s,
                                 detenedor=self.detenedor, **self.kwargs)

    @Slot()
    def run(self) -> None:  # noqa: D102 — Qt slot, runs off the UI thread
        try:
            try:
                signal, value = self.signals.finished, self._llama()
            except Exception as exc:  # D2 boundary: value crosses to UI thread
                exc._f15_trace = traceback.format_exc(limit=3)  # noqa: SLF001
                signal, value = self.signals.failed, exc
            try:
                signal.emit(value)
            except RuntimeError:        # la ventana se cerró mientras tanto: ya no hay a quién avisar
                pass
        finally:
            try:
                self.signals._done.emit(self)
            except RuntimeError:
                with _CERROJO:
                    _VIVOS.discard(self)
