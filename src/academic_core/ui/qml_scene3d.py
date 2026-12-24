# SPDX-License-Identifier: MIT
"""UI-23: 3D en QML (``qml/AcScene3D.qml``). La proyección es ``PlotView3D.geometria``."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtQml import qmlRegisterType

from .lab_view import PlotView3D


class Scene3DModel(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.view = PlotView3D()  # controlador: datos y cámara; no se muestra
        self._figure = None
        self._size = (0.0, 0.0)

    def _get_figure(self):
        return self._figure

    def _set_figure(self, figure) -> None:
        """``(curvas, mallas)``, como ``PlotView3D.set_datos``."""
        self._figure = figure
        self.view.set_datos(*(figure or ([], [])))
        self.changed.emit()

    figure = Property("QVariant", _get_figure, _set_figure, notify=changed)

    @Property(str, notify=changed)
    def summary(self) -> str:
        return self.view.accessibleDescription()

    @Property("QVariant", notify=changed)
    def scene(self) -> dict:
        faces, curves, axes = self.view.geometria(*self._size)
        return {
            "empty": not axes,
            "faces": [{"color": c, "points": [list(p) for p in pts]} for c, pts in faces],
            "curves": [{"color": c, "lines": [[list(p) for p in t] for t in lines]}
                       for c, lines in curves],
            "axes": [list(a) for a in axes],
            "legend": [{"name": n, "color": c} for n, c in self.view.leyenda()] if axes else [],
        }

    @Slot(float, float)
    def resize(self, width: float, height: float) -> None:
        self._size = (width, height)
        self.changed.emit()

    @Slot(float, float)
    def rotate(self, dx: float, dy: float) -> None:
        """Arrastre en píxeles, con los mismos factores que el widget."""
        self.view.yaw += dx / 120.0
        self.view.pitch = max(-1.45, min(1.45, self.view.pitch + dy / 120.0))
        self.changed.emit()

    @Slot(float)
    def zoomBy(self, steps: float) -> None:  # noqa: N802 — nombre visto desde QML
        self.view.zoom = max(0.3, min(4.0, self.view.zoom * 1.15 ** steps))
        self.changed.emit()

    @Slot()
    def resetView(self) -> None:  # noqa: N802
        self.view.yaw, self.view.pitch, self.view.zoom = -0.6, 0.5, 1.0
        self.changed.emit()


qmlRegisterType(Scene3DModel, "AcademicCore", 1, 0, "Scene3DModel")
