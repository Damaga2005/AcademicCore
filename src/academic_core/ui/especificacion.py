# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): el panel de **línea de especificación**.

Una línea horizontal ``y = nivel`` (con tramo ``[x_lo, x_hi]`` opcional) sobre
la gráfica, y la comprobación de que la traza la **cumple** (``y ≥ nivel`` o
``y ≤ nivel``). La comprobación es del dominio
(:func:`circuits.anotaciones.comprueba`); este panel solo pide y enseña.

Es una vista reutilizable: el Bode (dB contra Hz, eje log) y el osciloscopio
(V contra s) la usan con sus unidades.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Marcador


class PanelEspecificacion(QWidget):
    """Tipo (≥ / ≤), nivel y tramo de una línea de especificación."""

    cambiado = Signal()

    def __init__(self, unidad_y: str = "", unidad_x: str = "", log_x: bool = False,
                 parent=None):
        super().__init__(parent)
        self._log_x = log_x
        self._unidad_y = unidad_y
        self.setAccessibleName("Línea de especificación")
        self.tipo = QComboBox()
        self.tipo.setAccessibleName("Tipo de especificación")
        self.tipo.addItem("y ≥ nivel (mínimo)", "min")
        self.tipo.addItem("y ≤ nivel (máximo)", "max")
        self.nivel = QLineEdit()
        self.nivel.setAccessibleName(f"Nivel de la especificación ({unidad_y})")
        self.nivel.setPlaceholderText(f"nivel ({unidad_y}); vacío: sin especificación")
        self.x_lo = QLineEdit()
        self.x_lo.setAccessibleName(f"Inicio del tramo de la especificación ({unidad_x})")
        self.x_lo.setPlaceholderText("desde")
        self.x_hi = QLineEdit()
        self.x_hi.setAccessibleName(f"Fin del tramo de la especificación ({unidad_x})")
        self.x_hi.setPlaceholderText("hasta")
        self.resultado = QLabel("")
        self.resultado.setWordWrap(True)
        self.resultado.setAccessibleName("Resultado de la especificación")
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        for w in (QLabel("Especificación:"), self.tipo, self.nivel, self.x_lo, self.x_hi):
            fila.addWidget(w)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addLayout(fila)
        raiz.addWidget(self.resultado)
        self.tipo.currentIndexChanged.connect(lambda _i: self.cambiado.emit())
        for campo in (self.nivel, self.x_lo, self.x_hi):
            campo.editingFinished.connect(self.cambiado.emit)
        self.ultimo = None            # el ``ResultadoSpec`` de la última evaluación

    def evalua(self, puntos) -> tuple:
        """``(curvas, marcadores)`` de la línea y del peor punto; el resultado
        queda en ``self.resultado`` y en ``self.ultimo``."""
        from academic_core.domain.circuits.circuits.anotaciones import comprueba
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.ultimo = None
        texto = self.nivel.text().strip().replace(",", ".")
        if not texto:
            self.resultado.setText("")
            return (), ()
        puntos = tuple(puntos)
        if not puntos:
            self.resultado.setText("especificación: no hay traza que comprobar")
            return (), ()
        lo = self.x_lo.text().strip().replace(",", ".") or None
        hi = self.x_hi.text().strip().replace(",", ".") or None
        try:
            res = comprueba(puntos, self.tipo.currentData(), texto, lo, hi,
                            log_x=self._log_x)
            nivel = Decimal(texto)
            a = puntos[0][0] if lo is None else Decimal(lo)
            b = puntos[-1][0] if hi is None else Decimal(hi)
        except (EntradaInvalida, ArithmeticError) as exc:
            self.resultado.setText(f"especificación no válida: {exc}")
            return (), ()
        self.ultimo = res
        signo = "≥" if self.tipo.currentData() == "min" else "≤"
        u = f" {self._unidad_y}" if self._unidad_y else ""
        linea = Curva(nombre=f"especificación {signo} {nivel.normalize():f}{u}",
                      puntos=((min(a, b), nivel), (max(a, b), nivel)), eje="izq",
                      estilo="discontinua", color=COLORES[5])
        if res.peor_x is None:
            self.resultado.setText("especificación: " + "; ".join(res.avisos))
            return (linea,), ()
        veredicto = "CUMPLE" if res.cumple else "NO CUMPLE"
        self.resultado.setText(
            f"especificación y {signo} {nivel.normalize():f}{u}: {veredicto} · peor punto "
            f"x = {float(res.peor_x):.6g}, y = {float(res.peor_y):.6g}{u} · margen "
            f"{float(res.margen):+.4g}{u} · {res.violaciones} muestra(s) que incumplen")
        marca = Marcador(res.peor_x, res.peor_y, "peor punto")
        return (linea,), (marca,)
