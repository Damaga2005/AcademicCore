# SPDX-License-Identifier: MIT
"""CI-7 ola 20 (§8.10): importar medidas reales en cualquier vista.

El botón «Importar medidas (CSV)…» y la etiqueta con la comparación, para las
vistas que no son el Bode (que tiene el suyo desde la ola 18): el
osciloscopio (``t``, ``v``) y la curva de un barrido. La lectura, la
comparación y el diagnóstico son del dominio (``circuits.medidas_reales``);
aquí solo se elige la unidad y se pinta.

Unidades: si la vista declara la **base** que espera en un eje (``s``, ``V``),
la columna del CSV puede venir en un múltiplo (``ms``, ``mV``) y se convierte;
una base distinta se rehúsa. Si la vista no declara base (el barrido), la
unidad del CSV debe coincidir **literalmente** con la de la simulación o
faltar en uno de los dos.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva


def _factor(unidad: str, base: str):
    """Factor a ``base`` de ``unidad`` (``None`` si no es de esa base)."""
    if unidad in ("", base):
        return Decimal(1)
    from academic_core.domain.circuits.units import parse_quantity
    try:
        u = parse_quantity(f"1 {unidad}").unit
    except Exception:   # noqa: BLE001 — una unidad que no se entiende se rehúsa
        return None
    return u.factor if u.base == base else None


class ImportadorMedidas(QWidget):
    """Botón de importación y etiqueta de comparación de una vista."""

    cambiado = Signal()

    def __init__(self, *, base_x: str | None = None, base_y: str | None = None,
                 escala_log: bool = False, parent=None):
        super().__init__(parent)
        self.base_x, self.base_y, self.escala_log = base_x, base_y, escala_log
        self.boton = QPushButton("Importar medidas (CSV)…")
        self.boton.setAccessibleName("Importar medidas reales")
        self.boton.clicked.connect(self._elige_csv)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Comparación con las medidas")
        self.medida = None
        self.comparacion = None
        self.diagnostico = ()
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.boton)
        raiz.addWidget(self.etiqueta)

    def _elige_csv(self) -> None:
        from pathlib import Path
        ruta, _ = QFileDialog.getOpenFileName(self, "Medidas reales", "",
                                              "CSV (*.csv *.txt)")
        if ruta:
            self.importar_texto(Path(ruta).read_text(encoding="utf-8"))

    def importar_texto(self, texto: str, curva: str | None = None) -> bool:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.medidas_reales import (
            MedidaReal, importa_medidas,
        )
        try:
            m = importa_medidas(texto, curva)
            fx = Decimal(1) if self.base_x is None else _factor(m.x_unidad, self.base_x)
            fy = Decimal(1) if self.base_y is None else _factor(m.y_unidad, self.base_y)
            if fx is None:
                raise EntradaInvalida(f"el eje x viene en {m.x_unidad!r}; "
                                      f"se espera {self.base_x} o un múltiplo")
            if fy is None:
                raise EntradaInvalida(f"el eje y viene en {m.y_unidad!r}; "
                                      f"se espera {self.base_y} o un múltiplo")
        except EntradaInvalida as exc:
            self.medida, self.comparacion, self.diagnostico = None, None, ()
            self.etiqueta.setText(f"medidas no importadas: {exc}")
            self.cambiado.emit()
            return False
        ux = self.base_x if self.base_x is not None else m.x_unidad
        uy = self.base_y if self.base_y is not None else m.y_unidad
        # el factor es una potencia de diez: con precisión de sobra el
        # producto es exacto (con las 28 cifras por defecto redondeaba)
        with localcontext() as ctx:
            ctx.prec = 80
            puntos = tuple((x * fx, y * fy) for x, y in m.puntos)
        self.medida = MedidaReal(m.x_nombre, ux, m.y_nombre, uy, puntos, m.avisos)
        self.cambiado.emit()
        return True

    def curva_y_compara(self, simulada, unidad_simulada: str | None = None):
        """La curva de la medida (o ``None``) y la etiqueta con la comparación."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.medidas_reales import (
            compara_medidas, diagnostico, texto_diagnostico,
        )
        if self.medida is None:
            return None
        curva = Curva(nombre="medida", puntos=self.medida.puntos, eje="izq",
                      estilo="puntos", color=COLORES[4])
        simulada = tuple(simulada or ())
        if not simulada:
            self.comparacion, self.diagnostico = None, ()
            self.etiqueta.setText("medidas importadas: no hay simulación con la "
                                  "que compararlas")
            return curva
        try:
            self.comparacion = compara_medidas(
                self.medida, simulada, escala_log=self.escala_log,
                unidad_simulada=unidad_simulada or None)
        except EntradaInvalida as exc:
            self.comparacion, self.diagnostico = None, ()
            self.etiqueta.setText(f"no se comparan: {exc}")
            return curva
        self.diagnostico = diagnostico(self.comparacion)
        texto = texto_diagnostico(self.comparacion, self.diagnostico)
        if self.medida.avisos:
            texto += "\n" + "; ".join(self.medida.avisos)
        self.etiqueta.setText(texto)
        return curva
