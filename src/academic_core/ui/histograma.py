# SPDX-License-Identifier: MIT
"""CI-7 ola 22 (§8.9.1): el histograma de un Monte Carlo.

Recuentos por clase (escalera), la normal ajustada superpuesta, los
percentiles 5/50/95 y los límites de especificación como cursores, y el
rendimiento en texto. Todo lo calcula el dominio
(``circuits.histograma_mc``); la vista pinta y pregunta los límites.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from PySide6.QtWidgets import (
    QFormLayout, QLabel, QLineEdit, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, PlotWidget


def _escalera(bordes, cuentas) -> tuple:
    """La silueta del histograma como una polilínea."""
    if not cuentas:
        return ()
    pts = [(bordes[0], Decimal(0))]
    for i, c in enumerate(cuentas):
        pts.append((bordes[i], Decimal(c)))
        pts.append((bordes[i + 1], Decimal(c)))
    pts.append((bordes[-1], Decimal(0)))
    return tuple(pts)


class HistogramaPlot(QWidget):
    """El histograma de un Monte Carlo con su normal y su rendimiento."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Histograma de Monte Carlo")
        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Histograma")
        self.lie = QLineEdit()
        self.lie.setAccessibleName("Límite inferior de especificación")
        self.lie.setPlaceholderText("sin límite")
        self.lse = QLineEdit()
        self.lse.setAccessibleName("Límite superior de especificación")
        self.lse.setPlaceholderText("sin límite")
        for campo in (self.lie, self.lse):
            campo.editingFinished.connect(self._repinta)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Estadística del Monte Carlo")
        self.pestanas = QTabWidget()
        self.pestanas.addTab(self.grafica, "Histograma")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)
        self.histograma = None
        self._ultimo = None
        forma = QFormLayout()
        forma.addRow("LIE:", self.lie)
        forma.addRow("LSE:", self.lse)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(forma)
        raiz.addWidget(self.etiqueta)

    def _al_cambiar_pestana(self, indice: int) -> None:
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(self._ultimo)

    @staticmethod
    def _limite(campo: QLineEdit):
        texto = campo.text().strip().replace(",", ".")
        if not texto:
            return None
        try:
            valor = Decimal(texto)
        except InvalidOperation:
            raise ValueError(f"«{campo.text()}» no es un número")
        if not valor.is_finite():
            raise ValueError(f"«{campo.text()}» no es finito")
        return valor

    def fijar(self, barrido) -> None:
        """Pinta el histograma de los valores de un ``SweepData`` de Monte Carlo."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.histograma_mc import (
            histograma, texto_histograma,
        )
        self._ultimo = barrido
        valores = tuple(getattr(barrido, "values", ()))
        try:
            lie, lse = self._limite(self.lie), self._limite(self.lse)
            h = histograma(valores, lie=lie, lse=lse)
        except (ValueError, EntradaInvalida) as exc:
            h = histograma(valores)
            self.histograma = h
            self._pinta(h, barrido)
            self.etiqueta.setText(f"límites no válidos: {exc}\n{texto_histograma(h)}")
            return
        self.histograma = h
        self._pinta(h, barrido)
        self.etiqueta.setText(texto_histograma(h))

    def _pinta(self, h, barrido) -> None:
        curvas = []
        if h.cuentas:
            curvas.append(Curva("recuentos", _escalera(h.bordes, h.cuentas), "izq",
                                "continua", COLORES[0]))
        if h.normal:
            curvas.append(Curva("normal ajustada", h.normal, "izq", "discontinua",
                                COLORES[1]))
        cursores = [Cursor(h.percentiles[p], f"P{p}") for p in (5, 50, 95)
                    if p in h.percentiles]
        if h.lie is not None:
            cursores.append(Cursor(h.lie, "LIE"))
        if h.lse is not None:
            cursores.append(Cursor(h.lse, "LSE"))
        unidad = getattr(barrido, "unit_label", "") or ""
        ejes = Ejes(etiqueta_x=f"valor ({unidad})" if unidad else "valor",
                    etiqueta_izq="recuento")
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores))
