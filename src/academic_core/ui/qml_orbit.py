# SPDX-License-Identifier: MIT
"""UI-13, subpantalla «Órbitas»: puente entre ``qml/AeroOrbit.qml`` y el motor orbital.

Las cuentas y los textos son de ``application/aero_orbits.py``.
"""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import aero_orbits as service
from academic_core.application.aero_orbits import EXAMPLES
from academic_core.application.aero_text import Figure, Text, dec

from .plot import Cursor, Curva, Ejes, Marcador
from .qml_bridge import Bridge
from .regional import entrada, numero

#: los números, como se escriben en la región del equipo
REGIONAL = Text(entrada, numero)
fmt = REGIONAL.fmt


def solve(form: dict) -> dict:
    return service.solve(form, REGIONAL)


def draw(figure: Figure | None):
    """La figura del servicio, como la quiere `AcPlot`."""
    if figure is None:
        return None
    return (Ejes(etiqueta_x=figure.x, etiqueta_izq=figure.y), tuple(Curva(x.name, x.points, estilo=x.style) for x in figure.lines),
            (), tuple(Marcador(*m) for m in figure.marks))


class OrbitBridge(Bridge):
    changed = Signal()
    timeChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._result: dict = {}
        self._fraction = 0.15
        self._now: dict = {}

    @Property("QVariantList", constant=True)
    def examples(self) -> list:
        return list(EXAMPLES)

    @Slot(str, result="QVariant")
    def example(self, name: str) -> dict:
        return dict(EXAMPLES[name])

    @Slot("QVariant", result=bool)
    def compute(self, form) -> bool:
        if hasattr(form, "toVariant"):
            form = form.toVariant()
        return self.run(self._store, solve, dict(form))

    def _store(self, result: dict) -> None:
        self._result = result
        self._update_now()
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def cards(self) -> list:
        return self._result.get("cards", [])

    @Property("QVariantList", notify=changed)
    def steps(self) -> list:
        return self._result.get("steps", [])

    @Property("QVariantList", notify=changed)
    def j2(self) -> list:
        return self._result.get("j2", [])

    @Property(str, notify=changed)
    def j2Note(self) -> str:  # noqa: N802 — nombre visto desde QML
        return self._result.get("j2_note", "")

    @Slot(float)
    def setTime(self, fraction: float) -> None:  # noqa: N802
        """Mueve el satélite a esa fracción del periodo."""
        self._fraction = min(1.0, max(0.0, fraction))
        if self._result:
            self._update_now()

    def _update_now(self) -> None:
        self._now = service.now(self._result, self._fraction, REGIONAL)
        self.timeChanged.emit()

    @Property("QVariantList", notify=timeChanged)
    def now(self) -> list:
        return self._now.get("values", [])

    @Property("QVariant", notify=timeChanged)
    def orbitFigure(self):  # noqa: N802
        if not self._result:
            return None
        return draw(service.orbit_figure(self._result, self._now))

    @Property("QVariant", notify=timeChanged)
    def seriesFigure(self):  # noqa: N802
        if not self._result:
            return None
        altitude, speed = self._result["series"]
        return (Ejes(etiqueta_x="t (min)", etiqueta_izq="altitud (km)", etiqueta_der="v (km/s)"),
                (Curva("altitud", altitude), Curva("velocidad", speed, eje="der", estilo="discontinua")),
                (Cursor(dec(round(self._now["minutes"], 1)), ""),))
