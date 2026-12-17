# SPDX-License-Identifier: MIT
"""DL-5: visor de formas de onda de cinco valores (``digital-trace/2``), solo presentación.

``layout_onda`` es la parte pura (sin objetos Qt): de los tramos de cada señal saca la
geometría. Estilos (el color nunca es la única pista; cada tramo lleva su valor en texto):

- ``0``: línea abajo; ``1``: línea arriba;
- ``X`` y ``U``: banda rayada entre las dos alturas, rotulada con la letra;
- ``Z``: línea a media altura, rotulada «Z».

Los tramos de ancho cero (ciclos delta) no se dibujan; la traza los conserva.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from academic_core.ui import textos_digital as TX
from academic_core.ui.regional import numero
from academic_core.ui.theme import current_tokens

MARGEN_IZQ = 90
MARGEN_DER = 12
ALTO_CARRIL = 34
SEPARACION = 10


@dataclass(frozen=True)
class Tramo:
    x0: float
    x1: float
    valor: str
    estilo: str            # "bajo", "alto", "banda", "medio"


@dataclass(frozen=True)
class Carril:
    nombre: str
    y: float
    tramos: tuple[Tramo, ...]


@dataclass(frozen=True)
class GeometriaOnda:
    carriles: tuple[Carril, ...]
    inicio: Decimal
    fin: Decimal
    ancho: int
    alto: int


_ESTILO = {"0": "bajo", "1": "alto", "X": "banda", "U": "banda", "Z": "medio"}


def tramos_de(inicial: str, cambios, fin: Decimal) -> list[tuple[Decimal, Decimal, str]]:
    """Tramos (desde, hasta, valor) con el último valor de cada instante."""
    ultimo: dict[Decimal, str] = {}
    for t, v in cambios:
        ultimo[Decimal(t)] = v
    out, t0, v0 = [], Decimal(0), inicial
    for t in sorted(ultimo):
        if ultimo[t] == v0:
            continue
        if t > t0:
            out.append((t0, t, v0))
        t0, v0 = t, ultimo[t]
    if fin > t0 or not out:
        out.append((t0, max(fin, t0), v0))
    return out


def layout_onda(senales, fin: Decimal, ancho: int) -> GeometriaOnda:
    """``senales``: lista de ``(nombre, inicial, cambios)``. Escala lineal de 0 a ``fin``."""
    fin = Decimal(fin) if Decimal(fin) > 0 else Decimal(1)
    util = max(1, ancho - MARGEN_IZQ - MARGEN_DER)

    def x(t: Decimal) -> float:
        return MARGEN_IZQ + float(t / fin) * util

    carriles = []
    for k, (nombre, inicial, cambios) in enumerate(senales):
        y = SEPARACION + k * (ALTO_CARRIL + SEPARACION)
        ts = tuple(Tramo(x(a), x(b), v, _ESTILO[v]) for a, b, v in tramos_de(inicial, cambios, fin))
        carriles.append(Carril(nombre, y, ts))
    alto = SEPARACION + len(carriles) * (ALTO_CARRIL + SEPARACION)
    return GeometriaOnda(tuple(carriles), Decimal(0), fin, ancho, alto)


class OndaWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._senales: list = []
        self._fin = Decimal(1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName(TX.t("onda5.forma_onda_valores_x"))
        self.setMinimumHeight(60)

    def set_traza(self, traza, redes: list[tuple[str, str]]) -> None:
        """``redes``: ``(nombre visible, red de la traza)``."""
        self._senales = [(n, traza.iniciales[r], traza.cambios[r]) for n, r in redes]
        self._fin = traza.fin if traza.fin > 0 else Decimal(1)
        self.setMinimumHeight(layout_onda(self._senales, self._fin, 400).alto)
        self.setAccessibleDescription(self.resumen())
        self.update()

    def geometria(self) -> GeometriaOnda:
        return layout_onda(self._senales, self._fin, max(self.width(), MARGEN_IZQ + 50))

    def resumen(self) -> str:
        partes = []
        for nombre, inicial, cambios in self._senales:
            ts = tramos_de(inicial, cambios, self._fin)
            partes.append(f"{nombre}: " + ", ".join(TX.t("onda.tramo", v=v, a=numero(a), b=numero(b))
                                                    for a, b, v in ts))
        return "; ".join(partes)

    def paintEvent(self, _event):
        g = self.geometria()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pal = self.palette()
        texto = pal.color(pal.ColorRole.WindowText)
        tk = current_tokens()
        linea = QPen(QColor(tk.success_ink), 2)
        banda = QBrush(QColor(tk.error_ink), Qt.BrushStyle.BDiagPattern)
        f = QFont(p.font())
        f.setPointSize(max(7, f.pointSize() - 1))
        p.setFont(f)
        for c in g.carriles:
            arriba, abajo = c.y + 4, c.y + ALTO_CARRIL - 4
            medio = (arriba + abajo) / 2
            p.setPen(texto)
            p.drawText(QRectF(4, c.y, MARGEN_IZQ - 8, ALTO_CARRIL),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, c.nombre)
            previo = None
            for t in c.tramos:
                if t.estilo == "banda":
                    p.setPen(QPen(QColor(tk.error_ink), 1))
                    p.setBrush(banda)
                    p.drawRect(QRectF(t.x0, arriba, max(1.0, t.x1 - t.x0), abajo - arriba))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    if t.x1 - t.x0 > 14:
                        p.setPen(texto)
                        p.drawText(QRectF(t.x0, arriba, t.x1 - t.x0, abajo - arriba),
                                   Qt.AlignmentFlag.AlignCenter, t.valor)
                    y = None
                else:
                    y = {"bajo": abajo, "alto": arriba, "medio": medio}[t.estilo]
                    p.setPen(linea if t.estilo != "medio" else QPen(QColor(tk.accent), 2,
                                                                     Qt.PenStyle.DashLine))
                    p.drawLine(int(t.x0), int(y), int(t.x1), int(y))
                    if t.estilo == "medio" and t.x1 - t.x0 > 14:
                        p.setPen(texto)
                        p.drawText(QRectF(t.x0, arriba, t.x1 - t.x0, medio - arriba),
                                   Qt.AlignmentFlag.AlignCenter, "Z")
                if previo is not None and y is not None:
                    p.setPen(linea)
                    p.drawLine(int(t.x0), int(previo), int(t.x0), int(y))
                previo = y
        p.end()
