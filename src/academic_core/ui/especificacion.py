# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): el panel de **línea de especificación**.

Una línea horizontal ``y = nivel`` (con tramo ``[x_lo, x_hi]`` opcional) sobre
la gráfica, y la comprobación de que la traza la **cumple** (``y ≥ nivel`` o
``y ≤ nivel``). La comprobación es del dominio
(:func:`circuits.anotaciones.comprueba`); este panel solo pide y enseña.

Es una vista reutilizable: el Bode (dB contra Hz, eje log) y el osciloscopio
(V contra s) la usan con sus unidades; desde la ola 40 también el espectro, el
barrido, la I-V y el trazador (este con :meth:`evalua_familia`: la misma regla
sobre cada curva de la familia, con «SIN VERIFICAR» si el tramo no corta alguna).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Marcador


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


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

    def fijar_unidad(self, unidad_y: str) -> None:
        """Cambia la unidad de ``y`` (el espectro la cambia con la escala; el
        barrido la sabe al recibir los datos)."""
        self._unidad_y = unidad_y or ""
        self.nivel.setAccessibleName(f"Nivel de la especificación ({self._unidad_y})")
        self.nivel.setPlaceholderText(
            f"nivel ({self._unidad_y}); vacío: sin especificación")

    def _lee(self):
        """``(tipo, nivel_texto, lo, hi)`` o ``None`` si no hay nivel."""
        texto = self.nivel.text().strip().replace(",", ".")
        if not texto:
            return None
        lo = self.x_lo.text().strip().replace(",", ".") or None
        hi = self.x_hi.text().strip().replace(",", ".") or None
        return self.tipo.currentData(), texto, lo, hi

    def evalua_familia(self, familia) -> tuple:
        """``(curvas, marcadores)`` para una familia ``[(nombre, puntos), ...]``:
        la línea y el peor punto de toda la familia. El resultado
        (``ResultadoFamilia``) queda en ``self.ultimo``."""
        from academic_core.domain.circuits.circuits.anotaciones_vistas import (
            comprueba_familia,
        )
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.ultimo = None
        leido = self._lee()
        if leido is None:
            self.resultado.setText("")
            return (), ()
        tipo, texto, lo, hi = leido
        familia = tuple((n, tuple(p)) for n, p in familia)
        xs = [x for _n, p in familia for x, _y in p]
        if not xs:
            self.resultado.setText("especificación: no hay curvas que comprobar")
            return (), ()
        try:
            res = comprueba_familia(familia, tipo, texto, lo, hi, log_x=self._log_x)
            nivel = Decimal(texto)
            a = min(xs) if lo is None else Decimal(lo)
            b = max(xs) if hi is None else Decimal(hi)
        except (EntradaInvalida, ArithmeticError) as exc:
            self.resultado.setText(f"especificación no válida: {exc}")
            return (), ()
        self.ultimo = res
        signo = "≥" if tipo == "min" else "≤"
        u = f" {self._unidad_y}" if self._unidad_y else ""
        linea = Curva(nombre=f"especificación {signo} {nivel.normalize():f}{u}",
                      puntos=((min(a, b), nivel), (max(a, b), nivel)), eje="izq",
                      estilo="discontinua", color=COLORES[5])
        if res.peor is None:
            self.resultado.setText(f"especificación: {res.veredicto} · "
                                   + "; ".join(res.avisos))
            return (linea,), ()
        p = res.peor
        n_incumplen = sum(r.violaciones for _n, r in res.por_curva)
        n_comprobadas = len(res.por_curva) - len(res.sin_comprobar)
        partes = [f"especificación y {signo} {nivel.normalize():f}{u}: {res.veredicto}",
                  f"peor punto en «{res.peor_curva}»: x = {float(p.peor_x):.6g}, "
                  f"y = {float(p.peor_y):.6g}{u}",
                  f"margen {float(p.margen):+.4g}{u}",
                  f"{_plural(n_incumplen, 'muestra que incumple', 'muestras que incumplen')} "
                  f"en {_plural(n_comprobadas, 'curva', 'curvas')} de "
                  f"{_plural(len(res.por_curva), 'curva', 'curvas')}"]
        partes.extend(res.avisos)
        self.resultado.setText(" · ".join(partes))
        return (linea,), (Marcador(p.peor_x, p.peor_y, "peor punto"),)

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
            f"{float(res.margen):+.4g}{u} · "
            f"{_plural(res.violaciones, 'muestra que incumple', 'muestras que incumplen')}")
        marca = Marcador(res.peor_x, res.peor_y, "peor punto")
        return (linea,), (marca,)
