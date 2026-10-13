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
        # lo libera Python al acabar ``run`` (ver _VIVOS), no Qt por su cuenta
        self.setAutoDelete(False)
        with _CERROJO:
            _VIVOS.add(self)

    @Slot()
    def run(self) -> None:  # noqa: D102 — Qt slot, runs off the UI thread
        try:
            self.signals.finished.emit(self.fn(*self.args, **self.kwargs))
        except Exception as exc:  # D2 boundary: value crosses to UI thread
            exc._f15_trace = traceback.format_exc(limit=3)  # noqa: SLF001
            self.signals.failed.emit(exc)
        finally:
            with _CERROJO:
                _VIVOS.discard(self)
