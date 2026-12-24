# SPDX-License-Identifier: MIT
"""CI-7: el núcleo de gráficas compartido del laboratorio (§17.5).

El spec pide «un único núcleo de gráficas compartido (`WaveformPlot` y widgets
nuevos que reutilizan el patrón de `ui/waveform.py`)» con soporte para forma de
onda (con **cursores** y medidas), Bode, Nyquist, lugar de raíces, diagrama
polo-cero, Smith, curvas I-V, diagrama de ojo, espectro, diagrama de bloques y
parámetros S, y para todas: zoom/pan, escala lineal/log, marcadores nombrados,
exportar a PNG/SVG/CSV y **tabla de datos** equivalente (accesibilidad
§17.7).

Este módulo es el núcleo:

* el **modelo** (:class:`Curva`, :class:`Ejes`, :class:`Cursor`) ✓ — datos, sin
  Qt ✓;
* la **geometría pura** (:func:`layout_plot`) ✓ — sin Qt ✓, así que se puede
  **comprobar exactamente** en las pruebas ✓ (el patrón de `ui/waveform.py` ✓);
* el **widget** (:class:`PlotWidget`) ✓ — pinta, hace zoom/pan y cambia la
  escala ✓;
* la **tabla de datos** (:meth:`PlotWidget.tabla_datos`) ✓ y la exportación a
  **CSV/PNG/SVG** ✓ (§17.5 y §17.7 ✓), y desde la ola 29 de CI-7 también a
  **PDF** y **pgfplots** (LaTeX) y al **portapapeles** (§8.9.3), con un **menú
  contextual** que las ofrece (antes no había forma de exportar desde la
  interfaz: los métodos existían y nadie los llamaba).

Accesibilidad (§17.7 ✓): el color **nunca** es la única señal ✓ — cada curva
tiene un **estilo** (continua, discontinua, punteada, puntos ✓) y un **nombre**
✓, y la tabla de datos lleva los valores en texto ✓.

Sin `float` en los datos ✓: todo es `Decimal` ✓ (el pixel es presentacional ✓).
"""

from __future__ import annotations

import math
from array import array
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import (
    QAbstractTableModel, QModelIndex, QPoint, QPointF, QRect, QRectF, Qt, Signal,
)
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QMenu, QTableView,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

#: Los estilos de trazo: el color nunca es la única señal (§17.7 ✓).
ESTILOS = ("continua", "discontinua", "punteada", "puntos")

#: Los colores por defecto: la serie categórica del tema, por nombre, que se
#: resuelve al pintar (``theme.live``) y sigue el modo claro/oscuro; el estilo
#: los acompaña siempre.
COLORES = tuple(f"series{i}" for i in range(6))


def color_de(nombre: str) -> QColor:
    """El color de un nombre: un token del tema (``series2``, ``ink``…) o un color de Qt."""
    from academic_core.ui.theme import live
    try:
        return QColor(getattr(live, nombre))
    except AttributeError:
        return QColor(nombre)


def _dec(valor) -> Decimal:
    """El valor como ``Decimal`` (sin ``float`` por medio ✓)."""
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


@dataclass(frozen=True)
class Curva:
    """Una curva del gráfico: los puntos, el eje y el estilo."""

    nombre: str
    puntos: tuple = ()            # ((x, y), ...) en Decimal
    eje: str = "izq"              # "izq" | "der"
    estilo: str = "continua"
    color: str = ""

    def __post_init__(self) -> None:
        if self.eje not in ("izq", "der"):
            raise ValueError(f"eje {self.eje!r}: use 'izq' o 'der'")
        if self.estilo not in ESTILOS:
            raise ValueError(f"estilo {self.estilo!r}: use {ESTILOS}")


@dataclass(frozen=True)
class Ejes:
    """Los ejes del gráfico y sus escalas."""

    etiqueta_x: str = ""
    etiqueta_izq: str = ""
    etiqueta_der: str = ""
    x_log: bool = False
    y_log: bool = False
    y_der_log: bool = False
    x_min: Decimal | None = None
    x_max: Decimal | None = None
    y_min: Decimal | None = None
    y_max: Decimal | None = None
    # CI-7 ola 31: rango propio del eje derecho; sin él, el derecho usa
    # y_min/y_max como antes (comportamiento previo intacto).
    y_der_min: Decimal | None = None
    y_der_max: Decimal | None = None
    # CI-7 ola 33 (§8.9.3): la unidad de cada eje. Con unidad, las marcas
    # llevan un prefijo SI por eje (ms, mV, kHz) y el rótulo es
    # «etiqueta (prefijo+unidad)»; sin ella, las marcas salen como antes.
    unidad_x: str = ""
    unidad_izq: str = ""
    unidad_der: str = ""


def limites_redondos(valores, tramos: int = 4) -> tuple[Decimal, Decimal]:
    """El menor intervalo que contiene los valores y cuyas ``tramos + 1`` marcas son números redondos.

    El paso es 1, 2, 2,5 o 5 por una potencia de diez y los extremos son múltiplos de él."""
    lo, hi = min(valores), max(valores)
    if hi - lo <= abs(hi) * Decimal("1e-9"):               # una recta horizontal: que quede en medio
        holgura = abs(hi) / 4 or Decimal(1)
        lo, hi = lo - holgura, hi + holgura
    potencia = Decimal(1).scaleb(((hi - lo) / tramos).adjusted())
    resto = (hi - lo) * Decimal("1e-6")                    # un −1e-15 no pide otra marca por debajo de 0
    for m in (Decimal(x) * potencia for x in ("1", "2", "2.5", "5", "10", "20")):
        abajo = ((lo + resto) / m).to_integral_value(rounding="ROUND_FLOOR") * m
        if abajo + tramos * m >= hi - resto:
            break
    return abajo, abajo + tramos * m


@dataclass(frozen=True)
class Cursor:
    """Un cursor vertical: una abscisa con su etiqueta."""

    x: Decimal
    etiqueta: str = ""


@dataclass(frozen=True)
class Marcador:
    """Un punto marcado con su nombre (el punto de operacion, un polo...)."""

    x: Decimal
    y: Decimal
    etiqueta: str = ""


@dataclass(frozen=True)
class Flecha:
    """Una flecha de sentido sobre la gráfica (CI-7 ola 39): el punto ``(x, y)``
    y un **desplazamiento de datos** ``(dx, dy)`` pequeño que da la dirección.
    El ángulo en píxeles sale de la geometría de los ejes (log o lineal)."""

    x: Decimal
    y: Decimal
    dx: Decimal
    dy: Decimal


@dataclass(frozen=True)
class Trazo:
    """La geometría de un gráfico (lo puro, sin Qt ✓).

    Todas las coordenadas son de píxel y enteras o medias: son
    presentacionales ✓; los valores exactos se quedan en el modelo ✓.
    """

    rect: tuple = ()            # (x0, y0, x1, y1) del área de dibujo
    eje_x: tuple = ()           # (min, max) mostrados
    eje_izq: tuple = ()
    eje_der: tuple = ()
    trazos: tuple = ()          # por curva: ((x_pix, y_pix), ...)
    marcas_x: tuple = ()        # ((x_pix, etiqueta), ...)
    marcas_izq: tuple = ()
    marcas_der: tuple = ()
    cursores: tuple = ()        # ((x_pix, etiqueta), ...)
    marcadores: tuple = ()      # ((x_pix, y_pix, etiqueta), ...)
    vacio: bool = True
    # CI-7 ola 31: por curva, las polilíneas **recortadas** al área (sin
    # aplastar contra el borde lo que queda fuera). Es lo que se pinta;
    # ``trazos`` se conserva tal cual (acotado) por compatibilidad.
    tramos: tuple = ()
    # CI-7 ola 33: los rótulos de los ejes tal como se pintan
    rotulo_x: str = ""
    rotulo_izq: str = ""
    rotulo_der: str = ""
    # CI-7 ola 39: ((x_pix, y_pix, ángulo_rad), ...) de las flechas de sentido
    flechas: tuple = ()


@dataclass(frozen=True)
class _Escala:
    """El passage de valor a píxel de un eje (log o lineal ✓)."""

    minimo: Decimal
    maximo: Decimal
    inicio: float
    fin: float
    log: bool = False

    def a_pix_float(self, valor: float) -> float:
        """Lo mismo que ``a_pix`` en coma flotante (curvas diezmadas)."""
        if self.log:
            return self.a_pix(Decimal(repr(valor)))
        lo, hi = float(self.minimo), float(self.maximo)
        if hi == lo:
            return self.inicio
        t = min(1.0, max(0.0, (valor - lo) / (hi - lo)))
        return self.inicio + t * (self.fin - self.inicio)

    def a_pix(self, valor: Decimal) -> float:
        if self.log:
            if valor <= 0:
                return self.inicio
            v = float(valor)
            lo = float(self.minimo) if self.minimo > 0 else 1e-12
            hi = float(self.maximo) if self.maximo > 0 else lo * 10
            if hi <= lo:
                return self.inicio
            # la escala logaritmica va de log(lo) a log(hi) ✓
            t = (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
            t = min(1.0, max(0.0, t))
        else:
            span = self.maximo - self.minimo
            if span == 0:
                return self.inicio
            t = float((valor - self.minimo) / span)
            t = min(1.0, max(0.0, t))
        return self.inicio + t * (self.fin - self.inicio)


def _pix_libre(escala: _Escala, valor: float):
    """Píxel **sin acotar** (``None`` si no existe: ≤ 0 en escala log)."""
    if escala.log:
        lo = float(escala.minimo) if escala.minimo > 0 else 1e-12
        hi = float(escala.maximo) if escala.maximo > 0 else lo * 10
        if valor <= 0 or hi <= lo:
            return None
        t = (math.log10(valor) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    else:
        lo, hi = float(escala.minimo), float(escala.maximo)
        if hi == lo:
            return escala.inicio
        t = (valor - lo) / (hi - lo)
    return escala.inicio + t * (escala.fin - escala.inicio)


def _recorta_segmento(xa, ya, xb, yb, rect):
    """Liang–Barsky: el trozo del segmento dentro de ``rect`` o ``None``."""
    x0, y0, x1, y1 = rect
    dx, dy = xb - xa, yb - ya
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, xa - x0), (dx, x1 - xa), (-dy, ya - y0), (dy, y1 - ya)):
        if p == 0:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            if r > t1:
                return None
            t0 = max(t0, r)
        else:
            if r < t0:
                return None
            t1 = min(t1, r)
    return (xa + t0 * dx, ya + t0 * dy, xa + t1 * dx, ya + t1 * dy, t0 > 0, t1 < 1)


def recorta_polilinea(puntos, rect) -> tuple:
    """Parte una polilínea (píxeles; ``None`` corta) en los trozos que caen en
    ``rect``. Un punto fuera no se aplasta contra el borde: el trazo se corta
    donde sale y sigue donde vuelve a entrar."""
    trozos, actual = [], []
    previo = None
    rx0, ry0, rx1, ry1 = rect
    for punto in puntos:
        if punto is None or punto[0] is None or punto[1] is None:
            if len(actual) > 1:
                trozos.append(tuple(actual))
            actual, previo = [], None
            continue
        if previo is None:
            previo = punto
            if rx0 <= punto[0] <= rx1 and ry0 <= punto[1] <= ry1:
                actual = [punto]
            continue
        if actual and rx0 <= punto[0] <= rx1 and ry0 <= punto[1] <= ry1:
            # los dos extremos dentro (el caso corriente): sin recortar
            actual.append(punto)
            previo = punto
            continue
        corte = _recorta_segmento(previo[0], previo[1], punto[0], punto[1], rect)
        previo = punto
        if corte is None:
            if len(actual) > 1:
                trozos.append(tuple(actual))
            actual = []
            continue
        ax, ay, bx, by, entra, sale = corte
        if entra or not actual:
            if len(actual) > 1:
                trozos.append(tuple(actual))
            actual = [(ax, ay)]
        actual.append((bx, by))
        if sale:
            trozos.append(tuple(actual))
            actual = []
    if len(actual) > 1:
        trozos.append(tuple(actual))
    elif len(actual) == 1 and not trozos and len(puntos) == 1:
        trozos.append(tuple(actual))        # un único punto dentro
    return tuple(trozos)


def columnas_de_polilinea(trozo) -> dict:
    """``{columna: (y_min, y_max)}`` que cubre una polilínea en píxeles.

    Para pintar una curva diezmada como **envolvente por columnas** (un
    rectángulo de 1 px por columna): con una senoide densa a vista completa la
    polilínea son miles de tramos verticales largos y Qt tarda ≈ 20 ms en
    rasterizarlos; los rectángulos, ≈ 2 ms, con los mismos píxeles salvo el
    redondeo de los extremos (medido: 1,3 % de píxeles distintos)."""
    cols: dict = {}
    for (xa, ya), (xb, yb) in zip(trozo, trozo[1:]):
        if xb < xa:
            xa, ya, xb, yb = xb, yb, xa, ya
        ca, cb = math.floor(xa), math.floor(xb)
        if ca == cb:
            tramos = ((ca, ya, yb),)
        else:
            pendiente = (yb - ya) / (xb - xa)
            tramos = []
            for c in range(ca, cb + 1):
                u0, u1 = max(xa, c), min(xb, c + 1)
                tramos.append((c, ya + pendiente * (u0 - xa), ya + pendiente * (u1 - xa)))
        for c, y0, y1 in tramos:
            lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
            previo = cols.get(c)
            cols[c] = (lo, hi) if previo is None else (min(previo[0], lo), max(previo[1], hi))
    return cols


def _transformacion_float(escala: _Escala):
    """``(a, b)`` con píxel = a + b·valor en una escala lineal (o ``None``)."""
    if escala.log:
        return None
    lo, hi = float(escala.minimo), float(escala.maximo)
    if hi == lo:
        return None
    b = (escala.fin - escala.inicio) / (hi - lo)
    return escala.inicio - b * lo, b


def _pixeles_float(escala_x: _Escala, escala_y: _Escala, puntos) -> tuple:
    """Los píxeles de una curva diezmada (puntos float), recortados al área."""
    tx, ty = _transformacion_float(escala_x), _transformacion_float(escala_y)
    if tx is None or ty is None:
        return tuple((escala_x.a_pix_float(x), escala_y.a_pix_float(y))
                     for x, y in puntos)
    ax, bx = tx
    ay, by = ty
    x_a, x_b = sorted((escala_x.inicio, escala_x.fin))
    y_a, y_b = sorted((escala_y.inicio, escala_y.fin))
    return tuple((min(x_b, max(x_a, ax + bx * x)), min(y_b, max(y_a, ay + by * y)))
                 for x, y in puntos)


def _extremos(puntos, minimo, maximo) -> tuple:
    """Los extremos de un conjunto de abscisas (o los dados ✓)."""
    valores = [x for x, _y in puntos]
    lo = minimo if minimo is not None else (min(valores) if valores else Decimal(0))
    hi = maximo if maximo is not None else (max(valores) if valores else Decimal(1))
    lo, hi = _dec(lo), _dec(hi)   # una curva diezmada trae float
    if hi <= lo:
        hi = lo + 1
    return lo, hi


def _escala_y(puntos, minimo, maximo, log, inicio, fin) -> _Escala:
    ys = [y for _x, y in puntos]
    lo = minimo if minimo is not None else (min(ys) if ys else Decimal(0))
    hi = maximo if maximo is not None else (max(ys) if ys else Decimal(1))
    if log:
        positivos = [y for y in ys if y > 0]
        lo = minimo if minimo is not None else (min(positivos) if positivos else Decimal(1))
        hi = maximo if maximo is not None else (max(positivos) if positivos else Decimal(10))
    lo, hi = _dec(lo), _dec(hi)   # una curva diezmada trae float
    if hi <= lo:
        hi = lo + 1
    return _Escala(lo, hi, inicio, fin, log)


def _marcas(escala: _Escala, cantidad: int = 5, factor=None) -> tuple:
    """Las marcas de un eje (posición en píxel y etiqueta ✓).

    Con ``factor`` (prefijo SI del eje, ola 33) el valor se escribe dividido
    por él; en escala log se conserva la escritura ``1eN``."""
    from academic_core.domain.circuits.circuits.prefijos_si import marca
    if cantidad < 2:
        cantidad = 2
    salida = []
    for i in range(cantidad):
        t = Decimal(i) / Decimal(cantidad - 1)
        if escala.log and escala.minimo > 0:
            # el píxel avanza en décadas, así que el valor de la marca también
            valor = escala.minimo * (escala.maximo / escala.minimo) ** t
        else:
            valor = escala.minimo + (escala.maximo - escala.minimo) * t
            if abs(valor) < (escala.maximo - escala.minimo) * Decimal("1e-12"):    # −2,4 + 9,599999999999999/4: es el cero, no −2,5e-17
                valor = Decimal(0)
        pix = escala.inicio + float(t) * (escala.fin - escala.inicio)
        texto = (marca(valor, factor) if factor is not None and not escala.log
                 else _etiqueta(valor, escala.log))
        salida.append((pix, texto))
    return tuple(salida)


def _rotulo_y_factor(escala: _Escala, etiqueta: str, unidad: str) -> tuple:
    """``(rótulo, factor)`` de un eje: sin unidad, la etiqueta tal cual y sin
    factor (comportamiento previo); en log, la unidad sin prefijo."""
    from academic_core.domain.circuits.circuits.prefijos_si import escala_eje, rotulo
    if not unidad:
        return etiqueta, None
    if escala.log:
        return rotulo(etiqueta, unidad), None
    factor, sufijo = escala_eje(escala.minimo, escala.maximo, unidad)
    return rotulo(etiqueta, sufijo), factor


def _etiqueta(valor: Decimal, log: bool) -> str:
    """La etiqueta de una marca: corta y sin decimales inútiles ✓."""
    if log:
        # las marcas salen de 10**x en coma flotante: 100 puede llegar como 99,999…
        exponente = math.log10(float(valor)) if valor > 0 else None
        if exponente is not None and abs(exponente - round(exponente)) < 1e-6:
            return f"1e{round(exponente)}"
        return f"{valor:.3g}"
    return f"{valor:.4g}"


def layout_plot(ejes: Ejes, curvas: tuple, cursores: tuple = (),
                marcadores: tuple = (), ancho: int = 640, alto: int = 360,
                margenes: tuple = (56, 16, 44, 56),
                rapidas: frozenset = frozenset(), flechas: tuple = ()) -> Trazo:
    """La geometría del gráfico: **sin Qt** ✓, determinista ✓.

    ``margenes`` es ``(izq, der, arriba, abajo)`` ✓ en píxeles ✓.
    """
    izq, der, arriba, abajo = margenes
    x0, y0 = float(izq), float(arriba)
    x1, y1 = float(ancho - der), float(alto - abajo)
    if x1 <= x0 or y1 <= y0:
        return Trazo(vacio=True)

    puntos_izq = [p for c in curvas if c.eje == "izq" for p in c.puntos]
    puntos_der = [p for c in curvas if c.eje == "der" for p in c.puntos]
    todos = puntos_izq + puntos_der
    if not todos:
        return Trazo(rect=(x0, y0, x1, y1), vacio=True)
    if puntos_der:  # las marcas y el rótulo de la derecha necesitan su margen
        x1 = float(ancho - max(der, 56))
        if x1 <= x0:
            return Trazo(vacio=True)

    x_lo, x_hi = _extremos([p for p in todos], ejes.x_min, ejes.x_max)
    escala_x = _Escala(x_lo, x_hi, x0, x1, ejes.x_log)
    escala_izq = _escala_y(puntos_izq, ejes.y_min, ejes.y_max, ejes.y_log, y1, y0)
    escala_der = _escala_y(puntos_der,
                           ejes.y_min if ejes.y_der_min is None else ejes.y_der_min,
                           ejes.y_max if ejes.y_der_max is None else ejes.y_der_max,
                           ejes.y_der_log, y1, y0)

    trazos = []
    for indice, curva in enumerate(curvas):
        escala = escala_izq if curva.eje == "izq" else escala_der
        if indice in rapidas:
            # curva diezmada: puntos en float, píxel en float (presentacional)
            trazos.append(_pixeles_float(escala_x, escala, curva.puntos))
            continue
        trazos.append(tuple((escala_x.a_pix(_dec(px)), escala.a_pix(_dec(py)))
                            for px, py in curva.puntos))
    tramos = []
    tx = _transformacion_float(escala_x)
    for indice, curva in enumerate(curvas):
        escala = escala_izq if curva.eje == "izq" else escala_der
        ty = _transformacion_float(escala)
        if tx is not None and ty is not None:
            ax, bx = tx
            ay, by = ty
            libres = [(ax + bx * float(px), ay + by * float(py)) for px, py in curva.puntos]
        else:
            libres = [(_pix_libre(escala_x, float(px)), _pix_libre(escala, float(py)))
                      for px, py in curva.puntos]
        if curva.estilo == "puntos":
            tramos.append(tuple((p,) for p in libres
                                if p[0] is not None and p[1] is not None
                                and x0 <= p[0] <= x1 and y0 <= p[1] <= y1))
        else:
            tramos.append(recorta_polilinea(libres, (x0, y0, x1, y1)))
    rot_x, f_x = _rotulo_y_factor(escala_x, ejes.etiqueta_x, ejes.unidad_x)
    rot_i, f_i = _rotulo_y_factor(escala_izq, ejes.etiqueta_izq, ejes.unidad_izq)
    rot_d, f_d = _rotulo_y_factor(escala_der, ejes.etiqueta_der, ejes.unidad_der)
    marcas_cursores = tuple((escala_x.a_pix(_dec(c.x)), c.etiqueta) for c in cursores)
    puntos_marcados = tuple((escala_x.a_pix(_dec(m.x)), escala_izq.a_pix(_dec(m.y)),
                             m.etiqueta) for m in marcadores)
    flechas_pix = []
    for f in flechas:
        px, py = escala_x.a_pix(_dec(f.x)), escala_izq.a_pix(_dec(f.y))
        qx = escala_x.a_pix(_dec(f.x) + _dec(f.dx))
        qy = escala_izq.a_pix(_dec(f.y) + _dec(f.dy))
        if (qx, qy) != (px, py):
            flechas_pix.append((px, py, math.atan2(qy - py, qx - px)))
    return Trazo(
        rect=(x0, y0, x1, y1),
        eje_x=(x_lo, x_hi),
        eje_izq=(escala_izq.minimo, escala_izq.maximo),
        eje_der=(escala_der.minimo, escala_der.maximo),
        trazos=tuple(trazos),
        marcas_x=_marcas(escala_x, factor=f_x),
        marcas_izq=_marcas(escala_izq, factor=f_i),
        marcas_der=_marcas(escala_der, factor=f_d) if puntos_der else _marcas(escala_der),
        cursores=marcas_cursores,
        marcadores=puntos_marcados,
        vacio=False,
        tramos=tuple(tramos),
        rotulo_x=rot_x,
        rotulo_izq=rot_i,
        rotulo_der=rot_d if puntos_der else "",
        flechas=tuple(flechas_pix),
    )


#: A partir de cuántos puntos una curva se diezma al pintar (§8.9.3).
UMBRAL_DIEZMADO = 4096


class PiramideMinMax:
    """Diezmado **min-max** de una curva de abscisas no decrecientes (§8.9.3).

    Se construye una vez por curva: el nivel ``k`` guarda, por bloques de
    ``2^k`` muestras, el índice del mínimo y del máximo de ``y``. Una consulta
    elige el nivel cuyo bloque mide **como mucho una columna** de píxel y
    recorre solo los bloques visibles, así que su coste depende de las
    columnas, no de las muestras.

    Garantía (la que prueban las pruebas): de cada bloque visible se conservan
    su mínimo y su máximo **exactos** (son muestras originales), en el orden
    en que aparecen, y además la primera y la última muestra visibles y una
    vecina a cada lado (la línea entra y sale del área). Con un bloque de a lo
    sumo una columna, el extremo de cada columna aparece en esa columna o en
    la contigua. No es exacto a nivel de subpíxel; tampoco hace falta.

    Sin Qt: geometría pura en ``float`` (presentacional, como el píxel).
    """

    def __init__(self, xs, ys):
        if len(xs) != len(ys):
            raise ValueError("xs e ys de distinta longitud")
        self.xs = array("d", xs)
        self.ys = array("d", ys)
        n = len(self.xs)
        for i in range(1, n):
            if self.xs[i] < self.xs[i - 1]:
                raise ValueError("abscisas decrecientes: no se diezma")
        self.niveles = []      # [(tamaño, idx_min, idx_max)]
        ys_ = self.ys
        prev_min = array("q", range(n))
        prev_max = prev_min
        tam = 1
        while len(prev_min) > 1:
            m = len(prev_min)
            nmin, nmax = array("q"), array("q")
            for j in range(0, m - 1, 2):
                a, b = prev_min[j], prev_min[j + 1]
                nmin.append(a if ys_[a] <= ys_[b] else b)
                a, b = prev_max[j], prev_max[j + 1]
                nmax.append(a if ys_[a] >= ys_[b] else b)
            if m % 2:
                nmin.append(prev_min[-1])
                nmax.append(prev_max[-1])
            tam *= 2
            self.niveles.append((tam, nmin, nmax))
            prev_min, prev_max = nmin, nmax

    def __len__(self):
        return len(self.xs)

    def consulta(self, x_lo: float, x_hi: float, columnas: int,
                 log: bool = False) -> list:
        """Los índices a pintar en ``[x_lo, x_hi]`` con ``columnas`` píxeles.

        Se parte del nivel cuyo bloque tiene como mucho las muestras de una
        columna; un bloque que en **abscisas** mide más de una columna (paso
        irregular) o que corta el borde del área se baja a sus dos hijos,
        hasta llegar a muestras sueltas. Con ``log`` las columnas son
        uniformes en log10 x.
        """
        n = len(self.xs)
        if n == 0 or x_hi < x_lo:
            return []
        i0 = bisect_left(self.xs, x_lo)
        i1 = bisect_right(self.xs, x_hi)          # visibles: [i0, i1)
        a = max(0, i0 - 1)
        b = min(n, i1 + 1)
        visibles = i1 - i0
        columnas = max(1, int(columnas))
        if visibles <= 4 * columnas:
            return list(range(a, b))
        xs = self.xs
        if log:
            if x_lo <= 0:
                return list(range(a, b))
            ancho_col = (math.log10(x_hi) - math.log10(x_lo)) / columnas

            def mide(lo_i, hi_i):
                return math.log10(xs[hi_i]) - math.log10(xs[lo_i])
        else:
            ancho_col = (x_hi - x_lo) / columnas

            def mide(lo_i, hi_i):
                return xs[hi_i] - xs[lo_i]
        por_columna = visibles / columnas
        nivel = -1
        for k, (t, _nmin, _nmax) in enumerate(self.niveles):
            if t > por_columna:
                break
            nivel = k
        elegidos = {a, b - 1, i0, i1 - 1}
        if nivel < 0:
            return sorted(set(range(a, b)))
        tam = self.niveles[nivel][0]
        pila = [(nivel, j) for j in range((i1 - 1) // tam, i0 // tam - 1, -1)]
        while pila:
            k, j = pila.pop()
            if k < 0:                              # una muestra suelta
                if i0 <= j < i1:
                    elegidos.add(j)
                continue
            t, nmin, nmax = self.niveles[k]
            lo_j, hi_j = j * t, min(n, (j + 1) * t)
            if hi_j <= i0 or lo_j >= i1:
                continue
            if lo_j >= i0 and hi_j <= i1 and mide(lo_j, hi_j - 1) <= ancho_col:
                elegidos.add(nmin[j])
                elegidos.add(nmax[j])
                continue
            # hijos (el impar puede no existir al final)
            hijos = (2 * j, 2 * j + 1)
            for h in reversed(hijos):
                if k == 0:
                    if h < n:
                        pila.append((-1, h))
                elif h < len(self.niveles[k - 1][1]):
                    pila.append((k - 1, h))
        return sorted(elegidos)


def rango_visible(base_lo: float, base_hi: float, zoom: float,
                  desplazamiento: float, log: bool = False) -> tuple:
    """El tramo de abscisas que se ve con ese zoom y desplazamiento.

    ``desplazamiento`` va en fracciones del tramo base; el zoom divide el
    ancho alrededor del centro desplazado. En escala log se hace en log10.
    """
    if log:
        if base_lo <= 0 or base_hi <= 0:
            return base_lo, base_hi
        lo, hi = math.log10(base_lo), math.log10(base_hi)
    else:
        lo, hi = base_lo, base_hi
    ancho = hi - lo
    centro = (lo + hi) / 2 + desplazamiento * ancho
    medio = ancho / (2 * zoom)
    lo, hi = centro - medio, centro + medio
    if log:
        return 10 ** lo, 10 ** hi
    return lo, hi


def zoom_para(base_lo: float, base_hi: float, lo: float, hi: float,
              log: bool = False) -> tuple:
    """El ``(zoom, desplazamiento)`` con el que :func:`rango_visible` da
    ``(lo, hi)`` desde la base: la inversa, para el zoom por rectángulo."""
    if log:
        if min(base_lo, base_hi, lo, hi) <= 0:
            raise ValueError("escala log: los extremos tienen que ser positivos")
        base_lo, base_hi = math.log10(base_lo), math.log10(base_hi)
        lo, hi = math.log10(lo), math.log10(hi)
    if hi < lo:
        lo, hi = hi, lo
    ancho_base, ancho = base_hi - base_lo, hi - lo
    if ancho_base <= 0 or ancho <= 0:
        raise ValueError("tramo vacío")
    zoom = ancho_base / ancho
    desplazamiento = ((lo + hi) / 2 - (base_lo + base_hi) / 2) / ancho_base
    return zoom, desplazamiento


def _cifra(v: float, unidad: str = "") -> str:
    """Una cifra corta para leer en voz alta (4 significativas, coma decimal)."""
    texto = f"{v:.4g}".replace("e+0", "e").replace("e+", "e").replace("e-0", "e-")
    texto = texto.replace(".", ",").replace("-", "−")
    return f"{texto} {unidad}".strip()


def resumen_verbal(ejes, curvas, max_curvas: int = 6, piramides: dict | None = None) -> str:
    """CI-16 A7: lo que dice la gráfica en una o dos frases, para el lector de pantalla.

    Por curva: cuántos puntos, de dónde a dónde va x y entre qué valores se mueve y, con la
    abscisa de su máximo. Una curva sin puntos o con valores no finitos lo dice. No sustituye a
    la tabla de datos (que da todos los valores), la resume.
    """
    curvas = tuple(curvas)
    eje_x = ejes.etiqueta_x or "x"
    eje_y = ejes.etiqueta_izq or "y"
    if not curvas:
        return f"Gráfica de {eje_y} frente a {eje_x}, sin curvas."
    plural = "s" if len(curvas) != 1 else ""
    partes = [f"Gráfica de {eje_y} frente a {eje_x}: {len(curvas)} curva{plural}."]
    for indice, curva in enumerate(curvas[:max_curvas]):
        unidad_y = ejes.unidad_der if curva.eje == "der" else ejes.unidad_izq
        piramide = (piramides or {}).get(indice)
        if piramide is not None and all(map(math.isfinite, (min(piramide.ys), max(piramide.ys),
                                                            piramide.xs[0], piramide.xs[-1]))):
            xs, ys = piramide.xs, piramide.ys       # ya en float (diezmado): no se repite
        else:
            xs, ys = array("d"), array("d")
            for x, y in curva.puntos:
                try:
                    fx, fy = float(x), float(y)
                except (TypeError, ValueError, ArithmeticError):
                    continue
                if math.isfinite(fx) and math.isfinite(fy):
                    xs.append(fx)
                    ys.append(fy)
        nombre = curva.nombre or "sin nombre"
        if not xs:
            partes.append(f"«{nombre}»: sin puntos que dibujar.")
            continue
        y_max = max(ys)
        i_max = ys.index(y_max)
        omitidos = len(curva.puntos) - len(xs)
        partes.append(
            f"«{nombre}»: {len(xs)} puntos, {eje_x} de {_cifra(min(xs), ejes.unidad_x)} a "
            f"{_cifra(max(xs), ejes.unidad_x)}; valores entre {_cifra(min(ys), unidad_y)} y "
            f"{_cifra(y_max, unidad_y)}, máximo en {eje_x} = "
            f"{_cifra(xs[i_max], ejes.unidad_x)}" + (f"; {omitidos} puntos sin valor."
                                                       if omitidos else "."))
    if len(curvas) > max_curvas:
        partes.append(f"Y {len(curvas) - max_curvas} curvas más (todas en la tabla de datos).")
    return " ".join(partes)


class PlotWidget(QWidget):
    """El widget del núcleo de gráficas: pinta, hace zoom/pan y cambia la escala."""

    #: CI-7 ola 38 (§8.9.3): la vista horizontal ``(lo, hi)`` cambió (zoom, pan
    #: o reinicio) por una acción del usuario; sirve para enlazar gráficas.
    vista_cambiada = Signal(object)
    #: CI-7 ola 39 (§8.9.3): un clic (sin arrastrar) sobre una curva: índice y nombre.
    curva_elegida = Signal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ejes = Ejes()
        self.curvas: tuple = ()
        self.cursores: tuple = ()
        self.marcadores: tuple = ()
        self.flechas: tuple = ()
        self.curva_resaltada: int | None = None
        self._pulsado = None           # (x, y) de la pulsación, para distinguir clic de arrastre
        self._movido = 0.0
        self.zoom = 1.0
        self.desplazamiento = 0.0
        # CI-7 ola 31 (§8.9.3): zoom vertical y por rectángulo
        self.zoom_y = 1.0
        self.desplazamiento_y = 0.0
        self._rectangulo = None        # ((x0, y0), (x1, y1)) mientras se arrastra
        self._cache_base_y = None
        self._piramides: dict = {}     # índice de curva -> PiramideMinMax
        self._base_x: tuple | None = None
        self._arrastre = None
        self.setMinimumHeight(220)
        self.setAccessibleName("Gráfica")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # La lectura del trazador (el cursor que lee la curva ✓) ✓.
        self.etiqueta_lectura = QLabel("")
        self.etiqueta_lectura.setWordWrap(True)
        self.etiqueta_lectura.setAccessibleName("Lectura del trazador")
        self.etiqueta_lectura.setObjectName("CardStatus")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(2)
        # el propio widget pinta el área de la gráfica: el layout solo coloca
        # la lectura **debajo** (antes se añadía el widget a su propio layout,
        # Qt lo rehusaba con un aviso y la lectura ocupaba toda la gráfica)
        raiz.addStretch(1)
        raiz.addWidget(self.etiqueta_lectura)

    # -- datos ---------------------------------------------------------------
    def fijar(self, ejes: Ejes, curvas, cursores: tuple = (),
              marcadores: tuple = (), flechas: tuple = ()) -> None:
        """Fija los datos y repinta ✓."""
        self.ejes = ejes
        self.curvas = tuple(curvas)
        self.cursores = tuple(cursores)
        self.marcadores = tuple(marcadores)
        self.flechas = tuple(flechas)
        if self.curva_resaltada is not None and self.curva_resaltada >= len(self.curvas):
            self.curva_resaltada = None
        self._cache_base_y = None
        self._prepara_diezmado()
        self._actualiza_lectura()
        # CI-16 A7: además de la tabla de datos, un resumen que lee el lector de pantalla
        self.setAccessibleDescription(resumen_verbal(self.ejes, self.curvas,
                                                     piramides=self._piramides))
        self.update()

    def _prepara_diezmado(self) -> None:
        """Pirámide min-max de cada curva grande con abscisas crecientes."""
        self._piramides = {}
        lo = hi = None
        for indice, curva in enumerate(self.curvas):
            pts = curva.puntos
            if not pts:
                continue
            if len(pts) > UMBRAL_DIEZMADO:
                try:
                    self._piramides[indice] = PiramideMinMax(
                        [float(x) for x, _y in pts], [float(y) for _x, y in pts])
                except ValueError:
                    pass  # abscisas no monótonas (Nyquist, X-Y): sin diezmar
            piramide = self._piramides.get(indice)
            if piramide is not None:
                c_lo, c_hi = piramide.xs[0], piramide.xs[-1]
            else:
                xs = [float(x) for x, _y in pts]
                c_lo, c_hi = min(xs), max(xs)
            lo = c_lo if lo is None else min(lo, c_lo)
            hi = c_hi if hi is None else max(hi, c_hi)
        self._base_x = None if lo is None else (lo, hi)

    def _actualiza_lectura(self) -> None:
        """Refresca la lectura del trazador ✓."""
        self.etiqueta_lectura.setText(self.lectura_del_trazador())

    # -- zoom y pan ---------------------------------------------------------
    def rueda(self, delta: int) -> None:
        """La rueda hace zoom (el factor se acota ✓)."""
        factor = 1.2 if delta > 0 else (1 / 1.2)
        self.zoom = min(20.0, max(0.05, self.zoom * factor))
        self.update()
        self._notifica_vista()

    def desplazar(self, dx: float) -> None:
        """El arrastre de ``dx`` píxeles desplaza la gráfica lo mismo."""
        ancho = max(1.0, float(self.width() - 72))
        self.desplazamiento -= dx / ancho / self.zoom
        self.update()
        self._notifica_vista()

    def _notifica_vista(self) -> None:
        self.vista_cambiada.emit(self.vista_x())

    def fijar_vista_x(self, zoom: float, desplazamiento: float) -> None:
        """Copia el zoom y el desplazamiento horizontales de otra gráfica
        (sin avisar: lo usa el enlace de vistas, para no entrar en bucle)."""
        self.zoom, self.desplazamiento = zoom, desplazamiento
        self.update()

    def rueda_y(self, delta: int) -> None:
        """Zoom vertical (Ctrl + rueda, Ctrl + «+»/«−»), acotado como el horizontal."""
        factor = 1.2 if delta > 0 else (1 / 1.2)
        self.zoom_y = min(1e6, max(0.05, self.zoom_y * factor))
        self.update()

    def desplazar_y(self, dy: float) -> None:
        """Desplaza la vista ``dy`` píxeles hacia arriba (↑) o abajo (↓)."""
        alto = max(1.0, float(self.height() - 100))
        self.desplazamiento_y += dy / alto / self.zoom_y
        self.update()

    def _base_y(self, ejes) -> tuple:
        """Los rangos de los dos ejes verticales sin zoom vertical.

        No dependen del zoom horizontal (la escala y usa todas las muestras),
        así que se calculan una vez por ``fijar`` y por límites de los ejes:
        con 10⁶ puntos rehacerlos en cada fotograma costaría segundos."""
        clave = (ejes.y_min, ejes.y_max, ejes.y_der_min, ejes.y_der_max,
                 ejes.y_log, ejes.y_der_log)
        if self._cache_base_y is not None and self._cache_base_y[0] == clave:
            return self._cache_base_y[1]
        rangos = []
        for lado, lo_fijo, hi_fijo, log in (
                ("izq", ejes.y_min, ejes.y_max, ejes.y_log),
                ("der", ejes.y_min if ejes.y_der_min is None else ejes.y_der_min,
                 ejes.y_max if ejes.y_der_max is None else ejes.y_der_max, ejes.y_der_log)):
            ys = []
            for indice, curva in enumerate(self.curvas):
                if curva.eje != lado:
                    continue
                piramide = self._piramides.get(indice)
                ys.extend(piramide.ys if piramide is not None
                          else (float(y) for _x, y in curva.puntos))
            if not ys:
                rangos.append(())
                continue
            if log:
                ys = [y for y in ys if y > 0] or [1.0, 10.0]
            lo = float(lo_fijo) if lo_fijo is not None else min(ys)
            hi = float(hi_fijo) if hi_fijo is not None else max(ys)
            if hi <= lo:
                hi = lo + 1
            rangos.append((lo, hi))
        self._cache_base_y = (clave, tuple(rangos))
        return self._cache_base_y[1]

    def zoom_rectangulo(self, px0: float, py0: float, px1: float, py1: float) -> bool:
        """Encuadra el rectángulo de píxeles dado (Mayús + arrastre).

        Devuelve ``False`` y no cambia nada si el rectángulo es menor de 4 px
        por lado o cae fuera del área de dibujo."""
        trazo = self.trazo()
        if trazo.vacio or abs(px1 - px0) < 4 or abs(py1 - py0) < 4:
            return False
        x0, y0, x1, y1 = trazo.rect
        px0, px1 = sorted((max(x0, min(x1, px0)), max(x0, min(x1, px1))))
        py0, py1 = sorted((max(y0, min(y1, py0)), max(y0, min(y1, py1))))
        if px1 - px0 < 4 or py1 - py0 < 4:
            return False

        def a_dato(pix, ini, fin, lo, hi, log):
            t = (pix - ini) / (fin - ini)
            lo, hi = float(lo), float(hi)
            if log and lo > 0 and hi > 0:
                return 10 ** (math.log10(lo) + t * (math.log10(hi) - math.log10(lo)))
            return lo + t * (hi - lo)

        xs = [a_dato(p, x0, x1, *trazo.eje_x, self.ejes.x_log) for p in (px0, px1)]
        # en y, el píxel crece hacia abajo: y1 es el mínimo
        fy = [a_dato(p, y1, y0, *trazo.eje_izq, self.ejes.y_log) for p in (py1, py0)]
        lo_x, hi_x = self._base_x_vista()
        try:
            zoom, desp = zoom_para(lo_x, hi_x, xs[0], xs[1], self.ejes.x_log)
            b_izq, _b_der = self._base_y(self._ejes_con_x())
            zoom_y, desp_y = zoom_para(float(b_izq[0]), float(b_izq[1]), fy[0], fy[1],
                                       self.ejes.y_log)
        except ValueError:
            return False
        self.zoom, self.desplazamiento = min(1e6, zoom), desp
        self.zoom_y, self.desplazamiento_y = min(1e6, zoom_y), desp_y
        self.update()
        self._notifica_vista()
        return True
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802 — Qt override
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.rueda_y(event.angleDelta().y())
        else:
            self.rueda(event.angleDelta().y())
        event.accept()

    def curva_en(self, px: float, py: float, radio: float = 8.0):
        """Índice de la curva más cercana al píxel ``(px, py)`` si está a menos
        de ``radio`` píxeles de su trazo, o ``None`` (CI-7 ola 39). Mide contra
        las polilíneas ya recortadas que se pintan."""
        trazo = self.trazo()
        mejor, dist = None, radio
        for i, trozos in enumerate(trazo.tramos):
            for t in trozos:
                pares = list(zip(t, t[1:])) or [(t[0], t[0])]
                for (ax, ay), (bx, by) in pares:
                    dx, dy = bx - ax, by - ay
                    largo2 = dx * dx + dy * dy
                    u = 0.0 if largo2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / largo2))
                    d = math.hypot(px - (ax + u * dx), py - (ay + u * dy))
                    if d <= dist:
                        mejor, dist = i, d
        return mejor

    def resalta_curva(self, indice) -> None:
        """Pinta más gruesa la curva ``indice`` (``None`` la quita; fuera de
        rango se ignora)."""
        if indice is not None and not 0 <= indice < len(self.curvas):
            return
        self.curva_resaltada = indice
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                p = event.position()
                self._rectangulo = ((p.x(), p.y()), (p.x(), p.y()))
                self._pulsado = None
            else:
                self._arrastre = event.position().x()
                self._pulsado = (event.position().x(), event.position().y())
                self._movido = 0.0
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt override
        if self._rectangulo is not None:
            p = event.position()
            self._rectangulo = (self._rectangulo[0], (p.x(), p.y()))
            self.update()
        elif self._arrastre is not None:
            x = event.position().x()
            self._movido += abs(x - self._arrastre)
            if self._pulsado is not None:
                self._movido = max(self._movido, math.hypot(event.position().x() - self._pulsado[0],
                                                            event.position().y() - self._pulsado[1]))
            self.desplazar(x - self._arrastre)
            self._arrastre = x
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 — Qt override
        if (self._pulsado is not None and self._movido < 3.0
                and event.button() == Qt.MouseButton.LeftButton):
            hit = self.curva_en(*self._pulsado)
            self._pulsado = None
            if hit is not None:
                self.resalta_curva(hit)
                self.curva_elegida.emit(hit, self.curvas[hit].nombre)
        self._pulsado = None
        if self._rectangulo is not None:
            (ax, ay), (bx, by) = self._rectangulo
            self._rectangulo = None
            if not self.zoom_rectangulo(ax, ay, bx, by):
                self.update()
        self._arrastre = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 — Qt override
        self.reiniciar_vista()
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 — Qt override
        """Teclado (§17.7): + y − hacen zoom, flechas desplazan, 0 reinicia;
        con Ctrl, + y − hacen el zoom vertical, y ↑/↓ desplazan en vertical."""
        tecla = event.key()
        control = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if control and tecla in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.rueda_y(1)
        elif control and tecla == Qt.Key.Key_Minus:
            self.rueda_y(-1)
        elif tecla == Qt.Key.Key_Up:
            self.desplazar_y(40)
        elif tecla == Qt.Key.Key_Down:
            self.desplazar_y(-40)
        elif tecla in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.rueda(1)
        elif tecla == Qt.Key.Key_Minus:
            self.rueda(-1)
        elif tecla == Qt.Key.Key_Left:
            self.desplazar(40)
        elif tecla == Qt.Key.Key_Right:
            self.desplazar(-40)
        elif tecla == Qt.Key.Key_0:
            self.reiniciar_vista()
        else:
            super().keyPressEvent(event)

    def reiniciar_vista(self) -> None:
        """Vuelve al encuadre inicial ✓."""
        self.zoom = 1.0
        self.desplazamiento = 0.0
        self.zoom_y = 1.0
        self.desplazamiento_y = 0.0
        self.update()
        self._notifica_vista()

    # -- pintado -------------------------------------------------------------
    def _base_x_vista(self) -> tuple:
        """El tramo de abscisas sin zoom (con los límites fijados en los ejes)."""
        lo, hi = self._base_x
        if self.ejes.x_min is not None:
            lo = float(self.ejes.x_min)
        if self.ejes.x_max is not None:
            hi = float(self.ejes.x_max)
        if hi <= lo:
            hi = lo + 1
        return lo, hi

    def vista_x(self):
        """El tramo de abscisas visible ``(lo, hi)`` en float, o ``None``."""
        if self._base_x is None:
            return None
        lo, hi = self._base_x_vista()
        if self.zoom == 1.0 and self.desplazamiento == 0.0:
            return lo, hi
        return rango_visible(lo, hi, self.zoom, self.desplazamiento,
                             self.ejes.x_log)

    def curvas_visibles(self, columnas: int) -> tuple:
        """Las curvas que se pintan: las grandes, diezmadas al tramo visible."""
        if not self._piramides:
            return self.curvas
        vista = self.vista_x()
        salida = []
        for indice, curva in enumerate(self.curvas):
            piramide = self._piramides.get(indice)
            if piramide is None or vista is None:
                salida.append(curva)
                continue
            idx = piramide.consulta(vista[0], vista[1], columnas,
                                    self.ejes.x_log)
            xs, ys = piramide.xs, piramide.ys
            salida.append(Curva(curva.nombre, tuple((xs[i], ys[i]) for i in idx),
                                curva.eje, curva.estilo, curva.color))
        return tuple(salida)

    def _ejes_con_x(self):
        ejes = self.ejes
        if (self.zoom != 1.0 or self.desplazamiento != 0.0) and self._base_x:
            lo, hi = self.vista_x()
            from dataclasses import replace as _replace
            ejes = _replace(ejes, x_min=Decimal(repr(lo)), x_max=Decimal(repr(hi)))
        return ejes

    def _ejes_vista(self):
        """Los ejes con el zoom horizontal y el vertical aplicados."""
        ejes = self._ejes_con_x()
        if (self.zoom_y == 1.0 and self.desplazamiento_y == 0.0) or not self.curvas:
            return ejes
        from dataclasses import replace as _replace
        b_izq, b_der = self._base_y(ejes)
        cambios = {}
        for clave_lo, clave_hi, base, log in (("y_min", "y_max", b_izq, ejes.y_log),
                                              ("y_der_min", "y_der_max", b_der,
                                               ejes.y_der_log)):
            if not base:
                continue
            lo, hi = rango_visible(float(base[0]), float(base[1]), self.zoom_y,
                                   self.desplazamiento_y, log)
            cambios[clave_lo], cambios[clave_hi] = Decimal(repr(lo)), Decimal(repr(hi))
        return _replace(ejes, **cambios)

    def etiquetas_directas(self, trazo, x0, y0, x1, y1) -> list:
        """CI-16 A9: [(nombre, (x, y), color)] de las curvas dibujadas, si hay más de una.

        Cada nombre va a la izquierda del último punto visible de su curva, dentro del área
        de dibujo; si dos se pisan en vertical, la siguiente baja una línea.
        """
        dibujadas = []
        for indice, curva in enumerate(self.curvas):
            trozos = trazo.tramos[indice] if indice < len(trazo.tramos) else ()
            ultimo = next((t[-1] for t in reversed(trozos) if t), None)
            if ultimo is None or not curva.nombre:
                continue
            if isinstance(ultimo[0], tuple):                 # «puntos»: ((x, y),)
                ultimo = ultimo[0]
            dibujadas.append((indice, curva, ultimo))
        if len(dibujadas) < 2:
            return []
        alto_linea, ocupadas, salida = 13.0, [], []
        for indice, curva, (px, py) in sorted(dibujadas, key=lambda d: d[2][1]):
            texto = curva.nombre if len(curva.nombre) <= 28 else curva.nombre[:27] + "…"
            ancho = 6.5 * len(texto)
            x = min(max(x0 + 2, px - ancho - 4), x1 - ancho - 2)
            base = min(max(y0 + alto_linea, py - 4), y1 - 2)
            y = base
            for k in range(1, 2 * len(dibujadas) + 2):     # el hueco libre más cercano
                if not any(abs(y - o) < alto_linea for o in ocupadas):
                    break
                paso = alto_linea * ((k + 1) // 2) * (1 if k % 2 else -1)
                y = min(max(y0 + alto_linea, base + paso), y1 - 2)
            ocupadas.append(y)
            salida.append((texto, (x, y), curva.color or COLORES[indice % len(COLORES)]))
        return salida

    def trazo(self) -> Trazo:
        """La geometría actual (la misma que se pinta), con zoom, pan y diezmado."""
        ancho, alto = max(1, self.width()), max(1, self.height())
        ejes = self._ejes_vista()
        return layout_plot(ejes, self.curvas_visibles(max(1, ancho - 72)),
                           self.cursores, self.marcadores, ancho, alto,
                           rapidas=frozenset(self._piramides), flechas=self.flechas)

    def paintEvent(self, event) -> None:  # noqa: N802 — Qt override
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        trazo = self.trazo()
        if trazo.vacio:
            pintor.end()
            return
        x0, y0, x1, y1 = trazo.rect
        fondo = color_de("card")
        pintor.fillRect(self.rect(), fondo)
        # el marco del area de dibujo
        pintor.setPen(QPen(color_de("hairline"), 1))
        pintor.drawRect(QRectF(x0, y0, x1 - x0, y1 - y0))
        # las marcas de los ejes
        pintor.setPen(QPen(color_de("secondary"), 1))
        for pix, etiqueta in trazo.marcas_x:
            pintor.drawLine(QPointF(pix, y0), QPointF(pix, y1))
            pintor.drawText(QPointF(pix, y1 + 16), etiqueta)
        for pix, etiqueta in trazo.marcas_izq:
            pintor.drawText(QPointF(x0 - 6, pix + 4), etiqueta)
        for pix, etiqueta in trazo.marcas_der:
            pintor.drawText(QPointF(x1 + 6, pix + 4), etiqueta)
        # los rótulos de los ejes (§8.9.3: «magnitud (unidad)»; antes no se pintaban)
        if trazo.rotulo_x:
            pintor.drawText(QPointF((x0 + x1) / 2 - 4 * len(trazo.rotulo_x), y1 + 34),
                            trazo.rotulo_x)
        for texto, x_txt, angulo in ((trazo.rotulo_izq, 14.0, -90.0),
                                     (trazo.rotulo_der, float(self.width()) - 6, 90.0)):
            if texto:
                pintor.save()
                pintor.translate(x_txt, (y0 + y1) / 2)
                pintor.rotate(angulo)
                pintor.drawText(QPointF(-4 * len(texto), 0), texto)
                pintor.restore()
        # las curvas, con su estilo (el color no es la unica senal ✓),
        # recortadas al área de dibujo (con zoom se salían a los márgenes)
        pintor.save()
        pintor.setClipRect(QRectF(x0, y0, x1 - x0, y1 - y0))
        for indice, curva in enumerate(self.curvas):
            trozos = trazo.tramos[indice] if indice < len(trazo.tramos) else ()
            if not trozos:
                continue
            color = color_de(curva.color or COLORES[indice % len(COLORES)])
            pincel = QPen(color, 4 if indice == self.curva_resaltada else 2)
            if curva.estilo == "discontinua":
                pincel.setStyle(Qt.PenStyle.DashLine)
            elif curva.estilo == "punteada":
                pincel.setStyle(Qt.PenStyle.DotLine)
            pintor.setPen(pincel)
            if curva.estilo == "puntos":
                for (px, py), in trozos:
                    pintor.drawEllipse(QPointF(px, py), 2.5, 2.5)
                continue
            if indice in self._piramides and curva.estilo == "continua":
                # curva diezmada continua: envolvente por columnas (§8.9.3)
                rectangulos = []
                for puntos in trozos:
                    for c, (lo, hi) in columnas_de_polilinea(puntos).items():
                        a, b = math.floor(lo), math.floor(hi)
                        rectangulos.append(QRect(c, a, 1, b - a + 1))
                pintor.save()
                pintor.setRenderHint(QPainter.RenderHint.Antialiasing, False)
                pintor.setPen(Qt.PenStyle.NoPen)
                pintor.setBrush(color)
                pintor.drawRects(rectangulos)
                pintor.restore()
                continue
            for puntos in trozos:
                poligono = QPolygonF([QPointF(px, py) for px, py in puntos])
                if indice in self._piramides:
                    # curva diezmada (§8.9.3): miles de tramos casi verticales;
                    # el antialias y el trazo de 2 px de Qt cuestan ~10× más
                    # que la geometría, así que se pinta a 1 px sin antialias
                    pincel.setWidth(1)
                    pintor.setPen(pincel)
                    pintor.setRenderHint(QPainter.RenderHint.Antialiasing, False)
                    pintor.drawPolyline(poligono)
                    pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                else:
                    pintor.drawPolyline(poligono)
        # CI-16 A9: con más de una curva, cada una lleva su nombre junto a su último punto
        # visible (etiqueta directa): el color y el trazo no son las únicas señales
        for texto, (px, py), color in self.etiquetas_directas(trazo, x0, y0, x1, y1):
            pintor.setPen(QPen(color_de(color), 1))
            pintor.drawText(QPointF(px, py), texto)
        pintor.restore()
        # el rectángulo del zoom mientras se arrastra (Mayús + arrastre)
        if self._rectangulo is not None:
            (ax, ay), (bx, by) = self._rectangulo
            pintor.setPen(QPen(color_de("secondary"), 1, Qt.PenStyle.DashLine))
            pintor.drawRect(QRectF(min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)))
        # los cursores
        pintor.setPen(QPen(color_de("warning_ink"), 1, Qt.PenStyle.DashLine))
        for pix, etiqueta in trazo.cursores:
            pintor.drawLine(QPointF(pix, y0), QPointF(pix, y1))
            if etiqueta:
                pintor.drawText(QPointF(pix + 4, y0 + 14), etiqueta)
        # CI-7 ola 39: flechas de sentido (un triángulo orientado)
        pintor.setPen(QPen(color_de("ink"), 1))
        pintor.setBrush(color_de("ink"))
        for fx, fy, ang in trazo.flechas:
            pintor.save()
            pintor.translate(fx, fy)
            pintor.rotate(math.degrees(ang))
            pintor.drawPolygon(QPolygonF([QPointF(7, 0), QPointF(-5, 4), QPointF(-5, -4)]))
            pintor.restore()
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        # los marcadores nombrados: una cruz y su etiqueta ✓
        pintor.setPen(QPen(color_de("error_ink"), 2))
        for px, py, etiqueta in trazo.marcadores:
            pintor.drawLine(QPointF(px - 5, py), QPointF(px + 5, py))
            pintor.drawLine(QPointF(px, py - 5), QPointF(px, py + 5))
            if etiqueta:
                pintor.drawText(QPointF(px + 8, py - 6), etiqueta)
        pintor.end()

    # -- el trazador: la lectura bajo el cursor -------------------------------
    def valor_en(self, x: Decimal):
        """El valor de la curva en esa abscisa ✓ (el *trazador* ✓).

        Devuelve ``(valor, nombre_curva)`` ✓ con la **interpolacion lineal**
        entre las muestras vecinas ✓ (o ``(None, "")`` si no hay curva ahi ✓).
        """
        if not self.curvas:
            return None, ""
        objetivo = Decimal(str(x))
        for indice, curva in enumerate(self.curvas):
            puntos = sorted(curva.puntos, key=lambda p: p[0])
            if not puntos:
                continue
            if objetivo < puntos[0][0] or objetivo > puntos[-1][0]:
                continue
            for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):
                if x0 <= objetivo <= x1:
                    if x1 == x0:
                        return y0, curva.nombre
                    t = (objetivo - x0) / (x1 - x0)
                    return y0 + t * (y1 - y0), curva.nombre
        return None, ""

    def lectura_del_trazador(self):
        """La lectura del trazador en texto ✓ (o el aviso de que no hay ✓)."""
        cursores = self.cursores
        if not cursores:
            return "sin cursor: ponlo para leer la curva"
        x = cursores[0].x
        valor, nombre = self.valor_en(x)
        if valor is None:
            return f"en x = {x} no hay ninguna curva"
        return f"x = {x} · {nombre} = {valor}"

    # -- accesibilidad -------------------------------------------------------
    def tabla_datos(self) -> "TablaDatos":
        """La **tabla de datos** equivalente (§17.7 ✓): los valores en texto ✓.

        Es una tabla **virtual** (ola 16 de CI-7): las filas no se crean, se
        formatean cuando la vista las pide, así que una curva de 10⁶ puntos
        cuesta lo mismo de construir que una de 10. Tiene una fila por punto,
        sin diezmar: la tabla es la vía exacta a los datos.
        """
        return TablaDatos(self.curvas)

    # -- exportacion ---------------------------------------------------------
    def a_csv(self) -> str:
        """Los datos en CSV (§17.5 ✓): la exportacion sin perdidas ✓.

        Con el modulo `csv` (comillas cuando hacen falta): antes una curva con
        una coma en el nombre («V(out), medida») partia la fila en cuatro."""
        import csv
        import io

        from academic_core.domain.circuits.circuits.sim_csv import celda_segura
        salida = io.StringIO()
        escritor = csv.writer(salida, lineterminator="\n")
        escritor.writerow(("x", "curva", "y"))
        for curva in self.curvas:
            for px, py in curva.puntos:
                escritor.writerow((str(px), celda_segura(curva.nombre), str(py)))
        return salida.getvalue().rstrip("\n")

    def a_png(self) -> bytes:
        """La imagen en PNG (§17.5 ✓)."""
        from PySide6.QtCore import QBuffer
        imagen = self.grab().toImage()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        imagen.save(buffer, "PNG")
        return bytes(buffer.data())

    def a_svg(self) -> bytes:
        """La imagen en SVG (§17.5 ✓)."""
        from PySide6.QtCore import QBuffer
        from PySide6.QtSvg import QSvgGenerator
        generador = QSvgGenerator()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        generador.setOutputDevice(buffer)
        generador.setSize(self.size())
        pintor = QPainter(generador)
        try:
            self.render(pintor, QPoint(0, 0))
        finally:
            pintor.end()
        return bytes(buffer.data())

    def a_pdf(self) -> bytes:
        """La gráfica en PDF vectorial (§8.9.3), una página del tamaño del widget."""
        from PySide6.QtCore import QBuffer, QMarginsF, QSizeF
        from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        escritor = QPdfWriter(buffer)
        escritor.setResolution(96)
        ancho, alto = max(self.width(), 1), max(self.height(), 1)
        escritor.setPageLayout(QPageLayout(
            QPageSize(QSizeF(ancho * 72 / 96, alto * 72 / 96), QPageSize.Unit.Point),
            QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
        escritor.setTitle(self.accessibleName() or "Gráfica")
        pintor = QPainter(escritor)
        try:
            self.render(pintor, QPoint(0, 0))
        finally:
            pintor.end()
        return bytes(buffer.data())

    def a_pgfplots(self) -> str:
        """La gráfica como figura pgfplots de LaTeX, con los datos exactos."""
        return a_pgfplots(self.ejes, self.curvas)

    def a_mat(self) -> bytes:
        """CI-7 ola 43 (§8.9.3, «MAT opcional»): las series en un fichero MAT de
        nivel 5 (``domain/circuits/circuits/mat5.py``). Una matriz ``N × 2`` ``[x, y]`` por
        curva, con su nombre original en ``<variable>_nombre`` y su eje en
        ``<variable>_eje``; los rótulos de los ejes en ``eje_x``, ``eje_izq`` y
        ``eje_der``. En doble precisión IEEE: **no** son los datos exactos (eso es
        el CSV o el pgfplots)."""
        from academic_core.domain.circuits.circuits import mat5
        usados = {"eje_x", "eje_izq", "eje_der"}
        ejes = self.ejes or Ejes()

        def rotulo(etiqueta, unidad):
            return f"{etiqueta} ({unidad})" if unidad else etiqueta

        variables = [mat5.matriz_char("eje_x", rotulo(ejes.etiqueta_x, ejes.unidad_x)),
                     mat5.matriz_char("eje_izq", rotulo(ejes.etiqueta_izq, ejes.unidad_izq)),
                     mat5.matriz_char("eje_der", rotulo(ejes.etiqueta_der, ejes.unidad_der))]
        for curva in self.curvas:
            # el nombre y sus dos compañeros, sin chocar con nada usado
            base = mat5.nombre_variable(curva.nombre, usados)
            while {f"{base}_nombre", f"{base}_eje"} & usados:
                base = mat5.nombre_variable(base, usados)
            usados.update({f"{base}_nombre", f"{base}_eje"})
            variables.append(mat5.matriz_double(base, [(x, y) for x, y in curva.puntos]))
            variables.append(mat5.matriz_char(f"{base}_nombre", curva.nombre))
            variables.append(mat5.matriz_char(f"{base}_eje", curva.eje))
        return mat5.fichero(variables)

    def copiar_al_portapapeles(self) -> None:
        """Copia la imagen y, como texto, el CSV de las series (§8.9.3)."""
        from PySide6.QtCore import QMimeData
        from PySide6.QtWidgets import QApplication
        datos = QMimeData()
        imagen = self.grab().toImage()
        datos.setImageData(imagen)
        datos.setText(self.a_csv())
        portapapeles = QApplication.clipboard()
        portapapeles.setMimeData(datos)
        _al_salir_portapapeles(portapapeles, datos, imagen)

    #: extensión → (método, binario)
    FORMATOS = {".csv": ("a_csv", False), ".png": ("a_png", True),
                ".svg": ("a_svg", True), ".pdf": ("a_pdf", True),
                ".tex": ("a_pgfplots", False), ".mat": ("a_mat", True)}

    def exportar(self, ruta) -> None:
        """Escribe la gráfica en ``ruta``; el formato sale de la extensión."""
        from pathlib import Path
        ruta = Path(ruta)
        formato = self.FORMATOS.get(ruta.suffix.lower())
        if formato is None:
            raise ValueError(f"formato «{ruta.suffix}» no admitido: usa "
                             + ", ".join(self.FORMATOS))
        metodo, binario = formato
        contenido = getattr(self, metodo)()
        if binario:
            ruta.write_bytes(contenido)
        else:
            ruta.write_text(contenido + "\n", encoding="utf-8", newline="\n")   # §18.3: sin \r\n

    def menu_exportar(self) -> QMenu:
        """El menú contextual de exportación (clic derecho en la gráfica)."""
        menu = QMenu(self)
        menu.setAccessibleName("Exportar la gráfica")
        for texto, extension in (("Exportar CSV…", ".csv"), ("Exportar PNG…", ".png"),
                                 ("Exportar SVG…", ".svg"), ("Exportar PDF…", ".pdf"),
                                 ("Exportar pgfplots (LaTeX)…", ".tex"),
                                 ("Exportar MAT (MATLAB/Octave)…", ".mat")):
            accion = menu.addAction(texto)
            accion.setData(extension)
            accion.triggered.connect(lambda _=False, e=extension: self._pide_ruta(e))
        menu.addSeparator()
        copiar = menu.addAction("Copiar al portapapeles")
        copiar.triggered.connect(self.copiar_al_portapapeles)
        return menu

    def _pide_ruta(self, extension: str) -> None:
        from PySide6.QtWidgets import QFileDialog
        from academic_core.ui import dialogs
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar la gráfica", f"grafica{extension}", f"*{extension}")
        if not ruta:
            return
        if not ruta.lower().endswith(extension):
            ruta += extension
        try:
            self.exportar(ruta)
        except OSError as exc:
            dialogs.warning(self, "Exportar la gráfica",
                            f"No se pudo escribir «{ruta}» ({exc.strerror or 'error de disco'}).\n\n"
                            "Elige otra carpeta o comprueba los permisos.")

    def contextMenuEvent(self, event) -> None:  # noqa: N802 — Qt override
        self.menu_exportar().exec(event.globalPos())


_LATEX_ESPECIALES = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                     "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                     "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def _latex(texto: str) -> str:
    """Escapa los caracteres especiales de LaTeX en un rótulo."""
    return "".join(_LATEX_ESPECIALES.get(c, c) for c in texto)


def _num_pgf(valor) -> str:
    """El número tal cual (``Decimal``, sin pasar por ``float``)."""
    d = _dec(valor)
    return format(d, "f") if abs(d.adjusted()) < 16 else str(d).lower()


def a_pgfplots(ejes: Ejes, curvas) -> str:
    """Figura pgfplots con las series **exactas** (sin diezmar ni redondear).

    Las curvas del eje derecho van en un segundo ``axis`` superpuesto
    (``axis y line*=right``). Requiere ``\\usepackage{pgfplots}`` y entrada
    UTF-8 (los rótulos pueden llevar Ω, µ…). No se ha compilado con LaTeX en
    las pruebas: se comprueba la estructura y que los datos se releen igual.
    """
    def opciones(eje_y: str, log_y: bool, derecha: bool) -> str:
        partes = [f"xlabel={{{_latex(ejes.etiqueta_x)}}}",
                  f"ylabel={{{_latex(eje_y)}}}"]
        if ejes.x_log:
            partes.append("xmode=log")
        if log_y:
            partes.append("ymode=log")
        if derecha:
            partes += ["axis y line*=right", "axis x line=none"]
        else:
            partes.append("legend pos=outer north east")
        return ", ".join(partes)

    def bloque(lista) -> list:
        lineas = []
        for curva in lista:
            estilo = {"discontinua": "dashed", "punteada": "dotted",
                      "puntos": "only marks"}.get(curva.estilo, "solid")
            lineas.append(f"\\addplot[{estilo}] table[row sep=\\\\] {{")
            lineas.append("x y \\\\")
            for x, y in curva.puntos:
                lineas.append(f"{_num_pgf(x)} {_num_pgf(y)} \\\\")
            lineas.append("};")
            lineas.append(f"\\addlegendentry{{{_latex(curva.nombre)}}}")
        return lineas

    izq = [c for c in curvas if c.eje == "izq"]
    der = [c for c in curvas if c.eje == "der"]
    lineas = ["% generado por AcademicCore (Circuitos, CI-7): \\usepackage{pgfplots}",
              "\\begin{tikzpicture}",
              f"\\begin{{axis}}[{opciones(ejes.etiqueta_izq, ejes.y_log, False)}]"]
    lineas += bloque(izq)
    lineas.append("\\end{axis}")
    if der:
        lineas.append(f"\\begin{{axis}}[{opciones(ejes.etiqueta_der, ejes.y_der_log, True)}]")
        lineas += bloque(der)
        lineas.append("\\end{axis}")
    lineas.append("\\end{tikzpicture}")
    return "\n".join(lineas)


COLUMNAS_TABLA = ("x", "curva", "y")


class ModeloDatos(QAbstractTableModel):
    """Las filas ``(x, curva, y)`` de las curvas, calculadas al pedirlas.

    Guarda solo los **offsets acumulados** de cada curva (O(nº de curvas));
    la fila ``i`` se localiza con una búsqueda binaria y se formatea con
    ``str`` (el mismo texto que la tabla antigua y que ``a_csv``).
    """

    def __init__(self, curvas, parent=None):
        super().__init__(parent)
        self._curvas = tuple(curvas)
        self._inicio = []
        total = 0
        for curva in self._curvas:
            self._inicio.append(total)
            total += len(curva.puntos)
        self._total = total

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802 — Qt override
        return 0 if parent.isValid() else self._total

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802 — Qt override
        return 0 if parent.isValid() else len(COLUMNAS_TABLA)

    def texto(self, fila: int, columna: int):
        """El texto de la celda, o ``None`` fuera de rango (no se inventa)."""
        if not (0 <= fila < self._total and 0 <= columna < len(COLUMNAS_TABLA)):
            return None
        k = bisect_right(self._inicio, fila) - 1
        curva = self._curvas[k]
        if columna == 1:
            return curva.nombre
        punto = curva.puntos[fila - self._inicio[k]]
        return str(punto[0] if columna == 0 else punto[1])

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role not in (Qt.ItemDataRole.DisplayRole,
                        Qt.ItemDataRole.AccessibleTextRole) or not index.isValid():
            return None
        return self.texto(index.row(), index.column())

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(COLUMNAS_TABLA):
            return COLUMNAS_TABLA[section]
        return str(section + 1)


class TablaDatos(QTableView):
    """La vista de :class:`ModeloDatos`, con el acceso de ``QTableWidget``.

    ``rowCount``/``columnCount``/``item(f, c).text()`` se mantienen para quien
    leía la tabla antigua; ``item`` crea la celda al pedirla (no la guarda).
    """

    def __init__(self, curvas, parent=None):
        super().__init__(parent)
        self.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.modelo = ModeloDatos(curvas, self)
        self.setModel(self.modelo)
        self.setAccessibleName("Tabla de datos de la gráfica")
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().hide()
        # alto de fila fijo: la vista no mide 10⁶ filas para colocarlas
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def rowCount(self) -> int:  # noqa: N802 — API de QTableWidget
        return self.modelo.rowCount()

    def columnCount(self) -> int:  # noqa: N802 — API de QTableWidget
        return self.modelo.columnCount()

    def item(self, fila: int, columna: int):
        texto = self.modelo.texto(fila, columna)
        return None if texto is None else QTableWidgetItem(texto)


_PENDIENTE_AL_SALIR: dict = {}


def _al_salir_portapapeles(portapapeles, datos, imagen) -> None:
    """Ola 53: que cerrar la aplicación después de copiar no la rompa.

    Un ``QMimeData`` creado desde Python que sigue en el portapapeles se
    destruye al cerrar Qt, cuando Python ya está desmontado: violación de
    segmento al salir (reproducido con PySide6 6.12 en ``offscreen`` y
    ``minimal``; en X11, Windows y macOS no se ha probado). Al salir del bucle
    (``aboutToQuit``), si el portapapeles aún tiene lo que se copió aquí, se
    vuelve a poner **solo la imagen** con ``setImage``, que crea el dato del
    lado de Qt. Se pierde el texto CSV de esa copia; la imagen queda.
    """
    import shiboken6
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        return
    _PENDIENTE_AL_SALIR["datos"] = shiboken6.getCppPointer(datos)[0]
    _PENDIENTE_AL_SALIR["imagen"] = imagen
    if not _PENDIENTE_AL_SALIR.get("conectado"):
        _PENDIENTE_AL_SALIR["conectado"] = True
        app.aboutToQuit.connect(lambda: _repone_al_salir(portapapeles))


def _repone_al_salir(portapapeles) -> None:
    import shiboken6
    actual = portapapeles.mimeData()
    puntero = _PENDIENTE_AL_SALIR.pop("datos", None)
    imagen = _PENDIENTE_AL_SALIR.pop("imagen", None)
    if actual is None or puntero is None or imagen is None:
        return
    if shiboken6.getCppPointer(actual)[0] == puntero:
        portapapeles.setImage(imagen)
