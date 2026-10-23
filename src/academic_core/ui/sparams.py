# SPDX-License-Identifier: MIT
"""CI-7: la vista de los parámetros S (§17.5: rectangular y polar).

- **Módulo**: `|Sij|` en dB frente a la frecuencia (escala log).
- **Fase**: `∠Sij` en grados frente a la frecuencia.
- **Polar**: `S11` y `S22` (reflexión) y `S21` en el plano complejo, con el
  círculo unidad como referencia de pasividad.

Los datos los da el servicio (`EngineeringService.parametros_s`); la vista
solo convierte los fasores a coordenadas de dibujo.
"""

from __future__ import annotations

import math
from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, ESTILOS, Curva, Ejes, PlotWidget

NOMBRES = ("S11", "S12", "S21", "S22")


def _modulo(c) -> float:
    return math.hypot(float(c.re), float(c.im))


def _db(c) -> Decimal | None:
    m = _modulo(c)
    return None if m <= 0 else Decimal(str(round(20 * math.log10(m), 12)))


def _fase(c) -> Decimal:
    return Decimal(str(round(math.degrees(math.atan2(float(c.im), float(c.re))), 10)))


class SParamsPanel(QWidget):
    """Los cuatro parámetros S en módulo, fase y polar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Parámetros S")
        self.modulo = PlotWidget()
        self.modulo.setAccessibleName("Módulo de S en dB")
        self.fase = PlotWidget()
        self.fase.setAccessibleName("Fase de S")
        self.polar = PlotWidget()
        self.polar.setAccessibleName("S en el plano complejo")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Verificación de los parámetros S")
        self.pestanas = QTabWidget()
        self.pestanas.addTab(self.modulo, "Módulo (dB)")
        self.pestanas.addTab(self.fase, "Fase")
        self.pestanas.addTab(self.polar, "Polar")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if vista.estado == "INVALID_INPUT" or not vista.puntos:
            for g in (self.modulo, self.fase, self.polar):
                g.fijar(Ejes(), ())
            self.etiqueta.setText(f"Sin parámetros S: {vista.motivo or '; '.join(vista.avisos)}")
            return
        curvas_db, curvas_fase, curvas_polar = [], [], []
        for k, nombre in enumerate(NOMBRES):
            estilo, color = ESTILOS[k % 3], COLORES[k]
            db = tuple((Decimal(str(p[0])), _db(p[1 + k])) for p in vista.puntos
                       if _db(p[1 + k]) is not None)
            if db:
                curvas_db.append(Curva(nombre, db, "izq", estilo, color))
            curvas_fase.append(Curva(nombre, tuple((Decimal(str(p[0])), _fase(p[1 + k]))
                                                   for p in vista.puntos), "izq", estilo, color))
            if nombre != "S12":   # S12 = S21 en una red recíproca: no se duplica
                curvas_polar.append(Curva(nombre, tuple((Decimal(str(p[1 + k].re)),
                                                         Decimal(str(p[1 + k].im)))
                                                        for p in vista.puntos),
                                          "izq", estilo, color))
        unidad = tuple((Decimal(str(round(math.cos(t * math.pi / 32), 12))),
                        Decimal(str(round(math.sin(t * math.pi / 32), 12)))) for t in range(65))
        curvas_polar.append(Curva("|S| = 1", unidad, "izq", "punteada", "secondary"))
        self.modulo.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="|S| (dB)", x_log=True),
                          tuple(curvas_db))
        self.fase.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="∠S (°)", x_log=True),
                        tuple(curvas_fase))
        self.polar.fijar(Ejes(etiqueta_x="Re S", etiqueta_izq="Im S"), tuple(curvas_polar))
        self.etiqueta.setText(self._texto(vista))

    @staticmethod
    def _texto(vista) -> str:
        lineas = [f"Z0 = {vista.z0} Ω · {len(vista.puntos)} frecuencias"]
        desv = [p[6] for p in vista.puntos if p[6] is not None]
        caminos = sorted({p[5] for p in vista.puntos if p[5]})
        if desv:
            lineas.append(f"segundo camino ({' y '.join(caminos)}): desviación máxima "
                          f"{max(desv):.3g} en {len(desv)} de {len(vista.puntos)} puntos")
        lineas.append("recíproca (S12 = S21)" if vista.reciproca else "no recíproca (S12 ≠ S21)")
        if vista.estado != "SOLVED":
            lineas.append("ATENCIÓN: hay puntos sin verificar")
        lineas.extend(vista.avisos)
        lineas.extend(f"{f} Hz: {motivo}" for f, motivo in vista.fallidos)
        if vista.convencion:
            lineas.append(f"Convención: {vista.convencion}")
        return "\n".join(lineas)
