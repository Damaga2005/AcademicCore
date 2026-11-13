# SPDX-License-Identifier: MIT
"""CI-7: el generador de señales (el instrumento del §17.5).

El dominio ya tiene el generador certificado (`lab.stimulus.function_generator` ✓:
senoide ✓, pulso ✓ y cuadrada ✓, con su amplitud ✓, su frecuencia ✓, su
desfase ✓ y su retardo ✓) — lo que faltaba era la **vista** ✓.

El panel **pregunta** la forma de onda ✓ y entrega el `StimulusSpec` ✓ que el
análisis consume ✓.

CI-7 ola 32 (§8.10): triangular, diente de sierra, ruido, AM, FM, arbitraria
(CSV) y chirp, con offset y la **convención de amplitud** declarada (pico, Vpp
o Vrms). Estas formas no caben en `StimulusSpec` (ampliarlo cambiaría el digest
de las sesiones guardadas): salen como onda del motor (`onda`) y la página la
pone en la fuente de la copia que se simula (`lab.generador_ondas`).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QPlainTextEdit,
    QSpinBox, QVBoxLayout, QWidget,
)

#: Las formas de onda del generador: las cuatro de `StimulusSpec` y, desde la
#: ola 32 de CI-7, las del motor (`lab.generador_ondas.FORMAS_EXTRA`).
FORMAS = (("sine", "Senoide"), ("pulse", "Pulso"), ("square", "Cuadrada"),
          ("dc", "Continua"), ("triangular", "Triangular"),
          ("diente_sierra", "Diente de sierra"), ("ruido", "Ruido blanco"),
          ("am", "AM"), ("fm", "FM"), ("arbitraria", "Arbitraria (CSV)"),
          ("chirp", "Chirp lineal"))

#: Las convenciones de amplitud (§8.10: «Vpp o Vrms declarada»).
CONVENCIONES = (("pico", "pico (A)"), ("pp", "pico a pico (Vpp)"), ("rms", "eficaz (Vrms)"))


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

        # CI-7 ola 32 (§8.10)
        self.convencion = QComboBox()
        self.convencion.setAccessibleName("Convención de la amplitud")
        for clave, texto in CONVENCIONES:
            self.convencion.addItem(texto, clave)
        self.convencion.currentIndexChanged.connect(self._refresca)
        self.offset = QDoubleSpinBox()
        self.offset.setDecimals(6)
        self.offset.setRange(-1e6, 1e6)
        self.offset.setSuffix(" V")
        self.offset.setAccessibleName("Offset")
        self.moduladora = QDoubleSpinBox()
        self.moduladora.setDecimals(6)
        self.moduladora.setRange(1e-6, 1e9)
        self.moduladora.setValue(100.0)
        self.moduladora.setSuffix(" Hz")
        self.moduladora.setAccessibleName("Frecuencia moduladora")
        self.indice = QDoubleSpinBox()
        self.indice.setDecimals(4)
        self.indice.setRange(0.0, 1e3)
        self.indice.setValue(0.5)
        self.indice.setAccessibleName("Índice de modulación (m en AM, β en FM)")
        self.f_final = QDoubleSpinBox()
        self.f_final.setDecimals(6)
        self.f_final.setRange(1e-6, 1e9)
        self.f_final.setValue(5000.0)
        self.f_final.setSuffix(" Hz")
        self.f_final.setAccessibleName("Frecuencia final del chirp")
        self.duracion = QDoubleSpinBox()
        self.duracion.setDecimals(9)
        self.duracion.setRange(1e-9, 1e3)
        self.duracion.setValue(0.005)
        self.duracion.setSuffix(" s")
        self.duracion.setAccessibleName("Duración del chirp")
        self.semilla = QSpinBox()
        self.semilla.setRange(0, 2**31 - 1)
        self.semilla.setValue(1)
        self.semilla.setAccessibleName("Semilla del ruido")
        self.csv = QPlainTextEdit()
        self.csv.setAccessibleName("Onda arbitraria en CSV (t, v)")
        self.csv.setPlaceholderText("t, v\n0, 0\n0.001, 1\n0.002, 0")
        self.csv.setMaximumHeight(90)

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
        formulario.addRow("Convención", self.convencion)
        formulario.addRow("Offset", self.offset)
        formulario.addRow("f moduladora", self.moduladora)
        formulario.addRow("Índice m / β", self.indice)
        formulario.addRow("f final (chirp)", self.f_final)
        formulario.addRow("Duración (chirp)", self.duracion)
        formulario.addRow("Semilla (ruido)", self.semilla)
        formulario.addRow("CSV (arbitraria)", self.csv)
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
        self.frecuencia.setEnabled(not dc and forma != "arbitraria")
        self.desfase.setEnabled(forma == "sine")
        # El ciclo de trabajo solo lo usa el pulso (la cuadrada lo fija a 0,5).
        self.ciclo.setEnabled(forma == "pulse")
        self.convencion.setEnabled(forma not in ("dc", "pulse", "square", "arbitraria"))
        self.offset.setEnabled(forma not in ("dc", "am", "arbitraria"))
        self.moduladora.setEnabled(forma in ("am", "fm"))
        self.indice.setEnabled(forma in ("am", "fm"))
        self.f_final.setEnabled(forma == "chirp")
        self.duracion.setEnabled(forma == "chirp")
        self.semilla.setEnabled(forma == "ruido")
        self.csv.setEnabled(forma == "arbitraria")
        extra = {
            "triangular": "Triangular simétrica alrededor del offset (PWL periódica del motor).",
            "diente_sierra": "Diente de sierra: sube en 0,999·T y vuelve en 0,001·T "
                             "(un retorno nulo no es una PWL válida).",
            "ruido": "Ruido blanco gaussiano: la amplitud es σ (eficaz) y la frecuencia, "
                     "el ancho de banda B (muestras cada 1/(2B)); sembrado.",
            "am": "AM: A·(1 + m·sen 2πfₘt)·sen 2πf_c t, con f_c la frecuencia; sin offset.",
            "fm": "FM: offset + A·sen(2πf_c t + β·sen 2πfₘt), con f_c la frecuencia.",
            "arbitraria": "Arbitraria: la onda del CSV tal cual (t en s, v en V); "
                          "amplitud, offset y frecuencia no se usan.",
            "chirp": "Chirp lineal de la frecuencia a la final en la duración, PWL con 64 "
                     "muestras por periodo (error ≤ 1,2·10⁻³·A); después queda constante.",
        }
        if forma in extra:
            self.etiqueta.setText(extra[forma])
        elif dc:
            self.etiqueta.setText("Una continua: la amplitud es su valor.")
        elif forma == "sine":
            self.etiqueta.setText(
                "Senoide: amplitud, frecuencia y desfase (el desfase solo "
                "adelantado: un retardo de fase no se representa).")
        else:
            self.etiqueta.setText(
                "Pulso o cuadrada: la amplitud es la altura del escalón (Vpp), "
                "del offset al offset + amplitud; el ancho se toma al 50 %.")

    def bw(self):
        """El ancho de banda del generador en Hz, o ``None`` sin límite."""
        return self.ancho_banda.currentData()

    def rout(self):
        """``Rout`` en Ω si el generador es real, o ``None`` si es ideal."""
        from academic_core.domain.circuits.lab.realismo import ROUT_GENERADOR
        return ROUT_GENERADOR if self.real.isChecked() else None

    def es_onda_del_motor(self) -> bool:
        """``True`` si la forma elegida sale como onda del motor (``onda``)."""
        from academic_core.domain.circuits.lab.generador_ondas import FORMAS_EXTRA
        return self.forma.currentData() in FORMAS_EXTRA

    def onda(self):
        """La onda del motor de las formas de la ola 32 (o ``None`` y el motivo)."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.lab.generador_ondas import onda_generador
        if not self.es_onda_del_motor():
            return None
        try:
            return onda_generador(
                self.forma.currentData(), amplitud=_d(self.amplitud.value()),
                convencion=self.convencion.currentData(), offset=_d(self.offset.value()),
                frecuencia=_d(self.frecuencia.value()), moduladora=_d(self.moduladora.value()),
                indice=_d(self.indice.value()), semilla=self.semilla.value(),
                csv=self.csv.toPlainText(), f_final=_d(self.f_final.value()),
                duracion=_d(self.duracion.value()))
        except EntradaInvalida as exc:
            self.etiqueta.setText(f"no se pudo formar la onda: {exc}")
            return None

    def estimulo(self, ref_fuente: str):
        """El ``StimulusSpec`` de lo pedido ✓ (o el motivo del rechazo ✓).

        Las formas de la ola 32 no tienen ``StimulusSpec``: ``None`` (ver
        :meth:`onda`)."""
        from academic_core.domain.circuits.lab.generador_ondas import amplitud_pico
        from academic_core.domain.circuits.lab.stimulus import (
            function_generator,
        )
        forma = self.forma.currentData()
        if self.es_onda_del_motor():
            return None
        try:
            if forma == "dc":
                return function_generator(
                    ref_fuente, "dc",
                    offset=_cantidad(self.amplitud.value(), "V"))
            if forma == "sine":
                pico = amplitud_pico("sine", _d(self.amplitud.value()),
                                     self.convencion.currentData())
                return function_generator(
                    ref_fuente, "sine",
                    amplitude=_cantidad(pico, "V"),
                    offset=_cantidad(self.offset.value(), "V"),
                    frequency=Decimal(str(self.frecuencia.value())),
                    phase_lag=Decimal(str(self.desfase.value())))
            return function_generator(
                ref_fuente, forma,
                amplitude=_cantidad(self.amplitud.value(), "V"),
                offset=_cantidad(self.offset.value(), "V"),
                frequency=Decimal(str(self.frecuencia.value())),
                duty=Decimal(str(self.ciclo.value())) if forma == "pulse" else None)
        except Exception as exc:  # noqa: BLE001 — lo que no se puede, se dice
            self.etiqueta.setText(f"no se pudo formar el estímulo: {exc}")
            return None


def _d(valor) -> Decimal:
    """El valor de un QDoubleSpinBox como Decimal (por su texto, sin float)."""
    return Decimal(str(valor))


def _cantidad(valor, unidad: str):
    """El valor con su unidad ✓."""
    from academic_core.domain.circuits.units import parse_quantity
    return parse_quantity(f"{valor} {unidad}")
