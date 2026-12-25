# SPDX-License-Identifier: MIT
"""UI-23: las gráficas 2D en QML (dibujadas con ``Canvas`` en ``qml/AcPlot.qml``).

Aquí no se pinta nada: ``PlotModel`` entrega a QML la geometría ya calculada
(``layout_plot``, pura y probada) como ``scene``. El zoom, el desplazamiento, el
resaltado y la lectura son los de :class:`~academic_core.ui.plot.PlotWidget`, que
hace de controlador sin mostrarse nunca, para no duplicar esa lógica.
"""

from __future__ import annotations

import math
from dataclasses import replace
from decimal import Decimal

from PySide6.QtCore import Property, QEvent, QObject, QPointF, Qt, Signal, Slot
from PySide6.QtGui import QCursor, QKeyEvent, QMouseEvent
from PySide6.QtQml import qmlRegisterType

from academic_core.domain.circuits.circuits.prefijos_si import con_prefijo, escala_eje

from .plot import COLORES, ModeloDatos, PlotWidget, columnas_de_polilinea
from .regional import numero

_ROW = 18  # alto de una fila de leyenda
_PAD = 16  # margen extra a la izquierda: las marcas llevan unidad («-999,9 mV»)

_APART = 46  # separación mínima entre las marcas de abajo; con unidad, algo más

_KEYS = (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus, Qt.Key.Key_Up,
         Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_0)


def _nice(raw: Decimal) -> Decimal:
    """El menor 1, 2, 2,5 o 5 por una potencia de diez que no baja de ``raw``."""
    ten = Decimal(1).scaleb(raw.adjusted())
    return next(m * ten for m in (Decimal(1), Decimal(2), Decimal("2.5"), Decimal(5), Decimal(10)) if m * ten >= raw)


def _marks(span: tuple, ends: tuple[float, float], unit: str, log: bool, each: float) -> tuple:
    """Las marcas de un eje en números redondos, a no menos de ``each`` píxeles: ``((píxel, texto), ...)``. Vacías si no salen dos."""
    lo, hi = (Decimal(str(v)) for v in span)
    a, b = ends
    most = max(1, int(abs(b - a) // each))
    if hi <= lo or log and lo <= 0:
        return ()
    if log:
        first, last = math.ceil(lo.log10() - Decimal("1e-9")), math.floor(hi.log10() + Decimal("1e-9"))
        values = [Decimal(1).scaleb(k) for k in range(first, last + 1, max(1, math.ceil((last - first) / most)))]
        if last - first < 2:                                # menos de tres décadas: también el 2 y el 5
            values = [m * Decimal(1).scaleb(k) for k in range(first - 1, last + 1) for m in (1, 2, 5)]
            values = [v for v in values if lo <= v <= hi]
            if len(values) - 1 > most:
                values = [v for v in values if v == Decimal(1).scaleb(v.adjusted())]
        wide = (hi / lo).ln()
        out = [(a + float((v / lo).ln() / wide) * (b - a), str(v)) for v in values]
    else:
        factor = escala_eje(lo, hi, unit)[0] if unit else Decimal(1)
        lo, hi = lo / factor, hi / factor
        for parts in range(most, most + 4):                 # con sitio para poco, que al menos salgan dos
            step = _nice((hi - lo) / parts)
            first, last = math.ceil(lo / step - Decimal("1e-6")), math.floor(hi / step + Decimal("1e-6"))
            if last > first:
                break
        out = [(a + float((k * step - lo) / (hi - lo)) * (b - a), str(k * step)) for k in range(first, last + 1)]
        if len(out) > 2 and abs(out[1][0] - out[0][0]) < each - 1e-6:      # no hay sitio: las dos más separadas
            out = [out[0], out[-1]]
    return tuple((min(max(p, min(a, b)), max(a, b)), t) for p, t in out) if len(out) > 1 else ()


def _ticks(ticks, label: str, unit: str, log: bool, name: str):
    """Marcas con la coma de la región y su unidad; el rótulo se queda sin ella."""
    suffix = ""
    if unit and not log and label.endswith(")"):  # «nombre (mV)»: el prefijo del eje
        suffix = label[label.rfind("(") + 1:-1]
    out = []
    for pos, text in ticks:
        try:
            value = Decimal(text)
        except ArithmeticError:
            out.append([pos, text])
            continue
        value = value.normalize() if value else Decimal(0)  # «45.00» → 45; un cero calculado llega como «0E-9»
        value = value.quantize(Decimal(1)) if value.as_tuple().exponent > 0 else value
        if unit and log:
            number, _, unit_text = con_prefijo(value, unit).partition(" ")
            out.append([pos, f"{numero(Decimal(number))} {unit_text}"])
        else:
            out.append([pos, f"{numero(value)} {suffix}".strip()])
    return out, name if unit else label


def _read(value, unit: str) -> str:
    """Un valor leído en la curva, con prefijo y unidad si la tiene: «84,54 Hz»."""
    value = Decimal(format(value, ".6g"))
    if unit:
        number, _, unit = con_prefijo(value, unit).partition(" ")
        return f"{numero(Decimal(number))} {unit}"
    return numero(value.quantize(Decimal(1)) if value == value.to_integral_value() and abs(value) < 10**15 else value.normalize())


def _legend(curves, width: int):
    """Entradas de la leyenda (solo con dos o más curvas) en filas que caben en `width`."""
    named = [(i, c) for i, c in enumerate(curves) if c.nombre]
    if len(named) < 2:
        return [], 0
    out, x, row = [], 8.0, 0
    for i, curve in named:
        w = 40 + 6.5 * len(curve.nombre)
        if x + w > width and x > 8:
            x, row = 8.0, row + 1
        out.append((i, x, row))
        x += w
    return out, row + 1


class PlotModel(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.plot = PlotWidget()
        self._figure = None
        self._options: dict = {}
        self._size = (0, 0)
        self._table = None

    def _get_figure(self):
        return self._figure

    def _set_figure(self, figure) -> None:
        """``(ejes, curvas[, cursores, marcadores, flechas])``, como ``PlotWidget.fijar``."""
        self._figure = figure
        if figure:
            self.plot.fijar(*figure)
        else:
            self.plot.fijar(type(self.plot.ejes)(), ())
        self._table = None
        self._fit()
        self.changed.emit()

    figure = Property("QVariant", _get_figure, _set_figure, notify=changed)

    def _get_options(self):
        return self._options

    def _set_options(self, options) -> None:
        """``{"equal": True, "marks": {i: "stem"|"cross"|"circle"}, "fill": [i]}``.

        ``shade``: como ``fill``, sin dibujar el contorno.
        ``"axes": False`` quita escalas y rejilla (órbitas).
        ``texts``: rótulos ``(x, y, texto)`` del fondo, como los valores de una carta de Smith.
        ``equal``: una unidad mide lo mismo en x y en y (Nyquist, polos y ceros, Smith,
        órbitas). ``marks`` se aplica a curvas de estilo ``puntos``.
        """
        if hasattr(options, "toVariant"):
            options = options.toVariant()
        was_equal = self._options.get("equal")
        self._options = dict(options or {})
        if was_equal and not self._options.get("equal") and self._figure:  # la escala igualada era de la figura de antes
            self.plot.ejes = self._figure[0]
            self.plot._cache_base_y = None
        self._fit()
        self.changed.emit()

    options = Property("QVariant", _get_options, _set_options, notify=changed)

    def _fit(self) -> None:
        """El área de la gráfica es lo que deja libre la leyenda."""
        width, height = self._size
        if min(self._size) > 0:
            rows = _legend(self.plot.curvas, width - _PAD)[1]
            self.plot.setMinimumHeight(1)  # el mínimo del widget no vale aquí
            self.plot.resize(max(1, width - _PAD), max(1, height - rows * _ROW))
            self._square()

    def _square(self) -> None:
        """Con ``equal``, ensancha el eje que sobra para que las dos escalas coincidan."""
        plot = self.plot
        if not self._options.get("equal") or not plot.curvas or min(self._size) <= 0:
            return
        xs = [float(x) for c in plot.curvas for x, _y in c.puntos]
        ys = [float(y) for c in plot.curvas for _x, y in c.puntos]
        if not xs:
            return
        base = replace(self._figure[0], x_min=None, x_max=None, y_min=None, y_max=None)
        plot.ejes = base
        x0, y0, x1, y1 = plot.trazo().rect
        half = max((max(xs) - min(xs)) / (x1 - x0), (max(ys) - min(ys)) / (y1 - y0)) * 0.55 or 0.01
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        lo_x, hi_x = cx - half * (x1 - x0), cx + half * (x1 - x0)
        lo_y, hi_y = cy - half * (y1 - y0), cy + half * (y1 - y0)
        plot.ejes = replace(base, x_min=Decimal(repr(lo_x)), x_max=Decimal(repr(hi_x)),
                            y_min=Decimal(repr(lo_y)), y_max=Decimal(repr(hi_y)))
        plot._cache_base_y = None

    @Slot(result=QObject)
    def table(self) -> ModeloDatos:
        """La tabla de datos equivalente (§17.7), para verla en QML."""
        if self._table is None:
            self._table = ModeloDatos(self.plot.curvas, self)
        return self._table

    @Property(str, notify=changed)
    def summary(self) -> str:
        """Resumen en texto para el lector de pantalla."""
        return self.plot.accessibleDescription()

    @Property(str, notify=changed)
    def readout(self) -> str:
        """Lectura del trazador; vacía si no hay cursor."""
        if not self.plot.cursores:
            return ""
        x, ejes = self.plot.cursores[0].x, self.plot.ejes
        value, name = self.plot.valor_en(x)
        if value is None:
            return f"en x = {_read(x, ejes.unidad_x)} no hay ninguna curva"
        right = any(c.nombre == name and c.eje == "der" for c in self.plot.curvas)
        return f"x = {_read(x, ejes.unidad_x)} · {name} = {_read(value, ejes.unidad_der if right else ejes.unidad_izq)}"

    @Property("QVariant", notify=changed)
    def scene(self) -> dict:
        plot = self.plot
        trace = plot.trazo() if min(self._size) > 0 else None
        if trace is None or trace.vacio:
            return {"empty": True}
        curves = []
        for i, curve in enumerate(plot.curvas):
            parts = trace.tramos[i] if i < len(trace.tramos) else ()
            entry = {"color": curve.color or COLORES[i % len(COLORES)], "style": curve.estilo,
                     "width": 4 if i == plot.curva_resaltada else 2,
                     "lines": [], "points": [], "columns": []}
            entry["mark"] = self._options.get("marks", {}).get(i, "") or self._options.get(
                "marks", {}).get(str(i), "")
            entry["fill"] = i in self._options.get("fill", []) or i in self._options.get("shade", [])
            entry["bare"] = i in self._options.get("shade", [])
            if curve.estilo == "puntos":
                entry["points"] = [list(p) for (p,) in parts]
            elif i in plot._piramides and curve.estilo == "continua":
                # diezmada: envolvente por columnas (§8.9.3)
                entry["columns"] = [[c, lo, hi] for part in parts
                                    for c, (lo, hi) in columnas_de_polilinea(part).items()]
            else:
                entry["lines"] = [[list(p) for p in part] for part in parts]
            curves.append(entry)
        zoom = plot._rectangulo
        # base de los tallos: el píxel de y = 0, sin salirse del área
        lo, hi = (float(v) for v in trace.eje_izq) if trace.eje_izq else (0.0, 1.0)
        _x0, y0, _x1, y1 = trace.rect
        zero = y1 - (min(max(0.0, lo), hi) - lo) / ((hi - lo) or 1.0) * (y1 - y0)
        lo_x, hi_x = (float(v) for v in trace.eje_x)
        x0, _y0, x1, _y1 = trace.rect
        equal, axes = self._options.get("equal"), self._options.get("axes", True)
        zero_x = x0 - lo_x / ((hi_x - lo_x) or 1.0) * (x1 - x0) if equal and lo_x < 0 < hi_x else -1
        zero_y = zero if equal and lo < 0 < hi else -1
        ejes = plot.ejes
        ticks_x, label_x = _ticks(_marks(trace.eje_x, (x0, x1), ejes.unidad_x, ejes.x_log, _APART + (30 if ejes.unidad_x else 0)) or trace.marcas_x, trace.rotulo_x, ejes.unidad_x, ejes.x_log,
                                  ejes.etiqueta_x)
        ticks_l, label_l = _ticks(_marks(trace.eje_izq, (y1, y0), ejes.unidad_izq, ejes.y_log, 34) or trace.marcas_izq, trace.rotulo_izq, ejes.unidad_izq, ejes.y_log,
                                  ejes.etiqueta_izq)
        ticks_r, label_r = _ticks(_marks(trace.eje_der, (y1, y0), ejes.unidad_der, ejes.y_der_log, 34) or trace.marcas_der, trace.rotulo_der, ejes.unidad_der,
                                  ejes.y_der_log, ejes.etiqueta_der)
        entries, _rows = _legend(plot.curvas, self._size[0] - _PAD)

        def pixel(x, y) -> tuple[float, float]:
            return x0 + (float(x) - lo_x) / ((hi_x - lo_x) or 1.0) * (x1 - x0), y1 - (float(y) - lo) / ((hi - lo) or 1.0) * (y1 - y0)
        return {
            "texts": [[*pixel(x, y), text] for x, y, text in self._options.get("texts", [])],
            "legend": [{"text": plot.curvas[i].nombre, "color": curves[i]["color"],
                        "style": curves[i]["style"], "mark": curves[i]["mark"],
                        "x": x, "y": plot.height() + 10 + row * _ROW} for i, x, row in entries],
            "zeroLineX": zero_x if axes else -1, "zeroLineY": zero_y if axes else -1,
            "empty": False, "pad": _PAD,
            "rect": list(trace.rect), "zero": zero,
            "ticksX": ticks_x if axes else [],
            "ticksLeft": ticks_l if axes else [],
            # sin curvas a la derecha no hay escala que enseñar (salía 0…1 cortada)
            "ticksRight": ticks_r if axes and any(c.eje == "der" for c in plot.curvas) else [],
            "labelX": label_x, "labelLeft": label_l, "labelRight": label_r,
            "curves": curves,
            "cursors": [list(c) for c in trace.cursores],
            "markers": [list(m) for m in trace.marcadores],
            "arrows": [list(a) for a in trace.flechas],
            "zoomRect": [*zoom[0], *zoom[1]] if zoom else [],
        }

    @Slot(float, float)
    def resize(self, width: float, height: float) -> None:
        self._size = (int(width), int(height))
        self._fit()
        self.changed.emit()

    @Slot(str, float, float, int)
    def mouse(self, kind: str, x: float, y: float, modifiers: int) -> None:
        """``press``, ``move``, ``release`` o ``double`` en píxeles de la gráfica."""
        event_type, handler = {
            "press": (QEvent.Type.MouseButtonPress, self.plot.mousePressEvent),
            "move": (QEvent.Type.MouseMove, self.plot.mouseMoveEvent),
            "release": (QEvent.Type.MouseButtonRelease, self.plot.mouseReleaseEvent),
            "double": (QEvent.Type.MouseButtonDblClick, self.plot.mouseDoubleClickEvent),
        }[kind]
        point = QPointF(x - _PAD, y)  # de píxel de QML a píxel de la gráfica
        handler(QMouseEvent(event_type, point, point, Qt.MouseButton.LeftButton,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier(modifiers)))
        self.changed.emit()

    @Slot(int, int)
    def wheel(self, delta: int, modifiers: int) -> None:
        control = Qt.KeyboardModifier(modifiers) & Qt.KeyboardModifier.ControlModifier
        (self.plot.rueda_y if control else self.plot.rueda)(1 if delta > 0 else -1)
        self.changed.emit()

    @Slot(int, int, result=bool)
    def key(self, key: int, modifiers: int) -> bool:
        if key not in _KEYS:
            return False
        self.plot.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier(modifiers)))
        self.changed.emit()
        return True

    @Slot()
    def resetView(self) -> None:  # noqa: N802 — nombre visto desde QML
        self.plot.reiniciar_vista()
        self.changed.emit()

    @Slot()
    def exportMenu(self) -> None:  # noqa: N802
        self.plot.menu_exportar().exec(QCursor.pos())


qmlRegisterType(PlotModel, "AcademicCore", 1, 0, "PlotModel")
