# SPDX-License-Identifier: MIT
"""CI-7: la vista del trazador de curvas (§8.10).

Pinta la familia que da el servicio (`EngineeringService.trazador`): una curva
por escalón, la hipérbola del límite de potencia en discontinua y el punto en
que se cortó cada curva como marcador nombrado. Debajo, la verificación y los
avisos. No recalcula nada.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, ESTILOS, Curva, Ejes, Marcador, PlotWidget


class TrazadorPanel(QWidget):
    """La familia de curvas del dispositivo con su límite de potencia."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Trazador de curvas")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Curvas del dispositivo")

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Verificación del trazador")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Trazador")
        self.pestanas.addTab(self.grafica, "Curvas")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta)

    def _al_cambiar_pestana(self, indice: int) -> None:
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, vista) -> None:
        """Pinta la familia o dice por qué no la hay."""
        if vista.estado == "INVALID_INPUT":
            self.grafica.fijar(Ejes(), ())
            self.etiqueta.setText(f"No se ha trazado: {vista.motivo}")
            return
        curvas, marcadores = [], []
        for indice, (parametro, puntos, corte) in enumerate(vista.curvas):
            if puntos:
                curvas.append(Curva(
                    nombre=parametro,
                    puntos=tuple((Decimal(str(x)), Decimal(str(y))) for x, y in puntos),
                    eje="izq", estilo=ESTILOS[indice % 3],
                    color=COLORES[indice % len(COLORES)]))
            if corte:
                marcadores.append(Marcador(Decimal(str(corte[0])), Decimal(str(corte[1])),
                                           f"P_max ({parametro})"))
        if vista.hiperbola:
            curvas.append(Curva(
                nombre=f"P_max = {vista.p_max} W",
                puntos=tuple((Decimal(str(x)), Decimal(str(y))) for x, y in vista.hiperbola),
                eje="izq", estilo="punteada", color="secondary"))
        self.grafica.fijar(Ejes(etiqueta_x=vista.eje_x, etiqueta_izq=vista.eje_y),
                           tuple(curvas), (), tuple(marcadores))
        self.etiqueta.setText(self._texto(vista))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _texto(vista) -> str:
        lineas = []
        if vista.estado != "SOLVED":
            lineas.append("ATENCIÓN: alguna comprobación del segundo camino no se cumple")
        for nombre, valor, ok in vista.verificacion:
            lineas.append(f"{'cumple' if ok else 'NO cumple'} · {nombre}: {valor}")
        lineas.extend(vista.avisos)
        if vista.convencion:
            lineas.append(f"Convención: {vista.convencion}")
        return "\n".join(lineas)
