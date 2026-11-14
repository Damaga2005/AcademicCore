# SPDX-License-Identifier: MIT
"""CI-7 ola 42 (§8.9.3): enlace de las gráficas de la página de simulación con
el **editor de esquemas del proyecto** (la página «Circuitos electrónicos»).

Las dos páginas son independientes; este objeto las une sin que se conozcan:

* simulación → editor: la red que la página de simulación marca (desde una
  traza o desde su propio esquema, señal ``red_marcada``) se marca también en el
  editor (``SchematicView.resalta_red``);
* editor → simulación: un clic en un pin o un cable del editor (señal
  ``red_elegida``, ``elige_red``) resalta en la simulación las trazas que miden
  esa red (``SimulationPanel._esquema_a_traza``).

Solo si la corrida y el editor son el **mismo circuito sin cambios**
(``motivo_sin_enlace``): si no, no se marca nada y el editor dice por qué.
"""

from __future__ import annotations

from PySide6.QtCore import QObject

from academic_core.domain.circuits.circuits.enlace_esquema import motivo_sin_enlace


class EnlaceProyecto(QObject):
    def __init__(self, simulacion, ingenieria, parent=None):
        super().__init__(parent)
        self.sim = simulacion
        self.ing = ingenieria
        self.lienzo = ingenieria.schematic.canvas
        self.etiqueta = ingenieria.schematic.enlace
        self.lienzo.elige_red = True
        simulacion.red_marcada.connect(self.de_simulacion)
        self.lienzo.red_elegida.connect(self.de_editor)

    def _estado_editor(self):
        ing = self.ing
        circuito = self.lienzo.circuit
        return (ing.project, ing.circuit_name, tuple(getattr(ing, "_ruta", ()) or ()),
                circuito.to_netlist() if circuito is not None else None)

    def motivo(self):
        """``None`` si están enlazados; si no, por qué."""
        return motivo_sin_enlace(getattr(self.sim, "_origen_ultima", None), self._estado_editor())

    def de_simulacion(self, red) -> None:
        if red is None:
            self.lienzo.resalta_red(None)
            self.etiqueta.setText("")
            return
        motivo = self.motivo()
        if motivo is not None:
            self.lienzo.resalta_red(None)
            self.etiqueta.setText(f"la red «{red}» de la simulación no se marca aquí: {motivo}")
            return
        if self.lienzo.resalta_red(red):
            self.etiqueta.setText(f"red «{red}» marcada desde la simulación")
        else:                                         # pragma: no cover - misma netlist
            self.etiqueta.setText(f"la red «{red}» no está en este esquema")

    def de_editor(self, red) -> None:
        motivo = self.motivo()
        if motivo is not None:
            self.lienzo.resalta_red(None)
            if red is not None:
                self.etiqueta.setText(f"la red «{red}» no se busca en la simulación: {motivo}")
            return
        self.lienzo.resalta_red(red)
        self.sim._esquema_a_traza(red)          # resalta las trazas y su esquema
        self.etiqueta.setText("" if red is None else self.sim.etiqueta_enlace.text())


__all__ = ["EnlaceProyecto"]
