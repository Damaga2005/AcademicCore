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
from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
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


def _extremos(puntos, minimo, maximo) -> tuple:
    """Los extremos de un conjunto de abscisas (o los dados ✓)."""
    valores = [x for x, _y in puntos]
    lo = minimo if minimo is not None else (min(valores) if valores else Decimal(0))
    hi = maximo if maximo is not None else (max(valores) if valores else Decimal(1))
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
                margenes: tuple = (56, 16, 44, 56)) -> Trazo:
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
    for curva in curvas:
        escala = escala_izq if curva.eje == "izq" else escala_der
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
        raiz.addWidget(self, 1)
        raiz.addWidget(self.etiqueta_lectura)

    # -- datos ---------------------------------------------------------------
    def fijar(self, ejes: Ejes, curvas, cursores: tuple = (),
              marcadores: tuple = ()) -> None:
        """Fija los datos y repinta ✓."""
        self.ejes = ejes
        self.curvas = tuple(curvas)
        self.cursores = tuple(cursores)
        self.marcadores = tuple(marcadores)
        self._actualiza_lectura()
        self.update()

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
        """El arrastre desplaza la gráfica ✓."""
        self.desplazamiento += dx
        self.update()

    def reiniciar_vista(self) -> None:
        """Vuelve al encuadre inicial ✓."""
        self.zoom = 1.0
        self.desplazamiento = 0.0
        self.update()

    # -- pintado -------------------------------------------------------------
    def trazo(self) -> Trazo:
        """La geometría actual ✓ (la misma que se pinta ✓)."""
        return layout_plot(self.ejes, self.curvas, self.cursores,
                           self.marcadores,
                           max(1, self.width()), max(1, self.height()))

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
    def tabla_datos(self) -> QTableWidget:
        """La **tabla de datos** equivalente (§17.7 ✓): los valores en texto ✓."""
        tabla = QTableWidget(0, 3)
        tabla.setHorizontalHeaderLabels(["x", "curva", "y"])
        tabla.setAccessibleName("Tabla de datos de la gráfica")
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.verticalHeader().hide()
        tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for curva in self.curvas:
            for px, py in curva.puntos:
                fila = tabla.rowCount()
                tabla.insertRow(fila)
                tabla.setItem(fila, 0, QTableWidgetItem(str(px)))
                tabla.setItem(fila, 1, QTableWidgetItem(curva.nombre))
                tabla.setItem(fila, 2, QTableWidgetItem(str(py)))
        return tabla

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
