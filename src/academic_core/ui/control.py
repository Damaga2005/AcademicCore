# SPDX-License-Identifier: MIT
"""§13.5 dibujo dinámico del bloque de control: las 3 vistas coordinadas.

Esta ola es **solo el dibujo** del panel de control. Los datos ya existen en
el dominio F8-P1: el lugar de las raíces y los polos de lazo cerrado
(``control/plots.py::sample_locus``), la respuesta al escalón
(``plots.py::step_curve``), el Bode (``plots.py::bode_sweep``), el Nyquist
(``plots.py::nyquist_curve``), la narrativa regla a regla
(``control/locus.py::locus_steps``), el veredicto de Routh del lazo cerrado
(``control/stability.py::routh_of_tf``) y los márgenes
(``control/margins.py::margins``). Aquí no se recalcula nada: cada curva se
pinta tal cual viene, y lo que el motor declara (``ControlStatus``) se muestra
como texto en el veredicto en vez de inventar un número.

Estilo calcado de ``ui/bloques.py``: funciones puras ``pinta_*`` que reciben un
``QPainter`` y un ``QRectF`` (la aritmética de píxeles puede ser de coma
flotante, es UI; el dominio no), ``mapea`` como transformación de coordenadas
comprobable sin pintar, y un pequeño ``QWidget`` por lienzo. La página
``ControlPage`` ata el deslizador de ``K`` a las cuatro vistas —plano s,
escalón, Bode y Nyquist— para que todas se muevan con la misma ganancia.

Junto a esa vista clásica, la página lleva cinco pestañas más que muestran
otros tantos resultados del motor tal cual: «Compensación» (adelanto, atraso y
su serie, con el Bode del compensador), «Estado» (colocación de polos,
Ackermann, observador y Lyapunov), «Discretización» (ZOH/Tustin/MPZ, con el
plano z y el escalón discreto), «PID» (curva de reacción, filtro derivativo y
anti-windup) e «Identificación» (escalón de 1.er/2.º orden y ARX). Ninguna
recalcula: llama al dominio y enseña su ``ControlStatus``.
"""

from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor, QFont, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSlider, QTextEdit, QVBoxLayout, QWidget,
)

from academic_core.domain.circuits.control import plots
from academic_core.domain.circuits.control.compensators import (
    lag_compensator, lead_compensator,
)
from academic_core.domain.circuits.control.discrete import (
    is_discrete_stable, matched_pole_zero, tustin, zoh,
)
from academic_core.domain.circuits.control.discrete_analysis import (
    step_response, steady_state_error,
)
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.identification import (
    FirstOrderFit, SecondOrderFit, arx_fit, first_order_fit, second_order_fit,
)
from academic_core.domain.circuits.control.canonical import (
    controllable_canonical_form, modal_canonical_form, observable_canonical_form,
)
from academic_core.domain.circuits.control.symbolic import linearize_expresion
from academic_core.domain.circuits.control.kalman import (
    hidden_modes,
    kalman_decomposition,
)
from academic_core.domain.circuits.control.nonlinear import (
    Linearization,
    linearize,
    poly_from_coeffs,
    poly_from_matrix,
    rational,
    static_linearization,
)
from academic_core.domain.circuits.control.locus import locus_steps
from academic_core.domain.circuits.control.margins import margins, nichols
from academic_core.domain.circuits.control.pid import (
    pid_with_derivative_filter, simulate_pid, ultimate_gain, ultimate_gain_routh,
    ziegler_nichols, ziegler_nichols_reaction,
)
from academic_core.domain.circuits.control.stability import jury_of_poly, routh_of_tf
from academic_core.domain.circuits.control.steady_state import error_constants
from academic_core.domain.circuits.control.state_design import (
    ackermann_gain, integral_action, lyapunov, lyapunov_stability, observer_gain,
    place_poles,
)
from academic_core.domain.circuits.control.statespace import (
    EIGEN_TOL, classify_eigenvalues, closed_loop_matrix, controllability_matrix,
    ctrb_rank, make_statespace, observability_matrix, obsv_rank, phase_portrait,
    ss_to_tf, tf_to_ss,
)
from academic_core.domain.circuits.control.tf import (
    feedback, make_tf, series, tf_to_zpk,
)
from academic_core.ui.theme import live


# --------------------------------------------------------------------------- #
# Paleta (solo dibujo)
# --------------------------------------------------------------------------- #

def _tono(token: str) -> QColor:
    """Un token del tema activo (``theme.live``), leído al pintar: sigue el modo claro/oscuro."""
    return QColor(getattr(live, token))


def mapea(rect, xmin, xmax, ymin, ymax, x, y):
    """Mapea el punto de valor ``(x, y)`` a píxeles dentro de ``rect``.

    ``rect`` es un ``QRectF``; ``y`` se invierte (el sentido positivo va hacia
    arriba). Función pura: mismas entradas, mismas salidas. Los extremos del
    rectángulo corresponden a ``(xmin, ymin)`` abajo-izquierda y ``(xmax, ymax)``
    arriba-derecha.
    """
    x0 = float(rect.left())
    y0 = float(rect.top())
    ancho = float(rect.width())
    alto = float(rect.height())
    fx = 0.0 if xmax == xmin else (float(x) - float(xmin)) / (float(xmax) - float(xmin))
    fy = 0.0 if ymax == ymin else (float(y) - float(ymin)) / (float(ymax) - float(ymin))
    return (x0 + fx * ancho, y0 + alto - fy * alto)


def _fin(valor):
    """``float`` finito de una cadena/Decimal, o ``None`` si no es numérico."""
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return v


def _pares(datos):
    """Lista de ``(x, y)`` finitos a partir de los ``(re_str, im_str)`` del dominio."""
    out = []
    for item in datos or ():
        try:
            re_s, im_s = item
        except (TypeError, ValueError):
            continue
        x, y = _fin(re_s), _fin(im_s)
        if x is None or y is None:
            continue
        out.append((x, y))
    return out


def _serie(datos):
    """Lista de ``float`` finitos a partir de una tupla de cadenas del dominio."""
    out = []
    for valor in datos or ():
        v = _fin(valor)
        if v is not None:
            out.append(v)
    return out


def _rango(valores, extra=()):
    """Rango ``(lo, hi)`` con un 10 % de margen; incluye ``extra`` y el 0."""
    vals = [v for v in valores if v is not None]
    vals.extend(extra)
    if not vals:
        return (-1.0, 1.0)
    lo, hi = min(vals), max(vals)
    if hi <= lo:
        d = 1.0 if lo == 0 else abs(lo) * 0.5
        lo, hi = lo - d, hi + d
    pad = (hi - lo) * 0.10
    return (lo - pad, hi + pad)


def _parse_pares(texto):
    """Lee una tabla de dos columnas (espacio o ``;``) a una lista de ``Decimal``.

    Ignora líneas vacías y comentarios (``#``). Lanza ``INVALID`` con el número de
    línea si una fila no tiene exactamente dos números.
    """
    pares = []
    for numero, raw in enumerate(str(texto).splitlines(), 1):
        linea = raw.strip()
        if not linea or linea.startswith("#"):
            continue
        partes = linea.replace(";", " ").split()
        if len(partes) != 2:
            raise ControlError(ControlStatus.INVALID,
                               "línea " + str(numero) + ": se esperan 2 valores")
        try:
            pares.append((Decimal(partes[0]), Decimal(partes[1])))
        except (InvalidOperation, ValueError):
            raise ControlError(ControlStatus.INVALID,
                               "línea " + str(numero) + ": número no válido")
    return pares


def _parse_matriz(texto):
    """Lee una matriz de ``Decimal`` (filas por salto de línea o ``;``).

    Los elementos van separados por espacios o comas; los decimales, con ``.``.
    Ignora líneas vacías y comentarios (``#``). Lanza ``INVALID`` si no es
    rectangular o si un elemento no es numérico.
    """
    filas = []
    for raw in str(texto).splitlines():
        linea = raw.strip()
        if not linea or linea.startswith("#"):
            continue
        for trozo in linea.split(";"):
            trozo = trozo.strip()
            if not trozo:
                continue
            partes = trozo.replace(",", " ").split()
            try:
                filas.append([Decimal(p) for p in partes])
            except (InvalidOperation, ValueError):
                raise ControlError(ControlStatus.INVALID,
                                   "número no válido en la matriz")
    if not filas:
        raise ControlError(ControlStatus.INVALID, "matriz vacía")
    ancho = len(filas[0])
    if ancho == 0 or any(len(fila) != ancho for fila in filas):
        raise ControlError(ControlStatus.INVALID, "la matriz debe ser rectangular")
    return filas


def _parse_lista(texto):
    """Lee una lista de ``Decimal`` (espacio, coma o ``;``); decimales con ``.``."""
    partes = str(texto).replace(";", " ").replace(",", " ").split()
    valores = []
    for parte in partes:
        try:
            valores.append(Decimal(parte))
        except (InvalidOperation, ValueError):
            raise ControlError(ControlStatus.INVALID, "número no válido en la lista")
    if not valores:
        raise ControlError(ControlStatus.INVALID, "lista vacía")
    return valores


def _texto(painter, x, y, txt, color=None, tam=8.5, centrado=True):
    if not txt:
        return
    color = _tono("ink") if color is None else color
    fuente = QFont(painter.font())
    fuente.setPointSizeF(max(6.5, min(12.0, tam)))
    painter.setFont(fuente)
    painter.setPen(color)
    bandera = int(Qt.AlignmentFlag.AlignCenter if centrado
                  else (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter))
    caja = QRectF(x - 90.0, y - 9.0, 180.0, 18.0)
    painter.drawText(caja, bandera, str(txt))


def _marco(painter, rect, xmin, xmax, ymin, ymax, *, rejilla=True):
    """Marco con rejilla tenue y ejes (real/jω o el cruce por 0)."""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(_tono("border_control"), 1.0))
    painter.drawRect(rect)
    if rejilla and xmax > xmin and ymax > ymin:
        painter.setPen(QPen(_tono("hairline"), 0.8))
        for i in range(1, 5):
            fx = xmin + (xmax - xmin) * i / 5.0
            px, _ = mapea(rect, xmin, xmax, ymin, ymax, fx, ymin)
            painter.drawLine(QPointF(px, rect.top()), QPointF(px, rect.bottom()))
            fy = ymin + (ymax - ymin) * i / 5.0
            _, py = mapea(rect, xmin, xmax, ymin, ymax, xmin, fy)
            painter.drawLine(QPointF(rect.left(), py), QPointF(rect.right(), py))
    painter.setPen(QPen(_tono("secondary"), 1.2))  # ejes y círculo unidad: información, ≥ 3:1 (CI-16 A8)
    if xmin <= 0.0 <= xmax:
        px, _ = mapea(rect, xmin, xmax, ymin, ymax, 0.0, ymin)
        painter.drawLine(QPointF(px, rect.top()), QPointF(px, rect.bottom()))
    if ymin <= 0.0 <= ymax:
        _, py = mapea(rect, xmin, xmax, ymin, ymax, xmin, 0.0)
        painter.drawLine(QPointF(rect.left(), py), QPointF(rect.right(), py))
    painter.restore()


def _linea(painter, rect, xmin, xmax, ymin, ymax, puntos, color, ancho=1.5):
    if len(puntos) < 2:
        return
    camino = QPainterPath()
    primero = mapea(rect, xmin, xmax, ymin, ymax, puntos[0][0], puntos[0][1])
    camino.moveTo(primero[0], primero[1])
    for (px, py) in puntos[1:]:
        m = mapea(rect, xmin, xmax, ymin, ymax, px, py)
        camino.lineTo(m[0], m[1])
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, ancho))
    painter.drawPath(camino)
    painter.restore()


def _cruz(painter, px, py, radio, color=None):
    color = _tono("ink") if color is None else color
    painter.save()
    painter.setPen(QPen(color, 1.8))
    painter.drawLine(QPointF(px - radio, py - radio), QPointF(px + radio, py + radio))
    painter.drawLine(QPointF(px - radio, py + radio), QPointF(px + radio, py - radio))
    painter.restore()


def _circulo(painter, px, py, radio, color=None, relleno=False):
    color = _tono("series4") if color is None else color
    painter.save()
    painter.setPen(QPen(color, 1.6))
    painter.setBrush(color if relleno else Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QPointF(px, py), radio, radio)
    painter.restore()


# --------------------------------------------------------------------------- #
# 1) Plano s (lugar de las raíces)
# --------------------------------------------------------------------------- #

def pinta_plano_s(painter, rect, *, polos=(), ceros=(), ramas=(), cerrado=(),
                  cruces=(), gain=""):
    """Pinta el plano s: polos abiertos ``×``, ceros ``○``, ramas del LGR,
    polos de lazo cerrado rellenos y los cruces con jω resaltados.

    Todas las coordenadas son los ``(re_str, im_str)`` del dominio; ``cruces``
    son ``(omega_str, gain_str)`` y se marcan en ``s = ±jω``. Con datos vacíos
    o declarados se dibujan solo los ejes.
    """
    if painter is None:
        return
    polos_p = _pares(polos)
    ceros_p = _pares(ceros)
    cerrado_p = _pares(cerrado)
    ramas_p = [_pares(rama) for rama in (ramas or ())]
    omegas = []
    for cruce in cruces or ():
        try:
            om = _fin(cruce[0])
        except (TypeError, IndexError):
            continue
        if om is not None:
            omegas.append(om)

    xs = [p[0] for p in polos_p] + [z[0] for z in ceros_p] + [c[0] for c in cerrado_p]
    ys = [p[1] for p in polos_p] + [z[1] for z in ceros_p] + [c[1] for c in cerrado_p]
    for rama in ramas_p:
        xs.extend(p[0] for p in rama)
        ys.extend(p[1] for p in rama)
    for om in omegas:
        xs.append(0.0)
        ys.extend((om, -om))
    xmin, xmax = _rango(xs, extra=(0.0,))
    ymin, ymax = _rango(ys, extra=(0.0,))

    _marco(painter, rect, xmin, xmax, ymin, ymax)

    # Ramas del lugar de las raíces (debajo de los marcadores).
    for rama in ramas_p:
        _linea(painter, rect, xmin, xmax, ymin, ymax, rama, _tono("series0"), 1.4)

    # Cruces con jω resaltados.
    for om in omegas:
        for signo in (1.0, -1.0):
            px, py = mapea(rect, xmin, xmax, ymin, ymax, 0.0, signo * om)
            _circulo(painter, px, py, 4.0, _tono("warning_ink"), relleno=True)

    # Ceros (○) antes que los polos (×).
    for (px_v, py_v) in ceros_p:
        px, py = mapea(rect, xmin, xmax, ymin, ymax, px_v, py_v)
        _circulo(painter, px, py, 4.5, _tono("series4"), relleno=False)
    for (px_v, py_v) in polos_p:
        px, py = mapea(rect, xmin, xmax, ymin, ymax, px_v, py_v)
        _cruz(painter, px, py, 4.5, _tono("ink"))

    # Polos de lazo cerrado a la ganancia actual (rellenos, encima).
    for (px_v, py_v) in cerrado_p:
        px, py = mapea(rect, xmin, xmax, ymin, ymax, px_v, py_v)
        _circulo(painter, px, py, 4.0, _tono("series3"), relleno=True)

    if gain:
        _texto(painter, rect.left() + 46.0, rect.top() + 12.0, "K = " + str(gain),
               _tono("ink"), 9.0)


# --------------------------------------------------------------------------- #
# 1b) Plano z (polos y ceros del modelo discreto)
# --------------------------------------------------------------------------- #

def pinta_plano_z(painter, rect, *, polos=(), ceros=(), titulo="plano z"):
    """Pinta el plano z: círculo unidad, polos ``×`` y ceros ``○``.

    Las coordenadas son los ``(re_str, im_str)`` del dominio. El círculo unidad
    se dibuja en coordenadas de datos (una elipse en píxeles si el lienzo no es
    cuadrado). Sin datos se dibujan solo los ejes y el círculo unidad.
    """
    if painter is None:
        return
    polos_p = _pares(polos)
    ceros_p = _pares(ceros)
    r = 1.3
    for (x, y) in polos_p + ceros_p:
        r = max(r, abs(x) * 1.12, abs(y) * 1.12)
    xmin, xmax = -r, r
    ymin, ymax = -r, r

    _marco(painter, rect, xmin, xmax, ymin, ymax, rejilla=False)

    centro = mapea(rect, xmin, xmax, ymin, ymax, 0.0, 0.0)
    borde_x = mapea(rect, xmin, xmax, ymin, ymax, 1.0, 0.0)
    borde_y = mapea(rect, xmin, xmax, ymin, ymax, 0.0, 1.0)
    rx = abs(borde_x[0] - centro[0])
    ry = abs(borde_y[1] - centro[1])
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(_tono("secondary"), 1.2))  # ejes y círculo unidad: información, ≥ 3:1 (CI-16 A8)
    painter.drawEllipse(QPointF(centro[0], centro[1]), rx, ry)
    painter.restore()

    for (px_v, py_v) in ceros_p:
        px, py = mapea(rect, xmin, xmax, ymin, ymax, px_v, py_v)
        _circulo(painter, px, py, 4.5, _tono("series4"), relleno=False)
    for (px_v, py_v) in polos_p:
        px, py = mapea(rect, xmin, xmax, ymin, ymax, px_v, py_v)
        _cruz(painter, px, py, 4.5, _tono("ink"))

    _texto(painter, rect.left() + 46.0, rect.top() + 12.0, titulo, _tono("ink"), 9.0)


# --------------------------------------------------------------------------- #
# 1c) Plano de fases (trayectorias de un sistema de dos estados)
# --------------------------------------------------------------------------- #

def pinta_plano_fases(painter, rect, *, trayectorias=(), titulo="plano de fases"):
    """Pinta el plano de fases: ejes, origen y las trayectorias.

    Cada trayectoria es una secuencia de pares ``(x1, x2)`` del dominio; aquí
    solo se convierten a píxeles (la aritmética de la imagen es de UI).
    """
    if painter is None:
        return
    puntos = []
    for trayectoria in trayectorias or ():
        for par in trayectoria:
            puntos.append((float(par[0]), float(par[1])))
    if not puntos:
        return
    xmin, xmax = _rango([p[0] for p in puntos], extra=(0.0,))
    ymin, ymax = _rango([p[1] for p in puntos], extra=(0.0,))

    _marco(painter, rect, xmin, xmax, ymin, ymax, rejilla=False)
    for indice, trayectoria in enumerate(trayectorias or ()):
        pixeles = [(float(par[0]), float(par[1])) for par in trayectoria]
        if len(pixeles) < 2:
            continue
        _linea(painter, rect, xmin, xmax, ymin, ymax, pixeles,
               _tono("series0") if indice == 0 else _tono("series1"), 1.3)
    px, py = mapea(rect, xmin, xmax, ymin, ymax, 0.0, 0.0)
    _cruz(painter, px, py, 4.0, _tono("ink"))
    _texto(painter, rect.left() + 46.0, rect.top() + 12.0, titulo, _tono("ink"), 9.0)


# --------------------------------------------------------------------------- #
# 2) Respuesta al escalón
# --------------------------------------------------------------------------- #

def pinta_escalon(painter, rect, *, tiempos=(), valores=()):
    """Pinta la curva del escalón de lazo cerrado con sus ejes."""
    if painter is None:
        return
    ts = _serie(tiempos)
    vs = _serie(valores)
    puntos = list(zip(ts, vs))
    xmin, xmax = _rango([t for (t, _v) in puntos], extra=(0.0,))
    ymin, ymax = _rango([v for (_t, v) in puntos], extra=(0.0,))
    _marco(painter, rect, xmin, xmax, ymin, ymax)
    if ymin <= 1.0 <= ymax:
        _, py = mapea(rect, xmin, xmax, ymin, ymax, xmin, 1.0)
        painter.save()
        painter.setPen(QPen(_tono("series1"), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(rect.left(), py), QPointF(rect.right(), py))
        painter.restore()
    _linea(painter, rect, xmin, xmax, ymin, ymax, puntos, _tono("series0"), 1.6)
    _texto(painter, rect.left() + 46.0, rect.top() + 12.0, "escalón", _tono("ink"), 9.0)


# --------------------------------------------------------------------------- #
# 3) Bode (magnitud y fase superpuestas, eje ω logarítmico compartido)
# --------------------------------------------------------------------------- #

def pinta_bode(painter, rect, *, omega=(), magnitud_db=(), fase_deg=()):
    """Pinta dos sub-gráficos apilados (|L| en dB y fase en grados) con el
    eje log-ω compartido y las referencias de 0 dB y −180°."""
    if painter is None:
        return
    omegas = _serie(omega)
    mags = _serie(magnitud_db)
    fases = _serie(fase_deg)

    lx = [math.log10(o) for o in omegas if o > 0.0]
    n = min(len(lx), len(mags), len(fases)) if lx else 0
    puntos_mag = [(lx[i], mags[i]) for i in range(n)]
    puntos_fase = [(lx[i], fases[i]) for i in range(n)]

    alto = float(rect.height())
    hueco = 22.0
    mitad = max(1.0, (alto - hueco) / 2.0)
    rect_mag = QRectF(rect.left(), rect.top(), rect.width(), mitad)
    rect_fase = QRectF(rect.left(), rect.top() + mitad + hueco,
                       rect.width(), max(1.0, alto - mitad - hueco))

    if puntos_mag:
        lxmin, lxmax = _rango([p[0] for p in puntos_mag])
    else:
        lxmin, lxmax = -2.0, 2.0
    lx_min = min(lxmin, lxmax)
    lx_max = max(lxmin, lxmax)

    if puntos_mag:
        mag_min, mag_max = _rango([p[1] for p in puntos_mag], extra=(0.0,))
    else:
        mag_min, mag_max = -40.0, 40.0
    if puntos_fase:
        f_min, f_max = _rango([p[1] for p in puntos_fase], extra=(-180.0,))
    else:
        f_min, f_max = -270.0, 0.0

    if mag_min <= 0.0 <= mag_max:
        _, py = mapea(rect_mag, lx_min, lx_max, mag_min, mag_max, lx_min, 0.0)
        painter.save()
        painter.setPen(QPen(_tono("series1"), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(rect_mag.left(), py), QPointF(rect_mag.right(), py))
        painter.restore()
    if f_min <= -180.0 <= f_max:
        _, py = mapea(rect_fase, lx_min, lx_max, f_min, f_max, lx_min, -180.0)
        painter.save()
        painter.setPen(QPen(_tono("series1"), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(rect_fase.left(), py), QPointF(rect_fase.right(), py))
        painter.restore()

    _marco(painter, rect_mag, lx_min, lx_max, mag_min, mag_max)
    _linea(painter, rect_mag, lx_min, lx_max, mag_min, mag_max, puntos_mag, _tono("series0"), 1.6)
    _texto(painter, rect_mag.left() + 46.0, rect_mag.top() + 10.0, "|L| (dB)",
           _tono("ink"), 8.5)

    _marco(painter, rect_fase, lx_min, lx_max, f_min, f_max)
    _linea(painter, rect_fase, lx_min, lx_max, f_min, f_max, puntos_fase, _tono("series0"), 1.6)
    _texto(painter, rect_fase.left() + 52.0, rect_fase.top() + 10.0, "fase (°)",
           _tono("ink"), 8.5)


# --------------------------------------------------------------------------- #
# 4) Nyquist
# --------------------------------------------------------------------------- #

def pinta_nyquist(painter, rect, *, puntos=(), marcador=("-1", "0"), n=None, p=None,
                  resaltado=None):
    """Pinta la curva de Nyquist, el marcador abierto en −1 y el texto ``n``/``p``.

    ``resaltado`` es un índice entero de ``puntos`` (el punto animado actual).
    """
    if painter is None:
        return
    pts = _pares(puntos)
    try:
        mx = _fin(marcador[0])
        my = _fin(marcador[1])
    except (TypeError, IndexError):
        mx, my = -1.0, 0.0
    if mx is None:
        mx = -1.0
    if my is None:
        my = 0.0

    xs = [x for (x, _y) in pts] + [mx]
    ys = [y for (_x, y) in pts] + [my]
    xmin, xmax = _rango(xs, extra=(0.0,))
    ymin, ymax = _rango(ys, extra=(0.0,))

    _marco(painter, rect, xmin, xmax, ymin, ymax)
    _linea(painter, rect, xmin, xmax, ymin, ymax, pts, _tono("series0"), 1.5)

    if isinstance(resaltado, int) and 0 <= resaltado < len(pts):
        px, py = mapea(rect, xmin, xmax, ymin, ymax, pts[resaltado][0], pts[resaltado][1])
        _circulo(painter, px, py, 4.0, _tono("warning_ink"), relleno=True)

    px, py = mapea(rect, xmin, xmax, ymin, ymax, mx, my)
    _circulo(painter, px, py, 5.0, _tono("series3"), relleno=False)
    _texto(painter, px, py - 11.0, "-1", _tono("series3"), 9.0)

    if n is not None or p is not None:
        etiqueta = "n = " + str(n) + ",  p = " + str(p)
        _texto(painter, rect.left() + 58.0, rect.top() + 12.0, etiqueta, _tono("ink"), 9.0)


def pinta_nichols(painter, rect, *, curva=(), m_circulos=(), n_circulos=(),
                  critico=("-180", "0")):
    """Pinta la carta de Nichols (fase en grados frente a ganancia en dB), contornos M/N
    y el punto crítico (−180°, 0 dB)."""
    if painter is None:
        return
    pts = _pares(curva)
    try:
        cx = _fin(critico[0])
        cy = _fin(critico[1])
    except (TypeError, IndexError):
        cx, cy = -180.0, 0.0
    if cx is None:
        cx = -180.0
    if cy is None:
        cy = 0.0

    xs = [x for (x, _y) in pts] + [cx, -270.0, 0.0]
    ys = [y for (_x, y) in pts] + [cy, -40.0, 40.0]
    xmin = max(-360.0, min(xs))
    xmax = min(90.0, max(xs))
    ymin = max(-80.0, min(ys))
    ymax = min(80.0, max(ys))
    if xmax <= xmin:
        xmin, xmax = -270.0, 0.0
    if ymax <= ymin:
        ymin, ymax = -40.0, 40.0

    _marco(painter, rect, xmin, xmax, ymin, ymax)
    for contorno in m_circulos:
        cpts = [(x, y) for (x, y) in _pares(contorno) if xmin <= x <= xmax and ymin <= y <= ymax]
        if len(cpts) >= 2:
            _linea(painter, rect, xmin, xmax, ymin, ymax, cpts, _tono("border_control"), 0.8)
    for contorno in n_circulos:
        cpts = [(x, y) for (x, y) in _pares(contorno) if xmin <= x <= xmax and ymin <= y <= ymax]
        if len(cpts) >= 2:
            _linea(painter, rect, xmin, xmax, ymin, ymax, cpts, _tono("border_control"), 0.6)
    if len(pts) >= 2:
        _linea(painter, rect, xmin, xmax, ymin, ymax, pts, _tono("series0"), 1.6)

    px, py = mapea(rect, xmin, xmax, ymin, ymax, cx, cy)
    _circulo(painter, px, py, 5.0, _tono("series3"), relleno=False)
    _texto(painter, px + 6.0, py - 10.0, "-180°, 0 dB", _tono("series3"), 8.5)
    _texto(painter, rect.left() + 58.0, rect.top() + 12.0,
           "Carta de Nichols (fase ° / ganancia dB)", _tono("ink"), 8.5)


# --------------------------------------------------------------------------- #
# El lienzo de un solo pintor
# --------------------------------------------------------------------------- #

class Lienzo(QWidget):
    """Widget de solo lectura que pinta lo que le fije ``set_pintor``.

    ``set_pintor`` guarda un ``callable(painter, QRectF)`` (o ``None`` para
    dejarlo en blanco) y ``paintEvent`` lo invoca dentro de un rectángulo con
    márgenes. No decide nada del dominio: dibuja.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pintor = None
        self.setMinimumSize(240, 180)
        self.setAccessibleName("Lienzo de control")

    def set_pintor(self, pintor) -> None:
        self._pintor = pintor if callable(pintor) else None
        self.update()

    def pintor(self):
        return self._pintor

    def minimumSizeHint(self) -> QSize:  # noqa: N802 — override de Qt
        return QSize(240, 180)

    def paintEvent(self, evento) -> None:  # noqa: N802 — override de Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), self.palette().base().color())
        if self._pintor is not None:
            rect = QRectF(self.rect()).adjusted(14.0, 12.0, -14.0, -12.0)
            self._pintor(painter, rect)
        painter.end()


# --------------------------------------------------------------------------- #
# La página: 3 vistas coordinadas + panel de pasos
# --------------------------------------------------------------------------- #

def _estado(status) -> str:
    if isinstance(status, ControlStatus):
        return status.value
    return str(status)


def _fmt_numero(valor) -> str:
    """``Decimal``, ``"inf"`` o ``None`` como texto legible (nunca «None»)."""
    if valor is None:
        return "no aplica"
    return str(valor)


def _fmt_autovalor(z) -> str:
    """Autovalor complejo como texto (parte imaginaria nula → solo la real)."""
    if abs(z.im) <= EIGEN_TOL:
        return str(z.re)
    signo = "+" if z.im >= 0 else "-"
    return str(z.re) + " " + signo + " " + str(abs(z.im)) + " i"


#: Ejemplo por defecto de la pestaña «Identificación»: escalón de un 1.er orden
#: ``K = 2``, ``tau = 3``, ``A = 1`` muestreado en ``t = 0..10`` (solo demo).
_EJEMPLO_ESCALON = "\n".join([
    "# t   y   (escalón de un 1.er orden, K≈2, τ≈3)",
    "0   0",
    "1   0.566937",
    "2   0.973165",
    "3   1.264241",
    "4   1.472806",
    "5   1.622249",
    "6   1.729329",
    "7   1.806057",
    "8   1.861034",
    "9   1.900425",
    "10  1.928652",
])


class ControlPage(QWidget):
    """Panel del bloque de control (§13.5): K + plano s/escalón/Bode/Nyquist.

    Los datos vienen íntegros del dominio (``plots``, ``locus_steps``,
    ``routh_of_tf``, ``margins``); esta página solo los reparte entre los
    lienzos y el panel de pasos. Un ``K`` deslizante mueve las cuatro vistas a
    la vez y, si el motor declara algo (entrada inválida, lazo inestable o
    marginal), el veredicto muestra el ``detail``/``status`` en vez de un número
    inventado.
    """

    PRESETS = (
        ("K/(s(s+1)(s+2))", "1", "1 3 2 0"),
        ("100/(s^2+10s+100)", "100", "1 10 100"),
        ("K/(s+1)", "1", "1 1"),
    )
    K_MIN = Decimal("0.01")
    K_MAX = Decimal("100")
    SLIDER_MAX = 1000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._num = tuple(ControlPage.PRESETS[0][1].split())
        self._den = tuple(ControlPage.PRESETS[0][2].split())
        self._k = Decimal("1")
        self.ultimo_splane = None
        self.ultimo_escalon = None
        self.ultimo_bode = None
        self.ultimo_nyquist = None
        self.ultimo_pasos = None
        self.ultimo_routh = None
        self.ultimo_margenes = None
        self.ultimo_error_constantes = None
        self.ultimo_nichols = None
        self.ultimo_jury = None
        self.ultimo_discreto = None
        self.ultimo_error_discreto = None
        self.ultimo_ajuste_pid = None
        self.ultimo_antiwindup = None
        self.ultimo_punto_crítico = None
        self.ultimo_identificacion = None
        self.ultimo_compensador = None
        self.ultimo_compensador_tf = None
        self.ultimo_ganancia = None
        self.ultimo_liapunov = None
        self.ultimo_clasificacion = None
        self.ultimo_retrato = None
        self.ultimo_kalman = None
        self.ultimo_integral = None
        self.ultimo_linealizacion = None
        self.ultimo_ocultos = None
        self.ultimo_veredicto = ""
        self._construye()
        self.recompute()
        self._actualizar_compensacion()
        self._actualizar_estado()
        self._actualizar_identificacion()

    # -- construcción -------------------------------------------------------
    def _construye(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(8, 8, 8, 8)
        raiz.setSpacing(8)

        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(QLabel("Numerador"))
        self.num_edit = QLineEdit(" ".join(self._num))
        self.num_edit.setAccessibleName("Coeficientes del numerador")
        self.num_edit.setMaximumWidth(150)
        fila.addWidget(self.num_edit)
        fila.addWidget(QLabel("Denominador"))
        self.den_edit = QLineEdit(" ".join(self._den))
        self.den_edit.setAccessibleName("Coeficientes del denominador")
        self.den_edit.setMaximumWidth(220)
        fila.addWidget(self.den_edit)

        self.presets = QComboBox()
        self.presets.setAccessibleName("Ejemplos de función de transferencia")
        for nombre, num, den in ControlPage.PRESETS:
            self.presets.addItem(nombre, (num, den))
        fila.addWidget(self.presets)
        fila.addStretch(1)
        raiz.addLayout(fila)

        # Second row: the gain, the step toggle and the verdict.
        # One row of everything needed 1370 px and made Circuitos scroll sideways (D15).
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(QLabel("K"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Ganancia K (escala logarítmica)")
        self.slider.setMinimum(0)
        self.slider.setMaximum(ControlPage.SLIDER_MAX)
        self.slider.setValue(self._pos_de_k(self._k))
        self.slider.setMinimumWidth(160)
        fila.addWidget(self.slider)

        self.k_edit = QLineEdit(str(self._k))
        self.k_edit.setReadOnly(True)
        self.k_edit.setAccessibleName("Valor exacto de K")
        self.k_edit.setMaximumWidth(130)
        fila.addWidget(self.k_edit)

        self.boton_pasos = QPushButton("Ver el paso")
        self.boton_pasos.setCheckable(True)
        self.boton_pasos.setAccessibleName("Ver el paso")
        fila.addWidget(self.boton_pasos)

        # One elided line (full text in the tooltip): wrapped, it asked for ~450 px of width
        # and, narrower, grew in height and squeezed the plots (D15).
        from academic_core.ui.workspace import ElidedLabel
        self.veredicto = ElidedLabel("sin datos")
        self.veredicto.setObjectName("CardStatus")
        self.veredicto.setAccessibleName("Veredicto del lazo")
        fila.addWidget(self.veredicto, 1)
        raiz.addLayout(fila)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(8)
        rejilla = QGridLayout()
        rejilla.setSpacing(6)
        self.lienzo_s = Lienzo()
        self.lienzo_s.setAccessibleName("Plano s y lugar de las raíces")
        self.lienzo_escalon = Lienzo()
        self.lienzo_escalon.setAccessibleName("Respuesta al escalón")
        self.lienzo_bode = Lienzo()
        self.lienzo_bode.setAccessibleName("Bode de lazo abierto")
        self.lienzo_nyquist = Lienzo()
        self.lienzo_nyquist.setAccessibleName("Nyquist de lazo abierto")
        rejilla.addWidget(self.lienzo_s, 0, 0)
        rejilla.addWidget(self.lienzo_escalon, 0, 1)
        rejilla.addWidget(self.lienzo_bode, 1, 0)
        rejilla.addWidget(self.lienzo_nyquist, 1, 1)
        cuerpo.addLayout(rejilla, 3)

        self.panel_pasos = QTextEdit(readOnly=True)
        self.panel_pasos.setAccessibleName("Pasos del lugar de las raíces")
        self.panel_pasos.setProperty("role", "mono")
        self.panel_pasos.setMinimumWidth(240)
        cuerpo.addWidget(self.panel_pasos, 2)
        self.panel_pasos.setVisible(False)

        # La vista de control reúne seis pestañas: el lugar de las raíces (la
        # vista clásica) y las vistas de compensación/estado/dominio digital/
        # PID/identificación, que muestran los resultados del motor tal cual
        # (aquí no se recalcula nada).
        # Tabs (spec §7.3): underline style, and only the shown view sets the minimum width,
        # or the widest hidden one makes Circuitos scroll sideways (D15).
        from academic_core.ui.workspace import Tabs
        self.tabs = Tabs()
        self.tabs.setAccessibleName("Vistas de control")
        pagina_raices = QWidget()
        pagina_raices.setLayout(cuerpo)
        self.tabs.addTab(pagina_raices, "Lugar de las raíces")
        self.tabs.addTab(self._tab_compensacion(), "Compensación")
        self.tabs.addTab(self._tab_estado(), "Estado")
        self.tabs.addTab(self._tab_discretizacion(), "Discretización")
        self.tabs.addTab(self._tab_pid(), "PID")
        self.tabs.addTab(self._tab_identificacion(), "Identificación")
        self.tabs.addTab(self._tab_polo_cero(), "Polos y ceros (arrastrar)")
        self.tabs.addTab(self._tab_nichols(), "Carta de Nichols")
        raiz.addWidget(self.tabs, 1)
        # El panel de pasos arranca oculto y solo aparece en la pestaña clásica.
        self.panel_pasos.setVisible(False)

        # Conexiones al final: los lienzos y el panel ya existen.
        self.num_edit.editingFinished.connect(self._leer_edits)
        self.den_edit.editingFinished.connect(self._leer_edits)
        self.presets.currentIndexChanged.connect(self._aplicar_preset)
        self.slider.valueChanged.connect(self._slider_movido)
        self.slider.sliderReleased.connect(self.recompute)
        self.boton_pasos.toggled.connect(self._toggle_pasos)

    # -- pestaña «Compensación» ---------------------------------------------
    def _tab_compensacion(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        # Label above each field (D8, §7.9): one row of six label+field pairs made the
        # Control view need 1227 px and Circuitos scroll sideways (D15).
        fila = QGridLayout()
        fila.setHorizontalSpacing(8)
        fila.setVerticalSpacing(4)
        comp_lab = QLabel("Compensador")
        fila.addWidget(comp_lab, 0, 0)
        self.comp_metodo = QComboBox()
        self.comp_metodo.setAccessibleName("Tipo de compensador")
        self.comp_metodo.addItem("Adelanto", "lead")
        self.comp_metodo.addItem("Atraso", "lag")
        self.comp_metodo.addItem("Adelanto + atraso", "serie")
        comp_lab.setBuddy(self.comp_metodo)
        fila.addWidget(self.comp_metodo, 1, 0)

        self._campos_comp = {}

        def _campo(clave, etiqueta, predeterminado, ancho=80):
            lab = QLabel(etiqueta)
            campo = QLineEdit(predeterminado)
            campo.setAccessibleName("Compensación " + etiqueta)
            campo.setMaximumWidth(ancho)
            lab.setBuddy(campo)
            col = len(self._campos_comp) + 1
            fila.addWidget(lab, 0, col)
            fila.addWidget(campo, 1, col)
            self._campos_comp[clave] = (lab, campo)
            return campo

        self.comp_phi = _campo("phi", "φ_m (°)", "45")
        self.comp_wm = _campo("wm", "ω_m", "3")
        self.comp_t_lead = _campo("t_lead", "T (adelanto)", "")
        self.comp_beta = _campo("beta", "β", "10")
        self.comp_t_lag = _campo("t_lag", "T (atraso)", "1")
        fila.setColumnStretch(len(self._campos_comp) + 1, 1)
        caja.addLayout(fila)

        self.lienzo_comp = Lienzo()
        self.lienzo_comp.setAccessibleName("Bode del compensador")
        caja.addWidget(self.lienzo_comp, 3)

        self.comp_salida = QTextEdit(readOnly=True)
        self.comp_salida.setAccessibleName("Compensador diseñado")
        self.comp_salida.setProperty("role", "mono")
        caja.addWidget(self.comp_salida, 2)

        nota = QLabel("Adelanto: φ_m con ω_m (o T); atraso: β > 1 y T > 0; en serie, "
                      "C(s) = C_adelanto(s)·C_atraso(s). La curva es el Bode del "
                      "compensador; el motor diseña y declara ceros, polos y pasos.")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        self.comp_metodo.currentIndexChanged.connect(
            lambda _index: self._actualizar_compensacion())
        for clave in ("phi", "wm", "t_lead", "beta", "t_lag"):
            self._campos_comp[clave][1].editingFinished.connect(
                self._actualizar_compensacion)
        return pagina

    # -- pestaña «Estado» ---------------------------------------------------
    def _tab_estado(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Diseño"))
        self.est_metodo = QComboBox()
        self.est_metodo.setAccessibleName("Diseño de estado")
        self.est_metodo.addItem("Colocar polos (K)", "place")
        self.est_metodo.addItem("Ackermann (K)", "ackermann")
        self.est_metodo.addItem("Observador (L)", "observer")
        self.est_metodo.addItem("Lyapunov (A, Q)", "lyapunov")
        self.est_metodo.addItem("Clasificación y controlabilidad", "clasif")
        self.est_metodo.addItem("Integral (estado aumentado)", "integral")
        self.est_metodo.addItem("Kalman (subespacios)", "kalman")
        self.est_metodo.addItem("Linealización", "lineal")
        self.est_metodo.addItem("Formas canónicas", "canonicas")
        self.est_metodo.addItem("Modos ocultos", "ocultos")
        fila.addWidget(self.est_metodo)
        self.est_polos_label = QLabel("Polos deseados")
        fila.addWidget(self.est_polos_label)
        self.est_polos = QLineEdit("-4 -5")
        self.est_polos.setAccessibleName("Polos deseados")
        self.est_polos.setMaximumWidth(180)
        fila.addWidget(self.est_polos)
        fila.addStretch(1)
        caja.addLayout(fila)

        rejilla = QGridLayout()
        rejilla.setSpacing(6)
        self._campos_estado = {}

        def _campo_estado(fila_indice, col, etiqueta, predeterminado):
            lab = QLabel(etiqueta)
            campo = QTextEdit()
            campo.setAccessibleName("Estado " + etiqueta)
            campo.setProperty("role", "mono")
            campo.setPlainText(predeterminado)
            campo.setMinimumHeight(54)
            campo.setMaximumWidth(150)
            rejilla.addWidget(lab, fila_indice, col)
            rejilla.addWidget(campo, fila_indice, col + 1)
            self._campos_estado[etiqueta] = (lab, campo)
            return campo

        self.est_a = _campo_estado(0, 0, "A", "0 1\n-2 -3")
        self.est_b = _campo_estado(0, 2, "B", "0\n1")
        self.est_c = _campo_estado(1, 0, "C", "1 0")
        self.est_q = _campo_estado(1, 2, "Q", "1 0\n0 1")
        self.est_k = _campo_estado(2, 0, "K (opcional)", "")
        caja.addLayout(rejilla)

        # Datos de la linealización (una o dos variables, polinomios racionales).
        self._campos_nl = {}
        fila_nl = QHBoxLayout()
        for etiqueta, predeterminado, ancho in (("E", "sen(x)", 130),
                                               ("N", "1 0 0", 100),
                                               ("D", "1 0 1", 100),
                                               ("x0", "1", 60),
                                               ("u0", "1", 60)):
            lab = QLabel(etiqueta)
            campo = QLineEdit(predeterminado)
            campo.setAccessibleName("Linealización " + etiqueta)
            campo.setMaximumWidth(ancho)
            fila_nl.addWidget(lab)
            fila_nl.addWidget(campo)
            self._campos_nl[etiqueta] = (lab, campo)
        self.nl_tipo = QComboBox()
        self.nl_tipo.setAccessibleName("Tipo de no linealidad")
        self.nl_tipo.addItem("Racional (N/D)", "racional")
        self.nl_tipo.addItem("Expresión exacta", "expresion")
        fila_nl.addWidget(self.nl_tipo)
        fila_nl.addStretch(1)
        caja.addLayout(fila_nl)

        self.lienzo_fases = Lienzo()
        self.lienzo_fases.setAccessibleName("Plano de fases")
        caja.addWidget(self.lienzo_fases, 2)

        self.est_salida = QTextEdit(readOnly=True)
        self.est_salida.setAccessibleName("Diseño de estado (resultado)")
        self.est_salida.setProperty("role", "mono")
        caja.addWidget(self.est_salida, 1)

        nota = QLabel("A (n×n), B (n×1), C (1×n) y Q (n×n); polos deseados separados "
                      "por espacios. Filas por salto de línea o «;», decimales con «.». "
                      "El motor coloca los polos (Ackermann o por coeficientes), diseña "
                      "el observador por dualidad o resuelve Lyapunov.")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        self.est_metodo.currentIndexChanged.connect(
            lambda _index: self._actualizar_estado())
        self.nl_tipo.currentIndexChanged.connect(
            lambda _index: self._actualizar_estado())
        self.est_polos.editingFinished.connect(self._actualizar_estado)
        for etiqueta in ("A", "B", "C", "Q", "K (opcional)"):
            self._campos_estado[etiqueta][1].textChanged.connect(
                self._actualizar_estado)
        return pagina

    # -- pestaña «Discretización» ------------------------------------------
    def _tab_discretizacion(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Método"))
        self.disc_metodo = QComboBox()
        self.disc_metodo.setAccessibleName("Método de discretización")
        for etiqueta in ("ZOH", "Tustin", "MPZ"):
            self.disc_metodo.addItem(etiqueta)
        fila.addWidget(self.disc_metodo)
        fila.addWidget(QLabel("T"))
        self.disc_t = QLineEdit("0.1")
        self.disc_t.setAccessibleName("Periodo de muestreo T")
        self.disc_t.setMaximumWidth(90)
        fila.addWidget(self.disc_t)
        fila.addWidget(QLabel("ω para MPZ"))
        self.disc_match = QLineEdit("")
        self.disc_match.setAccessibleName("Frecuencia de ajuste (MPZ)")
        self.disc_match.setPlaceholderText("vacío = DC")
        self.disc_match.setMaximumWidth(120)
        fila.addWidget(self.disc_match)
        fila.addWidget(QLabel("Entrada"))
        self.disc_entrada = QComboBox()
        self.disc_entrada.setAccessibleName("Entrada para el error en régimen permanente")
        self.disc_entrada.addItem("Escalón", "step")
        self.disc_entrada.addItem("Rampa", "ramp")
        self.disc_entrada.addItem("Parábola", "parabola")
        fila.addWidget(self.disc_entrada)
        fila.addStretch(1)
        caja.addLayout(fila)

        graficos = QHBoxLayout()
        self.lienzo_z = Lienzo()
        self.lienzo_z.setAccessibleName("Plano z del modelo discreto")
        self.lienzo_escalon_d = Lienzo()
        self.lienzo_escalon_d.setAccessibleName("Escalón discreto")
        graficos.addWidget(self.lienzo_z)
        graficos.addWidget(self.lienzo_escalon_d)
        caja.addLayout(graficos, 3)

        self.disc_salida = QTextEdit(readOnly=True)
        self.disc_salida.setAccessibleName("Modelo discreto")
        self.disc_salida.setProperty("role", "mono")
        caja.addWidget(self.disc_salida, 1)

        nota = QLabel("Se discretiza el lazo L(s) = K·N(s)/D(s) con los valores de "
                      "arriba; el modelo, su plano z, su escalón discreto (lazo "
                      "cerrado) y el error en régimen permanente los declara el motor.")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        self.disc_metodo.currentIndexChanged.connect(
            lambda _index: self._actualizar_discretizacion())
        self.disc_entrada.currentIndexChanged.connect(
            lambda _index: self._actualizar_discretizacion())
        self.disc_t.editingFinished.connect(self._actualizar_discretizacion)
        self.disc_match.editingFinished.connect(self._actualizar_discretizacion)
        return pagina

    # -- pestaña «PID» ------------------------------------------------------
    def _tab_pid(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        def _campo(padre, etiqueta: str, predeterminado: str,
                   ancho: int = 60) -> QLineEdit:
            padre.addWidget(QLabel(etiqueta))
            campo = QLineEdit(predeterminado)
            campo.setAccessibleName("PID " + etiqueta)
            campo.setMaximumWidth(ancho)
            padre.addWidget(campo)
            return campo

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Tipo"))
        self.pid_tipo = QComboBox()
        self.pid_tipo.setAccessibleName("Tipo de controlador Z-N")
        for etiqueta in ("P", "PI", "PID"):
            self.pid_tipo.addItem(etiqueta)
        self.pid_tipo.setCurrentText("PID")
        fila.addWidget(self.pid_tipo)
        fila.addWidget(QLabel("Datos Z-N"))
        self.pid_zona = QComboBox()
        self.pid_zona.setAccessibleName("Origen de los datos Ziegler-Nichols")
        self.pid_zona.addItem("Curva de reacción", "reaccion")
        self.pid_zona.addItem("Oscilación sostenida", "oscilacion")
        fila.addWidget(self.pid_zona)
        fila.addStretch(1)
        caja.addLayout(fila)

        fila_datos = QHBoxLayout()
        self.pid_caja_reaccion = QWidget()
        fr = QHBoxLayout(self.pid_caja_reaccion)
        fr.setContentsMargins(0, 0, 0, 0)
        fr.setSpacing(6)
        self.pid_k = _campo(fr, "K", "2")
        self.pid_tau = _campo(fr, "τ", "1")
        self.pid_l = _campo(fr, "L", "0.5")
        fila_datos.addWidget(self.pid_caja_reaccion)

        self.pid_caja_oscilacion = QWidget()
        fo = QHBoxLayout(self.pid_caja_oscilacion)
        fo.setContentsMargins(0, 0, 0, 0)
        fo.setSpacing(6)
        self.pid_ku = _campo(fo, "K_u", "5")
        self.pid_pu = _campo(fo, "P_u", "1")
        self.pid_boton_ku = QPushButton("K_u del lazo")
        self.pid_boton_ku.setAccessibleName("Calcular K_u del lazo actual")
        fo.addWidget(self.pid_boton_ku)
        fila_datos.addWidget(self.pid_caja_oscilacion)
        fila_datos.addStretch(1)
        caja.addLayout(fila_datos)

        fila_aw = QHBoxLayout()
        self.pid_n = _campo(fila_aw, "N (filtro)", "10")
        self.pid_tt = _campo(fila_aw, "Tt", "1")
        self.pid_umax = _campo(fila_aw, "U máx", "10", 70)
        fila_aw.addWidget(QLabel("Anti-windup"))
        self.pid_modo = QComboBox()
        self.pid_modo.setAccessibleName("Modo anti-windup")
        self.pid_modo.addItem("Condicional", "conditional")
        self.pid_modo.addItem("Back-cálculo", "backcalc")
        self.pid_modo.addItem("Sin anti-windup", "off")
        fila_aw.addWidget(self.pid_modo)
        fila_aw.addStretch(1)
        caja.addLayout(fila_aw)

        self.pid_salida = QTextEdit(readOnly=True)
        self.pid_salida.setAccessibleName("Ajuste PID y simulación anti-windup")
        self.pid_salida.setProperty("role", "mono")
        caja.addWidget(self.pid_salida, 1)

        nota = QLabel("Ziegler-Nichols de curva de reacción (K, τ, L) o de oscilación "
                      "sostenida (K_u, P_u, calculables del lazo con el botón); "
                      "después, el PID con filtro derivativo y la simulación del "
                      "integrador ante un error unidad con saturación ±U máx.")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        for campo in (self.pid_k, self.pid_tau, self.pid_l, self.pid_n,
                      self.pid_tt, self.pid_umax, self.pid_ku, self.pid_pu):
            campo.editingFinished.connect(self._actualizar_pid)
        self.pid_tipo.currentIndexChanged.connect(self._actualizar_pid)
        self.pid_zona.currentIndexChanged.connect(self._actualizar_pid)
        self.pid_modo.currentIndexChanged.connect(self._actualizar_pid)
        self.pid_boton_ku.clicked.connect(self._calcular_ku)
        return pagina

    # -- pestaña «Polos y ceros» (CI-7 ola 39, §8.9.1) ----------------------------
    def _tab_polo_cero(self) -> QWidget:
        """El plano s con polos y ceros arrastrables; el Bode y el escalón
        reaccionan (el cálculo es del dominio, ``circuits.polo_cero``)."""
        from academic_core.ui.polo_cero import PoloCeroPlot
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        nota = QLabel("Arrastra los polos (×) y ceros (○) del plano s; el Bode y la "
                      "respuesta al escalón se recalculan. Ganancia en continua fija "
                      "a 1. Teclado: [ y ] eligen el elemento; Alt + flechas lo mueven.")
        nota.setWordWrap(True)
        caja.addWidget(nota)
        self.polo_cero = PoloCeroPlot()
        caja.addWidget(self.polo_cero, 1)
        return pagina

    # -- pestaña «Identificación» -------------------------------------------
    def _tab_identificacion(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Método"))
        self.id_metodo = QComboBox()
        self.id_metodo.setAccessibleName("Método de identificación")
        self.id_metodo.addItem("Escalón 1.er orden", "first")
        self.id_metodo.addItem("Escalón 2.º orden", "second")
        self.id_metodo.addItem("ARX (u, y)", "arx")
        fila.addWidget(self.id_metodo)

        def _campo(padre, etiqueta, predeterminado, ancho=70):
            padre.addWidget(QLabel(etiqueta))
            campo = QLineEdit(predeterminado)
            campo.setAccessibleName("Identificación " + etiqueta)
            campo.setMaximumWidth(ancho)
            padre.addWidget(campo)
            return campo

        self.id_caja_escalon = QWidget()
        ce = QHBoxLayout(self.id_caja_escalon)
        ce.setContentsMargins(0, 0, 0, 0)
        ce.setSpacing(6)
        self.id_a = _campo(ce, "A", "1")
        self.id_ts = _campo(ce, "t_s", "0")
        self.id_tf = _campo(ce, "T_f", "", 90)
        fila.addWidget(self.id_caja_escalon)

        self.id_caja_arx = QWidget()
        ca = QHBoxLayout(self.id_caja_arx)
        ca.setContentsMargins(0, 0, 0, 0)
        ca.setSpacing(6)
        self.id_na = _campo(ca, "na", "1", 50)
        self.id_nb = _campo(ca, "nb", "1", 50)
        self.id_dt = _campo(ca, "dt", "1", 60)
        fila.addWidget(self.id_caja_arx)

        fila.addStretch(1)
        caja.addLayout(fila)

        self.id_datos = QTextEdit()
        self.id_datos.setAccessibleName("Datos de identificación")
        self.id_datos.setProperty("role", "mono")
        self.id_datos.setPlainText(_EJEMPLO_ESCALON)
        self.id_datos.setMinimumHeight(120)
        caja.addWidget(self.id_datos, 2)

        self.id_salida = QTextEdit(readOnly=True)
        self.id_salida.setAccessibleName("Modelo identificado")
        self.id_salida.setProperty("role", "mono")
        caja.addWidget(self.id_salida, 1)

        nota = QLabel("Datos de dos columnas (espacio o «;», decimales con «.»): "
                      "«t y» para el escalón y «u y» para ARX. El motor identifica el "
                      "modelo o declara por qué no puede.")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        self.id_metodo.currentIndexChanged.connect(
            lambda _index: self._actualizar_identificacion())
        self.id_datos.textChanged.connect(self._actualizar_identificacion)
        for campo in (self.id_a, self.id_ts, self.id_tf, self.id_na, self.id_nb,
                      self.id_dt):
            campo.editingFinished.connect(self._actualizar_identificacion)
        return pagina

    # -- K en escala logarítmica -------------------------------------------
    def _k_de_pos(self, pos: int) -> Decimal:
        lo = math.log10(float(ControlPage.K_MIN))
        hi = math.log10(float(ControlPage.K_MAX))
        t = min(1.0, max(0.0, pos / float(ControlPage.SLIDER_MAX)))
        valor = 10.0 ** (lo + t * (hi - lo))
        return Decimal(f"{valor:.6g}")

    def _pos_de_k(self, k: Decimal) -> int:
        try:
            lg = math.log10(float(k))
        except (ValueError, OverflowError):
            return 0
        lo = math.log10(float(ControlPage.K_MIN))
        hi = math.log10(float(ControlPage.K_MAX))
        if hi <= lo:
            return 0
        t = (lg - lo) / (hi - lo)
        return int(round(min(1.0, max(0.0, t)) * ControlPage.SLIDER_MAX))

    def _slider_movido(self, pos: int) -> None:
        """Mueve ``K`` y su etiqueta al instante; recalcula al soltar el deslizador."""
        self._k = self._k_de_pos(pos)
        self.k_edit.setText(str(self._k))

    def _toggle_pasos(self, activo: bool) -> None:
        self.panel_pasos.setVisible(bool(activo))

    # -- entrada ------------------------------------------------------------
    def _leer_edits(self) -> None:
        self._num = tuple(t for t in self.num_edit.text().split() if t)
        self._den = tuple(t for t in self.den_edit.text().split() if t)
        self.recompute()

    def _aplicar_preset(self, indice: int) -> None:
        datos = self.presets.itemData(indice)
        if not datos:
            return
        num, den = datos
        self._num = tuple(num.split())
        self._den = tuple(den.split())
        self.num_edit.setText(num)
        self.den_edit.setText(den)
        self.recompute()

    def set_loop(self, num_coeffs, den_coeffs) -> None:
        """Fija numerador y denominador (cadenas) y recalcula las vistas."""
        self._num = tuple(str(c).strip() for c in num_coeffs)
        self._den = tuple(str(c).strip() for c in den_coeffs)
        self.num_edit.setText(" ".join(self._num))
        self.den_edit.setText(" ".join(self._den))
        self.recompute()

    def set_gain(self, k) -> None:
        """Fija la ganancia exacta ``K`` (str/Decimal/int) y recalcula."""
        try:
            valor = Decimal(str(k).strip())
        except (InvalidOperation, ValueError, AttributeError, TypeError):
            valor = None
        if valor is None or not valor.is_finite() or valor <= 0:
            self._k = None
            self.k_edit.setText(str(k))
        else:
            self._k = valor
            self.k_edit.setText(str(valor))
            self.slider.blockSignals(True)
            self.slider.setValue(self._pos_de_k(valor))
            self.slider.blockSignals(False)
        self.recompute()

    # -- cálculo y reparto --------------------------------------------------
    def _declarar(self, status, detail: str) -> None:
        self.ultimo_veredicto = _estado(status) + ": " + str(detail)
        self.veredicto.setText(self.ultimo_veredicto)
        for lienzo in (self.lienzo_s, self.lienzo_escalon, self.lienzo_bode,
                       self.lienzo_nyquist):
            lienzo.set_pintor(None)
        self.panel_pasos.setPlainText(self.ultimo_veredicto)
        self.ultimo_discreto = None
        self.ultimo_error_discreto = None
        self.ultimo_ajuste_pid = None
        self.ultimo_antiwindup = None
        self.lienzo_z.set_pintor(None)
        self.lienzo_escalon_d.set_pintor(None)
        self.disc_salida.setPlainText(self.ultimo_veredicto)
        self.pid_salida.setPlainText(self.ultimo_veredicto)

    def recompute(self) -> None:
        """Reparte los datos del dominio entre los cuatro lienzos y los textos."""
        self.ultimo_splane = None
        self.ultimo_escalon = None
        self.ultimo_bode = None
        self.ultimo_nyquist = None
        self.ultimo_pasos = None
        self.ultimo_routh = None
        self.ultimo_margenes = None
        self.ultimo_error_constantes = None
        self.ultimo_nichols = None
        self.ultimo_jury = None

        if self._k is None:
            self._declarar(ControlStatus.INVALID, "K debe ser un número positivo")
            return

        k = self._k
        try:
            base = make_tf(list(self._num), list(self._den))
        except ControlError as exc:
            self._declarar(exc.status, str(exc))
            return
        except Exception as exc:  # entrada del usuario: nunca dejar caer la UI
            self._declarar(ControlStatus.INVALID, str(exc))
            return
        try:
            lazo = make_tf(base.num.scale(k), base.den)
        except ControlError as exc:
            self._declarar(exc.status, str(exc))
            return

        # Datos del dominio (nada se recalcula aquí).
        sp = plots.sample_locus(base, gain=k)
        # ``step_curve`` escala su propio lazo por la ganancia: se le pasa la
        # planta sin escalar y la K exacta, para que el escalón corresponda a
        # la misma ganancia que las demás vistas.
        esc = plots.step_curve(base, k)
        bode = plots.bode_sweep(lazo)
        nyq = plots.nyquist_curve(lazo)

        self.ultimo_splane = sp
        self.ultimo_escalon = esc
        self.ultimo_bode = bode
        self.ultimo_nyquist = nyq

        try:
            self.ultimo_pasos = locus_steps(base)
        except ControlError:
            self.ultimo_pasos = None
        try:
            self.ultimo_routh = routh_of_tf(feedback(lazo))
        except ControlError:
            self.ultimo_routh = None
        try:
            self.ultimo_margenes = margins(lazo)
        except ControlError:
            self.ultimo_margenes = None
        try:
            self.ultimo_error_constantes = error_constants(lazo)
        except ControlError:
            self.ultimo_error_constantes = None

        self._pinta(sp, esc, bode, nyq)
        self._escribe(sp, esc, bode, nyq)
        self._actualizar_nichols(lazo)

        # Las otras dos pestañas parten del mismo lazo exacto L(s) = K·N/D.
        self._actualizar_discretizacion(lazo)
        self._actualizar_pid()

    def _pinta(self, sp, esc, bode, nyq) -> None:
        if sp is not None and sp.status == ControlStatus.COMPLETED:

            def pintar_s(painter, rect, _sp=sp):
                pinta_plano_s(painter, rect, polos=_sp.polos, ceros=_sp.ceros,
                              ramas=_sp.ramas, cerrado=_sp.cerrado,
                              cruces=_sp.cruces, gain=_sp.gain)

            self.lienzo_s.set_pintor(pintar_s)
        else:
            self.lienzo_s.set_pintor(None)

        if esc is not None and esc.status == ControlStatus.COMPLETED:

            def pintar_esc(painter, rect, _esc=esc):
                pinta_escalon(painter, rect, tiempos=_esc.tiempos, valores=_esc.valores)

            self.lienzo_escalon.set_pintor(pintar_esc)
        else:
            self.lienzo_escalon.set_pintor(None)

        if bode is not None and bode.status == ControlStatus.COMPLETED:

            def pintar_bode(painter, rect, _b=bode):
                pinta_bode(painter, rect, omega=_b.omega,
                           magnitud_db=_b.magnitud_db, fase_deg=_b.fase_deg)

            self.lienzo_bode.set_pintor(pintar_bode)
        else:
            self.lienzo_bode.set_pintor(None)

        if nyq is not None and nyq.status == ControlStatus.COMPLETED:

            def pintar_nyq(painter, rect, _n=nyq):
                pinta_nyquist(painter, rect, puntos=_n.puntos,
                              marcador=_n.marcador, n=_n.n, p=_n.p)

            self.lienzo_nyquist.set_pintor(pintar_nyq)
        else:
            self.lienzo_nyquist.set_pintor(None)

    def _escribe(self, sp, esc, bode, nyq) -> None:
        partes = []
        if self.ultimo_routh is not None:
            partes.append("Routh lazo cerrado: " + self.ultimo_routh.verdict
                          + " (" + self.ultimo_routh.detail + ")")
        if self.ultimo_margenes is not None:
            mar = self.ultimo_margenes
            gm = mar.gain_margin if mar.gain_margin else "n/d"
            gm_db = (" (" + mar.gain_margin_db + " dB)") if mar.gain_margin_db else ""
            pm = mar.phase_margin_deg if mar.phase_margin_deg else "n/d"
            partes.append("MG " + gm + gm_db + " a ω_pc=" + (mar.omega_pc or "n/d")
                          + "; MF " + pm + "° a ω_gc=" + (mar.omega_gc or "n/d"))
        if self.ultimo_error_constantes is not None:
            ec = self.ultimo_error_constantes
            partes.append("Tipo " + str(ec.system_type)
                          + ": K_p=" + _fmt_numero(ec.kp)
                          + ", K_v=" + _fmt_numero(ec.kv)
                          + ", K_a=" + _fmt_numero(ec.ka))
        if nyq is not None:
            partes.append("Nyquist n=" + str(nyq.n) + ", p=" + str(nyq.p)
                          + ", z=" + str(nyq.z)
                          + (" (estable)" if nyq.estable else " (inestable)"))
        for etiqueta, rep in (("plano s", sp), ("escalón", esc),
                              ("Bode", bode), ("Nyquist", nyq)):
            if rep is not None and rep.status != ControlStatus.COMPLETED:
                partes.append(etiqueta + " " + _estado(rep.status) + ": " + rep.detail)
        self.ultimo_veredicto = " | ".join(partes) if partes else "sin datos"
        self.veredicto.setText(self.ultimo_veredicto)

        lineas = []
        if self.ultimo_pasos is not None:
            pasos = self.ultimo_pasos
            lineas.append("Lugar de las raíces — " + _estado(pasos.status)
                          + ": " + pasos.detail)
            for i, paso in enumerate(pasos.steps, 1):
                lineas.append(str(i) + ". [" + paso.regla + "] " + paso.texto)
        else:
            lineas.append("Sin narrativa del lugar de las raíces.")
        lineas.append("")
        lineas.append(self.ultimo_veredicto)
        self.panel_pasos.setPlainText("\n".join(lineas))

    # -- pestaña «Compensación» ---------------------------------------------
    def _actualizar_compensacion(self) -> None:
        """Diseña el/los compensadores y dibuja su Bode (todo del motor)."""
        self.ultimo_compensador = None
        self.ultimo_compensador_tf = None
        self.lienzo_comp.set_pintor(None)
        metodo = self.comp_metodo.currentData()
        visibles = {
            "lead": ("phi", "wm", "t_lead"),
            "lag": ("beta", "t_lag"),
            "serie": ("phi", "wm", "t_lead", "beta", "t_lag"),
        }[metodo]
        for clave, (lab, campo) in self._campos_comp.items():
            visible = clave in visibles
            lab.setVisible(visible)
            campo.setVisible(visible)

        try:
            disenos = []
            if metodo in ("lead", "serie"):
                phi = Decimal(self.comp_phi.text().strip())
                wm_txt = self.comp_wm.text().strip()
                t_txt = self.comp_t_lead.text().strip()
                if wm_txt:
                    disenos.append(lead_compensator(phi, omega_m=Decimal(wm_txt)))
                elif t_txt:
                    disenos.append(lead_compensator(phi, T=Decimal(t_txt)))
                else:
                    raise ControlError(ControlStatus.INVALID,
                                       "ω_m o T (adelanto) requerido")
            if metodo in ("lag", "serie"):
                disenos.append(lag_compensator(Decimal(self.comp_beta.text().strip()),
                                               Decimal(self.comp_t_lag.text().strip())))
        except ControlError as exc:
            self.comp_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except (InvalidOperation, ValueError, AttributeError):
            self.comp_salida.setPlainText(
                "INVALID: φ_m, ω_m, T, β deben ser números")
            return

        total = disenos[0].tf
        for diseno in disenos[1:]:
            total = series(total, diseno.tf)
        self.ultimo_compensador = disenos
        self.ultimo_compensador_tf = total

        lineas = []
        for diseno in disenos:
            titulo = "Adelanto" if diseno.kind == "lead" else "Atraso"
            if diseno.detail:
                titulo += " — " + diseno.detail
            lineas.append(titulo)
            lineas.append("  cero = " + str(diseno.zero) + " ; polo = " + str(diseno.pole)
                          + " ; T = " + str(diseno.T))
            if diseno.alpha is not None:
                lineas.append("  α = " + str(diseno.alpha) + " ; φ_m = " + str(diseno.phi_m_deg)
                              + "° ; ω_m = " + str(diseno.omega_m)
                              + " ; |C(jω_m)| = " + str(diseno.gain_at_m))
            if diseno.beta is not None:
                lineas.append("  β = " + str(diseno.beta))
            lineas.extend("  " + paso for paso in diseno.pasos)
        if len(disenos) > 1:
            lineas.append("C(s) en serie = C_adelanto(s)·C_atraso(s)")
        lineas.append("num(C) = " + "  ".join(str(c) for c in total.num.coeffs))
        lineas.append("den(C) = " + "  ".join(str(c) for c in total.den.coeffs))
        self.comp_salida.setPlainText("\n".join(lineas))

        try:
            bode = plots.bode_sweep(total)
        except ControlError as exc:
            lineas.append("bode: " + _estado(exc.status) + ": " + str(exc))
            self.comp_salida.setPlainText("\n".join(lineas))
            return
        if bode.status == ControlStatus.COMPLETED:

            def pintar_bode_comp(painter, rect, _b=bode):
                pinta_bode(painter, rect, omega=_b.omega,
                           magnitud_db=_b.magnitud_db, fase_deg=_b.fase_deg)

            self.lienzo_comp.set_pintor(pintar_bode_comp)

    # -- pestaña «Estado» ---------------------------------------------------
    def _linealizacion_del_motor(self):
        """Linealiza la no linealidad que declara la pestaña.

        Con el tipo «Racional» la no linealidad es ``N/D`` (polinomios
        racionales) y la linealización es la del motor exacto; con el tipo
        «Expresión exacta» es una expresión del motor simbólico (``sen(x)``,
        ``-x+u^2``…) y la respuesta son **expresiones exactas** (``cos(1)``), no
        decimales.
        """
        n_txt = self._campos_nl["N"][1].text().strip()
        d_txt = self._campos_nl["D"][1].text().strip()
        e_txt = self._campos_nl["E"][1].text().strip()
        x0_txt = self._campos_nl["x0"][1].text().strip()
        u0_txt = self._campos_nl["u0"][1].text().strip()
        if self.nl_tipo.currentData() == "expresion":
            if not e_txt:
                raise ControlError(ControlStatus.INVALID, "E requerido")
            if not x0_txt:
                raise ControlError(ControlStatus.INVALID, "x0 requerido")
            x0 = _parse_lista(x0_txt)
            u0 = _parse_lista(u0_txt) if u0_txt else [Decimal(0)]
            return linearize_expresion([e_txt], x0, u0)
        if not n_txt:
            raise ControlError(ControlStatus.INVALID, "N requerido")
        if not u0_txt:
            raise ControlError(ControlStatus.INVALID, "u0 requerido")
        u0 = _parse_lista(u0_txt)
        if len(u0) != 1:
            raise ControlError(ControlStatus.INVALID,
                               "esta vista admite un solo punto de entrada")
        if x0_txt:
            num = poly_from_matrix(_parse_matriz(n_txt))
            den = poly_from_matrix(_parse_matriz(d_txt)) if d_txt else ()
            x0 = _parse_lista(x0_txt)
            if len(x0) != 1:
                raise ControlError(ControlStatus.INVALID,
                                   "esta vista admite un solo estado")
            return linearize([rational(num, den)], x0, u0)
        num = poly_from_coeffs(_parse_lista(n_txt))
        den = poly_from_coeffs(_parse_lista(d_txt)) if d_txt else ()
        ganancia, valor = static_linearization(rational(num, den), u0[0])
        return Linearization(a=(), b=((ganancia,),), values=(valor,),
                             equilibrium=(valor == 0),
                             detail="no linealidad estática: ganancia df/du")

    def _actualizar_estado(self) -> None:
        """Coloca polos, diseña el observador o resuelve Lyapunov (todo del motor)."""
        self.ultimo_ganancia = None
        self.ultimo_liapunov = None
        self.ultimo_clasificacion = None
        self.ultimo_retrato = None
        self.ultimo_kalman = None
        self.ultimo_integral = None
        self.ultimo_linealizacion = None
        metodo = self.est_metodo.currentData()
        visibles = {
            "place": ("A", "B"),
            "ackermann": ("A", "B"),
            "observer": ("A", "C"),
            "lyapunov": ("A", "Q"),
            "clasif": ("A", "B", "C", "K (opcional)"),
            "integral": ("A", "B", "C"),
            "kalman": ("A", "B", "C"),
            "lineal": (),
            "canonicas": ("A", "B", "C"),
            "ocultos": ("A", "B", "C"),
        }[metodo]
        for etiqueta, (lab, campo) in self._campos_estado.items():
            visible = etiqueta in visibles
            lab.setVisible(visible)
            campo.setVisible(visible)
        for etiqueta, (lab, campo) in self._campos_nl.items():
            visible = metodo == "lineal"
            lab.setVisible(visible)
            campo.setVisible(visible)
        self.nl_tipo.setVisible(metodo == "lineal")
        expresion = (metodo == "lineal"
                     and self.nl_tipo.currentData() == "expresion")
        racional = (metodo == "lineal" and not expresion)
        for etiqueta in ("E",):
            lab, campo = self._campos_nl[etiqueta]
            lab.setVisible(expresion)
            campo.setVisible(expresion)
        for etiqueta in ("N", "D"):
            lab, campo = self._campos_nl[etiqueta]
            lab.setVisible(racional)
            campo.setVisible(racional)
        for etiqueta in ("x0", "u0"):
            lab, campo = self._campos_nl[etiqueta]
            lab.setVisible(metodo == "lineal")
            campo.setVisible(metodo == "lineal")
        self.lienzo_fases.setVisible(metodo == "clasif")
        self.lienzo_fases.set_pintor(None)
        usa_polos = metodo in ("place", "ackermann", "observer", "integral")
        self.est_polos.setVisible(usa_polos)
        self.est_polos_label.setVisible(usa_polos)

        try:
            if metodo == "lineal":
                resultado = self._linealizacion_del_motor()
            else:
                a = _parse_matriz(self.est_a.toPlainText())
                if metodo == "lyapunov":
                    q_txt = self.est_q.toPlainText().strip()
                    resultado = (lyapunov(a, _parse_matriz(q_txt)) if q_txt
                                 else lyapunov_stability(a))
                elif metodo == "clasif":
                    modelo = make_statespace(
                        a,
                        _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()),
                        [[0]],
                    )
                    resultado = classify_eigenvalues(modelo)
                elif metodo == "kalman":
                    modelo = make_statespace(
                        a,
                        _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()),
                        [[0]],
                    )
                    resultado = kalman_decomposition(modelo)
                elif metodo == "integral":
                    resultado = integral_action(
                        a,
                        _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()),
                        _parse_lista(self.est_polos.text()),
                    )
                elif metodo == "canonicas":
                    modelo = make_statespace(
                        a,
                        _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()),
                        [[0]],
                    )
                    lineas = ["Formas canónicas del modelo"]
                    for nombre, funcion in (("controlable", controllable_canonical_form),
                                            ("observable", observable_canonical_form),
                                            ("modal", modal_canonical_form)):
                        try:
                            forma = funcion(modelo)
                        except ControlError as exc:
                            lineas.append(nombre + ": " + _estado(exc.status)
                                          + ": " + str(exc))
                            continue
                        lineas.append(nombre + ": A' =")
                        if forma.a:
                            lineas.extend("  " + "  ".join(str(v) for v in fila)
                                          for fila in forma.a)
                            lineas.append("  B' = "
                                          + "  ".join("  ".join(str(v) for v in fila)
                                                      for fila in forma.b))
                            lineas.append("  C' = "
                                          + "  ".join("  ".join(str(v) for v in fila)
                                                      for fila in forma.c))
                        else:
                            lineas.append("  " + forma.detail)
                        if forma.poles:
                            lineas.append("  polos = " + ", ".join(forma.poles))
                    self.est_salida.setPlainText("\n".join(lineas))
                    return
                elif metodo == "ocultos":
                    modelo = make_statespace(
                        a,
                        _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()),
                        [[0]],
                    )
                    ocultos = hidden_modes(modelo)
                    self.ultimo_ocultos = ocultos
                    lineas = ["Modos ocultos — " + ocultos.detail]
                    lineas.append("dimensión oculta = " + str(ocultos.dimension))
                    lineas.append("polinomio característico = "
                                  + "  ".join(str(v) for v in ocultos.polynomial))
                    lineas.append("veredicto de Routh = " + ocultos.verdict)
                    lineas.append("detectable: " + ("sí" if ocultos.detectable else "no"))
                    self.est_salida.setPlainText("\n".join(lineas))
                    return
                else:
                    polos = _parse_lista(self.est_polos.text())
                    if metodo == "observer":
                        ganancia = observer_gain(
                            a, _parse_matriz(self.est_c.toPlainText()), polos)
                    else:
                        b = _parse_matriz(self.est_b.toPlainText())
                        ganancia = (ackermann_gain(a, b, polos) if metodo == "ackermann"
                                    else place_poles(a, b, polos))
        except ControlError as exc:
            self.est_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except (InvalidOperation, ValueError, AttributeError) as exc:
            self.est_salida.setPlainText("INVALID: " + str(exc))
            return

        if metodo == "lineal":
            self.ultimo_linealizacion = resultado
            lineas = ["Linealización (jacobiano exacto) — " + resultado.detail]
            if resultado.a:
                lineas.append("A = " + "  ".join(
                    "  ".join(str(v) for v in fila) for fila in resultado.a))
                lineas.append("B = " + "  ".join(
                    "  ".join(str(v) for v in fila) for fila in resultado.b))
            else:
                lineas.append("ganancia df/du = " + "  ".join(
                    str(v) for v in resultado.b[0]))
            lineas.append("f(x0, u0) = "
                          + ", ".join(str(v) for v in resultado.values))
            self.est_salida.setPlainText("\n".join(lineas))
            return
        if metodo == "kalman":
            self.ultimo_kalman = resultado
            dims = resultado.dimensions()
            lineas = ["Descomposición de Kalman — " + resultado.detail]
            lineas.append("dimensiones co/cu/uo/uu = " + " / ".join(
                str(dims[clave]) for clave in ("co", "cu", "uo", "uu")))
            for nombre, base in (("co", resultado.co), ("cu", resultado.cu),
                                 ("uo", resultado.uo), ("uu", resultado.uu)):
                if not base:
                    continue
                lineas.append(nombre + ":")
                lineas.extend("  " + "  ".join(str(v) for v in vec) for vec in base)
            lineas.append("A' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.a)
            lineas.append("B' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.b)
            lineas.append("C' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.c)
            self.est_salida.setPlainText("\n".join(lineas))
            return
        if metodo == "integral":
            self.ultimo_integral = resultado
            lineas = ["Acción integral (estado aumentado) — " + resultado.detail]
            lineas.append("A' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.a)
            lineas.append("B' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.b)
            lineas.append("C' =")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.c)
            lineas.append("K (aumentada) = " + "  ".join(str(v) for v in resultado.k))
            lineas.append("Kx = " + "  ".join(str(v) for v in resultado.kx)
                          + " ; Ki = " + "  ".join(str(v) for v in resultado.ki))
            self.est_salida.setPlainText("\n".join(lineas))
            return

        if metodo == "clasif":
            self.ultimo_clasificacion = resultado
            n = len(a)
            lineas = ["Clasificación del origen — " + resultado.detail]
            lineas.append("tipo = " + resultado.kind
                          + " ; asintóticamente estable: "
                          + ("sí" if resultado.stable else "no")
                          + " ; neutral (marginal): "
                          + ("sí" if resultado.marginal else "no"))
            lineas.append("autovalores: " + "  ".join(
                _fmt_autovalor(z) for z in resultado.eigenvalues))
            lineas.append("controlabilidad: rango " + str(ctrb_rank(modelo))
                          + " de " + str(n))
            lineas.extend("  " + "  ".join(str(v) for v in fila)
                          for fila in controllability_matrix(modelo))
            lineas.append("observabilidad: rango " + str(obsv_rank(modelo))
                          + " de " + str(n))
            lineas.extend("  " + "  ".join(str(v) for v in fila)
                          for fila in observability_matrix(modelo))
            # Plano de fases: trayectoria de A y, si se da K, la del lazo cerrado.
            try:
                retrato = phase_portrait(modelo, t_end=Decimal("10"), steps=160)
                self.ultimo_retrato = retrato
                trazos = list(retrato.trajectories)
                k_txt = self.est_k.toPlainText().strip()
                if k_txt:
                    k = _parse_lista(k_txt)
                    a_cerrado = closed_loop_matrix(
                        a, _parse_matriz(self.est_b.toPlainText()), k)
                    cerrado = make_statespace(
                        a_cerrado, _parse_matriz(self.est_b.toPlainText()),
                        _parse_matriz(self.est_c.toPlainText()), [[0]])
                    retrato_cerrado = phase_portrait(cerrado, t_end=Decimal("10"),
                                                    steps=160)
                    self.ultimo_retrato = retrato_cerrado
                    trazos = list(retrato_cerrado.trajectories) + trazos
                    lineas.append("lazo cerrado: K = " + "  ".join(str(v) for v in k))
                lineas.append("plano de fases: " + retrato.kind)
                self.lienzo_fases.set_pintor(
                    lambda p, r, _t=trazos: pinta_plano_fases(p, r, trayectorias=_t))
            except ControlError as exc:
                lineas.append("plano de fases: " + _estado(exc.status) + ": " + str(exc))
        elif metodo == "lyapunov":
            self.ultimo_liapunov = resultado
            lineas = ["Lyapunov A^T P + P A = -Q"]
            lineas.append("estable (P definida positiva): "
                          + ("sí" if resultado.stable else "no"))
            lineas.append("menores principales = "
                          + "  ".join(str(m) for m in resultado.minors))
            lineas.append("P:")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.p)
            lineas.append("Q:")
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in resultado.q)
        else:
            self.ultimo_ganancia = ganancia
            filas = ganancia if metodo == "observer" else (ganancia,)
            titulo = "L (observador)" if metodo == "observer" else (
                "K (Ackermann)" if metodo == "ackermann" else "K (por coeficientes)")
            lineas = [titulo + ":"]
            lineas.extend("  " + "  ".join(str(v) for v in fila) for fila in filas)
            lineas.append("eig(A - L C) en los polos deseados" if metodo == "observer"
                          else "u = -K x coloca eig(A - B K) en los polos deseados")
        self.est_salida.setPlainText("\n".join(lineas))

    # -- pestaña «Discretización» ------------------------------------------
    def _actualizar_discretizacion(self, lazo=None) -> None:
        """Discretiza el lazo con el motor y muestra el modelo tal cual.

        ``lazo`` lo pasa ``recompute`` (el L(s) exacto ya formado); cuando la
        llamada viene de la propia pestaña se reconstruye desde los campos.
        """
        self.ultimo_discreto = None
        self.ultimo_error_discreto = None
        self.lienzo_z.set_pintor(None)
        self.lienzo_escalon_d.set_pintor(None)
        if lazo is None:
            try:
                base = make_tf(list(self._num), list(self._den))
                lazo = make_tf(base.num.scale(self._k), base.den) if self._k else None
            except ControlError:
                lazo = None
            except Exception:
                lazo = None
        if lazo is None:
            self.disc_salida.setPlainText("Sin lazo válido.")
            return
        try:
            t = Decimal(self.disc_t.text().strip())
        except (InvalidOperation, AttributeError):
            self.disc_salida.setPlainText("INVALID: T debe ser un número")
            return
        metodo = self.disc_metodo.currentText()
        try:
            if metodo == "Tustin":
                res = tustin(lazo, t)
                tf = res.tf
                cabecera = "Tustin (T = " + str(t) + ", c = " + str(res.c) + ")"
            elif metodo == "MPZ":
                texto = self.disc_match.text().strip()
                match = Decimal(texto) if texto else None
                res = matched_pole_zero(lazo, t, match_at=match)
                tf = res.tf
                cabecera = "MPZ (T = " + str(t) + "): " + res.detail
            else:  # ZOH
                ss = tf_to_ss(lazo)
                zd = zoh(ss.a, ss.b, t)
                tf = ss_to_tf(make_statespace(zd.phi, zd.gamma, ss.c, ss.d))
                cabecera = "ZOH (T = " + str(t) + ")"
        except ControlError as exc:
            self.disc_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except Exception as exc:  # entrada del usuario: nunca dejar caer la UI
            self.disc_salida.setPlainText("INVALID: " + str(exc))
            return
        self.ultimo_discreto = tf
        self.ultimo_error_discreto = None
        estable = is_discrete_stable(tf.den.coeffs)
        try:
            jury = jury_of_poly(tf.den)
        except ControlError:
            jury = None
        self.ultimo_jury = jury
        lineas = [
            cabecera,
            "num(z) = " + "  ".join(str(c) for c in tf.num.coeffs),
            "den(z) = " + "  ".join(str(c) for c in tf.den.coeffs),
            "estable (|z| < 1): " + ("sí" if estable else "no"),
        ]
        if jury is not None:
            lineas.append("")
            lineas.append("Criterio de Jury — " + _estado(jury.status)
                          + " (estable: " + ("sí" if jury.stable else "no") + "): " + jury.detail)
            for cond in jury.conditions:
                lineas.append("  " + cond)
            if jury.table:
                lineas.append("Tabla de Jury:")
                for idx_fila, fila in enumerate(jury.table):
                    lineas.append("  fila " + str(idx_fila) + ": " + "  ".join(fila))
        # Error en régimen permanente discreto: lo declara el motor.
        try:
            error = steady_state_error(tf, self.disc_entrada.currentData(), t)
        except ControlError as exc:
            error = None
            lineas.append("")
            lineas.append("error en régimen permanente: " + _estado(exc.status)
                          + ": " + str(exc))
        if error is not None:
            self.ultimo_error_discreto = error
            consts = error.constants
            lineas.append("")
            lineas.append("Error en régimen permanente (discreto) — " + error.detail)
            lineas.append("tipo de sistema (polos en z=1) = " + str(consts.system_type))
            lineas.append("K_p = " + _fmt_numero(consts.kp) + " ; K_v = "
                          + _fmt_numero(consts.kv) + " ; K_a = "
                          + _fmt_numero(consts.ka))
            lineas.append("e_ss = " + _fmt_numero(error.e_ss)
                          + " ; aplicable: " + ("sí" if error.applicable else "no")
                          + " ; lazo cerrado estable: "
                          + ("sí" if error.closed_loop_stable else "no"))
            lineas.extend("  " + paso for paso in error.steps)
        self.disc_salida.setPlainText("\n".join(lineas))

        # Plano z (polos/ceros del modelo) y escalón discreto de lazo cerrado.
        try:
            zpk = tf_to_zpk(tf)
            polos = tuple((str(z.re), str(z.im)) for z in zpk.poles)
            ceros = tuple((str(z.re), str(z.im)) for z in zpk.zeros)
        except ControlError:
            polos, ceros = (), ()
        try:
            valores = step_response(tf, 40)
            tiempos = tuple(str(k) for k in range(len(valores)))
        except ControlError:
            valores, tiempos = (), ()
        self.lienzo_z.set_pintor(
            lambda p, r, _p=polos, _c=ceros: pinta_plano_z(p, r, polos=_p, ceros=_c))
        self.lienzo_escalon_d.set_pintor(
            lambda p, r, _t=tiempos, _v=valores: pinta_escalon(
                p, r, tiempos=_t, valores=_v))

    # -- pestaña «PID» ------------------------------------------------------
    def _calcular_ku(self) -> None:
        """K_u y P_u del lazo actual (bisección de fase del motor)."""
        try:
            planta = make_tf(list(self._num), list(self._den))
        except ControlError as exc:
            self.pid_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        try:
            # Primero el camino exacto (Routh); si no hay borde de estabilidad,
            # se intenta la bisección de fase.
            try:
                punto = ultimate_gain_routh(planta)
            except ControlError:
                punto = ultimate_gain(planta)
        except ControlError as exc:
            self.pid_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except Exception as exc:
            self.pid_salida.setPlainText("INVALID: " + str(exc))
            return
        self.pid_ku.setText(punto.ku)
        self.pid_pu.setText(punto.period_u)
        self.ultimo_punto_crítico = punto
        self._actualizar_pid()
        if punto.detail and "Routh" in punto.detail:
            # El camino exacto explica cómo es la K_u (racional o algebraica).
            self.pid_salida.setPlainText(
                self.pid_salida.toPlainText() + "\n\nPunto crítico: " + punto.detail)

    def _actualizar_pid(self) -> None:
        """Ajuste Z-N, filtro derivativo y anti-windup (todo del motor)."""
        self.ultimo_ajuste_pid = None
        self.ultimo_antiwindup = None
        zona = self.pid_zona.currentData()
        self.pid_caja_reaccion.setVisible(zona == "reaccion")
        self.pid_caja_oscilacion.setVisible(zona == "oscilacion")
        try:
            if zona == "oscilacion":
                ku = Decimal(self.pid_ku.text().strip())
                pu = Decimal(self.pid_pu.text().strip())
                ajuste = ziegler_nichols(ku, pu, self.pid_tipo.currentText())
                cabecera = ("Ziegler-Nichols de oscilación sostenida — " + ajuste.kind)
            else:
                k = Decimal(self.pid_k.text().strip())
                tau = Decimal(self.pid_tau.text().strip())
                l = Decimal(self.pid_l.text().strip())
                ajuste = ziegler_nichols_reaction(k, tau, l, self.pid_tipo.currentText())
                cabecera = "Curva de reacción de Ziegler-Nichols — " + ajuste.kind
        except ControlError as exc:
            self.pid_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except (InvalidOperation, AttributeError):
            if zona == "oscilacion":
                self.pid_salida.setPlainText("INVALID: K_u y P_u deben ser números")
            else:
                self.pid_salida.setPlainText("INVALID: K, τ y L deben ser números")
            return
        except Exception as exc:
            self.pid_salida.setPlainText("INVALID: " + str(exc))
            return
        self.ultimo_ajuste_pid = ajuste
        lineas = [cabecera,
                  "Kp = " + ajuste.kp]
        for etiqueta, valor in (("Ti", ajuste.ti), ("Td", ajuste.td),
                                ("Ki", ajuste.ki), ("Kd", ajuste.kd)):
            if valor:
                lineas.append(etiqueta + " = " + valor)

        if ajuste.kind == "PID":
            try:
                n = Decimal(self.pid_n.text().strip())
                filtro = pid_with_derivative_filter(
                    ajuste.compensator.kp, ajuste.compensator.ti,
                    ajuste.compensator.td, n)
                lineas.append("PID con filtro derivativo (N = " + str(n) + "):")
                lineas.append("  num = " + "  ".join(str(c) for c in filtro.num.coeffs))
                lineas.append("  den = " + "  ".join(str(c) for c in filtro.den.coeffs))
            except ControlError as exc:
                lineas.append("filtro derivativo: " + _estado(exc.status) + ": " + str(exc))
            except (InvalidOperation, AttributeError):
                lineas.append("filtro derivativo: INVALID: N debe ser un número")

        # Simulación del integrador ante un error unidad con saturación.
        modo = self.pid_modo.currentData()
        try:
            umax = Decimal(self.pid_umax.text().strip())
            if modo == "off":
                sim = simulate_pid(
                    [Decimal(1)] * 20, ajuste.compensator.kp, ajuste.compensator.ki,
                    ajuste.compensator.kd, Decimal(1), u_min=-umax, u_max=umax,
                    anti_windup=False)
            elif modo == "backcalc":
                tt = Decimal(self.pid_tt.text().strip())
                sim = simulate_pid(
                    [Decimal(1)] * 20, ajuste.compensator.kp, ajuste.compensator.ki,
                    ajuste.compensator.kd, Decimal(1), u_min=-umax, u_max=umax,
                    anti_windup=True, mode="backcalc", tracking_time=tt)
            else:
                sim = simulate_pid(
                    [Decimal(1)] * 20, ajuste.compensator.kp, ajuste.compensator.ki,
                    ajuste.compensator.kd, Decimal(1), u_min=-umax, u_max=umax,
                    anti_windup=True)
            self.ultimo_antiwindup = sim
            lineas.append("Anti-windup " + self.pid_modo.currentText()
                          + " (error unidad, |u| ≤ " + str(umax) + "):")
            lineas.append("  integral final = " + str(sim.integral[-1])
                          + " ; salida final = " + str(sim.output[-1]))
        except ControlError as exc:
            lineas.append("anti-windup: " + _estado(exc.status) + ": " + str(exc))
        except (InvalidOperation, AttributeError):
            lineas.append("anti-windup: INVALID: U máx/Tt deben ser números")
        self.pid_salida.setPlainText("\n".join(lineas))

    # -- pestaña «Identificación» -------------------------------------------
    def _actualizar_identificacion(self) -> None:
        """Identifica un modelo del motor (escalón 1.er/2.º orden o ARX)."""
        self.ultimo_identificacion = None
        metodo = self.id_metodo.currentData()
        escalon = metodo != "arx"
        self.id_caja_escalon.setVisible(escalon)
        self.id_caja_arx.setVisible(not escalon)
        try:
            pares = _parse_pares(self.id_datos.toPlainText())
        except ControlError as exc:
            self.id_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        if len(pares) < 3:
            self.id_salida.setPlainText("INVALID: se necesitan al menos 3 muestras")
            return
        try:
            if not escalon:
                na = int(self.id_na.text().strip())
                nb = int(self.id_nb.text().strip())
                res = arx_fit([p[0] for p in pares], [p[1] for p in pares], na=na, nb=nb)
            else:
                amp = Decimal(self.id_a.text().strip())
                ts = Decimal(self.id_ts.text().strip())
                tf_txt = self.id_tf.text().strip()
                tf_val = Decimal(tf_txt) if tf_txt else None
                tiempos = [p[0] for p in pares]
                valores = [p[1] for p in pares]
                funcion = second_order_fit if metodo == "second" else first_order_fit
                res = funcion(tiempos, valores, input_amplitude=amp,
                              step_time=ts, final_value=tf_val)
        except ControlError as exc:
            self.id_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        except (InvalidOperation, ValueError, AttributeError) as exc:
            self.id_salida.setPlainText("INVALID: " + str(exc))
            return
        self.ultimo_identificacion = res
        lineas = []
        if isinstance(res, (FirstOrderFit, SecondOrderFit)):
            lineas.append("Escalón " + ("2.º" if isinstance(res, SecondOrderFit)
                                        else "1.er") + " orden — " + res.detail)
            lineas.append("K = " + str(res.gain))
            if isinstance(res, FirstOrderFit):
                lineas.append("τ = " + str(res.tau) + " ; L = " + str(res.delay))
            else:
                lineas.append("ζ = " + str(res.zeta) + " ; ω_n = " + str(res.omega_n)
                              + " ; sobrepaso = " + str(res.overshoot)
                              + " ; t_p = " + str(res.peak_time))
            lineas.append("T_i = " + str(res.initial_value)
                          + " ; T_f = " + str(res.final_value))
        else:
            lineas.append("ARX — " + res.detail)
            lineas.append("a = " + "  ".join(str(v) for v in res.a))
            lineas.append("b = " + "  ".join(str(v) for v in res.b))
            lineas.append("filas = " + str(res.rows) + " ; rms residual = "
                          + str(res.residual_rms))
            modelo = res.discrete_tf()
            lineas.append("G(z) = B(z)/A(z):")
            lineas.append("  num = " + "  ".join(str(c) for c in modelo.num.coeffs))
            lineas.append("  den = " + "  ".join(str(c) for c in modelo.den.coeffs))
            if res.na == 1 and res.nb == 1:
                try:
                    dt = Decimal(self.id_dt.text().strip())
                    gain, tau = res.first_order_gain_tau(dt)
                    lineas.append("equivalente continuo: K = " + str(gain)
                                  + ", τ = " + str(tau))
                except ControlError as exc:
                    lineas.append("equivalente continuo: " + _estado(exc.status)
                                  + ": " + str(exc))
                except (InvalidOperation, AttributeError):
                    lineas.append("equivalente continuo: INVALID: dt debe ser un número")
        self.id_salida.setPlainText("\n".join(lineas))

    # -- pestaña «Carta de Nichols» -----------------------------------------
    def _tab_nichols(self) -> QWidget:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(8, 8, 8, 8)
        caja.setSpacing(8)

        self.lienzo_nichols = Lienzo()
        self.lienzo_nichols.setAccessibleName("Carta de Nichols")
        caja.addWidget(self.lienzo_nichols, 3)

        self.nichols_salida = QTextEdit(readOnly=True)
        self.nichols_salida.setAccessibleName("Resumen de la carta de Nichols")
        self.nichols_salida.setProperty("role", "mono")
        caja.addWidget(self.nichols_salida, 1)
        return pagina

    def _actualizar_nichols(self, lazo) -> None:
        self.ultimo_nichols = None
        try:
            rep = nichols(lazo, por_decada=10)
        except ControlError as exc:
            self.lienzo_nichols.set_pintor(None)
            self.nichols_salida.setPlainText(_estado(exc.status) + ": " + str(exc))
            return
        self.ultimo_nichols = rep
        self.lienzo_nichols.set_pintor(
            lambda p, r, _rep=rep: pinta_nichols(
                p, r,
                curva=_rep.curva,
                m_circulos=_rep.m_circulos,
                n_circulos=_rep.n_circulos,
                critico=_rep.critico,
            )
        )
        mar = rep.margenes
        lineas = [
            "Carta de Nichols — " + _estado(rep.status)
            + (" (estable en lazo cerrado)" if rep.estable else " (inestable en lazo cerrado)"),
            "Curva: " + str(len(rep.curva)) + " puntos; contornos M: "
            + ", ".join(rep.m_valores) + "; contornos N: " + ", ".join(rep.n_valores) + "°",
        ]
        if mar is not None:
            gm = mar.gain_margin_db or mar.gain_margin or "n/d"
            pm = mar.phase_margin_deg or "n/d"
            lineas.append("MG = " + gm + " dB ; MF = " + pm + "°")
        if rep.detail:
            lineas.append(rep.detail)
        self.nichols_salida.setPlainText("\n".join(lineas))
