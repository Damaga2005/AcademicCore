# SPDX-License-Identifier: MIT
"""CI-7: el diagrama de ojo en la vista.

Los tramos de un periodo superpuestos ✓ — el ojo se ve como se abre ✓.

Los datos (`DiagramaOjo` ✓) los da el dominio
(`circuits.simulacion.diagrama_ojo` ✓); la vista solo los pinta ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QDoubleSpinBox, QHBoxLayout, QLabel, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Ejes, PlotWidget


class EyePlot(QWidget):
    """El diagrama de ojo: los tramos de un periodo, superpuestos ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Diagrama de ojo")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Diagrama de ojo")

        self.caja_periodo = QDoubleSpinBox()
        self.caja_periodo.setDecimals(9)
        self.caja_periodo.setRange(1e-9, 1e3)
        self.caja_periodo.setValue(1e-3)
        self.caja_periodo.setSuffix(" s")
        self.caja_periodo.setAccessibleName("Periodo del símbolo")
        self.caja_periodo.valueChanged.connect(self._recalcular)

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Lectura del diagrama de ojo")

        fila = QHBoxLayout()
        etiqueta_periodo = QLabel("Periodo del símbolo:")
        fila.addWidget(etiqueta_periodo)
        fila.addWidget(self.caja_periodo)
        fila.addStretch(1)

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Diagrama de ojo")
        self.pestanas.addTab(self.grafica, "Ojo")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(fila)
        raiz.addWidget(self.etiqueta)

        self._muestras = None
        self._resultado = None

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, muestras, periodo=None) -> None:
        """Fija las muestras de la señal y calcula el ojo ✓."""
        self._muestras = muestras
        if periodo is not None:
            self.caja_periodo.blockSignals(True)
            self.caja_periodo.setValue(float(periodo))
            self.caja_periodo.blockSignals(False)
        self._recalcular()

    def _recalcular(self) -> None:
        """Vuelve a dibujar el ojo con el periodo actual ✓."""
        if not self._muestras:
            return
        from academic_core.domain.engineering.circuits.simulacion import (
            diagrama_ojo,
        )
        tiempos, valores = self._muestras
        try:
            resultado = diagrama_ojo(tiempos, valores,
                                     Decimal(str(self.caja_periodo.value())))
        except Exception as exc:  # noqa: BLE001 — lo que no se cubre se declara
            self._resultado = None
            self.grafica.fijar(Ejes(), ())
            self.etiqueta.setText(f"no se pudo calcular el ojo: {exc}")
            return
        self._resultado = resultado
        curvas = tuple(
            Curva(nombre=f"tramo {i + 1}",
                 puntos=tuple((Decimal(str(x)), Decimal(str(y))) for x, y in tramo),
                 eje="izq", estilo="continua",
                 color=COLORES[i % len(COLORES)])
            for i, tramo in enumerate(resultado.tramos))
        self.grafica.fijar(Ejes(etiqueta_x="t (s)", etiqueta_izq="v"), curvas)
        self.etiqueta.setText(resultado.detalle)
