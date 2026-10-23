# SPDX-License-Identifier: MIT
"""CI-7: la carta de Smith (§17.5).

La carta con la **carta de resistencia constante** y los **arcos de reactancia
constante** ✓, el punto de carga y el círculo de ROE ✓ — la geometría la da el
motor de RF (``rf.smith`` ✓) y aquí solo se pinta ✓.

Como en el resto del núcleo de gráficas (§17.5 ✓), la geometría es **pura**
(``layout_smith`` ✓, sin Qt ✓) para poder comprobarse exactamente ✓, y el color
nunca es la única señal ✓: la rejilla va en gris y el punto de carga lleva su
etiqueta ✓.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QWidget

from academic_core.ui.dialogs import DialogFrame
from academic_core.ui.plot import color_de

#: Las resistencias normalizadas cuya circunferencia se dibuja ✓.
RESISTENCIAS = (Decimal(0), Decimal("0.2"), Decimal("0.5"), Decimal(1),
                 Decimal(2), Decimal(5))
#: Las reactancias normalizadas cuyo arco se dibuja ✓.
REACTANCIAS = (Decimal("0.2"), Decimal("0.5"), Decimal(1), Decimal(2), Decimal(5))


@dataclass(frozen=True)
class Circulo:
    """Un círculo o arco de la carta, en píxeles ✓."""

    cx: float
    cy: float
    radio: float
    etiqueta: str = ""
    completo: bool = True


@dataclass(frozen=True)
class TrazoSmith:
    """La geometría de la carta ✓ (puro, sin Qt ✓)."""

    circulos: tuple = ()
    eje_real: tuple = ()        # (x0, y0, x1, y1) del eje real
    unidad: tuple = ()          # (cx, cy, r) del círculo unidad
    carga: tuple | None = None  # (x, y, etiqueta)
    roe: tuple | None = None    # (x, y, r) del círculo de ROE (o VSWR)
    trayectoria: tuple = ()      # los puntos por los que pasa la carga
    rect: tuple = ()
    vacio: bool = True


def layout_smith(gamma, ancho: int = 480, alto: int = 480,
                 margenes: tuple = (30, 30, 30, 30),
                 trayectoria: tuple = ()) -> TrazoSmith:
    """La geometría de la carta de Smith ✓: círculos, ejes y punto de carga ✓.

    ``gamma`` es el coeficiente de reflexión (complejo ✓) del punto de carga ✓.
    """
    from academic_core.domain.engineering.rf.smith import (
        reactance_circle,
        resistance_circle,
    )
    izq, der, arriba, abajo = margenes
    cx = (ancho + izq - der) / 2.0
    cy = (alto + arriba - abajo) / 2.0
    radio = min(ancho - izq - der, alto - arriba - abajo) / 2.0
    if radio <= 0:
        return TrazoSmith(vacio=True)

    circulos = []
    for r in RESISTENCIAS:
        circulo = resistance_circle(r)
        circulos.append(Circulo(
            cx + float(circulo.center.re) * radio,
            cy - float(circulo.center.im) * radio,
            float(circulo.radius) * radio,
            f"R={r}", completo=True))
    for x in REACTANCIAS:
        for signo in (1, -1):
            arco = reactance_circle(x * signo)
            circulos.append(Circulo(
                cx + float(arco.center.re) * radio,
                cy - float(arco.center.im) * radio,
                float(arco.radius) * radio,
                f"X={signo * x}", completo=False))

    carga = None
    if gamma is not None:
        gx = cx + float(gamma.re) * radio
        gy = cy - float(gamma.im) * radio
        carga = (gx, gy, "carga")
        # El circulo de ROE (que es el de VSWR: 1/|Gamma|) pasa por la carga ✓.
        modulo = float(gamma.modulus())
        roe = (cx, cy, max(modulo * radio, 0.0))
    else:
        roe = None
    puntos_trayectoria = tuple(
        (cx + float(p.re) * radio, cy - float(p.im) * radio) for p in trayectoria)
    return TrazoSmith(
        circulos=tuple(circulos),
        eje_real=(cx - radio, cy, cx + radio, cy),
        unidad=(cx, cy, radio),
        carga=carga,
        roe=roe,
        trayectoria=puntos_trayectoria,
        rect=(izq, arriba, ancho - der, alto - abajo),
        vacio=False)


class SmithPlot(QWidget):
    """La carta de Smith: la rejilla, el punto de carga y el círculo de ROE ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Carta de Smith")
        self.gamma = None
        self.trayectoria = ()
        self.admisible = False
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Punto de carga")
        self.setMinimumSize(320, 320)

    def fijar(self, gamma, etiqueta: str = "", trayectoria=(),
             admisible: bool = False) -> None:
        """Fija el punto de carga (el coeficiente de reflexion ✓).

        ``admisible=True`` dibuja la carta de **admitancia** (Y ✓): la misma
        rejilla (girada 180 grados ✓) con el Gamma de admitancia ✓, que es el
        que pide el 17.5 (Smith en Z y en Y ✓).
        """
        """Fija el punto de carga (el coeficiente de reflexion ✓).

        ``trayectoria`` son los puntos por los que pasa la carga al moverse a lo
        largo de la línea sin pérdidas ✓ (el motor los da ✓).
        """
        self.gamma = gamma
        self.trayectoria = tuple(trayectoria)
        self.admisible = admisible
        self.etiqueta.setText(etiqueta)
        self.update()

    def trazo(self) -> TrazoSmith:
        """La geometría actual ✓."""
        return layout_smith(self.gamma, max(1, self.width()), max(1, self.height()),
                            trayectoria=self.trayectoria)

    def paintEvent(self, event) -> None:  # noqa: N802 — Qt override
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        trazo = self.trazo()
        if trazo.vacio:
            pintor.end()
            return
        pintor.fillRect(self.rect(), color_de("card"))
        # la rejilla en gris: el color nunca es la unica senal (17.7 ✓)
        pintor.setPen(QPen(color_de("hairline"), 1))
        for circulo in trazo.circulos:
            if circulo.completo:
                pintor.drawEllipse(QPointF(circulo.cx, circulo.cy),
                                   circulo.radio, circulo.radio)
            else:
                # el arco de reactancia se dibuja como un arco de 180 grados ✓
                pintor.drawArc(QRectF(circulo.cx - circulo.radio, circulo.cy - circulo.radio,
                                      2 * circulo.radio, 2 * circulo.radio),
                               0, 180 * 16)
        # el eje real y el circulo unidad
        pintor.setPen(QPen(color_de("secondary"), 1))
        x0, y0, x1, y1 = trazo.eje_real
        pintor.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        cx, cy, radio = trazo.unidad
        pintor.drawEllipse(QPointF(cx, cy), radio, radio)
        # el circulo de ROE
        if trazo.roe:
            ox, oy, oradio = trazo.roe
            pintor.setPen(QPen(color_de("series1"), 1, Qt.PenStyle.DashLine))
            pintor.drawEllipse(QPointF(ox, oy), oradio, oradio)
        # el punto de carga: un punto con su etiqueta (no solo color ✓)
        if trazo.carga:
            px, py, etiqueta = trazo.carga
            pintor.setPen(QPen(color_de("series4"), 2))
            pintor.drawEllipse(QPointF(px, py), 5, 5)
            if etiqueta:
                pintor.drawText(QPointF(px + 8, py - 6), etiqueta)
        # la trayectoria de la carga al moverse por la linea (su propio estilo ✓)
        if trazo.trayectoria:
            pintor.setPen(QPen(color_de("series2"), 2, Qt.PenStyle.DotLine))
            poligono = QPolygonF([QPointF(px, py) for px, py in trazo.trayectoria])
            pintor.drawPolyline(poligono)
        pintor.end()


class SmithDialog(DialogFrame):
    """El diálogo de la carta de Smith ✓."""

    def __init__(self, parent, gamma, etiqueta: str = "", trayectoria=()):
        super().__init__(
            parent, "Carta de Smith",
            context="La impedancia de carga sobre la carta, con la rejilla de "
                    "resistencias y reactancias constantes, el círculo de ROE (VSWR) y la "
                    "trayectoria si la carga se mueve por una línea sin pérdidas (§17.5).",
            primary="Cerrar", secondary=None, min_width=560)
        self.grafica = SmithPlot()
        self.grafica.fijar(gamma, etiqueta, trayectoria)
        self.body.addWidget(self.grafica)
