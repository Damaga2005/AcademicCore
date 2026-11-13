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
  **CSV/PNG/SVG** ✓ (§17.5 y §17.7 ✓).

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

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableView,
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


def _marcas(escala: _Escala, cantidad: int = 5) -> tuple:
    """Las marcas de un eje (posición en píxel y etiqueta ✓)."""
    if cantidad < 2:
        cantidad = 2
    salida = []
    for i in range(cantidad):
        t = Decimal(i) / Decimal(cantidad - 1)
        valor = escala.minimo + (escala.maximo - escala.minimo) * t
        pix = escala.inicio + float(t) * (escala.fin - escala.inicio)
        salida.append((pix, _etiqueta(valor, escala.log)))
    return tuple(salida)


def _etiqueta(valor: Decimal, log: bool) -> str:
    """La etiqueta de una marca: corta y sin decimales inútiles ✓."""
    if log:
        return f"1e{valor.normalize().as_tuple().exponent}"
    return f"{valor:.4g}"


def layout_plot(ejes: Ejes, curvas: tuple, cursores: tuple = (),
                marcadores: tuple = (), ancho: int = 640, alto: int = 360,
                margenes: tuple = (56, 16, 44, 56),
                rapidas: frozenset = frozenset()) -> Trazo:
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

    x_lo, x_hi = _extremos([p for p in todos], ejes.x_min, ejes.x_max)
    escala_x = _Escala(x_lo, x_hi, x0, x1, ejes.x_log)
    escala_izq = _escala_y(puntos_izq, ejes.y_min, ejes.y_max, ejes.y_log, y1, y0)
    escala_der = _escala_y(puntos_der, ejes.y_min, ejes.y_max, ejes.y_der_log, y1, y0)

    trazos = []
    for indice, curva in enumerate(curvas):
        escala = escala_izq if curva.eje == "izq" else escala_der
        if indice in rapidas:
            # curva diezmada: puntos en float, píxel en float (presentacional)
            trazos.append(_pixeles_float(escala_x, escala, curva.puntos))
            continue
        trazos.append(tuple((escala_x.a_pix(_dec(px)), escala.a_pix(_dec(py)))
                            for px, py in curva.puntos))
    marcas_cursores = tuple((escala_x.a_pix(_dec(c.x)), c.etiqueta) for c in cursores)
    puntos_marcados = tuple((escala_x.a_pix(_dec(m.x)), escala_izq.a_pix(_dec(m.y)),
                             m.etiqueta) for m in marcadores)
    return Trazo(
        rect=(x0, y0, x1, y1),
        eje_x=(x_lo, x_hi),
        eje_izq=(escala_izq.minimo, escala_izq.maximo),
        eje_der=(escala_der.minimo, escala_der.maximo),
        trazos=tuple(trazos),
        marcas_x=_marcas(escala_x),
        marcas_izq=_marcas(escala_izq),
        marcas_der=_marcas(escala_der),
        cursores=marcas_cursores,
        marcadores=puntos_marcados,
        vacio=False,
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
        xs, ys = self.xs, self.ys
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


class PlotWidget(QWidget):
    """El widget del núcleo de gráficas: pinta, hace zoom/pan y cambia la escala."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ejes = Ejes()
        self.curvas: tuple = ()
        self.cursores: tuple = ()
        self.marcadores: tuple = ()
        self.zoom = 1.0
        self.desplazamiento = 0.0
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
              marcadores: tuple = ()) -> None:
        """Fija los datos y repinta ✓."""
        self.ejes = ejes
        self.curvas = tuple(curvas)
        self.cursores = tuple(cursores)
        self.marcadores = tuple(marcadores)
        self._prepara_diezmado()
        self._actualiza_lectura()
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

    def desplazar(self, dx: float) -> None:
        """El arrastre de ``dx`` píxeles desplaza la gráfica lo mismo."""
        ancho = max(1.0, float(self.width() - 72))
        self.desplazamiento -= dx / ancho / self.zoom
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802 — Qt override
        self.rueda(event.angleDelta().y())
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self._arrastre = event.position().x()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt override
        if self._arrastre is not None:
            x = event.position().x()
            self.desplazar(x - self._arrastre)
            self._arrastre = x
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 — Qt override
        self._arrastre = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 — Qt override
        self.reiniciar_vista()
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 — Qt override
        """Teclado (§17.7): + y − hacen zoom, flechas desplazan, 0 reinicia."""
        tecla = event.key()
        if tecla in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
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
        self.update()

    # -- pintado -------------------------------------------------------------
    def vista_x(self):
        """El tramo de abscisas visible ``(lo, hi)`` en float, o ``None``."""
        if self._base_x is None:
            return None
        lo, hi = self._base_x
        if self.ejes.x_min is not None:
            lo = float(self.ejes.x_min)
        if self.ejes.x_max is not None:
            hi = float(self.ejes.x_max)
        if hi <= lo:
            hi = lo + 1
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
            pts = curva.puntos
            xs, ys = piramide.xs, piramide.ys
            salida.append(Curva(curva.nombre, tuple((xs[i], ys[i]) for i in idx),
                                curva.eje, curva.estilo, curva.color))
        return tuple(salida)

    def trazo(self) -> Trazo:
        """La geometría actual (la misma que se pinta), con zoom, pan y diezmado."""
        ancho, alto = max(1, self.width()), max(1, self.height())
        ejes = self.ejes
        if (self.zoom != 1.0 or self.desplazamiento != 0.0) and self._base_x:
            lo, hi = self.vista_x()
            from dataclasses import replace as _replace
            ejes = _replace(ejes, x_min=Decimal(repr(lo)), x_max=Decimal(repr(hi)))
        return layout_plot(ejes, self.curvas_visibles(max(1, ancho - 72)),
                           self.cursores, self.marcadores, ancho, alto,
                           rapidas=frozenset(self._piramides))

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
        # las curvas, con su estilo (el color no es la unica senal ✓)
        for indice, curva in enumerate(self.curvas):
            puntos = trazo.trazos[indice] if indice < len(trazo.trazos) else ()
            if not puntos:
                continue
            color = color_de(curva.color or COLORES[indice % len(COLORES)])
            pincel = QPen(color, 2)
            if curva.estilo == "discontinua":
                pincel.setStyle(Qt.PenStyle.DashLine)
            elif curva.estilo == "punteada":
                pincel.setStyle(Qt.PenStyle.DotLine)
            pintor.setPen(pincel)
            if curva.estilo == "puntos":
                for px, py in puntos:
                    pintor.drawEllipse(QPointF(px, py), 2.5, 2.5)
            else:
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
        # los cursores
        pintor.setPen(QPen(color_de("warning_ink"), 1, Qt.PenStyle.DashLine))
        for pix, etiqueta in trazo.cursores:
            pintor.drawLine(QPointF(pix, y0), QPointF(pix, y1))
            if etiqueta:
                pintor.drawText(QPointF(pix + 4, y0 + 14), etiqueta)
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
        salida = io.StringIO()
        escritor = csv.writer(salida, lineterminator="\n")
        escritor.writerow(("x", "curva", "y"))
        for curva in self.curvas:
            for px, py in curva.puntos:
                escritor.writerow((str(px), curva.nombre, str(py)))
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
        self.render(pintor, QPoint(0, 0))
        pintor.end()
        return bytes(buffer.data())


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
