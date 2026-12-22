# SPDX-License-Identifier: MIT
"""Lienzo vectorial mínimo para los esquemas de Física: SVG sin Qt.

Solo usa lo que entiende el visor de Qt (SVG Tiny): las puntas de flecha son polígonos, no
marcadores. Cada elemento puede llevar un nombre (``data-nombre``) para poder comprobarlo.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass

ANCHO, ALTO = 640, 420
NEGRO, GRIS, ROJO, AZUL, VERDE, NARANJA, MORADO = (
    "#1a1a1a", "#8a8a8a", "#c0392b", "#1f5fbf", "#1e8449", "#c87f0a", "#7d3c98")


def numero(x: float, unidad: str = "") -> str:
    texto = f"{float(x):.4g}".replace(".", ",")
    return texto + unidad if unidad == "°" else f"{texto} {unidad}".strip()


def con_prefijo(x: float, unidad: str) -> str:
    """5e-09 C → «5 nC»."""
    for factor, prefijo in ((1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(x) >= factor:
            return numero(x / factor, prefijo + unidad)
    return numero(x, unidad)


@dataclass(frozen=True)
class Esquema:
    titulo: str
    descripcion: str  # texto alternativo: lo que se ve, con sus números
    svg: str


class Lienzo:
    def __init__(self) -> None:
        self.partes: list[str] = []

    def _nombre(self, nombre: str) -> str:
        return f' data-nombre="{html.escape(nombre)}"' if nombre else ""

    @staticmethod
    def _n(*xs: float) -> None:
        if not all(math.isfinite(x) for x in xs):
            raise ValueError("coordenada no finita")

    def linea(self, x1, y1, x2, y2, color=NEGRO, grosor=1.6, trazos=False, nombre="") -> None:
        self._n(x1, y1, x2, y2)
        guion = ' stroke-dasharray="6,4"' if trazos else ""
        self.partes.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" '
                           f'stroke-width="{grosor}"{guion}{self._nombre(nombre)}/>')

    def flecha(self, x1, y1, x2, y2, color=NEGRO, rotulo="", grosor=2.2, trazos=False, nombre="",
               lado=1) -> None:
        self.linea(x1, y1, x2, y2, color, grosor, trazos, nombre)
        largo = math.hypot(x2 - x1, y2 - y1)
        if largo < 1e-6:
            return
        ux, uy = (x2 - x1) / largo, (y2 - y1) / largo
        punta = min(11.0, 0.6 * largo)
        self.poligono([(x2, y2), (x2 - punta * ux - 0.45 * punta * uy, y2 - punta * uy + 0.45 * punta * ux),
                       (x2 - punta * ux + 0.45 * punta * uy, y2 - punta * uy - 0.45 * punta * ux)], color, color)
        if rotulo:
            # junto a la punta, desplazado hacia fuera
            tx, ty = x2 + 8 * ux - 12 * uy * lado * (abs(uy) > 0.92), y2 + 14 * uy + 4
            ancla = "start" if ux > 0.3 else "end" if ux < -0.3 else "start" if lado > 0 else "end"
            if abs(ux) <= 0.3:
                tx = x2 + 8 * lado
            self.texto(tx, ty, rotulo, color, ancla=ancla)

    def poligono(self, puntos, relleno="none", color=NEGRO, grosor=1.4, nombre="") -> None:
        self._n(*[c for p in puntos for c in p])
        lista = " ".join(f"{x:.2f},{y:.2f}" for x, y in puntos)
        self.partes.append(f'<polygon points="{lista}" fill="{relleno}" stroke="{color}" '
                           f'stroke-width="{grosor}"{self._nombre(nombre)}/>')

    def curva(self, puntos, color=AZUL, grosor=2.0, trazos=False, nombre="") -> None:
        self._n(*[c for p in puntos for c in p])
        lista = " ".join(f"{x:.2f},{y:.2f}" for x, y in puntos)
        guion = ' stroke-dasharray="6,4"' if trazos else ""
        self.partes.append(f'<polyline points="{lista}" fill="none" stroke="{color}" stroke-width="{grosor}"'
                           f'{guion}{self._nombre(nombre)}/>')

    def rect(self, x, y, w, h, relleno="none", color=NEGRO, grosor=1.6, nombre="") -> None:
        self._n(x, y, w, h)
        self.partes.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{relleno}" '
                           f'stroke="{color}" stroke-width="{grosor}"{self._nombre(nombre)}/>')

    def circulo(self, x, y, r, relleno="none", color=NEGRO, grosor=1.6, nombre="") -> None:
        self._n(x, y, r)
        self.partes.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{relleno}" stroke="{color}" '
                           f'stroke-width="{grosor}"{self._nombre(nombre)}/>')

    def arco(self, x, y, r, desde_deg, hasta_deg, color=GRIS, rotulo="", separa=8) -> None:
        """Ángulos en grados, sentido matemático (antihorario, con y hacia arriba)."""
        pasos = 24
        puntos = [(x + r * math.cos(math.radians(a)), y - r * math.sin(math.radians(a)))
                  for a in (desde_deg + (hasta_deg - desde_deg) * i / pasos for i in range(pasos + 1))]
        self.curva(puntos, color, 1.3)
        if rotulo:
            medio = math.radians((desde_deg + hasta_deg) / 2)
            ancla = "middle" if separa > 8 else "start" if math.cos(medio) >= 0 else "end"
            self.texto(x + (r + separa) * math.cos(medio), y - (r + separa) * math.sin(medio) + 4, rotulo, color,
                       ancla=ancla)

    def texto(self, x, y, t, color=NEGRO, tam=13, ancla="start", negrita=False) -> None:
        self._n(x, y)
        # nada se sale del lienzo
        ancho = 0.56 * tam * len(str(t))
        izquierda = x - (ancho if ancla == "end" else ancho / 2 if ancla == "middle" else 0)
        x += max(4 - izquierda, 0) - max(izquierda + ancho - (ANCHO - 4), 0)
        y = min(max(y, tam), ALTO - 4)
        peso = ' font-weight="bold"' if negrita else ""
        self.partes.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-family="sans-serif" '
                           f'font-size="{tam}" text-anchor="{ancla}"{peso}>{html.escape(str(t))}</text>')

    def esquema(self, titulo: str, descripcion: str, nota: str = "") -> Esquema:
        cabeza = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{ALTO}" '
                  f'viewBox="0 0 {ANCHO} {ALTO}"><rect x="0" y="0" width="{ANCHO}" height="{ALTO}" fill="#ffffff"/>')
        self.texto(12, 20, titulo, NEGRO, 15, negrita=True)
        if nota:
            self.texto(12, ALTO - 8, nota, GRIS, 11)
        return Esquema(titulo, descripcion, cabeza + "".join(self.partes) + "</svg>")


class Ejes:
    """Pasa coordenadas físicas (y hacia arriba) a píxeles dentro de una caja."""

    def __init__(self, xmin, xmax, ymin, ymax, caja=(70, 45, 600, 370), igual=False):
        if xmax - xmin <= 0:
            xmin, xmax = xmin - 1, xmax + 1
        if ymax - ymin <= 0:
            ymin, ymax = ymin - 1, ymax + 1
        x0, y0, x1, y1 = caja
        self.sx, self.sy = (x1 - x0) / (xmax - xmin), (y1 - y0) / (ymax - ymin)
        if igual:
            self.sx = self.sy = min(self.sx, self.sy)
        self.ox = x0 + ((x1 - x0) - self.sx * (xmax - xmin)) / 2 - self.sx * xmin
        self.oy = y1 - ((y1 - y0) - self.sy * (ymax - ymin)) / 2 + self.sy * ymin

    def x(self, v: float) -> float:
        return self.ox + self.sx * v

    def y(self, v: float) -> float:
        return self.oy - self.sy * v

    def p(self, x: float, y: float) -> tuple[float, float]:
        return self.x(x), self.y(y)
