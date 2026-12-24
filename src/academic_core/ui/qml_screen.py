# SPDX-License-Identifier: MIT
"""Puente común de las pantallas «formulario → motor → resultado»."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from .qml_bridge import Bridge


class ScreenBridge(Bridge):
    """La subclase pone `solver` (formulario → dict de resultados) y `examples_by_name`."""

    changed = Signal()
    solver = None
    examples_by_name: dict = {}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._result: dict = {}

    @Property("QVariantList", constant=True)
    def examples(self) -> list:
        return list(self.examples_by_name)

    @Slot(str, result="QVariant")
    def example(self, name: str) -> dict:
        return dict(self.examples_by_name[name])

    @Slot("QVariant", result=bool)
    def compute(self, form) -> bool:
        if hasattr(form, "toVariant"):
            form = form.toVariant()
        return self.run(self._store, self.solver, dict(form))

    def _store(self, result: dict) -> None:
        self._result = result
        self.changed.emit()

    @Property("QVariant", notify=changed)
    def result(self) -> dict:
        """Lo que QML puede leer; las figuras van aparte (llevan objetos de Python)."""
        return {k: v for k, v in self._result.items() if k not in ("figure", "track")}

    @Property("QVariant", notify=changed)
    def figure(self):
        return self._result.get("figure")

    @Property("QVariant", notify=changed)
    def track(self):
        return self._result.get("track")
