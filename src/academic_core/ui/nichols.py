# SPDX-License-Identifier: MIT
"""CI-7 ola 21 (§8.9.1): el diagrama de Nichols del laboratorio.

Fase (°) en el eje x, ganancia (dB) en el y, la curva de la traza y la
rejilla M/N de lazo cerrado. Los datos y la rejilla los da el dominio
(``circuits.nichols_traza``); la vista solo pinta y, como el Bode con MF/MG,
pregunta si la curva es la ganancia de lazo: si no, no pinta la rejilla ni
da ``M_r``, y lo dice.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QCheckBox, QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget


class NicholsPlot(QWidget):
    """Nichols: la curva, el punto crítico (−180°, 0 dB) y la rejilla M/N."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Diagrama de Nichols")
        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Nichols")
        self.es_lazo = QCheckBox("es ganancia de lazo L(jω) (rejilla M/N y M_r)")
        self.es_lazo.setAccessibleName("Es ganancia de lazo (Nichols)")
        self.es_lazo.toggled.connect(self._repinta)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Lectura del Nichols")
        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Nichols")
        self.pestanas.addTab(self.grafica, "Nichols")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)
        self.nichols = None
        self._ultimo = None
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.es_lazo)
        raiz.addWidget(self.etiqueta)

    def _al_cambiar_pestana(self, indice: int) -> None:
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(self._ultimo)

    def fijar(self, bode) -> None:
        """Pinta el Nichols de un ``BodeData``."""
        from academic_core.domain.circuits.circuits.nichols_traza import (
            nichols_desde_bode,
        )
        self._ultimo = bode
        lazo = self.es_lazo.isChecked()
        n = nichols_desde_bode(bode) if lazo else nichols_desde_bode(bode, m_db=(), n_grados=())
        self.nichols = n
        curvas = []
        if n.curva:
            curvas.append(Curva("L(jω)", n.curva, "izq", "continua", COLORES[0]))
        for m, pts in n.contornos_m:
            if pts:
                curvas.append(Curva(f"M = {m} dB", pts, "izq", "punteada", COLORES[2]))
        for g, pts in n.contornos_n:
            if pts:
                curvas.append(Curva(f"N = {g}°", pts, "izq", "discontinua", COLORES[3]))
        y_min = y_max = None
        if n.curva:
            dbs = [p[1] for p in n.curva]
            y_min, y_max = min(dbs) - 10, max(dbs) + 10
        ejes = Ejes(etiqueta_x="fase (°)", etiqueta_izq="dB",
                    x_min=Decimal(-360), x_max=Decimal(0), y_min=y_min, y_max=y_max)
        self.grafica.fijar(ejes, tuple(curvas), (),
                           (Marcador(Decimal(-180), Decimal(0), "−1"),))
        self.etiqueta.setText(self._texto(n, lazo))

    @staticmethod
    def _texto(n, lazo: bool) -> str:
        if not n.curva:
            return "; ".join(n.avisos)
        partes = [f"{len(n.curva)} muestras de {float(n.frecuencias[0]):.4g} a "
                  f"{float(n.frecuencias[-1]):.4g} Hz"]
        if lazo:
            if n.m_r_db is not None:
                partes.append(f"M_r ≈ {float(n.m_r_db):.4g} dB en "
                              f"{float(n.f_m_r):.4g} Hz")
            return " · ".join(partes) + "\n" + "; ".join(n.avisos)
        return " · ".join(partes) + ("\nmarca «es ganancia de lazo» para la rejilla "
                                     "M/N y M_r (solo valen para L(jω))")
