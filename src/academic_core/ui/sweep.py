# SPDX-License-Identifier: MIT
"""CI-7: la curva de un barrido (§17.5).

El parámetro barrido (el eje X ✓) contra el observable (el eje Y ✓), sobre el
núcleo de gráficas compartido (:mod:`academic_core.ui.plot` ✓).

Los datos (``SweepData`` ✓) los da el dominio ✓; la vista solo los pinta ✓.
Los puntos **fallidos** vienen como ``None`` ✓ y **no se dibujan** ✓ — el
dominio garantiza que nunca son 0 ✓ (un fallo no es un cero ✓).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Ejes, PlotWidget


class SweepPlot(QWidget):
    """La curva de un barrido: el eje barrido contra el observable ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Curva del barrido")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Barrido")

        self.etiqueta_estado = QLabel("")
        self.etiqueta_estado.setWordWrap(True)
        self.etiqueta_estado.setAccessibleName("Estado del barrido")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Barrido")
        self.pestanas.addTab(self.grafica, "Curva")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta_estado)
        # CI-7 ola 20 (§8.10): medidas reales contra la curva del barrido.
        from academic_core.ui.medidas_import import ImportadorMedidas
        self.medidas = ImportadorMedidas()
        self.medidas.cambiado.connect(self._repinta)
        raiz.addWidget(self.medidas)
        self._ultimo = None

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None or self.medidas.medida is not None:
            self.fijar(self._ultimo)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, barrido) -> None:
        """Pinta un ``SweepData`` ✓: los puntos válidos y el recuento de fallos ✓."""
        self._ultimo = barrido
        eje = tuple(getattr(barrido, "axis", ()))
        valores = tuple(getattr(barrido, "values", ()))
        puntos = []
        fallidos = 0
        for x, y in zip(eje, valores):
            if y is None:
                fallidos += 1
                continue
            puntos.append((Decimal(str(x)), Decimal(str(y))))
        ejes = Ejes(etiqueta_x=getattr(barrido, "axis_label", "") or "x",
                    etiqueta_izq=getattr(barrido, "unit_label", "") or "y")
        curvas = (Curva(nombre="barrido", puntos=tuple(puntos), eje="izq",
                        estilo="continua", color=COLORES[0]),) if puntos else ()
        medida = self.medidas.curva_y_compara(tuple(puntos),
                                              getattr(barrido, "unit_label", "") or None)
        if medida is not None:
            curvas += (medida,)
        self.grafica.fijar(ejes, curvas, ())
        total = len(valores)
        self.etiqueta_estado.setText(
            f"puntos: {len(puntos)} de {total}" +
            (f" · fallidos: {fallidos}" if fallidos else ""))
        self.pestanas.setTabText(1, "Datos")
