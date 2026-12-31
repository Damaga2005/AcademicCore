# SPDX-License-Identifier: MIT
"""Puente Python ↔ QML (UI-22): un objeto por servicio.

QML solo pinta: lee propiedades y modelos y llama a slots. `Bridge` pone lo común
(trabajo fuera del hilo de la interfaz con `ServiceWorker`, «ocupado», cancelar y
errores pasados por `errors.to_ui_error`, como `ui/errors.py`). Los puentes de cada
servicio heredan de él según llegan sus pantallas.
"""

from __future__ import annotations

from PySide6.QtCore import (Property, QAbstractListModel, QModelIndex, QObject, Qt,
                            QThreadPool, Signal, Slot)

from academic_core.application import plazo
from academic_core.errors import to_ui_error

from .workers import ServiceWorker


class ListModel(QAbstractListModel):
    """Lista de diccionarios; cada clave de `keys` es un rol con ese nombre en QML."""

    countChanged = Signal()

    def __init__(self, keys: tuple[str, ...], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._keys = keys
        self._rows: list[dict] = []

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802 — Qt override
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self) -> dict:  # noqa: N802 — Qt override
        return {Qt.ItemDataRole.UserRole + 1 + i: k.encode() for i, k in enumerate(self._keys)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        i = role - Qt.ItemDataRole.UserRole - 1
        if not (index.isValid() and 0 <= index.row() < len(self._rows)
                and 0 <= i < len(self._keys)):
            return None
        return self._rows[index.row()].get(self._keys[i])

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()
        self.countChanged.emit()

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._rows)


class Bridge(QObject):
    """Una tarea a la vez, en un hilo del `QThreadPool`, con plazo y cancelación."""

    busyChanged = Signal()
    errorChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._stopper = None  # distinto de None mientras hay tarea
        self._done = None
        self._error = None

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._stopper is not None

    @Property(str, notify=errorChanged)
    def errorCode(self) -> str:
        return self._error.error_code if self._error else ""

    @Property(str, notify=errorChanged)
    def errorMessage(self) -> str:
        return self._error.safe_message if self._error else ""

    @Property(str, notify=errorChanged)
    def errorAction(self) -> str:
        return self._error.user_action if self._error else ""

    def run(self, done, fn, *args, **kwargs) -> bool:
        """`fn` en otro hilo y `done(resultado)` en el de la interfaz; False si está ocupado."""
        return self._launch(plazo.MAX_OPERACION_S, done, fn, *args, **kwargs)

    def run_long(self, done, fn, *args, **kwargs) -> bool:
        """Sin el tope de 60 s: lo que depende de cuántos datos hay, como una copia de seguridad."""
        return self._launch(None, done, fn, *args, **kwargs)

    def _launch(self, limit, done, fn, *args, **kwargs) -> bool:
        if self.busy:
            return False
        self._stopper, self._done = plazo.Detenedor(), done
        self.clearError()
        worker = ServiceWorker(fn, *args, **kwargs).limita(limit, self._stopper)
        # métodos de un QObject: la señal cruza de hilo en cola y se atiende aquí
        worker.signals.finished.connect(self._finished)
        worker.signals.failed.connect(self._failed)
        self.busyChanged.emit()
        QThreadPool.globalInstance().start(worker)
        return True

    @Slot()
    def cancel(self) -> None:
        if self._stopper is not None:
            self._stopper.cancelar()

    @Slot()
    def clearError(self) -> None:  # noqa: N802 — nombre visto desde QML
        if self._error is not None:
            self._error = None
            self.errorChanged.emit()

    @Slot(object)
    def _finished(self, result) -> None:
        done = getattr(self, "_done", None)
        self._release()
        if done is None:
            return
        try:
            done(result)
        except Exception as exc:  # frontera con la interfaz, como en el worker
            self._show(exc)

    @Slot(object)
    def _failed(self, exc) -> None:
        self._release()
        self._show(exc)

    def _release(self) -> None:
        self._stopper = self._done = None
        self.busyChanged.emit()

    def _show(self, exc: BaseException) -> None:
        self._error = to_ui_error(exc)
        self.errorChanged.emit()


class SubjectsBridge(Bridge):
    """Las asignaturas de `AcademicQueries.tree()`, en el orden del árbol."""

    def __init__(self, core, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.core = core
        self._model = ListModel(("stableId", "name", "code", "credits", "term"), self)

    @Property(QObject, constant=True)
    def model(self) -> ListModel:
        return self._model

    @Slot(result=bool)
    def load(self) -> bool:
        return self.run(self._model.set_rows, self._rows)

    def _rows(self) -> list[dict]:
        return [{"stableId": s.stable_id, "name": s.name, "code": s.code,
                 "credits": s.credits, "term": term["term"].label}
                for uni in self.core.queries.tree()
                for degree in uni["degrees"]
                for year in degree["years"]
                for term in year["terms"]
                for s in term["subjects"]]
