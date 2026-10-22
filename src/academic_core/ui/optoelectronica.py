# SPDX-License-Identifier: MIT
"""CI-9: la optoelectronica del §9.7 (materiales y LED).

Dos paneles pequenos y una tabla cada uno ✓: los **saltos de banda** de una
heterounion ✓ (con la comprobacion de rango del spec ✓) y el **LED** ✓ (el
color ✓, las eficiencias ✓, la potencia optica ✓ y la resistencia
limitadora ✓).

Los datos los da el dominio (`circuits/optoelectronica.py` ✓); la vista solo
los muestra ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class _PanelTabla(QWidget):
    """Un panel con una tabla y una etiqueta de veredicto ✓."""

    COLUMNAS: tuple = ()

    def __init__(self, nombre: str, columnas: tuple, parent=None):
        super().__init__(parent)
        self.setAccessibleName(nombre)
        self.tabla = self._tabla(columnas, nombre)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName(f"{nombre}: veredicto")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.etiqueta)

    @staticmethod
    def _tabla(columnas, nombre) -> QTableWidget:
        tabla = QTableWidget(0, len(columnas))
        tabla.setHorizontalHeaderLabels(list(columnas))
        tabla.setAccessibleName(nombre)
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.verticalHeader().hide()
        tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        return tabla

    def _llena(self, filas) -> None:
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, texto in enumerate(fila):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

    def _vacia(self, vista) -> None:
        self.tabla.setRowCount(0)
        self.etiqueta.setText(getattr(vista, "motivo", "") or
                              "no se pudo calcular")


class HeterounionPanel(_PanelTabla):
    """Los saltos de banda y el potencial interno de una heterounion ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("Heterounión", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("ΔEc", vista.d_ec, "|χ1 − χ2|"),
            ("ΔEv", vista.d_ev, "|(χ1 + Eg1) − (χ2 + Eg2)|"),
            ("ΔEg", vista.d_eg, "|Eg1 − Eg2|"),
            ("Comprobación ΔEc + ΔEv − ΔEg", vista.comprobacion,
             "debe dar cero (rango del §9.7)"),
            ("Potencial interno Vbi", vista.vbi,
             "Eg1 − (χ1 − χ2) − δ1 − δ2"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "ΔEc + ΔEv = ΔEg, con los saltos en magnitud")


class LedPanel(_PanelTabla):
    """El LED: el color, las eficiencias, la potencia y la resistencia ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("LED", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("Longitud de onda", vista.lam_um, "λ = 1,24/Eg  [µm]"),
            ("Eficiencia cuántica interna", vista.eta_int,
             "η_int = τ_nr/(τ_r + τ_nr)"),
            ("Eficiencia cuántica externa", vista.eta_ext,
             "η_ext = η_int·extracción"),
            ("Potencia óptica", vista.potencia, "P = η_ext·(I_F/q)·Eg  [W]"),
            ("Resistencia limitadora", vista.r_limitadora,
             "R = (Vs − V_F)/I_F  [Ω]"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "λ[µm] = 1,24/Eg[eV]; η_int = τ_nr/(τ_r + τ_nr)")
