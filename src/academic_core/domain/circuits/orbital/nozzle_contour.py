# SPDX-License-Identifier: MIT
"""Contorno de tobera bell (aproximación de Huzel-Rao, práctica estándar).

Construcción declarada (NO es el método de características completo de Rao):
arco circular de garganta de radio 0.5·rt que gira el flujo hasta el ángulo
del cono equivalente, sección recta cónica corta y arco parabólico (Hermite
cúbica) que devuelve la pared a axial en la salida, con longitud axial bell
≈ 0.8 × la del cono de 15° de igual expansión (relación empírica clásica de
Rao/Huzel). El método de características con reflexiones queda como hueco
declarado; esta aproximación da el contorno suave estándar usado para el
dimensionado preliminar, con el Mach de salida isentrópico de la relación
área-Mach exacta resuelta por Newton en Decimal."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)

NOZZLE_CONTOUR_VERSION = "ae-nozzle-contour/1"

_D = Decimal


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v


def area_mach_ratio(*, mach: object, gamma: object) -> Decimal:
    """Relación isentrópica A/A* = (1/M)·[(2/(γ+1))(1+γ−1)/2·M²)]^((γ+1)/(2(γ−1)))."""
    m = _pos(mach, "Mach")
    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    ctx = make_context()
    gm1 = ctx.subtract(g, 1)
    base = ctx.multiply(ctx.divide(2, ctx.add(g, 1)),
                        ctx.add(1, ctx.multiply(ctx.divide(gm1, 2), ctx.multiply(m, m))))
    exponent = ctx.divide(ctx.add(g, 1), ctx.multiply(2, gm1))
    return ctx.divide(ctx.power(base, exponent), m)


def mach_from_area_ratio(*, area_ratio: object, gamma: object,
                         supersonic: bool = True,
                         tolerance: object = _D("1E-14")) -> Decimal:
    """Mach desde A/A* por Newton (rama supersónica por defecto; M ≥ 1)."""
    eps = _pos(area_ratio, "relación de áreas")
    g = _pos(gamma, "γ")
    tol = _pos(tolerance, "tolerancia")
    if eps < 1:
        raise _fail(ControlStatus.INVALID, "A/A* >= 1")
    ctx = make_context()
    if eps == 1:
        return _D(1)
    # Semilla: correlación suave (o 2.0 si no supersónico).
    m = _D(2) if supersonic else _D("0.5")
    for _ in range(200):
        f = ctx.subtract(area_mach_ratio(mach=m, gamma=g), eps)
        if ctx.abs(f) < tol:
            return m
        hstep = ctx.multiply(_D("1E-8"), m)
        deriv = ctx.divide(ctx.subtract(area_mach_ratio(mach=ctx.add(m, hstep), gamma=g),
                                        area_mach_ratio(mach=m, gamma=g)), hstep)
        if deriv == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "derivada nula en inversión área-Mach")
        m = ctx.subtract(m, ctx.divide(f, deriv))
        if supersonic and m < 1:
            m = _D(1) + _D("1E-9")
        if not supersonic and m <= 0:
            m = _D("0.5")
    raise _fail(ControlStatus.UNSUPPORTED, "inversión área-Mach sin converger")


@dataclass(frozen=True)
class BellContour:
    """Contorno bell (x axial desde la garganta, y radio de pared), en metros.

    points: polilínea densa del contorno completo (garganta→salida).
    cone_length_m: longitud axial del cono equivalente (15° por defecto).
    bell_length_m: longitud axial bell adoptada (length_ratio × cone_length).
    exit_mach: Mach isentrópico de la relación de áreas de diseño.
    divergence_factor_cone: λ = (1+cos θc)/2 del cono equivalente (referencia)."""
    throat_radius_m: Decimal
    exit_radius_m: Decimal
    expansion_ratio: Decimal
    cone_half_angle_rad: Decimal
    cone_length_m: Decimal
    bell_length_m: Decimal
    exit_mach: Decimal
    divergence_factor_cone: Decimal
    points: tuple


def _hermite(p0, p1, m0, m1, t):
    """Hermite cúbica escalar en t∈[0,1] con derivadas m0, m1 (respecto a t)."""
    t2 = t * t
    t3 = t2 * t
    return ((2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * m0
            + (-2 * t3 + 3 * t2) * p1 + (t3 - t2) * m1)


def bell_nozzle_contour(*, throat_radius_m: object, expansion_ratio: object,
                        gamma: object, cone_half_angle_deg: object = 15,
                        length_ratio: object = _D("0.8"),
                        throat_arc_radius_factor: object = _D("0.5"),
                        stations_per_section: int = 24) -> BellContour:
    """Contorno bell Huzel-Rao (aproximación declarada, ver cabecera del módulo).

    Ejes: x axial desde el plano de garganta (x=0 en el radio mínimo), y radial.
    Tramos: arco de garganta (radio factor·rt, hasta el ángulo del cono), recta
    cónica corta (25% de la longitud bell) y Hermite cúbica hasta la salida con
    tangente axial. La longitud axial total es length_ratio × L_cono(15°)."""
    rt = _pos(throat_radius_m, "radio de garganta")
    eps = _pos(expansion_ratio, "relación de expansión")
    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if eps < 1:
        raise _fail(ControlStatus.INVALID, "relación de expansión >= 1")
    theta_deg = _dec(cone_half_angle_deg, "semiángulo del cono")
    if not (0 < theta_deg < 45):
        raise _fail(ControlStatus.INVALID, "semiángulo del cono en (0, 45) grados")
    lr = _pos(length_ratio, "ratio de longitudes bell/cono")
    if lr > 2:
        raise _fail(ControlStatus.INVALID, "ratio bell/cono <= 2 (una bell es más corta)")
    arc_factor = _pos(throat_arc_radius_factor, "factor de arco de garganta")
    if isinstance(stations_per_section, bool) or not isinstance(stations_per_section, int) \
            or stations_per_section < 4:
        raise _fail(ControlStatus.INVALID, "stations_per_section: entero >= 4")
    ctx = make_context()
    theta = ctx.multiply(theta_deg, ctx.divide(decimal_pi(), 180))
    re = ctx.multiply(rt, decimal_sqrt(eps))
    exit_mach = mach_from_area_ratio(area_ratio=eps, gamma=g, supersonic=True)
    # Longitud axial del cono recto de semiángulo theta entre rt y re: (re-rt)/tan(theta).
    cone_axial = ctx.divide(ctx.subtract(re, rt), ctx.divide(decimal_sin(theta), decimal_cos(theta)))
    bell_axial_total = ctx.multiply(lr, cone_axial)
    r_arc = ctx.multiply(arc_factor, rt)
    # Arco de garganta: centro (0, rt+R), punto = centro + R·(sinφ, −cosφ), φ: 0→theta.
    x_arc_end = ctx.multiply(r_arc, decimal_sin(theta))
    y_arc_end = ctx.add(rt, ctx.multiply(r_arc, ctx.subtract(1, decimal_cos(theta))))
    if bell_axial_total <= x_arc_end:
        raise _fail(ControlStatus.INVALID,
                    "la longitud bell adoptada no deja sitio tras el arco de garganta")
    straight_len = ctx.multiply(_D("0.25"), bell_axial_total)
    x_bell_start = ctx.add(x_arc_end, straight_len)
    y_bell_start = ctx.add(y_arc_end, ctx.multiply(straight_len, ctx.divide(decimal_sin(theta), decimal_cos(theta))))
    if y_bell_start >= re:
        raise _fail(ControlStatus.INVALID, "tramo recto sobrepasa el radio de salida")
    x_exit = bell_axial_total
    # Hermite cúbica en x: y(x) con pendiente tan(theta) al inicio y 0 en la salida.
    span = ctx.subtract(x_exit, x_bell_start)
    slope0 = ctx.divide(decimal_sin(theta), decimal_cos(theta))
    points = []
    n = stations_per_section
    for i in range(n + 1):
        phi = ctx.multiply(theta, ctx.divide(_D(i), n))
        points.append((ctx.multiply(r_arc, decimal_sin(phi)),
                       ctx.add(rt, ctx.multiply(r_arc, ctx.subtract(1, decimal_cos(phi))))))
    for i in range(1, n + 1):
        frac = ctx.divide(_D(i), n)
        x = ctx.add(x_arc_end, ctx.multiply(straight_len, frac))
        y = ctx.add(y_arc_end, ctx.multiply(ctx.multiply(straight_len, frac), slope0))
        points.append((x, y))
    for i in range(1, n + 1):
        t = ctx.divide(_D(i), n)
        x = ctx.add(x_bell_start, ctx.multiply(span, t))
        # Hermite con t como parámetro normalizado en x (m0, m1 escalados por span).
        y = _hermite(y_bell_start, re, ctx.multiply(slope0, span), _D(0), t)
        points.append((x, y))
    divergence = ctx.divide(ctx.add(1, decimal_cos(theta)), 2)
    return BellContour(
        throat_radius_m=rt, exit_radius_m=re, expansion_ratio=eps,
        cone_half_angle_rad=theta, cone_length_m=cone_axial,
        bell_length_m=bell_axial_total, exit_mach=exit_mach,
        divergence_factor_cone=divergence, points=tuple(points))


def contour_axial_length_m(contour: BellContour) -> Decimal:
    """Longitud axial total (x de salida − x de garganta)."""
    return contour.points[-1][0] - contour.points[0][0]


def contour_wall_length_m(contour: BellContour) -> Decimal:
    """Longitud de la polilínea de pared (suma de segmentos)."""
    ctx = make_context()
    total = _D(0)
    pts = contour.points
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        total = ctx.add(total, decimal_sqrt(ctx.add(ctx.multiply(ctx.subtract(x2, x1), ctx.subtract(x2, x1)),
                                                    ctx.multiply(ctx.subtract(y2, y1), ctx.subtract(y2, y1)))))
    return total