# SPDX-License-Identifier: MIT
"""CI-7 ola 24 (§8.9.1): la dispersión de un Monte Carlo.

Un observable frente a la magnitud que se elija (un parámetro muestreado de
la misma corrida), con la recta de mínimos cuadrados y ``r``. Todo lo
calcula el dominio (``circuits.dispersion_mc``); la vista pinta y deja elegir
el eje x.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Ejes, PlotWidget


class DispersionPlot(QWidget):
    """Dispersión ``y`` frente a ``x`` de un Monte Carlo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Dispersión de Monte Carlo")
        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Dispersión")
        self.eje_x = QComboBox()
        self.eje_x.setAccessibleName("Magnitud del eje x")
        self.eje_x.currentIndexChanged.connect(self._repinta)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Correlación y recta")
        self.dispersion = None
        self._y = None
        self._y_nombre = "y"
        self._xs: dict = {}
        forma = QFormLayout()
        forma.addRow("Eje x:", self.eje_x)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.grafica, 1)
        raiz.addLayout(forma)
        raiz.addWidget(self.etiqueta)

    def fijar(self, y_barrido, candidatos_x: dict, y_nombre: str = "y") -> None:
        """``y_barrido`` y cada candidato son ``SweepData`` de la misma corrida."""
        self._y, self._y_nombre = y_barrido, y_nombre
        self._xs = dict(candidatos_x)
        anterior = self.eje_x.currentText()
        self.eje_x.blockSignals(True)
        self.eje_x.clear()
        self.eje_x.addItems(list(self._xs))
        if anterior in self._xs:
            self.eje_x.setCurrentText(anterior)
        self.eje_x.blockSignals(False)
        self._repinta()

    def _repinta(self, *_args) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.dispersion_mc import (
            dispersion, texto_dispersion,
        )
        nombre = self.eje_x.currentText()
        if self._y is None or nombre not in self._xs:
            self.dispersion = None
            self.grafica.fijar(Ejes(), (), ())
            self.etiqueta.setText("sin magnitud para el eje x")
            return
        xb = self._xs[nombre]
        try:
            d = dispersion(getattr(xb, "values", ()), getattr(self._y, "values", ()))
        except EntradaInvalida as exc:
            self.dispersion = None
            self.grafica.fijar(Ejes(), (), ())
            self.etiqueta.setText(str(exc))
            return
        self.dispersion = d
        curvas = []
        if d.puntos:
            curvas.append(Curva("iteraciones", d.puntos, "izq", "puntos", COLORES[0]))
        if d.recta:
            curvas.append(Curva("mínimos cuadrados", d.recta, "izq", "discontinua",
                                COLORES[1]))
        ux = getattr(xb, "unit_label", "") or ""
        uy = getattr(self._y, "unit_label", "") or ""
        ejes = Ejes(etiqueta_x=f"{nombre} ({ux})" if ux else nombre,
                    etiqueta_izq=f"{self._y_nombre} ({uy})" if uy else self._y_nombre)
        self.grafica.fijar(ejes, tuple(curvas), ())
        self.etiqueta.setText(texto_dispersion(d, nombre, self._y_nombre))
