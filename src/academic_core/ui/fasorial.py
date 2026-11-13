# SPDX-License-Identifier: MIT
"""CI-7 ola 23 (§8.9.1): la vista del diagrama fasorial.

Pestaña «Fasores»: cada tensión como un segmento desde el origen hasta su
punta (con un marcador nombrado) y las corrientes escaladas por un factor
que se dice; la suma vectorial (caídas punta con cola) si el circuito es un
lazo. Pestaña «Potencias»: el triángulo P, Q, S de lo que entregan las
fuentes. Todo lo calcula el dominio (``circuits.fasorial``).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget


def factor_corrientes(diagrama) -> Decimal:
    """Potencia de diez que lleva las corrientes a la escala de las tensiones."""
    mv = max((f.modulo for f in diagrama.fasores if f.tipo == "V"), default=Decimal(0))
    mi = max((f.modulo for f in diagrama.fasores if f.tipo == "I"), default=Decimal(0))
    if mv == 0 or mi == 0:
        return Decimal(1)
    k = Decimal(1)
    while mi * k * 10 <= mv:
        k *= 10
    while mi * k > mv * 10:
        k /= 10
    return k


class FasorialPlot(QWidget):
    """Diagrama fasorial y triángulo de potencias."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Diagrama fasorial")
        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Fasores")
        self.triangulo = PlotWidget()
        self.triangulo.setAccessibleName("Triángulo de potencias")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Lectura del diagrama fasorial")
        self.pestanas = QTabWidget()
        self.pestanas.addTab(self.grafica, "Fasores")
        self.pestanas.addTab(self.triangulo, "Potencias")
        self.diagrama = None
        self.factor = Decimal(1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta)

    def fijar(self, diagrama) -> None:
        from academic_core.domain.circuits.circuits.fasorial import texto_diagrama
        self.diagrama = diagrama
        cero = Decimal(0)
        self.factor = k = factor_corrientes(diagrama)
        curvas, marcas = [], []
        for f in diagrama.fasores:
            if f.tipo == "V":
                punta = (f.re, f.im)
                curvas.append(Curva(f"V({f.ref})", ((cero, cero), punta), "izq",
                                    "continua", COLORES[0]))
                marcas.append(Marcador(f.re, f.im, f"V{f.ref}"))
            else:
                punta = (f.re * k, f.im * k)
                curvas.append(Curva(f"I({f.ref})×{k}", ((cero, cero), punta), "izq",
                                    "discontinua", COLORES[1]))
                marcas.append(Marcador(punta[0], punta[1], f"I{f.ref}"))
        if diagrama.cadena:
            pts = ((cero, cero),) + tuple((re, im) for _r, re, im in diagrama.cadena)
            curvas.append(Curva("suma de caídas", pts, "izq", "punteada", COLORES[2]))
        self.grafica.fijar(Ejes(etiqueta_x="Re", etiqueta_izq="Im"), tuple(curvas), (),
                           tuple(marcas))
        tri = ()
        if diagrama.p_fuentes is not None:
            p, q = diagrama.p_fuentes, diagrama.q_fuentes
            tri = (Curva("P", ((cero, cero), (p, cero)), "izq", "continua", COLORES[0]),
                   Curva("Q", ((p, cero), (p, q)), "izq", "discontinua", COLORES[1]),
                   Curva("S", ((cero, cero), (p, q)), "izq", "punteada", COLORES[2]))
        self.triangulo.fijar(Ejes(etiqueta_x="P (W)", etiqueta_izq="Q (var)"), tri, ())
        texto = texto_diagrama(diagrama)
        if diagrama.fasores and k != 1:
            texto += f"\ncorrientes dibujadas ×{k} (escala aparte de las tensiones)"
        self.etiqueta.setText(texto)
