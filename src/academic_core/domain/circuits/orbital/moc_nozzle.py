# SPDX-License-Identifier: MIT
"""Método de características (MoC) planar: tobera de longitud mínima.

Diseño planar 2D (mitad superior, eje y=0) por el procedimiento clásico de
Rao: abanico centrado de Prandtl-Meyer en la garganta sónica, puntos en el
eje, puntos interiores por intersección de características y pared de
rectificación desde las C+ con el invariante de pared K− = νe, que garantiza
salida uniforme en la dirección axial con el Mach de diseño.

Convenciones (compatibilidad, verificadas contra la forma diferencial
dθ = ±√(M²−1) dV/V y contra el abanico simple): a lo largo de la
característica descendente C− (dirección θ−μ) se conserva θ+ν; a lo largo de
la ascendente C+ (dirección θ+μ) se conserva θ−ν. Fuentes: procedimiento de
diseño de Rao para toberas contorneadas mínimas, tal como lo sistematiza la
literatura universitaria de MoC (UPC, "Study of minimum length supersonic
nozzle design using the Method of Characteristics", §2.3.3 y §3.1.1: zonas
kernel/transición/rectificación, invariantes y distribución lineal de Mach
en la red). Implementación propia en Decimal; sin copiar código.
"""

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
from academic_core.domain.circuits.math.trig import decimal_asin
from academic_core.domain.circuits.orbital.advanced_orbit import (
    mach_from_prandtl_meyer_rad,
    prandtl_meyer_rad,
)

MOC_NOZZLE_VERSION = "ae-moc-nozzle/1"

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


def _tan(ctx, angle: Decimal) -> Decimal:
    return ctx.divide(decimal_sin(angle), decimal_cos(angle))


def _mu_from_mach(ctx, mach: Decimal) -> Decimal:
    return decimal_asin(ctx.divide(1, mach))


@dataclass(frozen=True)
class MocPoint:
    x_m: Decimal
    y_m: Decimal
    theta_rad: Decimal
    nu_rad: Decimal
    mach: Decimal
    mu_rad: Decimal


def _make_point(x: Decimal, y: Decimal, k_minus: Decimal, k_plus: Decimal,
                gamma: Decimal) -> MocPoint:
    ctx = make_context()
    theta = ctx.divide(ctx.add(k_minus, k_plus), 2)
    nu = ctx.divide(ctx.subtract(k_minus, k_plus), 2)
    if nu < 0:
        if nu < _D("-1E-30"):
            raise _fail(ControlStatus.UNSUPPORTED, "ν negativa en punto MoC")
        nu = _D(0)
    mach = mach_from_prandtl_meyer_rad(nu_rad=nu, gamma=gamma)
    return MocPoint(x, y, theta, nu, mach, _mu_from_mach(ctx, mach))


def _interior_point(r_point: MocPoint, l_point: MocPoint, gamma: Decimal) -> MocPoint:
    """Punto interior: C− desde R (θ+ν), C+ desde L (θ−ν); pendientes con medias."""
    ctx = make_context()
    k_minus = ctx.add(r_point.theta_rad, r_point.nu_rad)
    k_plus = ctx.subtract(l_point.theta_rad, l_point.nu_rad)
    theta_p = ctx.divide(ctx.add(k_minus, k_plus), 2)
    nu_p = ctx.divide(ctx.subtract(k_minus, k_plus), 2)
    if nu_p < 0:
        raise _fail(ControlStatus.UNSUPPORTED, "ν negativa en punto interior MoC")
    mach_p = mach_from_prandtl_meyer_rad(nu_rad=nu_p, gamma=gamma)
    mu_p = _mu_from_mach(ctx, mach_p)
    m_minus = _tan(ctx, ctx.divide(ctx.add(ctx.subtract(r_point.theta_rad, r_point.mu_rad),
                                           ctx.subtract(theta_p, mu_p)), 2))
    m_plus = _tan(ctx, ctx.divide(ctx.add(ctx.add(l_point.theta_rad, l_point.mu_rad),
                                          ctx.add(theta_p, mu_p)), 2))
    if m_minus == m_plus:
        raise _fail(ControlStatus.UNSUPPORTED, "características paralelas en punto interior")
    x_p = ctx.divide(ctx.add(ctx.subtract(l_point.y_m, r_point.y_m),
                             ctx.subtract(ctx.multiply(m_minus, r_point.x_m),
                                          ctx.multiply(m_plus, l_point.x_m))),
                     ctx.subtract(m_minus, m_plus))
    y_p = ctx.add(r_point.y_m, ctx.multiply(m_minus, ctx.subtract(x_p, r_point.x_m)))
    return MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)


def _centerline_point(r_point: MocPoint, gamma: Decimal) -> MocPoint:
    """Punto en el eje (θ=0, y=0) sobre la C− que viene de R (θ+ν constante)."""
    ctx = make_context()
    nu_p = ctx.add(r_point.theta_rad, r_point.nu_rad)
    mach_p = mach_from_prandtl_meyer_rad(nu_rad=nu_p, gamma=gamma)
    mu_p = _mu_from_mach(ctx, mach_p)
    m_minus = _tan(ctx, ctx.divide(ctx.add(ctx.subtract(r_point.theta_rad, r_point.mu_rad),
                                           ctx.subtract(_D(0), mu_p)), 2))
    if m_minus == 0:
        raise _fail(ControlStatus.UNSUPPORTED, "característica degenerada hacia el eje")
    x_p = ctx.add(r_point.x_m, ctx.divide(ctx.minus(r_point.y_m), m_minus))
    return MocPoint(x_p, _D(0), _D(0), nu_p, mach_p, mu_p)


def _wall_design_point(f_point: MocPoint, w_prev: MocPoint, k_minus_wall: Decimal,
                       gamma: Decimal) -> MocPoint:
    """Punto de pared de rectificación: C+ desde F (θ−ν) + invariante de pared
    θ+ν = k_minus_wall, con tangente de pared media desde el punto anterior."""
    ctx = make_context()
    k_plus = ctx.subtract(f_point.theta_rad, f_point.nu_rad)
    theta_p = ctx.divide(ctx.add(k_minus_wall, k_plus), 2)
    nu_p = ctx.divide(ctx.subtract(k_minus_wall, k_plus), 2)
    if nu_p < 0:
        raise _fail(ControlStatus.UNSUPPORTED, "ν negativa en punto de pared MoC")
    mach_p = mach_from_prandtl_meyer_rad(nu_rad=nu_p, gamma=gamma)
    mu_p = _mu_from_mach(ctx, mach_p)
    m_plus = _tan(ctx, ctx.divide(ctx.add(ctx.add(f_point.theta_rad, f_point.mu_rad),
                                          ctx.add(theta_p, mu_p)), 2))
    m_wall = _tan(ctx, ctx.divide(ctx.add(w_prev.theta_rad, theta_p), 2))
    if m_plus == m_wall:
        raise _fail(ControlStatus.UNSUPPORTED, "C+ paralela a la pared en punto de diseño")
    x_p = ctx.divide(ctx.add(ctx.subtract(w_prev.y_m, f_point.y_m),
                             ctx.subtract(ctx.multiply(m_plus, f_point.x_m),
                                          ctx.multiply(m_wall, w_prev.x_m))),
                     ctx.subtract(m_plus, m_wall))
    y_p = ctx.add(f_point.y_m, ctx.multiply(m_plus, ctx.subtract(x_p, f_point.x_m)))
    return MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)


@dataclass(frozen=True)
class MocContourResult:
    """Contorno MoC planar mínimo: puntos de pared (garganta→salida), Mach de salida
    del último punto de pared, altura de salida, longitud axial y ratio de alturas."""
    wall_points: tuple
    exit_mach: Decimal
    exit_height_m: Decimal
    length_m: Decimal
    height_ratio: Decimal
    max_wall_angle_rad: Decimal


def moc_minimum_length_nozzle(*, exit_mach: object, gamma: object,
                              throat_half_height_m: object,
                              n_characteristics: int = 20,
                              first_turning_deg: object = _D("0.375")) -> MocContourResult:
    """Diseño planar de longitud mínima para el Mach de salida dado (Rao/MoC clásico).

    Mitad superior (eje y=0, garganta en x=0 con semialtura dada, flujo sónico
    uniforme en la garganta). Abanico centrado en el hombro con giros lineales
    de ``first_turning_deg`` a νe/2; red interior por procesos unitarios y pared
    de rectificación hasta θ=0 en la salida. El ratio de alturas de salida
    tiende a la relación de áreas isentrópica A/A*(Me) al refinar la red."""
    me = _pos(exit_mach, "Mach de salida")
    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if me <= 1:
        raise _fail(ControlStatus.INVALID, "Mach de salida debe ser > 1")
    rt = _pos(throat_half_height_m, "semialtura de garganta")
    if isinstance(n_characteristics, bool) or not isinstance(n_characteristics, int) \
            or n_characteristics < 3:
        raise _fail(ControlStatus.INVALID, "n_characteristics: entero >= 3")
    theta_first = ctx_deg(_dec(first_turning_deg, "primer giro del abanico"))
    nu_exit = prandtl_meyer_rad(mach=me, gamma=g)
    theta_w_max = nu_exit / 2
    if theta_first >= theta_w_max:
        raise _fail(ControlStatus.INVALID,
                    "el primer giro del abanico debe ser menor que νe/2")
    ctx = make_context()
    n_char = n_characteristics
    # 1) Abanico: puntos en el hombro (0, rt) con K−=2θ_i, K+=0 (ν=θ en el abanico).
    fan = []
    for i in range(n_char):
        theta_i = ctx.add(theta_first, ctx.multiply(ctx.subtract(theta_w_max, theta_first),
                                                    ctx.divide(i, n_char - 1)))
        fan.append(_make_point(_D(0), rt, ctx.multiply(2, theta_i), _D(0), g))
    # 2) Puntos en el eje desde cada rayo del abanico por su C−.
    center = [_centerline_point(fan[i], g) for i in range(n_char)]
    # 3) Puntos interiores P[i][j] (0-indexado): P[i][0] desde Fan[i+1] y Center[i].
    interior = {}
    for i in range(n_char - 1):
        interior[(i, 0)] = _interior_point(fan[i + 1], center[i], g)
    for j in range(1, n_char - 1):
        for i in range(n_char - 1 - j):
            interior[(i, j)] = _interior_point(interior[(i + 1, j - 1)],
                                               interior[(i, j - 1)], g)
    # 4) Pared de rectificación: Wall[0]=Fan[N-1]; desde la diagonal interior y Center[N-1].
    k_minus_wall = ctx.multiply(2, theta_w_max)
    wall = [fan[n_char - 1]]
    for i in range(n_char - 1):
        f_point = interior[(i, n_char - 2 - i)] if n_char - 2 - i >= 0 else center[i]
        wall.append(_wall_design_point(f_point, wall[-1], k_minus_wall, g))
    wall.append(_wall_design_point(center[n_char - 1], wall[-1], k_minus_wall, g))
    exit_point = wall[-1]
    return MocContourResult(
        wall_points=tuple(wall),
        exit_mach=exit_point.mach,
        exit_height_m=exit_point.y_m,
        length_m=exit_point.x_m,
        height_ratio=ctx.divide(exit_point.y_m, rt),
        max_wall_angle_rad=max(p.theta_rad for p in wall),
    )


def ctx_deg(deg_value: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.multiply(deg_value, ctx.divide(decimal_pi(), 180))