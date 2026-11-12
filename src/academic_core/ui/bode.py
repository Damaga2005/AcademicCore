# SPDX-License-Identifier: MIT
"""CI-7: el diagrama de Bode del laboratorio (§17.5).

Magnitud (dB) y fase (rad) con **dos ejes verticales** ✓, el eje de frecuencia
**logarítmico** ✓ y la **banda de paso** marcada ✓ — los datos (``BodeData`` ✓)
los da el dominio certificado (``lab.instruments.evaluate_fr_viewer`` ✓).

El widget es una **vista** ✓: no calcula ni un milímetro ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QLabel, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, PlotWidget


class BodePlot(QWidget):
    """El diagrama de Bode: la magnitud a la izquierda y la fase a la derecha ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Diagrama de Bode")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Bode")

        self.etiqueta_banda = QLabel("")
        self.etiqueta_banda.setWordWrap(True)
        self.etiqueta_banda.setAccessibleName("Banda de paso")

        # CI-7 (reapertura, §8.9.1): MF/MG, GBW y referencia de −20 dB/déc.
        self.es_lazo = QCheckBox("es ganancia de lazo T(jω) (MF/MG)")
        self.es_lazo.setAccessibleName("Es ganancia de lazo")
        self.es_lazo.setToolTip("MF y MG solo tienen sentido si la curva es la "
                                "ganancia de lazo; márcalo si lo es")
        self.es_lazo.toggled.connect(self._repinta)
        self.etiqueta_marcas = QLabel("")
        self.etiqueta_marcas.setWordWrap(True)
        self.etiqueta_marcas.setAccessibleName("Marcas del Bode")
        self.marcas = None
        self._ultimo = None

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Bode")
        self.pestanas.addTab(self.grafica, "Bode")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        forma = QFormLayout()
        forma.setContentsMargins(0, 0, 0, 0)
        forma.addRow(self.etiqueta_banda)
        forma.addRow(self.es_lazo)
        forma.addRow(self.etiqueta_marcas)
        raiz.addLayout(forma)

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(*self._ultimo)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, bode, asintotas=None) -> None:
        """Pinta un ``BodeData`` ✓: magnitud, fase y banda de paso ✓.

        ``asintotas`` son los puntos de la asintota de la magnitud ✓ (el §17.5
        las pide superpuestas ✓): van con su propio estilo ✓.
        """
        magnitud = []
        fase = []
        for punto in getattr(bode, "points", ()):
            frecuencia = punto.frequency_hz
            if getattr(punto, "db", None) is not None:
                magnitud.append((frecuencia, punto.db))
            if getattr(punto, "unwrapped_rad", None) is not None:
                fase.append((frecuencia, punto.unwrapped_rad))
        ejes = Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB", etiqueta_der="rad",
                    x_log=True)
        curvas = []
        if magnitud:
            curvas.append(Curva(nombre="magnitud", puntos=tuple(magnitud),
                                 eje="izq", estilo="continua",
                                 color=COLORES[0]))
        if fase:
            curvas.append(Curva(nombre="fase", puntos=tuple(fase),
                                 eje="der", estilo="discontinua",
                                 color=COLORES[1]))
        if asintotas:
            puntos_asintota = tuple(
                (Decimal(str(w)), Decimal(str(v))) for w, v in asintotas)
            if puntos_asintota:
                curvas.append(Curva(nombre="asíntota", puntos=puntos_asintota,
                                    eje="izq", estilo="punteada",
                                    color=COLORES[3]))
        from academic_core.domain.circuits.circuits.bode_marcas import (
            marcas_bode,
            texto_marcas,
        )
        self._ultimo = (bode, asintotas)
        self.marcas = marcas_bode(bode, es_lazo=self.es_lazo.isChecked())
        if self.marcas.referencia:
            curvas.append(Curva(nombre="−20 dB/déc (GBW/f)",
                                puntos=self.marcas.referencia, eje="izq",
                                estilo="punteada", color=COLORES[2]))
        cursores = []
        for atributo, etiqueta in (("bandwidth_lo_hz", "paso"),
                                   ("bandwidth_hi_hz", "paso")):
            valor = getattr(bode, atributo, None)
            if valor is not None:
                cursores.append(Cursor(Decimal(str(valor)), etiqueta))
        for valor, etiqueta in ((self.marcas.f_3db, "−3 dB"),
                                (self.marcas.f_unidad, "0 dB"),
                                (self.marcas.f_180, "−180°")):
            if valor is not None:
                cursores.append(Cursor(valor, etiqueta))
        self.etiqueta_marcas.setText(texto_marcas(self.marcas))
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores))
        self.etiqueta_banda.setText(self._texto_banda(bode))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _texto_banda(bode) -> str:
        """La banda de paso en texto (§17.7 ✓: el resumen verbal ✓)."""
        lo = getattr(bode, "bandwidth_lo_hz", None)
        hi = getattr(bode, "bandwidth_hi_hz", None)
        umbral = getattr(bode, "bandwidth_threshold_db", None)
        if lo is None or hi is None:
            return "banda de paso: no determinada"
        partes = [f"banda de paso: de {lo} a {hi} Hz"]
        if umbral is not None:
            partes.append(f"(umbral {umbral} dB)")
        return " · ".join(partes)
