# SPDX-License-Identifier: MIT
"""CI-7 ola 26 (§8.9.1): el panel de configuración del Monte Carlo.

Iteraciones, tolerancia de las resistencias, distribución y semilla. Lo
traduce el dominio (``circuits.mc_config``); si la combinación no vale, el
panel lo dice y la página no corre.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QLineEdit, QSpinBox, QWidget

from academic_core.domain.circuits.circuits.mc_config import (
    DISTRIBUCIONES,
    MAX_ITERACIONES,
    ConfigMC,
)


class MCConfigPanel(QWidget):
    """Lo que el estudiante elige del Monte Carlo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Configuración del Monte Carlo")
        base = ConfigMC()
        self.iteraciones = QSpinBox()
        self.iteraciones.setRange(1, MAX_ITERACIONES)
        self.iteraciones.setValue(base.iteraciones)
        self.iteraciones.setAccessibleName("Iteraciones")
        self.tolerancia = QLineEdit(str(base.tolerancia_pct))
        self.tolerancia.setAccessibleName("Tolerancia de las resistencias (%)")
        self.distribucion = QComboBox()
        self.distribucion.addItems(list(DISTRIBUCIONES))
        self.distribucion.setAccessibleName("Distribución")
        self.distribucion.setToolTip("uniforme: U[R(1−t), R(1+t)]; normal: t = 3σ, "
                                     "límites R(1 ± 2t)")
        self.semilla = QSpinBox()
        self.semilla.setRange(0, 2**31 - 1)
        self.semilla.setValue(base.semilla)
        self.semilla.setAccessibleName("Semilla")
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setAccessibleName("Aviso de la configuración")
        forma = QFormLayout(self)
        forma.setContentsMargins(0, 0, 0, 0)
        forma.addRow("Iteraciones:", self.iteraciones)
        forma.addRow("Tolerancia (%):", self.tolerancia)
        forma.addRow("Distribución:", self.distribucion)
        forma.addRow("Semilla:", self.semilla)
        forma.addRow(self.aviso)
        self.tolerancia.editingFinished.connect(self._valida)
        self.distribucion.currentIndexChanged.connect(self._valida)

    def config(self) -> ConfigMC:
        """La configuración elegida; ``EntradaInvalida`` si no vale."""
        texto = self.tolerancia.text().strip().replace(",", ".").removesuffix("%").strip()
        return ConfigMC(self.iteraciones.value(), texto, self.distribucion.currentText(),
                        self.semilla.value())

    def _valida(self, *_args) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        try:
            self.config()
        except EntradaInvalida as exc:
            self.aviso.setText(str(exc))
            return
        self.aviso.setText("")
