# SPDX-License-Identifier: MIT
"""CI-7: el generador de señales (el instrumento del §17.5).

El dominio ya tiene el generador certificado (`lab.stimulus.function_generator` ✓:
senoide ✓, pulso ✓ y cuadrada ✓, con su amplitud ✓, su frecuencia ✓, su
desfase ✓ y su retardo ✓) — lo que faltaba era la **vista** ✓.

El panel **pregunta** la forma de onda ✓ y entrega el `StimulusSpec` ✓ que el
análisis consume ✓; lo que no se puede representar (triangular ✓, ruido ✓) se
dice ✓, no se inventa ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QVBoxLayout,
    QWidget,
)

#: Las formas de onda que el generador certificado sabe hacer ✓.
FORMAS = (("sine", "Senoide"), ("pulse", "Pulso"), ("square", "Cuadrada"),
          ("dc", "Continua"))


class GeneradorPanel(QWidget):
    """El generador de señales: la forma de onda y sus parámetros ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Generador de señales")

        self.forma = QComboBox()
        self.forma.setAccessibleName("Forma de onda")
        for clave, texto in FORMAS:
            self.forma.addItem(texto, clave)
        self.forma.currentIndexChanged.connect(self._refresca)

        self.amplitud = QDoubleSpinBox()
        self.amplitud.setDecimals(6)
        self.amplitud.setRange(0.0, 1e6)
        self.amplitud.setValue(1.0)
        self.amplitud.setSuffix(" V")
        self.amplitud.setAccessibleName("Amplitud")

        self.frecuencia = QDoubleSpinBox()
        self.frecuencia.setDecimals(6)
        self.frecuencia.setRange(1e-6, 1e9)
        self.frecuencia.setValue(1000.0)
        self.frecuencia.setSuffix(" Hz")
        self.frecuencia.setAccessibleName("Frecuencia")

        self.desfase = QDoubleSpinBox()
        self.desfase.setDecimals(3)
        self.desfase.setRange(0.0, 360.0)
        self.desfase.setValue(0.0)
        self.desfase.setSuffix(" °")
        self.desfase.setAccessibleName("Desfase")

        self.ciclo = QDoubleSpinBox()
        self.ciclo.setDecimals(3)
        self.ciclo.setRange(0.001, 0.999)
        self.ciclo.setValue(0.5)
        self.ciclo.setSingleStep(0.05)
        self.ciclo.setAccessibleName("Ciclo de trabajo")

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Descripción del estímulo")

        # CI-7 (reapertura, §8.10): el generador real tiene Rout = 50 Ω.
        self.real = QCheckBox("generador real: Rout = 50 Ω en serie")
        self.real.setAccessibleName("Generador real con Rout")
        self.real.setToolTip("Se simula una resistencia de 50 Ω entre la fuente "
                             "y su borne (cae tensión si la carga es baja)")

        formulario = QFormLayout()
        formulario.addRow("Forma de onda", self.forma)
        formulario.addRow("Amplitud", self.amplitud)
        formulario.addRow("Frecuencia", self.frecuencia)
        formulario.addRow("Desfase", self.desfase)
        formulario.addRow("Ciclo de trabajo", self.ciclo)
        formulario.addRow(self.real)
        # CI-7 ola 19 (§8.10): ancho de banda opcional del generador (un polo).
        self.ancho_banda = QComboBox()
        self.ancho_banda.setAccessibleName("Ancho de banda del generador")
        for texto, valor in (("sin límite", None), ("25 MHz", Decimal("25000000")),
                             ("1 MHz", Decimal("1000000")),
                             ("10 kHz (didáctico)", Decimal("10000")),
                             ("1 kHz (didáctico)", Decimal("1000"))):
            self.ancho_banda.addItem(texto, valor)
        self.ancho_banda.setToolTip("Un polo en la salida del generador: "
                                    "los flancos se redondean con τ = 1/(2π·BW)")
        formulario.addRow("Ancho de banda", self.ancho_banda)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addLayout(formulario)
        raiz.addWidget(self.etiqueta)
        self._refresca()

    def _refresca(self) -> None:
        """Muestra (o esconde) los parametros que la forma elegida usa ✓."""
        forma = self.forma.currentData()
        dc = forma == "dc"
        self.frecuencia.setEnabled(not dc)
        self.desfase.setEnabled(forma == "sine")
        # El ciclo de trabajo solo lo usan el pulso y la cuadrada ✓.
        self.ciclo.setEnabled(forma in ("pulse", "square"))
        if dc:
            self.etiqueta.setText("Una continua: la amplitud es su valor.")
        elif forma == "sine":
            self.etiqueta.setText(
                "Senoide: amplitud, frecuencia y desfase (el desfase solo "
                "adelantado: un retardo de fase no se representa).")
        else:
            self.etiqueta.setText(
                "Pulso o cuadrada: amplitud, frecuencia y retardo; el ancho "
                "se toma al 50 % de la amplitud.")

    def bw(self):
        """El ancho de banda del generador en Hz, o ``None`` sin límite."""
        return self.ancho_banda.currentData()

    def rout(self):
        """``Rout`` en Ω si el generador es real, o ``None`` si es ideal."""
        from academic_core.domain.circuits.lab.realismo import ROUT_GENERADOR
        return ROUT_GENERADOR if self.real.isChecked() else None

    def estimulo(self, ref_fuente: str):
        """El ``StimulusSpec`` de lo pedido ✓ (o el motivo del rechazo ✓)."""
        from academic_core.domain.circuits.lab.stimulus import (
            function_generator,
        )
        forma = self.forma.currentData()
        try:
            if forma == "dc":
                return function_generator(
                    ref_fuente, "dc",
                    offset=_cantidad(self.amplitud.value(), "V"))
            if forma == "sine":
                return function_generator(
                    ref_fuente, "sine",
                    amplitude=_cantidad(self.amplitud.value(), "V"),
                    offset=_cantidad(0.0, "V"),
                    frequency=Decimal(str(self.frecuencia.value())),
                    phase_lag=Decimal(str(self.desfase.value())))
            return function_generator(
                ref_fuente, forma,
                amplitude=_cantidad(self.amplitud.value(), "V"),
                offset=_cantidad(0.0, "V"),
                frequency=Decimal(str(self.frecuencia.value())),
                duty=Decimal(str(self.ciclo.value())))
        except Exception as exc:  # noqa: BLE001 — lo que no se puede, se dice
            self.etiqueta.setText(f"no se pudo formar el estímulo: {exc}")
            return None


def _cantidad(valor, unidad: str):
    """El valor con su unidad ✓."""
    from academic_core.domain.circuits.units import parse_quantity
    return parse_quantity(f"{valor} {unidad}")
