# SPDX-License-Identifier: MIT
"""TR-S-2 ola 5: render del diagrama de bloques / grafo de flujo de señal.

La ola 1 derivó el grafo de flujo de señal (``diagrama_bloques.py``: nudos y
ramas con su ganancia simbólica); la ola 2 resolvió la función de transferencia
por Mason; la ola 3 simplificó el diagrama por reglas. Esta ola es **solo el
dibujo**: cómo se pinta ese grafo en pantalla y cómo se integra con la vista
del transformado (``ui/schematic.py``, ``TransformPage``).

Todo lo que aquí se ve viene del dominio: la posición de los nudos la decide
:func:`dispone_nodos` (una capa por nivel, calculado desde la entrada) y el
texto de cada rama es la propia ``rama.ganancia`` (ya simbólica), nunca un
valor recalculado en la UI.

El módulo es Python puro salvo por el dibujo: :func:`niveles_de` y
:func:`dispone_nodos` son funciones puras y comprobables; :func:`pinta_diagrama_bloques`
usa ``QPainter`` y :class:`BloquesView` es el ``QWidget`` que lo envuelve. La
aritmética de píxeles puede ser de coma flotante (es UI); el dominio no.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF,
)
from PySide6.QtWidgets import QWidget


# --------------------------------------------------------------------------- #
# Paleta por defecto (se puede sobrescribir con el argumento ``colores``)
# --------------------------------------------------------------------------- #

# Los valores son tokens del tema activo (``theme.live``), que se resuelven al
# pintar y siguen el modo claro/oscuro; un valor que no es un token se toma
# como un color de Qt.
_COLORES = {
    "fondo": None,              # None = no se pinta fondo (se ve el del widget)
    "nodo": "ink",
    "nodo_resaltado": "series1",
    "borde_nodo": "card",
    "rama": "secondary",
    "rama_resaltada": "series1",
    "texto": "ink",
}


def _color(valor: str) -> QColor:
    from academic_core.ui.theme import live
    try:
        return QColor(getattr(live, valor))
    except AttributeError:
        return QColor(valor)


def _paleta(colores) -> dict:
    """Fusiona ``colores`` (nombres o ``QColor``) sobre la paleta por defecto."""
    crudo = dict(_COLORES)
    if colores:
        crudo.update(colores)
    salida = {}
    for clave, valor in crudo.items():
        if valor is None:
            salida[clave] = None
        elif isinstance(valor, QColor):
            salida[clave] = QColor(valor)
        else:
            salida[clave] = _color(str(valor))
    return salida


def _texto_ganancia(ganancia) -> str:
    """Texto legible de una ganancia: la cadena tal cual o el ``Expr`` simbólico."""
    if isinstance(ganancia, str):
        return ganancia
    try:
        from academic_core.domain.engineering.circuits import simbolico
        return simbolico.texto(ganancia)
    except Exception:
        return str(ganancia)


def _rect_valores(rect) -> tuple[float, float, float, float]:
    """``(x, y, ancho, alto)`` de un ``QRectF``/``QRect`` o de una tupla."""
    if hasattr(rect, "left"):
        return (float(rect.left()), float(rect.top()),
                float(rect.width()), float(rect.height()))
    x, y, ancho, alto = rect[0], rect[1], rect[2], rect[3]
    return (float(x), float(y), float(ancho), float(alto))


# --------------------------------------------------------------------------- #
# Posiciones (puro, comprobable)
# --------------------------------------------------------------------------- #

def niveles_de(diagrama, entrada: str | None = None) -> dict[str, int]:
    """Nivel (columna, de izquierda a derecha) de cada nudo del diagrama.

    El nivel se calcula con un recorrido en anchura desde la ``entrada``
    siguiendo las ramas en su sentido (``origen`` -> ``destino``). Los nudos no
    alcanzables se colocan a la izquierda de la ``salida`` (recorrido inverso)
    y, los que aún queden sueltos, a la derecha del máximo. El resultado depende
    solo del diagrama: es determinista.
    """
    ids = [n.id for n in diagrama.nodos]
    if not ids:
        return {}

    entrada = str(entrada if entrada is not None else diagrama.entrada).strip()
    if entrada not in ids:
        entrada = ids[0]

    adyacentes: dict[str, list[str]] = {i: [] for i in ids}
    inversos: dict[str, list[str]] = {i: [] for i in ids}
    for rama in diagrama.ramas:
        u, v = str(rama.origen).strip(), str(rama.destino).strip()
        if u in adyacentes and v in adyacentes:
            adyacentes[u].append(v)
            inversos[v].append(u)

    nivel: dict[str, int] = {entrada: 0}
    cola = [entrada]
    while cola:
        u = cola.pop(0)
        for v in adyacentes[u]:
            if v not in nivel:
                nivel[v] = nivel[u] + 1
                cola.append(v)

    salida = str(diagrama.salida).strip()
    if salida in ids and salida not in nivel:
        nivel[salida] = 0
        cola = [salida]
        while cola:
            u = cola.pop(0)
            for w in inversos[u]:
                if w not in nivel:
                    nivel[w] = nivel[u] - 1
                    cola.append(w)

    sueltos = [i for i in ids if i not in nivel]
    if sueltos:
        base = max(nivel.values(), default=0) + 1
        for i in sorted(sueltos):
            nivel[i] = base

    minimo = min(nivel.values())
    if minimo < 0:
        for i in nivel:
            nivel[i] -= minimo
    return nivel


def dispone_nodos(diagrama, rect) -> dict[str, tuple[float, float]]:
    """Posición ``(x, y)`` en píxeles de cada nudo dentro de ``rect``.

    ``rect`` puede ser un ``QRectF``/``QRect`` o una tupla ``(x, y, ancho, alto)``.
    Distribución por capas: una columna por nivel (de la entrada a la salida,
    izquierda a derecha) y los nudos de cada columna repartidos en vertical.
    Función pura y determinista (mismo diagrama + mismo rect => mismas
    posiciones), pensada para poder comprobarse sin pintar nada.
    """
    ids = [n.id for n in diagrama.nodos]
    if not ids:
        return {}

    x0, y0, ancho, alto = _rect_valores(rect)
    nivel = niveles_de(diagrama)

    por_nivel: dict[int, list[str]] = {}
    for i in ids:
        por_nivel.setdefault(nivel.get(i, 0), []).append(i)
    for grupo in por_nivel.values():
        grupo.sort()
    niveles = sorted(por_nivel)
    max_nivel = niveles[-1]

    margen_x = min(48.0, ancho * 0.12)
    margen_y = min(36.0, alto * 0.12)
    util_x = max(1.0, ancho - 2.0 * margen_x)
    util_y = max(1.0, alto - 2.0 * margen_y)
    paso_x = util_x / max_nivel if max_nivel > 0 else 0.0

    posiciones: dict[str, tuple[float, float]] = {}
    for nivel_actual in niveles:
        grupo = por_nivel[nivel_actual]
        n = len(grupo)
        paso_y = util_y / (n + 1)
        if max_nivel > 0:
            x = x0 + margen_x + nivel_actual * paso_x
        else:
            x = x0 + ancho / 2.0
        for k, i in enumerate(grupo):
            y = y0 + margen_y + paso_y * (k + 1)
            posiciones[i] = (x, y)
    return posiciones


# --------------------------------------------------------------------------- #
# Pintura
# --------------------------------------------------------------------------- #

def _punta_flecha(painter: QPainter, punta: QPointF, angulo: float,
                  tam: float, color: QColor) -> None:
    """Triángulo de la punta de una rama, orientado según ``angulo``."""
    puntos = [
        punta,
        QPointF(punta.x() - tam * math.cos(angulo - 0.42),
                punta.y() - tam * math.sin(angulo - 0.42)),
        QPointF(punta.x() - tam * math.cos(angulo + 0.42),
                punta.y() - tam * math.sin(angulo + 0.42)),
    ]
    painter.setBrush(color)
    painter.drawPolygon(QPolygonF(puntos))
    painter.setBrush(Qt.BrushStyle.NoBrush)


def pinta_diagrama_bloques(painter: QPainter, diagrama, rect, *, escala=None,
                           resaltados=(), colores=None) -> None:
    """Pinta el grafo de flujo de señal de ``diagrama`` dentro de ``rect``.

    Los nudos son círculos rellenos con su etiqueta al lado y las ramas son
    flechas dirigidas de ``origen`` a ``destino`` con el texto de su ganancia
    (``rama.ganancia``, ya simbólico) en medio. El reparto lo decide
    :func:`dispone_nodos`.

    ``escala`` es el factor de escala del símbolo (radio del nudo y tamaño del
    texto), 1.0 por defecto. ``resaltados`` es una colección de ids de nudo o
    claves de rama ``"origen->destino"`` que se pintan en otro color.
    ``colores`` permite sobrescribir la paleta (ver ``_COLORES``).
    """
    if diagrama is None or painter is None:
        return
    ids = [n.id for n in diagrama.nodos]
    if not ids:
        return

    x0, y0, ancho, alto = _rect_valores(rect)
    if ancho <= 0 or alto <= 0:
        return

    paleta = _paleta(colores)
    factor = max(0.1, float(escala)) if escala is not None else 1.0
    radio = max(5.0, min(18.0, min(ancho, alto) * 0.035)) * factor
    tam_punta = max(5.0, radio * 0.85)
    resaltado = {str(r).strip() for r in (resaltados or ())}

    if paleta["fondo"] is not None:
        painter.fillRect(QRectF(x0, y0, ancho, alto), paleta["fondo"])

    posiciones = dispone_nodos(diagrama, (x0, y0, ancho, alto))
    indice = {i: k for k, i in enumerate(ids)}

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # --- Ramas primero, para que los nudos queden por encima ---
    vistos: dict[tuple[str, str], int] = {}
    for rama in diagrama.ramas:
        u, v = str(rama.origen).strip(), str(rama.destino).strip()
        if u not in posiciones or v not in posiciones:
            continue
        clave = (u, v)
        repeticion = vistos.get(clave, 0)
        vistos[clave] = repeticion + 1

        a = QPointF(*posiciones[u])
        b = QPointF(*posiciones[v])
        dx, dy = b.x() - a.x(), b.y() - a.y()
        largo = math.hypot(dx, dy) or 1.0
        # normal unitaria a la recta a-b, para desviar las ramas paralelas
        nx, ny = -dy / largo, dx / largo
        signo = 1.0 if indice.get(u, 0) <= indice.get(v, 0) else -1.0
        desvio = signo * radio * (0.55 + 0.35 * repeticion)
        control = QPointF((a.x() + b.x()) / 2.0 + nx * desvio,
                          (a.y() + b.y()) / 2.0 + ny * desvio)

        clave_texto = f"{u}->{v}"
        marcada = (u in resaltado or v in resaltado
                   or clave_texto in resaltado)
        color = paleta["rama_resaltada"] if marcada else paleta["rama"]
        painter.setPen(QPen(color, 1.8 if marcada else 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        trayectoria = QPainterPath(a)
        trayectoria.quadTo(control, b)
        painter.drawPath(trayectoria)

        # punta de flecha detenida en el borde del nudo de destino
        tx, ty = b.x() - control.x(), b.y() - control.y()
        angulo = math.atan2(ty, tx)
        punta = QPointF(b.x() - math.cos(angulo) * radio,
                        b.y() - math.sin(angulo) * radio)
        _punta_flecha(painter, punta, angulo, tam_punta, color)

        # ganancia a un lado de la rama (punto medio de la curva)
        medio = QPointF((a.x() + 2.0 * control.x() + b.x()) / 4.0,
                        (a.y() + 2.0 * control.y() + b.y()) / 4.0)
        off = radio * 0.95
        punto_texto = QPointF(medio.x() + nx * math.copysign(off, desvio or 1.0),
                              medio.y() + ny * math.copysign(off, desvio or 1.0))
        _pinta_texto(painter, punto_texto, _texto_ganancia(rama.ganancia),
                     color, paleta, radio * factor)

    # --- Nudos encima ---
    for i in ids:
        x, y = posiciones[i]
        centro = QPointF(x, y)
        activo = i in resaltado or f"nodo:{i}" in resaltado
        color = paleta["nodo_resaltado"] if activo else paleta["nodo"]
        painter.setPen(QPen(paleta["borde_nodo"], 1.4))
        painter.setBrush(color)
        painter.drawEllipse(centro, radio, radio)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        etiqueta = ""
        for nodo in diagrama.nodos:
            if nodo.id == i:
                etiqueta = nodo.etiqueta or i
                break
        etiqueta = etiqueta or i
        _pinta_texto(painter, QPointF(x, y + radio * 1.55), etiqueta,
                     color, paleta, radio * factor, centrado=True)

    painter.restore()


def _pinta_texto(painter: QPainter, punto: QPointF, texto: str, color: QColor,
                 paleta: dict, base: float, centrado: bool = False) -> None:
    """Texto con un fondo tenue para que se lea sobre las ramas."""
    if not texto:
        return
    fuente = QFont(painter.font())
    fuente.setPointSizeF(max(6.5, min(15.0, base * 0.85)))
    painter.setFont(fuente)
    fm = QFontMetricsF(fuente)
    ancho_txt = fm.horizontalAdvance(texto)
    alto_txt = fm.height()
    caja = QRectF(punto.x() - ancho_txt / 2.0 - 3.0,
                  punto.y() - alto_txt / 2.0 - 1.0,
                  ancho_txt + 6.0, alto_txt + 2.0)
    if paleta["fondo"] is not None:
        fondo = QColor(paleta["fondo"])
        fondo.setAlpha(210 if not centrado else 0)
        if fondo.alpha() > 0:
            painter.fillRect(caja, fondo)
    painter.setPen(color)
    painter.drawText(caja, int(Qt.AlignmentFlag.AlignCenter), texto)


# --------------------------------------------------------------------------- #
# El widget
# --------------------------------------------------------------------------- #

class BloquesView(QWidget):
    """Lienzo de solo lectura del grafo de flujo de señal (TR-S-2 ola 5).

    Guarda un :class:`~academic_core.domain.engineering.circuits.diagrama_bloques.DiagramaBloques`
    (``set_diagrama``) y lo pinta en :meth:`paintEvent` con
    :func:`pinta_diagrama_bloques`. No decide nada del dominio: dibuja.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.diagrama = None
        self.resaltados: tuple = ()
        self.setMinimumSize(220, 160)
        self.setAccessibleName("Vista de bloques")

    def set_diagrama(self, diagrama, resaltados=()) -> None:
        """Fija el diagrama a dibujar (``None`` deja el lienzo vacío)."""
        self.diagrama = diagrama
        if resaltados:
            self.resaltados = tuple(resaltados)
        self.update()

    def paintEvent(self, evento) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        base = self.palette().base().color()
        painter.fillRect(self.rect(), base)
        if self.diagrama is None:
            painter.end()
            return
        texto = self.palette().text().color()
        colores = {
            "nodo": texto,
            "borde_nodo": base,
            "texto": texto,
            "rama": self.palette().mid().color(),
            "nodo_resaltado": _color("series1"),
            "rama_resaltada": _color("series1"),
        }
        rect = QRectF(self.rect()).adjusted(18.0, 14.0, -18.0, -14.0)
        pinta_diagrama_bloques(painter, self.diagrama, rect,
                               resaltados=self.resaltados, colores=colores)
        painter.end()
