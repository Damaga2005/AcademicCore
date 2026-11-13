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

from academic_core.ui.especificacion import PanelEspecificacion
from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget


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
        # CI-7 ola 40 (§8.9.3): máximo y mínimo anotados y línea de especificación.
        self.etiqueta_extremos = QLabel("")
        self.etiqueta_extremos.setWordWrap(True)
        self.etiqueta_extremos.setAccessibleName("Máximo y mínimo del barrido")
        raiz.addWidget(self.etiqueta_extremos)
        self.especificacion = PanelEspecificacion()
        self.especificacion.cambiado.connect(self._repinta)
        raiz.addWidget(self.especificacion)
        self.extremos = None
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
        marcadores = self._anota_extremos(tuple(puntos), ejes.etiqueta_izq)
        self.especificacion.fijar_unidad(getattr(barrido, "unit_label", "") or "")
        lineas, marcas_spec = self.especificacion.evalua(tuple(puntos))
        curvas += tuple(lineas)
        marcadores += list(marcas_spec)
        self.grafica.fijar(ejes, curvas, (), tuple(marcadores))
        total = len(valores)
        self.etiqueta_estado.setText(
            f"puntos: {len(puntos)} de {total}" +
            (f" · fallidos: {fallidos}" if fallidos else ""))
        self.pestanas.setTabText(1, "Datos")

    def _anota_extremos(self, puntos, unidad: str) -> list:
        """Máximo y mínimo de los puntos válidos (dominio ``anotaciones_vistas``)."""
        from academic_core.domain.circuits.circuits.anotaciones_vistas import extremos
        self.extremos = extremos(puntos) if puntos else None
        if self.extremos is None:
            self.etiqueta_extremos.setText("")
            return []
        e = self.extremos
        self.etiqueta_extremos.setText(
            f"máximo {float(e.y_max):.6g} {unidad} en x = {float(e.x_max):.6g} · "
            f"mínimo {float(e.y_min):.6g} {unidad} en x = {float(e.x_min):.6g} "
            "(de las muestras válidas)")
        return [Marcador(e.x_max, e.y_max, "máx"), Marcador(e.x_min, e.y_min, "mín")]
