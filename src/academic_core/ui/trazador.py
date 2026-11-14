# SPDX-License-Identifier: MIT
"""CI-7: la vista del trazador de curvas (§8.10).

Pinta la familia que da el servicio (`CircuitsService.trazador`): una curva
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
        # CI-7 ola 40 (§8.9.3): una línea de especificación para toda la familia.
        from academic_core.ui.especificacion import PanelEspecificacion
        self.especificacion = PanelEspecificacion()
        self.especificacion.cambiado.connect(self._repinta)
        raiz.addWidget(self.especificacion)
        self._ultimo = None

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(self._ultimo)

    def _al_cambiar_pestana(self, indice: int) -> None:
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, vista) -> None:
        """Pinta la familia o dice por qué no la hay."""
        self._ultimo = vista
        if vista.estado == "INVALID_INPUT":
            self.grafica.fijar(Ejes(), ())
            self.etiqueta.setText(f"No se ha trazado: {vista.motivo}")
            return
        curvas, marcadores = [], []
        familia = []
        for indice, (parametro, puntos, corte) in enumerate(vista.curvas):
            if puntos:
                pts = tuple((Decimal(str(x)), Decimal(str(y))) for x, y in puntos)
                familia.append((parametro, pts))
                curvas.append(Curva(
                    nombre=parametro, puntos=pts,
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
        # la especificación se comprueba sobre las curvas, no sobre la hipérbola
        self.especificacion.fijar_unidad(self._unidad(vista.eje_y))
        lineas, marcas_spec = self.especificacion.evalua_familia(familia)
        curvas.extend(lineas)
        marcadores.extend(marcas_spec)
        self.grafica.fijar(Ejes(etiqueta_x=vista.eje_x, etiqueta_izq=vista.eje_y),
                           tuple(curvas), (), tuple(marcadores))
        self.etiqueta.setText(self._texto(vista))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _unidad(rotulo: str) -> str:
        """La unidad entre paréntesis del rótulo del eje («Id (A)» → «A»)."""
        rotulo = rotulo or ""
        if rotulo.endswith(")") and "(" in rotulo:
            return rotulo[rotulo.rindex("(") + 1:-1]
        return ""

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
