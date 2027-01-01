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
from functools import lru_cache
import math
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.trig import decimal_asin, decimal_atan, decimal_sincos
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
    s, c = decimal_sincos(angle, ctx)
    return ctx.divide(s, c)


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


def _planar_net_grid(*, theta_w_max, theta_first, gamma, rt, n_char):
    """Red planar completa (abanico, eje, interiores, pared) sin envolver en resultado."""
    g = gamma
    ctx = make_context()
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
    return fan, center, interior, wall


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
    _fan, _center, _interior, wall = _planar_net_grid(
        theta_w_max=theta_w_max, theta_first=theta_first, gamma=g, rt=rt,
        n_char=n_characteristics)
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

# --- MoC axisimétrico: términos fuente (UPC ec. 2.20-2.21) -------------------------------------
# A lo largo de C− (θ−μ): d(θ+ν)/dm = sinμ·sinθ/r; a lo largo de C+ (θ+μ):
# d(θ−ν)/dm = −sinμ·sinθ/r, con r = coordenada radial (eje en r=0). Integración
# del término fuente por punto medio sobre cada segmento, con iteración de punto
# fijo por punto (el estado en P depende de la integral y de la posición de P).

def _source_mid(ctx, pa: MocPoint, pb: MocPoint) -> Decimal:
    """sinμ·sinθ/r en el punto medio del segmento a-b (r>0 salvo segmento al eje,
    donde el punto medio sigue teniendo r>0)."""
    r_mid = ctx.divide(ctx.add(pa.y_m, pb.y_m), 2)
    if r_mid == 0:
        return _D(0)
    theta_mid = ctx.divide(ctx.add(pa.theta_rad, pb.theta_rad), 2)
    mu_mid = ctx.divide(ctx.add(pa.mu_rad, pb.mu_rad), 2)
    return ctx.divide(ctx.multiply(decimal_sin(mu_mid), decimal_sin(theta_mid)), r_mid)


def _seg_len(ctx, pa: MocPoint, pb: MocPoint, x: Decimal, y: Decimal) -> Decimal:
    dx = ctx.subtract(x, pa.x_m)
    dy = ctx.subtract(y, pa.y_m)
    return decimal_sqrt(ctx.add(ctx.multiply(dx, dx), ctx.multiply(dy, dy)))


@lru_cache(maxsize=64)
def _pm_constants(gamma: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Constantes de Prandtl-Meyer dependientes solo de γ: (νmax, k, 1/k, (γ-1)/2)."""
    ctx = make_context()
    ratio = ctx.divide(ctx.add(gamma, 1), ctx.subtract(gamma, 1))
    k = decimal_sqrt(ratio, ctx)
    inv_k = decimal_sqrt(ctx.divide(1, ratio), ctx)
    nu_max = ctx.multiply(ctx.divide(decimal_pi(ctx), 2), ctx.subtract(k, 1))
    g_half = ctx.divide(ctx.subtract(gamma, 1), 2)
    return nu_max, k, inv_k, g_half


def _nu_max_cached(gamma: Decimal) -> Decimal:
    return _pm_constants(gamma)[0]


def _mach_from_nu_local(ctx, nu: Decimal, gamma: Decimal, guess_mach: Decimal) -> Decimal:
    """Inversión ν(M) con Newton analítico (dν/dM = √(M²−1)/(M(1+(γ−1)/2·M²)))
    y salvaguarda de bisección en [1, hi]. Robusta en M→1 (derivada nula)."""
    if nu == 0:
        return _D(1)
    nu_max, k, inv_k, g_half = _pm_constants(gamma)
    if nu >= nu_max:
        raise _fail(ControlStatus.UNSUPPORTED, "ν fuera del rango físico (< νmax)")
    lo = _D(1)
    hi: Decimal | None = None
    m = guess_mach if guess_mach > 1 else _D("1.1")
    for _ in range(100):
        m2 = ctx.multiply(m, m)
        s = decimal_sqrt(ctx.subtract(m2, 1), ctx) if m > 1 else _D(0)
        nu_m = ctx.subtract(ctx.multiply(k, decimal_atan(ctx.multiply(inv_k, s), ctx)),
                            decimal_atan(s, ctx)) if m > 1 else _D(0)
        f_val = ctx.subtract(nu_m, nu)
        if ctx.abs(f_val) < _D("1E-18"):
            return m
        if f_val > 0:
            hi = m if hi is None or m < hi else hi
        else:
            lo = m if m > lo else lo
        if m > 1:
            deriv = ctx.divide(s, ctx.multiply(m, ctx.add(1, ctx.multiply(g_half, m2))))
        else:
            deriv = _D(0)
        if deriv != 0:
            m_new = ctx.subtract(m, ctx.divide(f_val, deriv))
            if m_new > lo and (hi is None or m_new < hi):
                m = m_new
                continue
        if hi is None:
            hi = ctx.max(m, _D("1.0000001"))
            for _ in range(200):
                hi = ctx.multiply(hi, 2)
                s_hi = decimal_sqrt(ctx.subtract(ctx.multiply(hi, hi), 1), ctx)
                nu_hi = ctx.subtract(ctx.multiply(k, decimal_atan(ctx.multiply(inv_k, s_hi), ctx)),
                                     decimal_atan(s_hi, ctx))
                if nu_hi >= nu:
                    break
            else:
                raise _fail(ControlStatus.UNSUPPORTED, "inversión Prandtl-Meyer sin bracket")
        m = ctx.divide(ctx.add(lo, hi), 2)
    raise _fail(ControlStatus.UNSUPPORTED, "inversión Prandtl-Meyer sin converger (local)")


def _state_from_nu(ctx, nu: Decimal, gamma: Decimal, guess_mach: Decimal):
    mach = _mach_from_nu_local(ctx, nu, gamma, guess_mach)
    return mach, _mu_from_mach(ctx, mach)


def _axisym_centerline_point(r_point: MocPoint, gamma: Decimal,
                             include_source: bool) -> MocPoint:
    ctx = make_context()
    seed = _centerline_point(r_point, gamma)
    if not include_source:
        return seed
    theta_p, nu_p, mach_p, mu_p = seed.theta_rad, seed.nu_rad, seed.mach, seed.mu_rad
    x_p = seed.x_m
    nu_max = _nu_max_cached(gamma)
    a_r = ctx.add(r_point.theta_rad, r_point.nu_rad)
    prev_err: Decimal | None = None
    shrink_ratio = _D("0.75")
    for it in range(200):
        probe = MocPoint(x_p, _D(0), theta_p, nu_p, mach_p, mu_p)
        nu_new = ctx.add(a_r, ctx.multiply(_source_mid(ctx, r_point, probe),
                                           _seg_len(ctx, r_point, probe, x_p, _D(0))))
        clamped = False
        if nu_new < 0 or nu_new >= nu_max:
            clamped = True
            nu_new = ctx.divide(ctx.add(nu_new, nu_p), 2)
            if nu_new < 0 or nu_new >= nu_max:
                nu_new = nu_p
        mach_new, mu_new = _state_from_nu(ctx, nu_new, gamma, mach_p)
        m_minus = _tan(ctx, ctx.divide(ctx.add(ctx.subtract(r_point.theta_rad, r_point.mu_rad),
                                               ctx.subtract(_D(0), mu_new)), 2))
        if m_minus == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "característica degenerada hacia el eje")
        x_new = ctx.add(r_point.x_m, ctx.divide(ctx.minus(r_point.y_m), m_minus))
        err_nu = ctx.abs(ctx.subtract(nu_new, nu_p))
        err_x = ctx.abs(ctx.subtract(x_new, x_p))
        if err_nu < _D("1E-22") and err_x < _D("1E-16"):
            return MocPoint(x_new, _D(0), _D(0), nu_new, mach_new, mu_new)
        err = err_nu if err_nu > err_x else err_x
        if it >= 4 and not clamped and prev_err is not None and err < ctx.multiply(prev_err, shrink_ratio):
            nu_p, mach_p, mu_p, x_p = nu_new, mach_new, mu_new, x_new
        else:
            nu_p = ctx.divide(ctx.add(nu_p, nu_new), 2)
            mach_p, mu_p = _state_from_nu(ctx, nu_p, gamma, ctx.divide(ctx.add(mach_p, mach_new), 2))
            x_p = ctx.divide(ctx.add(x_p, x_new), 2)
        prev_err = err
    return MocPoint(x_p, _D(0), _D(0), nu_p, mach_p, mu_p)


def _nu_max(ctx, gamma: Decimal) -> Decimal:
    _ = ctx
    return _nu_max_cached(gamma)


def _axisym_interior_point(r_point: MocPoint, l_point: MocPoint, gamma: Decimal,
                           include_source: bool) -> MocPoint:
    ctx = make_context()
    seed = _interior_point(r_point, l_point, gamma)
    if not include_source:
        return seed
    a_r = ctx.add(r_point.theta_rad, r_point.nu_rad)
    b_l = ctx.subtract(l_point.theta_rad, l_point.nu_rad)
    theta_p, nu_p, mach_p, mu_p = seed.theta_rad, seed.nu_rad, seed.mach, seed.mu_rad
    x_p, y_p = seed.x_m, seed.y_m
    nu_max = _nu_max_cached(gamma)
    prev_err: Decimal | None = None
    shrink_ratio = _D("0.75")
    for it in range(200):
        probe = MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)
        a_val = ctx.add(a_r, ctx.multiply(_source_mid(ctx, r_point, probe),
                                          _seg_len(ctx, r_point, probe, x_p, y_p)))
        b_val = ctx.subtract(b_l, ctx.multiply(_source_mid(ctx, l_point, probe),
                                               _seg_len(ctx, l_point, probe, x_p, y_p)))
        theta_new = ctx.divide(ctx.add(a_val, b_val), 2)
        nu_new = ctx.divide(ctx.subtract(a_val, b_val), 2)
        clamped = False
        if nu_new < 0 or nu_new >= nu_max:
            clamped = True
            theta_new = ctx.divide(ctx.add(theta_new, theta_p), 2)
            nu_new = ctx.divide(ctx.add(nu_new, nu_p), 2)
            if nu_new < 0 or nu_new >= nu_max:
                nu_new = nu_p
                theta_new = theta_p
        mach_new, mu_new = _state_from_nu(ctx, nu_new, gamma, mach_p)
        m_minus = _tan(ctx, ctx.divide(ctx.add(ctx.subtract(r_point.theta_rad, r_point.mu_rad),
                                               ctx.subtract(theta_new, mu_new)), 2))
        m_plus = _tan(ctx, ctx.divide(ctx.add(ctx.add(l_point.theta_rad, l_point.mu_rad),
                                              ctx.add(theta_new, mu_new)), 2))
        if m_minus == m_plus:
            raise _fail(ControlStatus.UNSUPPORTED, "características paralelas (axisimétrico)")
        x_new = ctx.divide(ctx.add(ctx.subtract(l_point.y_m, r_point.y_m),
                                   ctx.subtract(ctx.multiply(m_minus, r_point.x_m),
                                                ctx.multiply(m_plus, l_point.x_m))),
                           ctx.subtract(m_minus, m_plus))
        y_new = ctx.add(r_point.y_m, ctx.multiply(m_minus, ctx.subtract(x_new, r_point.x_m)))
        err_th = ctx.abs(ctx.subtract(theta_new, theta_p))
        err_x = ctx.abs(ctx.subtract(x_new, x_p))
        if err_th < _D("1E-22") and err_x < _D("1E-16"):
            return MocPoint(x_new, y_new, theta_new, nu_new, mach_new, mu_new)
        err = err_th if err_th > err_x else err_x
        if (it >= 4 and not clamped and y_new >= 0 and prev_err is not None
                and err < ctx.multiply(prev_err, shrink_ratio)):
            theta_p, nu_p, mach_p, mu_p, x_p, y_p = theta_new, nu_new, mach_new, mu_new, x_new, y_new
        else:
            theta_p = ctx.divide(ctx.add(theta_p, theta_new), 2)
            nu_p = ctx.divide(ctx.add(nu_p, nu_new), 2)
            mach_p, mu_p = _state_from_nu(ctx, nu_p, gamma, ctx.divide(ctx.add(mach_p, mach_new), 2))
            x_p = ctx.divide(ctx.add(x_p, x_new), 2)
            y_p = ctx.divide(ctx.add(y_p, y_new), 2)
            if y_p < 0:
                y_p = _D(0)
        prev_err = err
    return MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)


def _axisym_wall_design_point(f_point: MocPoint, w_prev: MocPoint, a_wall: Decimal,
                              gamma: Decimal, include_source: bool) -> MocPoint:
    """Pared axisimétrica: A_P := a_wall (θ+ν prescrito de diseño), B_P transportado
    desde F por su C+ con término fuente; intersección C+/tangente de pared."""
    ctx = make_context()
    seed = _wall_design_point(f_point, w_prev, a_wall, gamma)
    if not include_source:
        return seed
    b_f = ctx.subtract(f_point.theta_rad, f_point.nu_rad)
    theta_p, nu_p, mach_p, mu_p = seed.theta_rad, seed.nu_rad, seed.mach, seed.mu_rad
    x_p, y_p = seed.x_m, seed.y_m
    nu_max = _nu_max_cached(gamma)
    prev_err: Decimal | None = None
    shrink_ratio = _D("0.75")
    for it in range(200):
        probe = MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)
        b_val = ctx.subtract(b_f, ctx.multiply(_source_mid(ctx, f_point, probe),
                                               _seg_len(ctx, f_point, probe, x_p, y_p)))
        theta_new = ctx.divide(ctx.add(a_wall, b_val), 2)
        nu_new = ctx.divide(ctx.subtract(a_wall, b_val), 2)
        clamped = False
        if nu_new < 0 or nu_new >= nu_max:
            clamped = True
            theta_new = ctx.divide(ctx.add(theta_new, theta_p), 2)
            nu_new = ctx.divide(ctx.add(nu_new, nu_p), 2)
            if nu_new < 0 or nu_new >= nu_max:
                nu_new = nu_p
                theta_new = theta_p
        mach_new, mu_new = _state_from_nu(ctx, nu_new, gamma, mach_p)
        m_plus = _tan(ctx, ctx.divide(ctx.add(ctx.add(f_point.theta_rad, f_point.mu_rad),
                                              ctx.add(theta_new, mu_new)), 2))
        m_wall = _tan(ctx, ctx.divide(ctx.add(w_prev.theta_rad, theta_new), 2))
        if m_plus == m_wall:
            raise _fail(ControlStatus.UNSUPPORTED, "C+ paralela a la pared (axisimétrico)")
        x_new = ctx.divide(ctx.add(ctx.subtract(w_prev.y_m, f_point.y_m),
                                   ctx.subtract(ctx.multiply(m_plus, f_point.x_m),
                                                ctx.multiply(m_wall, w_prev.x_m))),
                           ctx.subtract(m_plus, m_wall))
        y_new = ctx.add(f_point.y_m, ctx.multiply(m_plus, ctx.subtract(x_new, f_point.x_m)))
        err_th = ctx.abs(ctx.subtract(theta_new, theta_p))
        err_x = ctx.abs(ctx.subtract(x_new, x_p))
        if err_th < _D("1E-22") and err_x < _D("1E-16"):
            return MocPoint(x_new, y_new, theta_new, nu_new, mach_new, mu_new)
        err = err_th if err_th > err_x else err_x
        if (it >= 4 and not clamped and y_new >= 0 and prev_err is not None
                and err < ctx.multiply(prev_err, shrink_ratio)):
            theta_p, nu_p, mach_p, mu_p, x_p, y_p = theta_new, nu_new, mach_new, mu_new, x_new, y_new
        else:
            theta_p = ctx.divide(ctx.add(theta_p, theta_new), 2)
            nu_p = ctx.divide(ctx.add(nu_p, nu_new), 2)
            mach_p, mu_p = _state_from_nu(ctx, nu_p, gamma, ctx.divide(ctx.add(mach_p, mach_new), 2))
            x_p = ctx.divide(ctx.add(x_p, x_new), 2)
            y_p = ctx.divide(ctx.add(y_p, y_new), 2)
            if y_p < 0:
                y_p = _D(0)
        prev_err = err
    return MocPoint(x_p, y_p, theta_p, nu_p, mach_p, mu_p)


def _axisym_net_once(theta_w_max: Decimal, *, gamma: Decimal, rt: Decimal,
                     n_char: int, theta_first: Decimal,
                     include_source: bool) -> tuple:
    """Una pasada completa de la red axisimétrica con θw_max de abanico dado."""
    ctx = make_context()
    fan = []
    for i in range(n_char):
        theta_i = ctx.add(theta_first, ctx.multiply(ctx.subtract(theta_w_max, theta_first),
                                                    ctx.divide(i, n_char - 1)))
        fan.append(_make_point(_D(0), rt, ctx.multiply(2, theta_i), _D(0), gamma))
    center = [_axisym_centerline_point(fan[i], gamma, include_source) for i in range(n_char)]
    interior = {}
    for i in range(n_char - 1):
        interior[(i, 0)] = _axisym_interior_point(fan[i + 1], center[i], gamma, include_source)
    for j in range(1, n_char - 1):
        for i in range(n_char - 1 - j):
            interior[(i, j)] = _axisym_interior_point(interior[(i + 1, j - 1)],
                                                      interior[(i, j - 1)], gamma, include_source)
    a_wall = center[n_char - 1].nu_rad  # θ=0 en eje ⇒ ν_center = A transportado
    wall = [fan[n_char - 1]]
    for i in range(n_char - 1):
        f_point = interior[(i, n_char - 2 - i)]
        wall.append(_axisym_wall_design_point(f_point, wall[-1], a_wall, gamma, include_source))
    wall.append(_axisym_wall_design_point(center[n_char - 1], wall[-1], a_wall, gamma, include_source))
    return tuple(wall), fan, center, interior


def moc_axisymmetric_nozzle(*, exit_mach: object, gamma: object,
                            throat_radius_m: object,
                            n_characteristics: int = 16,
                            first_turning_deg: object = _D("0.375"),
                            include_source_terms: bool = True) -> MocContourResult:
    """MoC axisimétrico de longitud mínima (términos fuente §2.20-2.21 UPC).

    Igual que el planar, pero los invariantes se transportan con la integral
    del término fuente sinμ·sinθ/r a lo largo de cada segmento (punto medio,
    iteración de punto fijo por punto). Bucle exterior por secante sobre el
    ángulo máximo del abanico para imponer el Mach de salida de diseño.
    El contour es adimensional por rt (autosimilar): escala lineal con rt.
    Con ``include_source_terms=False`` reproduce la red planar (validación).
    Limitación declarada: la red no impone conservación de masa con líneas de
    corriente; la altura de salida difiere de √(A/A*) (~10-20% en área), como
    en la literatura del método sin streamlines. Existe
    :func:`moc_axisymmetric_nozzle_conserved` con cierre integral de masa
    (factor λ calibrado) que impone la altura isentrópica."""
    me = _pos(exit_mach, "Mach de salida")
    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if me <= 1:
        raise _fail(ControlStatus.INVALID, "Mach de salida debe ser > 1")
    rt = _pos(throat_radius_m, "radio de garganta")
    if isinstance(n_characteristics, bool) or not isinstance(n_characteristics, int) \
            or n_characteristics < 3:
        raise _fail(ControlStatus.INVALID, "n_characteristics: entero >= 3")
    theta_first = ctx_deg(_dec(first_turning_deg, "primer giro del abanico"))
    ctx = make_context()
    nu_target = prandtl_meyer_rad(mach=me, gamma=g)
    theta_w0 = ctx.divide(nu_target, 2)
    if theta_first >= theta_w0:
        raise _fail(ControlStatus.INVALID, "el primer giro debe ser menor que νe/2")

    def evaluate(theta_w_max):
        wall, _fan, _center, _interior = _axisym_net_once(
            theta_w_max, gamma=g, rt=rt, n_char=n_characteristics,
            theta_first=theta_first, include_source=include_source_terms)
        return wall, wall[-1].nu_rad, (_fan, _center, _interior)

    # Secante con salvaguarda en [νe/4, νe] para el ángulo del abanico.
    lo, hi = ctx.divide(nu_target, 4), nu_target
    x0 = theta_w0
    wall0, f0, _grid0 = evaluate(x0)
    if ctx.abs(ctx.subtract(f0, nu_target)) < _D("1E-18"):
        wall = wall0
    else:
        x1 = ctx.multiply(theta_w0, _D("1.05"))
        if x1 >= hi:
            x1 = ctx.divide(ctx.add(x0, hi), 2)
        wall1, f1, _grid1 = evaluate(x1)
        wall = wall1
        for _ in range(24):
            if ctx.abs(ctx.subtract(f1, nu_target)) < ctx.multiply(_D("1E-12"), ctx.max(1, nu_target)):
                wall = wall1
                break
            denom = ctx.subtract(f1, f0)
            if denom == 0:
                raise _fail(ControlStatus.UNSUPPORTED, "secante degenerada en MoC axisimétrico")
            x_new = ctx.subtract(x1, ctx.multiply(ctx.subtract(f1, nu_target),
                                                   ctx.divide(ctx.subtract(x1, x0), denom)))
            if not (lo < x_new < hi):
                x_new = ctx.divide(ctx.add(lo, hi), 2) if f1 < nu_target else \
                    ctx.divide(ctx.add(x1, hi), 2)
                if f1 < nu_target:
                    lo = x1
                else:
                    hi = x1
            x0, f0 = x1, f1
            x1 = x_new
            wall1, f1, _grid1 = evaluate(x1)
            wall = wall1
        else:
            raise _fail(ControlStatus.UNSUPPORTED, "bucle exterior MoC sin converger")
    exit_point = wall[-1]
    return MocContourResult(
        wall_points=tuple(wall),
        exit_mach=exit_point.mach,
        exit_height_m=exit_point.y_m,
        length_m=exit_point.x_m,
        height_ratio=ctx.divide(exit_point.y_m, rt),
        max_wall_angle_rad=max(p.theta_rad for p in wall),
    )

# --- MoC axisimétrico con cierre integral de masa (float) ---------------------------------------
# La red Decimal anterior (λ=1) no impone conservación de masa: (h/rt)² queda
# ~22 % por debajo de A/A* y el déficit crece al refinar la red (12→24→36:
# 0,782→0,719→0,691), así que es estructural —el abanico puntual en el hombro
# no es una onda simple axisimétrica exacta—, no un error de discretización.
# Este solver añade un bucle exterior por secante sobre un factor λ que escala
# el término fuente sinμ·sinθ/r, calibrado en cada caso para imponer a la vez
# la altura de salida isentrópica √(A/A*)·rt y el ν de salida en la pared (el
# bucle interior). λ≠1: es un cierre integral (área y Mach de salida exactos por
# construcción), no conservación local; la altura trazada de la streamline del
# hombro y el ratio medio de masa por tubo se devuelven como diagnóstico. Con
# λ=1 este solver float reproduce la red Decimal (misma altura de salida a 9
# dígitos en Me=2,4, γ=1,4, n=12).

@dataclass(frozen=True)
class _FMocPoint:
    x: float
    y: float
    th: float
    nu: float
    mach: float
    mu: float


@dataclass(frozen=True)
class MocConservedContourResult:
    """Contorno axisimétrico con cierre integral de masa: pared, salida exacta
    en área (√(A/A*)·rt) y Mach de diseño, factor λ del término fuente usado
    para calibrar el cierre, y diagnóstico de trazado (altura de salida de la
    streamline del hombro y ratio medio de masa por tubo, que miden el resto
    de inconsistencia local no cerrada por λ)."""
    wall_points: tuple
    exit_mach: Decimal
    exit_height_m: Decimal
    length_m: Decimal
    height_ratio: Decimal
    max_wall_angle_rad: Decimal
    required_exit_height_m: Decimal
    source_scale: Decimal
    traced_exit_height_m: Decimal
    mean_mass_ratio: Decimal


def _nu_of_mach_f(mach: float, gamma: float) -> float:
    if mach <= 1.0:
        return 0.0
    return (math.sqrt((gamma + 1) / (gamma - 1))
            * math.atan(math.sqrt((gamma - 1) / (gamma + 1) * (mach * mach - 1)))
            - math.atan(math.sqrt(mach * mach - 1)))


def _nu_max_f(gamma: float) -> float:
    return math.pi / 2 * (math.sqrt((gamma + 1) / (gamma - 1)) - 1)


def _mach_from_nu_f(nu: float, gamma: float) -> float:
    """Inversión ν(M) en float: Newton con salvaguarda de bisección; ν se
    acota por debajo de νmax para que el bracket siempre exista."""
    if nu <= 0.0:
        return 1.0
    nu = min(nu, _nu_max_f(gamma) * (1.0 - 1e-9))
    lo, hi = 1.0, 2.0
    tries = 0
    while _nu_of_mach_f(hi, gamma) < nu and tries < 80:
        hi *= 2.0
        tries += 1
    m = min(max(1.0 + nu, lo), hi)
    for _ in range(80):
        f_val = _nu_of_mach_f(m, gamma) - nu
        if abs(f_val) < 1e-12:
            break
        if f_val > 0:
            hi = m
        else:
            lo = m
        if m > 1.0:
            deriv = math.sqrt(m * m - 1) / (m * (1 + (gamma - 1) / 2 * m * m))
        else:
            deriv = 0.0
        m_new = m - f_val / deriv if deriv > 0 else 0.5 * (lo + hi)
        if not lo < m_new < hi:
            m_new = 0.5 * (lo + hi)
        m = m_new
    return m


def _fpoint(x: float, y: float, th: float, nu: float, gamma: float) -> _FMocPoint:
    nu_c = min(max(nu, 0.0), _nu_max_f(gamma) * (1.0 - 1e-9))
    mach = _mach_from_nu_f(nu_c, gamma)
    return _FMocPoint(x, y, th, nu_c, mach, math.asin(min(1.0, 1.0 / mach)))


def _source_mid_f(pa: _FMocPoint, pb: _FMocPoint, lam: float) -> float:
    r_mid = 0.5 * (pa.y + pb.y)
    if r_mid == 0.0:
        return 0.0
    return lam * math.sin(0.5 * (pa.mu + pb.mu)) * math.sin(0.5 * (pa.th + pb.th)) / r_mid


def _seg_len_f(pa: _FMocPoint, x: float, y: float) -> float:
    return math.hypot(x - pa.x, y - pa.y)


def _float_centerline(rp: _FMocPoint, gamma: float, lam: float) -> _FMocPoint:
    numx = _nu_max_f(gamma)
    seed_nu = rp.th + rp.nu
    mach = _mach_from_nu_f(seed_nu, gamma)
    mu = math.asin(min(1.0, 1.0 / mach))
    m_minus = math.tan(0.5 * ((rp.th - rp.mu) + (0.0 - mu)))
    x = rp.x - rp.y / m_minus
    nu = seed_nu
    for _ in range(120):
        probe = _fpoint(x, 0.0, 0.0, nu, gamma)
        nu_new = seed_nu + _source_mid_f(rp, probe, lam) * _seg_len_f(rp, x, 0.0)
        if nu_new < 0.0 or nu_new >= numx:
            nu_new = 0.5 * (nu_new + nu)
            if nu_new < 0.0 or nu_new >= numx:
                nu_new = nu
        mach_new = _mach_from_nu_f(nu_new, gamma)
        mu_new = math.asin(min(1.0, 1.0 / mach_new))
        m_minus = math.tan(0.5 * ((rp.th - rp.mu) + (0.0 - mu_new)))
        x_new = rp.x - rp.y / m_minus
        done = abs(nu_new - nu) < 1e-12 and abs(x_new - x) < 1e-10
        if done:
            return _fpoint(x_new, 0.0, 0.0, nu_new, gamma)
        nu = 0.5 * (nu + nu_new)
        x = 0.5 * (x + x_new)
    return _fpoint(x, 0.0, 0.0, nu, gamma)


def _float_interior(rp: _FMocPoint, lp: _FMocPoint, gamma: float, lam: float) -> _FMocPoint:
    numx = _nu_max_f(gamma)
    a_r = rp.th + rp.nu
    b_l = lp.th - lp.nu
    th = 0.5 * (a_r + b_l)
    nu = 0.5 * (a_r - b_l)

    def intersect(th_, mu_):
        m_minus = math.tan(0.5 * ((rp.th - rp.mu) + (th_ - mu_)))
        m_plus = math.tan(0.5 * ((lp.th + lp.mu) + (th_ + mu_)))
        x_ = (lp.y - rp.y + m_minus * rp.x - m_plus * lp.x) / (m_minus - m_plus)
        return x_, rp.y + m_minus * (x_ - rp.x)

    mach = _mach_from_nu_f(nu, gamma)
    x, y = intersect(th, math.asin(min(1.0, 1.0 / mach)))
    for _ in range(120):
        probe = _fpoint(x, y, th, nu, gamma)
        a_val = a_r + _source_mid_f(rp, probe, lam) * _seg_len_f(rp, x, y)
        b_val = b_l - _source_mid_f(lp, probe, lam) * _seg_len_f(lp, x, y)
        th_new = 0.5 * (a_val + b_val)
        nu_new = 0.5 * (a_val - b_val)
        if nu_new < 0.0 or nu_new >= numx:
            th_new = 0.5 * (th_new + th)
            nu_new = 0.5 * (nu_new + nu)
            if nu_new < 0.0 or nu_new >= numx:
                nu_new, th_new = nu, th
        mach_new = _mach_from_nu_f(nu_new, gamma)
        mu_new = math.asin(min(1.0, 1.0 / mach_new))
        x_new, y_new = intersect(th_new, mu_new)
        done = abs(th_new - th) < 1e-12 and abs(x_new - x) < 1e-10
        if done:
            return _fpoint(x_new, max(y_new, 0.0), th_new, nu_new, gamma)
        th = 0.5 * (th + th_new)
        nu = 0.5 * (nu + nu_new)
        x = 0.5 * (x + x_new)
        y = max(0.0, 0.5 * (y + y_new))
    return _fpoint(x, y, th, nu, gamma)


def _float_wall_design(f_point: _FMocPoint, w_prev: _FMocPoint, a_wall: float,
                       gamma: float, lam: float) -> _FMocPoint:
    numx = _nu_max_f(gamma)
    b_f = f_point.th - f_point.nu
    th = 0.5 * (a_wall + b_f)
    nu = 0.5 * (a_wall - b_f)

    def intersect(th_, mu_):
        m_plus = math.tan(0.5 * ((f_point.th + f_point.mu) + (th_ + mu_)))
        m_wall = math.tan(0.5 * (w_prev.th + th_))
        x_ = (w_prev.y - f_point.y + m_plus * f_point.x
              - m_wall * w_prev.x) / (m_plus - m_wall)
        return x_, f_point.y + m_plus * (x_ - f_point.x)

    mach = _mach_from_nu_f(nu, gamma)
    x, y = intersect(th, math.asin(min(1.0, 1.0 / mach)))
    for _ in range(120):
        probe = _fpoint(x, y, th, nu, gamma)
        b_val = b_f - _source_mid_f(f_point, probe, lam) * _seg_len_f(f_point, x, y)
        th_new = 0.5 * (a_wall + b_val)
        nu_new = 0.5 * (a_wall - b_val)
        if nu_new < 0.0 or nu_new >= numx:
            th_new = 0.5 * (th_new + th)
            nu_new = 0.5 * (nu_new + nu)
            if nu_new < 0.0 or nu_new >= numx:
                nu_new, th_new = nu, th
        mach_new = _mach_from_nu_f(nu_new, gamma)
        mu_new = math.asin(min(1.0, 1.0 / mach_new))
        x_new, y_new = intersect(th_new, mu_new)
        done = abs(th_new - th) < 1e-12 and abs(x_new - x) < 1e-10
        if done:
            return _fpoint(x_new, max(y_new, 0.0), th_new, nu_new, gamma)
        th = 0.5 * (th + th_new)
        nu = 0.5 * (nu + nu_new)
        x = 0.5 * (x + x_new)
        y = max(0.0, 0.5 * (y + y_new))
    return _fpoint(x, y, th, nu, gamma)


def _float_net_once(theta_w: float, *, gamma: float, rt: float, n_char: int,
                    theta_first: float, lam: float):
    """Red axisimétrica float completa con el término fuente escalado por λ."""
    fan = []
    for i in range(n_char):
        thi = theta_first + (theta_w - theta_first) * i / (n_char - 1)
        fan.append(_fpoint(0.0, rt, thi, thi, gamma))
    center = [_float_centerline(fan[i], gamma, lam) for i in range(n_char)]
    interior = {}
    for i in range(n_char - 1):
        interior[(i, 0)] = _float_interior(fan[i + 1], center[i], gamma, lam)
    for j in range(1, n_char - 1):
        for i in range(n_char - 1 - j):
            interior[(i, j)] = _float_interior(
                interior[(i + 1, j - 1)], interior[(i, j - 1)], gamma, lam)
    a_wall = center[n_char - 1].nu
    wall = [fan[n_char - 1]]
    for i in range(n_char - 1):
        wall.append(_float_wall_design(
            interior[(i, n_char - 2 - i)], wall[-1], a_wall, gamma, lam))
    wall.append(_float_wall_design(center[n_char - 1], wall[-1], a_wall, gamma, lam))
    return wall, fan, center, interior


def _float_solve_theta_w(target_nu: float, lam: float, tw_guess, *,
                         gamma: float, rt: float, n_char: int, theta_first: float):
    """Secante sobre θw_max (con arranque en caliente) para ν de salida = target."""
    lo, hi = target_nu / 4, target_nu

    def evaluate(theta_w):
        wall, fan, center, interior = _float_net_once(
            theta_w, gamma=gamma, rt=rt, n_char=n_char,
            theta_first=theta_first, lam=lam)
        return wall, fan, center, interior, wall[-1].nu

    x0 = tw_guess if (tw_guess is not None and lo < tw_guess < hi) else target_nu / 2
    wall0, fan0, center0, interior0, f0 = evaluate(x0)
    if abs(f0 - target_nu) < 1e-11:
        return wall0, fan0, center0, interior0, x0
    x1 = x0 * 1.05
    if x1 >= hi:
        x1 = 0.5 * (x0 + hi)
    wall1, fan1, center1, interior1, f1 = evaluate(x1)
    for _ in range(40):
        if abs(f1 - target_nu) < 1e-10 * max(1.0, target_nu):
            return wall1, fan1, center1, interior1, x1
        denom = f1 - f0
        if denom == 0.0:
            raise _fail(ControlStatus.UNSUPPORTED, "secante degenerada en MoC conservado")
        x_new = x1 - (f1 - target_nu) * (x1 - x0) / denom
        if not lo < x_new < hi:
            x_new = 0.5 * (lo + hi) if f1 < target_nu else 0.5 * (x1 + hi)
            if f1 < target_nu:
                lo = x1
            else:
                hi = x1
        x0, f0 = x1, f1
        x1 = x_new
        wall1, fan1, center1, interior1, f1 = evaluate(x1)
    raise _fail(ControlStatus.UNSUPPORTED, "secante de θw sin converger (MoC conservado)")


def _area_ratio_f(mach: float, gamma: float) -> float:
    return (1.0 / mach) * ((2.0 / (gamma + 1.0))
                           * (1.0 + (gamma - 1.0) / 2.0 * mach * mach)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))


def _flux_norm_f(mach: float, gamma: float) -> float:
    base = (gamma + 1.0) / (2.0 + (gamma - 1.0) * mach * mach)
    return mach * math.sqrt(base) * base ** (1.0 / (gamma - 1.0))


def _conserved_mass_diagnostic(wall, fan, center, interior, gamma: float, rt: float):
    """Traza las streamlines axisimétricas por la red float ya cerrada y
    devuelve (altura trazada del hombro, ratio medio de masa por tubo)."""
    grid = list(fan) + list(center) + list(interior.values()) + list(wall)
    grid_xy = [(p.x, p.y) for p in grid]
    grid_tm = [(p.th, p.mach) for p in grid]
    x_exit = wall[-1].x
    n_tubes = 12
    ds = rt / 60.0
    seeds_y = [rt * math.sqrt(k / n_tubes) for k in range(n_tubes + 1)]
    exit_ys = []
    exit_ms = []
    for k, y0 in enumerate(seeds_y):
        theta0 = wall[0].th if k == n_tubes else 0.0
        x_start = ds * math.cos(theta0)
        y_start = max(0.0, y0 + ds * math.sin(theta0))
        _pts, y_exit, mach_exit = _trace_streamline_float(
            grid_xy, grid_tm, x_start, y_start, theta0, ds, x_exit)
        exit_ys.append(y_exit)
        exit_ms.append(mach_exit)
    ratios = []
    for k in range(n_tubes):
        m_e = 0.5 * (exit_ms[k] + exit_ms[k + 1])
        flux_e = _flux_norm_f(m_e, gamma)
        num = flux_e * 0.5 * (exit_ys[k] + exit_ys[k + 1]) * abs(exit_ys[k + 1] - exit_ys[k])
        den = 0.5 * (seeds_y[k] + seeds_y[k + 1]) * (seeds_y[k + 1] - seeds_y[k])
        ratios.append(num / max(den, 1e-300))
    return exit_ys[-1], sum(ratios) / len(ratios)


def moc_axisymmetric_nozzle_conserved(*, exit_mach: object, gamma: object,
                                      throat_radius_m: object,
                                      n_characteristics: int = 16,
                                      first_turning_deg: object = _D("0.375")) -> MocConservedContourResult:
    """Diseño axisimétrico de longitud mínima con cierre integral de masa.

    Como :func:`moc_axisymmetric_nozzle`, pero con un bucle exterior por
    secante sobre el factor λ del término fuente que impone la altura de
    salida isentrópica √(A/A*(Me))·rt (a la vez que el bucle interior impone
    el Mach de salida en la pared). En float; el resultado se devuelve en
    Decimal. Limitaciones declaradas: λ≠1 (cierre integral, no local — ver el
    diagnóstico de trazado en el resultado) y abanico puntual en el hombro,
    igual que en la red sin cerrar.
    """
    me = _pos(exit_mach, "Mach de salida")
    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if me <= 1:
        raise _fail(ControlStatus.INVALID, "Mach de salida debe ser > 1")
    rt = _pos(throat_radius_m, "radio de garganta")
    if isinstance(n_characteristics, bool) or not isinstance(n_characteristics, int) \
            or n_characteristics < 6:
        raise _fail(ControlStatus.INVALID, "n_characteristics: entero >= 6")
    theta_first_deg = float(_dec(first_turning_deg, "primer giro del abanico"))
    me_f, g_f, rt_f = float(me), float(g), float(rt)
    if me_f <= 1.0 or g_f <= 1.0 or not (me_f < 1e6):
        raise _fail(ControlStatus.UNSUPPORTED, "parámetros fuera de rango (MoC conservado)")
    nu_target = _nu_of_mach_f(me_f, g_f)
    theta_first = math.radians(theta_first_deg)
    if theta_first >= nu_target / 2:
        raise _fail(ControlStatus.INVALID, "el primer giro debe ser menor que νe/2")
    req_h = math.sqrt(_area_ratio_f(me_f, g_f)) * rt_f

    converged = {}

    def eval_h(lam: float, tw_guess):
        wall, fan, center, interior, tw = _float_solve_theta_w(
            nu_target, lam, tw_guess, gamma=g_f, rt=rt_f,
            n_char=n_characteristics, theta_first=theta_first)
        converged["result"] = (wall, fan, center, interior, tw, lam)
        return wall[-1].y, tw

    lo, hi = 0.0, 1.0
    h_lo, tw_warm = eval_h(lo, nu_target / 2)
    if h_lo < req_h:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "ni con λ=0 (planar) se alcanza la altura requerida")
    h_hi, tw_warm = eval_h(hi, tw_warm)
    tries = 0
    while h_hi > req_h and hi < 8.0 and tries < 6:
        lo, h_lo = hi, h_hi
        hi *= 1.5
        h_hi, tw_warm = eval_h(hi, tw_warm)
        tries += 1
    if h_hi > req_h:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "sin cierre de área: λ no acota la altura requerida")
    lam_found = None
    for _ in range(40):
        if h_hi == h_lo:
            lam = 0.5 * (lo + hi)
        else:
            lam = lo + (req_h - h_lo) * (hi - lo) / (h_hi - h_lo)
        if not lo < lam < hi:
            lam = 0.5 * (lo + hi)
        h_lam, tw_warm = eval_h(lam, tw_warm)
        if abs(h_lam - req_h) <= 2e-4 * req_h:
            lam_found = lam
            break
        if h_lam > req_h:
            lo, h_lo = lam, h_lam
        else:
            hi, h_hi = lam, h_lam
    if lam_found is None:
        raise _fail(ControlStatus.UNSUPPORTED, "bucle de cierre λ sin converger")
    wall, fan, center, interior, _tw, lam = converged["result"]
    traced_y, mean_ratio = _conserved_mass_diagnostic(
        wall, fan, center, interior, g_f, rt_f)
    ctx = make_context()
    exit_point = wall[-1]
    wall_dec = tuple(
        MocPoint(_D(str(p.x)), _D(str(p.y)), _D(str(p.th)), _D(str(p.nu)),
                 _D(str(p.mach)), _D(str(p.mu)))
        for p in wall)
    return MocConservedContourResult(
        wall_points=wall_dec,
        exit_mach=_D(str(exit_point.mach)),
        exit_height_m=_D(str(exit_point.y)),
        length_m=_D(str(exit_point.x)),
        height_ratio=ctx.divide(_D(str(exit_point.y)), rt),
        max_wall_angle_rad=max(p.theta_rad for p in wall_dec),
        required_exit_height_m=_D(str(req_h)),
        source_scale=_D(str(lam)),
        traced_exit_height_m=_D(str(traced_y)),
        mean_mass_ratio=_D(str(mean_ratio)),
    )


# --- Líneas de corriente y conservación de masa sobre la red MoC --------------------------------
# Trazado de streamlines a través del campo (θ, M) de la red (punto más cercano +
# paso de Euler con ds fijo), diagnóstico de flujo másico por tubo y pared
# corregida = streamline que parte del hombro. La red de características por sí
# sola no impone continuidad; el trazado la mide tubo a tubo.

@dataclass(frozen=True)
class MocStreamlineTube:
    throat_y0_m: Decimal
    throat_y1_m: Decimal
    exit_y0_m: Decimal
    exit_y1_m: Decimal
    mass_ratio: Decimal


@dataclass(frozen=True)
class MocStreamlineDiagnostic:
    tubes: tuple
    mean_mass_ratio: Decimal
    max_mass_deviation: Decimal
    corrected_wall_points: tuple
    corrected_exit_height_m: Decimal
    design_exit_height_m: Decimal


def _mass_flux_normalized(ctx, mach: Decimal, gamma: Decimal) -> Decimal:
    """(ρV)/(ρ*a*) isentrópico: M·(a/a*)·(ρ/ρ*) con relaciones T*(M), ρ*(M)."""
    base = ctx.divide(ctx.add(gamma, 1),
                      ctx.add(2, ctx.multiply(ctx.subtract(gamma, 1), ctx.multiply(mach, mach))))
    a_ratio = decimal_sqrt(base)
    rho_ratio = ctx.power(base, ctx.divide(1, ctx.subtract(gamma, 1)))
    return ctx.multiply(ctx.multiply(mach, a_ratio), rho_ratio)


def _trace_streamline_float(grid_xy, grid_theta_mach, x0, y0, theta0, ds, x_exit):
    """Trazado Euler en float con campo por punto más cercano. Devuelve (puntos, y_exit, mach_exit)."""
    import math as _math

    def field(x, y):
        # Media ponderada por inverso de distancia de los 4 puntos más cercanos
        # (campo suave a partir de la red discreta; sin interpolación de malla porque
        # la red es triangular en índices y degenerada en el hombro).
        dists = sorted(((gx - x) * (gx - x) + (gy - y) * (gy - y), i)
                       for i, (gx, gy) in enumerate(grid_xy))
        w_sum = 0.0
        theta_acc = 0.0
        mach_acc = 0.0
        for d2, i in dists[:4]:
            w = 1.0 / (_math.sqrt(d2) + 1e-12)
            w_sum += w
            theta_acc += w * grid_theta_mach[i][0]
            mach_acc += w * grid_theta_mach[i][1]
        return theta_acc / w_sum, mach_acc / w_sum

    pts = [(x0, y0)]
    x, y = x0, y0
    theta, mach = theta0, field(x, y)[1]
    steps = 0
    while x < x_exit and steps < 20000:
        theta, mach = field(x, y)
        x_new = x + ds * _math.cos(theta)
        y_new = y + ds * _math.sin(theta)
        if y_new < 0.0:
            y_new = 0.0
        x, y = x_new, y_new
        pts.append((x, y))
        steps += 1
    # y en x_exit por interpolación lineal del último segmento.
    if len(pts) >= 2 and pts[-1][0] > x_exit:
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        if x2 > x1:
            y_exit = y1 + (y2 - y1) * (x_exit - x1) / (x2 - x1)
        else:
            y_exit = y2
    else:
        y_exit = pts[-1][1]
    _t, mach_exit = field(x_exit, y_exit)
    return pts, y_exit, mach_exit


def moc_streamline_diagnostic(*, wall_points: tuple, grid_points: tuple,
                              gamma: object, throat_radius_m: object,
                              n_streamtubes: int = 12,
                              axisymmetric: bool = False) -> MocStreamlineDiagnostic:
    """Diagnóstico de conservación de masa trazando streamlines por la red MoC.

    Tubos de flujo igual en la garganta (planos: Δy uniforme; axisimétricos:
    Δ(y²) uniforme ⇒ Δy ∝ 1/y). Para cada tubo: ratio entre el flujo másico en
    la salida (ρ·V·Δn·(r si axisimétrico)) y en la garganta (ρ*·a*·Δn·r). La
    pared corregida es la streamline que parte del hombro (y=rt, θ=θ de pared
    en el hombro) trazada por el mismo campo."""
    import math as _math

    g = _pos(gamma, "γ")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    rt = _pos(throat_radius_m, "radio de garganta")
    if isinstance(n_streamtubes, bool) or not isinstance(n_streamtubes, int) \
            or n_streamtubes < 2:
        raise _fail(ControlStatus.INVALID, "n_streamtubes: entero >= 2")
    if not wall_points or not grid_points:
        raise _fail(ControlStatus.INVALID, "sin puntos de pared o de red")
    ctx = make_context()
    rt_f = float(rt)
    x_exit = float(wall_points[-1].x_m)
    grid_xy = [(float(p.x_m), float(p.y_m)) for p in grid_points]
    grid_tm = [(float(p.theta_rad), float(p.mach)) for p in grid_points]
    # Semillas en la garganta (x=0): tubo k entre y_k e y_{k+1}.
    if axisymmetric:
        seeds_y = [rt_f * _math.sqrt(k / n_streamtubes) for k in range(n_streamtubes + 1)]
    else:
        seeds_y = [rt_f * k / n_streamtubes for k in range(n_streamtubes + 1)]
    ds = rt_f / 60.0
    traced = []
    for k, y0 in enumerate(seeds_y):
        is_wall = (k == n_streamtubes)
        theta0 = float(wall_points[0].theta_rad) if is_wall else 0.0
        # Primer paso con theta0 (hombro) o axial (garganta): el campo por punto
        # más cercano es ambiguo en el hombro; se fuerza el primer avance.
        pts = [(0.0, y0)]
        x, y = 0.0, y0
        x += ds * _math.cos(theta0)
        y += ds * _math.sin(theta0)
        if y < 0.0:
            y = 0.0
        pts.append((x, y))
        # Resto por el campo.
        rest, y_exit, mach_exit = _trace_streamline_float(
            grid_xy, grid_tm, x, y, theta0, ds, x_exit)
        pts.extend(rest[1:])
        traced.append((pts, y_exit, mach_exit))
    tubes = []
    exit_ys = [t[1] for t in traced]
    exit_ms = [t[2] for t in traced]
    for k in range(n_streamtubes):
        y_t0, y_t1 = seeds_y[k], seeds_y[k + 1]
        y_e0, y_e1 = exit_ys[k], exit_ys[k + 1]
        m_e = 0.5 * (exit_ms[k] + exit_ms[k + 1])
        flux_e = float(_mass_flux_normalized(ctx, _D(str(m_e)), g))
        dn_e = abs(y_e1 - y_e0)
        if axisymmetric:
            ratio = flux_e * (0.5 * (y_e0 + y_e1)) * dn_e / max(0.5 * (y_t0 + y_t1) * (y_t1 - y_t0), 1e-300)
        else:
            ratio = flux_e * dn_e / max(y_t1 - y_t0, 1e-300)
        tubes.append(MocStreamlineTube(
            _D(str(y_t0)), _D(str(y_t1)), _D(str(y_e0)), _D(str(y_e1)), _D(str(ratio))))
    ratios = [float(t.mass_ratio) for t in tubes]
    mean_ratio = sum(ratios) / len(ratios)
    max_dev = max(abs(r - 1.0) for r in ratios)
    wall_trace = traced[-1][0]
    corrected = tuple((_D(str(x)), _D(str(y))) for x, y in wall_trace)
    return MocStreamlineDiagnostic(
        tubes=tuple(tubes),
        mean_mass_ratio=_D(str(mean_ratio)),
        max_mass_deviation=_D(str(max_dev)),
        corrected_wall_points=corrected,
        corrected_exit_height_m=_D(str(exit_ys[-1])),
        design_exit_height_m=wall_points[-1].y_m,
    )


def moc_planar_streamline_diagnostic(*, exit_mach: object, gamma: object,
                                     throat_half_height_m: object,
                                     n_characteristics: int = 12,
                                     n_streamtubes: int = 12) -> MocStreamlineDiagnostic:
    """Diagnóstico de masa sobre la red planar de longitud mínima (Mach de diseño dado)."""
    g = _pos(gamma, "γ")
    rt = _pos(throat_half_height_m, "semialtura de garganta")
    me = _pos(exit_mach, "Mach de salida")
    ctx = make_context()
    nu_exit = prandtl_meyer_rad(mach=me, gamma=g)
    theta_w_max = ctx.divide(nu_exit, 2)
    theta_first = ctx_deg(_D("0.375"))
    fan, center, interior, wall = _planar_net_grid(
        theta_w_max=theta_w_max, theta_first=theta_first, gamma=g, rt=rt,
        n_char=n_characteristics)
    grid = tuple(fan) + tuple(center) + tuple(interior.values()) + tuple(wall)
    return moc_streamline_diagnostic(
        wall_points=tuple(wall), grid_points=grid, gamma=g, throat_radius_m=rt,
        n_streamtubes=n_streamtubes, axisymmetric=False)


def moc_axisymmetric_streamline_diagnostic(*, exit_mach: object, gamma: object,
                                           throat_radius_m: object,
                                           n_characteristics: int = 12,
                                           n_streamtubes: int = 12) -> MocStreamlineDiagnostic:
    """Diagnóstico de masa sobre la red axisimétrica (convergida al Mach de diseño)."""
    g = _pos(gamma, "γ")
    rt = _pos(throat_radius_m, "radio de garganta")
    me = _pos(exit_mach, "Mach de salida")
    ctx = make_context()
    nu_target = prandtl_meyer_rad(mach=me, gamma=g)
    theta_first = ctx_deg(_D("0.375"))

    def evaluate(theta_w_max):
        wall, fan, center, interior = _axisym_net_once(
            theta_w_max, gamma=g, rt=rt, n_char=n_characteristics,
            theta_first=theta_first, include_source=True)
        return wall, fan, center, interior, wall[-1].nu_rad

    lo, hi = ctx.divide(nu_target, 4), nu_target
    x0 = ctx.divide(nu_target, 2)
    wall, fan, center, interior, f0 = evaluate(x0)
    if ctx.abs(ctx.subtract(f0, nu_target)) >= ctx.multiply(_D("1E-12"), ctx.max(1, nu_target)):
        x1 = ctx.multiply(x0, _D("1.05"))
        if x1 >= hi:
            x1 = ctx.divide(ctx.add(x0, hi), 2)
        wall, fan, center, interior, f1 = evaluate(x1)
        for _ in range(24):
            if ctx.abs(ctx.subtract(f1, nu_target)) < ctx.multiply(_D("1E-12"), ctx.max(1, nu_target)):
                break
            denom = ctx.subtract(f1, f0)
            if denom == 0:
                raise _fail(ControlStatus.UNSUPPORTED, "secante degenerada (diagnóstico axi)")
            x_new = ctx.subtract(x1, ctx.multiply(ctx.subtract(f1, nu_target),
                                                   ctx.divide(ctx.subtract(x1, x0), denom)))
            if not (lo < x_new < hi):
                x_new = ctx.divide(ctx.add(lo, hi), 2) if f1 < nu_target else \
                    ctx.divide(ctx.add(x1, hi), 2)
                if f1 < nu_target:
                    lo = x1
                else:
                    hi = x1
            x0, f0 = x1, f1
            x1 = x_new
            wall, fan, center, interior, f1 = evaluate(x1)
    grid = tuple(fan) + tuple(center) + tuple(interior.values()) + tuple(wall)
    return moc_streamline_diagnostic(
        wall_points=tuple(wall), grid_points=grid, gamma=g, throat_radius_m=rt,
        n_streamtubes=n_streamtubes, axisymmetric=True)
