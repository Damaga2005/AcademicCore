# SPDX-License-Identifier: MIT
"""AE astrometría: precesión (IAU 1976), nutación (IAU 1980) y refracción atmosférica.

* ``mean_obliquity``: oblicuidad media ε₀ (Lieske, IAU 1976; Meeus ec. 22.2).
* ``nutation``: Δψ y Δε con la serie IAU 1980 de 63 términos (Meeus, tabla 22.A, términos de más
  de 0,0003″), argumentos D, M, M′, F, Ω de Meeus cap. 22; da también ε = ε₀ + Δε.
* ``precess_equatorial``: precesión rigurosa de (α, δ) entre dos equinoccios cualesquiera con los
  ángulos ζ, z, θ de Lieske (IAU 1976; Meeus ecs. 21.2–21.4). Sin movimiento propio.
* ``refraction_from_apparent`` (Bennett, Meeus ec. 16.4) y ``refraction_from_true``
  (Sæmundsson, ec. 16.5), con el factor (P/1010)·(283/T) de presión y temperatura.

Segundo camino (comprobaciones):

* precesión: el vector unitario por tres matrices de rotación R_z(−z)·R_y(θ)·R_z(−ζ) coincide con
  la forma trigonométrica A, B, C;
* nutación: la serie completa queda dentro de la cota de la fórmula corta de 4 términos (0,5″ en
  Δψ, 0,1″ en Δε, precisión que Meeus da para esa fórmula);
* refracción: ida y vuelta (altura verdadera → aparente por iteración de punto fijo sobre Bennett).

Fuera del modelo: nutación IAU 2000/2006, precesión IAU 2006, movimiento propio, aberración,
paralaje y refracción por debajo de −1° o con perfiles atmosféricos medidos.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_atan2, decimal_cos, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_asin, decimal_pi
from academic_core.domain.circuits.orbital.lambert import norm, sub
from academic_core.domain.circuits.orbital.transfers import Check, compare, compare_abs

ASTROMETRY_VERSION = "ae-astrometry/1"
_J2000 = Decimal("2451545.0")
_ARCSEC_PER_DEG = Decimal(3600)

# Meeus, tabla 22.A (IAU 1980), transcrita del fichero nutate.pro de la IDL Astronomy Library
# (NASA GSFC), que la reproduce. Columnas: D, M, M′, F, Ω, S₀, S₁, C₀, C₁ en 0,0001″:
#   Δψ = Σ (S₀ + S₁·T)·sin(arg),  Δε = Σ (C₀ + C₁·T)·cos(arg).
_NUTATION_1980 = (
    (0, 0, 0, 0, 1, -171996, -174.2, 92025, 8.9),
    (-2, 0, 0, 2, 2, -13187, -1.6, 5736, -3.1),
    (0, 0, 0, 2, 2, -2274, -0.2, 977, -0.5),
    (0, 0, 0, 0, 2, 2062, 0.2, -895, 0.5),
    (0, 1, 0, 0, 0, 1426, -3.4, 54, -0.1),
    (0, 0, 1, 0, 0, 712, 0.1, -7, 0.0),
    (-2, 1, 0, 2, 2, -517, 1.2, 224, -0.6),
    (0, 0, 0, 2, 1, -386, -0.4, 200, 0.0),
    (0, 0, 1, 2, 2, -301, 0, 129, -0.1),
    (-2, -1, 0, 2, 2, 217, -0.5, -95, 0.3),
    (-2, 0, 1, 0, 0, -158, 0, 0, 0),
    (-2, 0, 0, 2, 1, 129, 0.1, -70, 0),
    (0, 0, -1, 2, 2, 123, 0, -53, 0),
    (2, 0, 0, 0, 0, 63, 0, 0, 0),
    (0, 0, 1, 0, 1, 63, 0.1, -33, 0),
    (2, 0, -1, 2, 2, -59, 0, 26, 0),
    (0, 0, -1, 0, 1, -58, -0.1, 32, 0),
    (0, 0, 1, 2, 1, -51, 0, 27, 0),
    (-2, 0, 2, 0, 0, 48, 0, 0, 0),
    (0, 0, -2, 2, 1, 46, 0, -24, 0),
    (2, 0, 0, 2, 2, -38, 0, 16, 0),
    (0, 0, 2, 2, 2, -31, 0, 13, 0),
    (0, 0, 2, 0, 0, 29, 0, 0, 0),
    (-2, 0, 1, 2, 2, 29, 0, -12, 0),
    (0, 0, 0, 2, 0, 26, 0, 0, 0),
    (-2, 0, 0, 2, 0, -22, 0, 0, 0),
    (0, 0, -1, 2, 1, 21, 0, -10, 0),
    (0, 2, 0, 0, 0, 17, -0.1, 0, 0),
    (2, 0, -1, 0, 1, 16, 0, -8, 0),
    (-2, 2, 0, 2, 2, -16, 0.1, 7, 0),
    (0, 1, 0, 0, 1, -15, 0, 9, 0),
    (-2, 0, 1, 0, 1, -13, 0, 7, 0),
    (0, -1, 0, 0, 1, -12, 0, 6, 0),
    (0, 0, 2, -2, 0, 11, 0, 0, 0),
    (2, 0, -1, 2, 1, -10, 0, 5, 0),
    (2, 0, 1, 2, 2, -8, 0, 3, 0),
    (0, 1, 0, 2, 2, 7, 0, -3, 0),
    (-2, 1, 1, 0, 0, -7, 0, 0, 0),
    (0, -1, 0, 2, 2, -7, 0, 3, 0),
    (2, 0, 0, 2, 1, -7, 0, 3, 0),
    (2, 0, 1, 0, 0, 6, 0, 0, 0),
    (-2, 0, 2, 2, 2, 6, 0, -3, 0),
    (-2, 0, 1, 2, 1, 6, 0, -3, 0),
    (2, 0, -2, 0, 1, -6, 0, 3, 0),
    (2, 0, 0, 0, 1, -6, 0, 3, 0),
    (0, -1, 1, 0, 0, 5, 0, 0, 0),
    (-2, -1, 0, 2, 1, -5, 0, 3, 0),
    (-2, 0, 0, 0, 1, -5, 0, 3, 0),
    (0, 0, 2, 2, 1, -5, 0, 3, 0),
    (-2, 0, 2, 0, 1, 4, 0, 0, 0),
    (-2, 1, 0, 2, 1, 4, 0, 0, 0),
    (0, 0, 1, -2, 0, 4, 0, 0, 0),
    (-1, 0, 1, 0, 0, -4, 0, 0, 0),
    (-2, 1, 0, 0, 0, -4, 0, 0, 0),
    (1, 0, 0, 0, 0, -4, 0, 0, 0),
    (0, 0, 1, 2, 0, 3, 0, 0, 0),
    (0, 0, -2, 2, 2, -3, 0, 0, 0),
    (-1, -1, 1, 0, 0, -3, 0, 0, 0),
    (0, 1, 1, 0, 0, -3, 0, 0, 0),
    (0, -1, 1, 2, 2, -3, 0, 0, 0),
    (2, -1, -1, 2, 2, -3, 0, 0, 0),
    (0, 0, 3, 2, 2, -3, 0, 0, 0),
    (2, -1, 0, 2, 2, -3, 0, 0, 0),
)
_FOOTPRINT = len(_NUTATION_1980)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _rad(deg: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(deg, decimal_pi()), Decimal(180))


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _wrap360(deg: Decimal) -> Decimal:
    ctx = make_context()
    r = ctx.remainder(deg, Decimal(360))
    return r + 360 if r < 0 else r


def _poly(t: Decimal, coeffs: tuple) -> Decimal:
    ctx = make_context()
    acc = Decimal(0)
    for c in reversed(coeffs):
        acc = ctx.add(ctx.multiply(acc, t), c)
    return acc


def _centuries(jde: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.subtract(jde, _J2000), Decimal(36525))


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


# -- oblicuidad y nutación --------------------------------------------------------------------

def mean_obliquity(jde: Decimal) -> Decimal:
    """ε₀ en grados (IAU 1976): 23°26′21,448″ − 46,8150″T − 0,00059″T² + 0,001813″T³."""
    t = _centuries(_dec(jde, "JDE"))
    ctx = make_context()
    arcsec = _poly(t, (Decimal("84381.448"), Decimal("-46.8150"), Decimal("-0.00059"), Decimal("0.001813")))
    return ctx.divide(arcsec, _ARCSEC_PER_DEG)


@dataclass(frozen=True)
class Nutation:
    jde: Decimal
    nutation_longitude_arcsec: Decimal   # Δψ
    nutation_obliquity_arcsec: Decimal   # Δε
    mean_obliquity_deg: Decimal          # ε₀
    true_obliquity_deg: Decimal          # ε = ε₀ + Δε
    checks: tuple
    hypotheses: tuple = ("IAU 1980, 63 términos (Meeus tabla 22.A, > 0,0003″)",
                         "fecha en tiempo dinámico (JDE)", "no es la nutación IAU 2000A")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def _fundamental(t: Decimal) -> tuple:
    one = Decimal(1)
    ctx = make_context()
    d = _poly(t, (Decimal("297.85036"), Decimal("445267.111480"), Decimal("-0.0019142"),
                  ctx.divide(one, Decimal(189474))))
    m = _poly(t, (Decimal("357.52772"), Decimal("35999.050340"), Decimal("-0.0001603"),
                  ctx.divide(-one, Decimal(300000))))
    mp = _poly(t, (Decimal("134.96298"), Decimal("477198.867398"), Decimal("0.0086972"),
                   ctx.divide(one, Decimal(56250))))
    f = _poly(t, (Decimal("93.27191"), Decimal("483202.017538"), Decimal("-0.0036825"),
                  ctx.divide(-one, Decimal(327270))))
    om = _poly(t, (Decimal("125.04452"), Decimal("-1934.136261"), Decimal("0.0020708"),
                   ctx.divide(one, Decimal(450000))))
    return tuple(_wrap360(x) for x in (d, m, mp, f, om))


def nutation(jde: Decimal) -> Nutation:
    jd = _dec(jde, "JDE")
    ctx = make_context()
    t = _centuries(jd)
    args = _fundamental(t)
    dpsi = deps = Decimal(0)
    for row in _NUTATION_1980:
        arg = Decimal(0)
        for k, a in zip(row[:5], args):
            if k:
                arg = ctx.add(arg, ctx.multiply(Decimal(k), a))
        ar = _rad(arg)
        s = ctx.add(Decimal(str(row[5])), ctx.multiply(Decimal(str(row[6])), t))
        c = ctx.add(Decimal(str(row[7])), ctx.multiply(Decimal(str(row[8])), t))
        if s:
            dpsi = ctx.add(dpsi, ctx.multiply(s, decimal_sin(ar)))
        if c:
            deps = ctx.add(deps, ctx.multiply(c, decimal_cos(ar)))
    scale = Decimal("0.0001")
    dpsi, deps = ctx.multiply(dpsi, scale), ctx.multiply(deps, scale)
    # Fórmula corta de Meeus (cap. 22): L = 280,4665 + 36000,7698T, L′ = 218,3165 + 481267,8813T.
    lsun = _rad(ctx.add(Decimal("280.4665"), ctx.multiply(Decimal("36000.7698"), t)))
    lmoon = _rad(ctx.add(Decimal("218.3165"), ctx.multiply(Decimal("481267.8813"), t)))
    omr = _rad(args[4])
    two = Decimal(2)
    dpsi_s = (-Decimal("17.20") * decimal_sin(omr) - Decimal("1.32") * decimal_sin(two * lsun)
              - Decimal("0.23") * decimal_sin(two * lmoon) + Decimal("0.21") * decimal_sin(two * omr))
    deps_s = (Decimal("9.20") * decimal_cos(omr) + Decimal("0.57") * decimal_cos(two * lsun)
              + Decimal("0.10") * decimal_cos(two * lmoon) - Decimal("0.09") * decimal_cos(two * omr))
    eps0 = mean_obliquity(jd)
    eps = ctx.add(eps0, ctx.divide(deps, _ARCSEC_PER_DEG))
    checks = (
        compare_abs("Δψ serie − fórmula corta (cota 0,5″)", ctx.subtract(dpsi, dpsi_s), Decimal(0),
                    Decimal("0.5")),
        compare_abs("Δε serie − fórmula corta (cota 0,1″)", ctx.subtract(deps, deps_s), Decimal(0),
                    Decimal("0.1")),
        Check("63 términos sumados", _FOOTPRINT == 63, Decimal(_FOOTPRINT - 63).copy_abs(), Decimal(0)),
    )
    return Nutation(jd, dpsi, deps, eps0, eps, checks)


# -- precesión --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Precession:
    right_ascension_deg: Decimal
    declination_deg: Decimal
    zeta_arcsec: Decimal
    z_arcsec: Decimal
    theta_arcsec: Decimal
    checks: tuple
    hypotheses: tuple = ("IAU 1976 (Lieske), Meeus ecs. 21.2–21.4", "posición media, sin movimiento propio",
                         "sin nutación ni aberración (añádalas aparte)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def _rz(v: tuple, ang: Decimal) -> tuple:
    ctx = make_context()
    c, s = decimal_cos(ang), decimal_sin(ang)
    return (ctx.subtract(ctx.multiply(c, v[0]), ctx.multiply(s, v[1])),
            ctx.add(ctx.multiply(s, v[0]), ctx.multiply(c, v[1])), v[2])


def _ry(v: tuple, ang: Decimal) -> tuple:
    ctx = make_context()
    c, s = decimal_cos(ang), decimal_sin(ang)
    return (ctx.add(ctx.multiply(c, v[0]), ctx.multiply(s, v[2])), v[1],
            ctx.subtract(ctx.multiply(c, v[2]), ctx.multiply(s, v[0])))


def precess_equatorial(right_ascension_deg: Decimal, declination_deg: Decimal, jde_from: Decimal,
                       jde_to: Decimal) -> Precession:
    ctx = make_context()
    a0 = _dec(right_ascension_deg, "α")
    d0 = _dec(declination_deg, "δ")
    if d0.copy_abs() > 90:
        raise ControlError(ControlStatus.INVALID, "|δ| debe ser ≤ 90°")
    j0, j1 = _dec(jde_from, "JDE inicial"), _dec(jde_to, "JDE final")
    big_t = _centuries(j0)
    t = ctx.divide(ctx.subtract(j1, j0), Decimal(36525))
    if big_t.copy_abs() > 5 or t.copy_abs() > 5:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "precesión IAU 1976 fuera de ±5 siglos de J2000 (validez del desarrollo)")
    base = _poly(big_t, (Decimal("2306.2181"), Decimal("1.39656"), Decimal("-0.000139")))
    t2, t3 = ctx.multiply(t, t), ctx.multiply(ctx.multiply(t, t), t)
    zeta = ctx.add(ctx.add(ctx.multiply(base, t),
                           ctx.multiply(ctx.subtract(Decimal("0.30188"), ctx.multiply(Decimal("0.000344"), big_t)), t2)),
                   ctx.multiply(Decimal("0.017998"), t3))
    zz = ctx.add(ctx.add(ctx.multiply(base, t),
                         ctx.multiply(ctx.add(Decimal("1.09468"), ctx.multiply(Decimal("0.000066"), big_t)), t2)),
                 ctx.multiply(Decimal("0.018203"), t3))
    th_base = _poly(big_t, (Decimal("2004.3109"), Decimal("-0.85330"), Decimal("-0.000217")))
    theta = ctx.subtract(ctx.subtract(ctx.multiply(th_base, t),
                                      ctx.multiply(ctx.add(Decimal("0.42665"), ctx.multiply(Decimal("0.000217"), big_t)), t2)),
                         ctx.multiply(Decimal("0.041833"), t3))
    zr, zzr, thr = (_rad(ctx.divide(x, _ARCSEC_PER_DEG)) for x in (zeta, zz, theta))
    ar, dr = _rad(a0), _rad(d0)
    cd, sd = decimal_cos(dr), decimal_sin(dr)
    cth, sth = decimal_cos(thr), decimal_sin(thr)
    az = ctx.add(ar, zr)
    big_a = ctx.multiply(cd, decimal_sin(az))
    big_b = ctx.subtract(ctx.multiply(ctx.multiply(cth, cd), decimal_cos(az)), ctx.multiply(sth, sd))
    big_c = ctx.add(ctx.multiply(ctx.multiply(sth, cd), decimal_cos(az)), ctx.multiply(cth, sd))
    alpha = _wrap360(_deg(ctx.add(decimal_atan2(big_a, big_b), zzr)))
    big_c = min(max(big_c, Decimal(-1)), Decimal(1))
    delta = _deg(decimal_asin(big_c))
    # Segundo camino: matrices de rotación sobre el vector unitario.
    u0 = (ctx.multiply(cd, decimal_cos(ar)), ctx.multiply(cd, decimal_sin(ar)), sd)
    u1 = _rz(_ry(_rz(u0, zr), -thr), zzr)
    a1, d1 = _rad(alpha), _rad(delta)
    u_out = (ctx.multiply(decimal_cos(d1), decimal_cos(a1)), ctx.multiply(decimal_cos(d1), decimal_sin(a1)),
             decimal_sin(d1))
    checks = (
        compare_abs("û(A,B,C) = R_z(z)·R_y(−θ)·R_z(ζ)·û₀", norm(sub(u1, u_out)), Decimal(0), Decimal("1E-25")),
        compare("|û| = 1", norm(u1), Decimal(1)),
    )
    return Precession(alpha, delta, zeta, zz, theta, checks)


# -- refracción -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Refraction:
    apparent_altitude_deg: Decimal
    true_altitude_deg: Decimal
    refraction_arcmin: Decimal
    formula: str
    checks: tuple
    hypotheses: tuple = ("Bennett (desde la altura aparente) o Sæmundsson (desde la verdadera)",
                         "factor (P/1010 hPa)·(283 K/T)", "longitud de onda visible, atmósfera media",
                         "precisión de unas décimas de minuto cerca del horizonte")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


_REFRACTION_MIN_DEG = Decimal(-1)


def _pt_factor(pressure_hpa, temperature_k) -> Decimal:
    ctx = make_context()
    p = _dec(pressure_hpa, "presión")
    tk = _dec(temperature_k, "temperatura")
    if p < 0 or tk <= 0:
        raise ControlError(ControlStatus.INVALID, "presión ≥ 0 y temperatura > 0 K")
    return ctx.multiply(ctx.divide(p, Decimal(1010)), ctx.divide(Decimal(283), tk))


def _cot_deg(x: Decimal) -> Decimal:
    ctx = make_context()
    r = _rad(x)
    return ctx.divide(decimal_cos(r), decimal_sin(r))


def _bennett(h0: Decimal, k: Decimal) -> Decimal:
    ctx = make_context()
    arg = ctx.add(h0, ctx.divide(Decimal("7.31"), ctx.add(h0, Decimal("4.4"))))
    return ctx.multiply(k, _cot_deg(arg))


def _saemundsson(h: Decimal, k: Decimal) -> Decimal:
    ctx = make_context()
    arg = ctx.add(h, ctx.divide(Decimal("10.3"), ctx.add(h, Decimal("5.11"))))
    return ctx.multiply(k, ctx.multiply(Decimal("1.02"), _cot_deg(arg)))


def _check_altitude(h: Decimal, label: str) -> None:
    if h < _REFRACTION_MIN_DEG or h > 90:
        raise ControlError(ControlStatus.UNSUPPORTED, f"{label} fuera de [−1°, 90°] (validez de la fórmula)")


def _invert_bennett(h_true: Decimal, k: Decimal) -> Decimal:
    """Altura aparente h₀ tal que h₀ − R_Bennett(h₀) = h (iteración de punto fijo)."""
    ctx = make_context()
    h0 = h_true
    for _ in range(200):
        nxt = ctx.add(h_true, ctx.divide(_bennett(h0, k), Decimal(60)))
        if ctx.subtract(nxt, h0).copy_abs() < Decimal("1E-40"):
            return nxt
        h0 = nxt
    raise ControlError(ControlStatus.MAX_ITERATIONS, "la inversión de Bennett no converge en 200 pasos")


def refraction_from_apparent(apparent_altitude_deg: Decimal, pressure_hpa: Decimal = Decimal(1010),
                             temperature_k: Decimal = Decimal(283)) -> Refraction:
    """R (Bennett) desde la altura observada h₀; altura verdadera h = h₀ − R."""
    ctx = make_context()
    h0 = _dec(apparent_altitude_deg, "altura aparente")
    _check_altitude(h0, "altura aparente")
    k = _pt_factor(pressure_hpa, temperature_k)
    r = _bennett(h0, k)
    h = ctx.subtract(h0, ctx.divide(r, Decimal(60)))
    back = _invert_bennett(h, k)
    checks = (compare_abs("ida y vuelta h → h₀ (punto fijo)", ctx.subtract(back, h0), Decimal(0), Decimal("1E-30")),)
    return Refraction(h0, h, r, "Bennett", checks)


def refraction_from_true(true_altitude_deg: Decimal, pressure_hpa: Decimal = Decimal(1010),
                         temperature_k: Decimal = Decimal(283)) -> Refraction:
    """R (Sæmundsson) desde la altura verdadera h; altura aparente h₀ = h + R."""
    ctx = make_context()
    h = _dec(true_altitude_deg, "altura verdadera")
    _check_altitude(h, "altura verdadera")
    k = _pt_factor(pressure_hpa, temperature_k)
    r = _saemundsson(h, k)
    h0 = ctx.add(h, ctx.divide(r, Decimal(60)))
    # Segundo camino: Bennett invertido da otra h₀. Son dos ajustes distintos del mismo fenómeno:
    # su diferencia es < 0,1′ para h ≥ 0° y < 0,6′ en [−1°, 0°) (barrido en el test); no es una
    # cota física de la refracción real.
    hb = _invert_bennett(h, k)
    tol = Decimal("0.1") if h >= 0 else Decimal("0.6")
    checks = (compare_abs(f"h₀ Sæmundsson − h₀ Bennett invertido (cota {tol}′)",
                          ctx.multiply(ctx.subtract(h0, hb), Decimal(60)), Decimal(0),
                          ctx.multiply(tol, max(k, Decimal(1)))),)
    return Refraction(h0, h, r, "Sæmundsson", checks)


# -- cadena J2000 → verdadero de la fecha (para ángulos de observación) -------------------------

def _rx(v: tuple, ang: Decimal) -> tuple:
    ctx = make_context()
    c, s = decimal_cos(ang), decimal_sin(ang)
    return (v[0], ctx.subtract(ctx.multiply(c, v[1]), ctx.multiply(s, v[2])),
            ctx.add(ctx.multiply(s, v[1]), ctx.multiply(c, v[2])))


@dataclass(frozen=True)
class TrueOfDate:
    r_vec: tuple
    equation_of_equinoxes_rad: Decimal   # Δψ·cos ε (GAST − GMST)
    nutation: Nutation
    precession_angles_arcsec: tuple      # (ζ, z, θ)
    checks: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def mean_j2000_to_true_of_date(r_vec: tuple, jde: Decimal) -> TrueOfDate:
    """r (ecuador y equinoccio medios J2000) → ecuador y equinoccio verdaderos de la fecha:
    precesión IAU 1976 (R_z(z)·R_y(−θ)·R_z(ζ)) y nutación IAU 1980 (R_x(ε)·R_z(Δψ)·R_x(−ε₀))."""
    ctx = make_context()
    if not isinstance(r_vec, (tuple, list)) or len(r_vec) != 3:
        raise ControlError(ControlStatus.INVALID, "r: tres componentes Decimal")
    r = tuple(_dec(x, "r") for x in r_vec)
    jd = _dec(jde, "JDE")
    big_t = _centuries(jd)
    if big_t.copy_abs() > 5:
        raise ControlError(ControlStatus.UNSUPPORTED, "fuera de ±5 siglos de J2000")
    # Ángulos de precesión desde J2000 (T = 0 en las ecs. 21.2–21.4).
    t = big_t
    t2, t3 = ctx.multiply(t, t), ctx.multiply(ctx.multiply(t, t), t)
    zeta = _poly(t, (Decimal(0), Decimal("2306.2181"), Decimal("0.30188"), Decimal("0.017998")))
    zz = _poly(t, (Decimal(0), Decimal("2306.2181"), Decimal("1.09468"), Decimal("0.018203")))
    theta = _poly(t, (Decimal(0), Decimal("2004.3109"), Decimal("-0.42665"), Decimal("-0.041833")))
    del t2, t3
    to_rad = lambda arcsec: _rad(ctx.divide(arcsec, _ARCSEC_PER_DEG))  # noqa: E731
    p = _rz(_ry(_rz(r, to_rad(zeta)), ctx.minus(to_rad(theta))), to_rad(zz))
    nut = nutation(jd)
    eps0 = _rad(nut.mean_obliquity_deg)
    eps = _rad(nut.true_obliquity_deg)
    dpsi = to_rad(nut.nutation_longitude_arcsec)
    out = _rx(_rz(_rx(p, ctx.minus(eps0)), dpsi), eps)
    eqeq = ctx.multiply(dpsi, decimal_cos(eps))
    # Segundo camino: el ángulo con la dirección original cambia como mucho lo que mueven
    # precesión + nutación (cota: |ζ| + |z| + |θ| + |Δψ| + |Δε|); y |r| se conserva.
    bound = ctx.add(ctx.add(ctx.add(to_rad(zeta.copy_abs()), to_rad(zz.copy_abs())), to_rad(theta.copy_abs())),
                    ctx.add(dpsi.copy_abs(), to_rad(nut.nutation_obliquity_arcsec.copy_abs())))
    nr = norm(r)
    sep = norm(sub(out, r))
    checks = (compare("|r| conservado", norm(out), nr),
              Check("separación ≤ cota de los giros", sep <= ctx.multiply(ctx.multiply(Decimal(2), nr),
                                                                          decimal_sin(ctx.divide(bound, Decimal(2)))) * Decimal("1.0000001"),
                    sep, bound),
              *nut.checks)
    return TrueOfDate(out, eqeq, nut, (zeta, zz, theta), checks)


# -- aberración anual y lugar aparente de una estrella (Meeus cap. 23) ------------------------

_KAPPA_ARCSEC = Decimal("20.49552")      # constante de aberración (Meeus cap. 23)
_C_AU_PER_DAY = Decimal("173.1446327")   # velocidad de la luz en UA/día


def _sun_geometric(jde: Decimal) -> tuple:
    """Longitud verdadera geométrica del Sol (grados, equinoccio medio de la fecha), distancia (UA),
    excentricidad y longitud del perihelio terrestre (grados): Meeus cap. 25 y 23."""
    ctx = make_context()
    t = _centuries(jde)
    l0 = _poly(t, (Decimal("280.46646"), Decimal("36000.76983"), Decimal("0.0003032")))
    m = _poly(t, (Decimal("357.52911"), Decimal("35999.05029"), Decimal("-0.0001537")))
    e = _poly(t, (Decimal("0.016708634"), Decimal("-0.000042037"), Decimal("-0.0000001267")))
    mr = _rad(m)
    c = ctx.add(ctx.add(
        ctx.multiply(_poly(t, (Decimal("1.914602"), Decimal("-0.004817"), Decimal("-0.000014"))), decimal_sin(mr)),
        ctx.multiply(_poly(t, (Decimal("0.019993"), Decimal("-0.000101"))), decimal_sin(ctx.multiply(Decimal(2), mr)))),
        ctx.multiply(Decimal("0.000289"), decimal_sin(ctx.multiply(Decimal(3), mr))))
    lon = _wrap360(ctx.add(l0, c))
    nu = _rad(ctx.add(m, c))
    r = ctx.divide(ctx.multiply(Decimal("1.000001018"), ctx.subtract(Decimal(1), ctx.multiply(e, e))),
                   ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(nu))))
    varpi = _poly(t, (Decimal("102.93735"), Decimal("1.71946"), Decimal("0.00046")))
    return lon, r, e, varpi


@dataclass(frozen=True)
class Aberration:
    delta_ra_arcsec: Decimal
    delta_dec_arcsec: Decimal
    checks: tuple
    hypotheses: tuple = ("aberración anual de Meeus ec. 23.3 (κ = 20,49552″, términos de excentricidad)",
                         "Sol de Meeus cap. 25 (baja precisión); sin aberración diurna ni efecto relativista")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def annual_aberration(right_ascension_deg: Decimal, declination_deg: Decimal, jde: Decimal) -> Aberration:
    """Δα, Δδ por aberración anual (ecuador y equinoccio verdaderos de la fecha)."""
    ctx = make_context()
    a, d, jd = _dec(right_ascension_deg, "α"), _dec(declination_deg, "δ"), _dec(jde, "JDE")
    if d.copy_abs() >= 90:
        raise ControlError(ControlStatus.UNSUPPORTED, "aberración en α: |δ| < 90°")
    lon, r_au, e, varpi = _sun_geometric(jd)
    eps = _rad(nutation(jd).true_obliquity_deg)
    ar, dr, sr, pr = _rad(a), _rad(d), _rad(lon), _rad(varpi)
    ca, sa, cd, sd = decimal_cos(ar), decimal_sin(ar), decimal_cos(dr), decimal_sin(dr)
    ce, se = decimal_cos(eps), decimal_sin(eps)
    te = ctx.divide(se, ce)
    ek = ctx.multiply(e, _KAPPA_ARCSEC)

    def term(ang):
        c_, s_ = decimal_cos(ang), decimal_sin(ang)
        ra = ctx.divide(ctx.add(ctx.multiply(ctx.multiply(ca, c_), ce), ctx.multiply(sa, s_)), cd)
        de = ctx.add(ctx.multiply(ctx.multiply(c_, ce), ctx.subtract(ctx.multiply(te, cd), ctx.multiply(sa, sd))),
                     ctx.multiply(ctx.multiply(ca, sd), s_))
        return ra, de

    ra_s, de_s = term(sr)
    ra_p, de_p = term(pr)
    dra = ctx.add(ctx.multiply(ctx.minus(_KAPPA_ARCSEC), ra_s), ctx.multiply(ek, ra_p))
    ddec = ctx.add(ctx.multiply(ctx.minus(_KAPPA_ARCSEC), de_s), ctx.multiply(ek, de_p))
    # Segundo camino: u' = u + V/c − (u·V/c)u con V = velocidad de la Tierra (−dS/dt, S = vector
    # geocéntrico del Sol en la eclíptica de la fecha), por diferencias centradas de ±0,05 d.
    h = Decimal("0.05")

    def sun_vec(jj):
        lo, rr, _, _ = _sun_geometric(jj)
        lr = _rad(lo)
        x, y = ctx.multiply(rr, decimal_cos(lr)), ctx.multiply(rr, decimal_sin(lr))
        return (x, ctx.multiply(y, ce), ctx.multiply(y, se))

    sp, sm = sun_vec(ctx.add(jd, h)), sun_vec(ctx.subtract(jd, h))
    vel = tuple(ctx.divide(ctx.minus(ctx.subtract(sp[i], sm[i])), ctx.multiply(Decimal(2), h)) for i in range(3))
    beta = tuple(ctx.divide(x, _C_AU_PER_DAY) for x in vel)
    u = (ctx.multiply(cd, ca), ctx.multiply(cd, sa), sd)
    ub = sum((ctx.multiply(u[i], beta[i]) for i in range(3)), Decimal(0))
    u2 = tuple(ctx.add(u[i], ctx.subtract(beta[i], ctx.multiply(ub, u[i]))) for i in range(3))
    n2 = norm(u2)
    u2 = tuple(ctx.divide(x, n2) for x in u2)
    a2 = decimal_atan2(u2[1], u2[0])
    d2 = decimal_asin(u2[2])
    dra2 = _deg(ctx.subtract(a2, ar))
    dra2 = ctx.subtract(dra2, ctx.multiply(Decimal(360), (dra2 / Decimal(360)).to_integral_value()))
    dra2 = ctx.multiply(dra2, _ARCSEC_PER_DEG)
    ddec2 = ctx.multiply(_deg(ctx.subtract(d2, dr)), _ARCSEC_PER_DEG)
    # Tolerancia: 23.3 usa κ medio y el Sol de baja precisión; la vectorial usa la velocidad real de
    # esa misma órbita: difieren unas centésimas de segundo de arco (escalado con 1/cos δ en α).
    tol = Decimal("0.05")
    checks = (
        compare_abs("Δα·cos δ (23.3) = vectorial", ctx.multiply(ctx.subtract(dra, dra2), cd), Decimal(0), tol),
        compare_abs("Δδ (23.3) = vectorial", ctx.subtract(ddec, ddec2), Decimal(0), tol),
    )
    return Aberration(dra, ddec, checks)


@dataclass(frozen=True)
class ApparentPlace:
    right_ascension_deg: Decimal
    declination_deg: Decimal
    mean_right_ascension_deg: Decimal    # tras movimiento propio y precesión
    mean_declination_deg: Decimal
    nutation: Nutation
    aberration: Aberration
    checks: tuple
    hypotheses: tuple = ("movimiento propio lineal en α y δ (Meeus 21.b)", "precesión IAU 1976",
                         "nutación IAU 1980 por rotación (R_x(ε)·R_z(Δψ)·R_x(−ε₀))",
                         "aberración anual 23.3; sin paralaje anual, velocidad radial ni deflexión de la luz")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def apparent_place(right_ascension_deg: Decimal, declination_deg: Decimal, jde: Decimal, *,
                   proper_motion_ra_s_per_year: Decimal = Decimal(0),
                   proper_motion_dec_arcsec_per_year: Decimal = Decimal(0),
                   epoch_jde: Decimal = Decimal("2451545.0")) -> ApparentPlace:
    """Lugar aparente de una estrella dada en el ecuador y equinoccio medios de ``epoch_jde``."""
    ctx = make_context()
    a0, d0, jd, ep = (_dec(right_ascension_deg, "α"), _dec(declination_deg, "δ"), _dec(jde, "JDE"),
                      _dec(epoch_jde, "época"))
    mu_a, mu_d = _dec(proper_motion_ra_s_per_year, "μα"), _dec(proper_motion_dec_arcsec_per_year, "μδ")
    years = ctx.divide(ctx.subtract(jd, ep), Decimal("365.25"))
    # μα en segundos de tiempo por año: 1 s = 15″ = 15/3600 grados.
    a1 = ctx.add(a0, ctx.divide(ctx.multiply(ctx.multiply(mu_a, Decimal(15)), years), _ARCSEC_PER_DEG))
    d1 = ctx.add(d0, ctx.divide(ctx.multiply(mu_d, years), _ARCSEC_PER_DEG))
    if d1.copy_abs() >= 90:
        raise ControlError(ControlStatus.UNSUPPORTED, "el movimiento propio lleva |δ| a 90°")
    prec = precess_equatorial(a1, d1, ep, jd)
    nut = nutation(jd)
    to_rad = lambda arcsec: _rad(ctx.divide(arcsec, _ARCSEC_PER_DEG))  # noqa: E731
    ar, dr = _rad(prec.right_ascension_deg), _rad(prec.declination_deg)
    u = (ctx.multiply(decimal_cos(dr), decimal_cos(ar)), ctx.multiply(decimal_cos(dr), decimal_sin(ar)),
         decimal_sin(dr))
    ut = _rx(_rz(_rx(u, ctx.minus(_rad(nut.mean_obliquity_deg))), to_rad(nut.nutation_longitude_arcsec)),
             _rad(nut.true_obliquity_deg))
    a_t = _wrap360(_deg(decimal_atan2(ut[1], ut[0])))
    d_t = _deg(decimal_asin(ut[2]))
    ab = annual_aberration(a_t, d_t, jd)
    a_app = _wrap360(ctx.add(a_t, ctx.divide(ab.delta_ra_arcsec, _ARCSEC_PER_DEG)))
    d_app = ctx.add(d_t, ctx.divide(ab.delta_dec_arcsec, _ARCSEC_PER_DEG))
    # Segundo camino para la nutación: fórmulas de primer orden de Meeus 23.1 (≈ 0,01″ de acuerdo).
    eps = _rad(nut.true_obliquity_deg)
    td = ctx.divide(decimal_sin(dr), decimal_cos(dr))
    dpsi, deps = nut.nutation_longitude_arcsec, nut.nutation_obliquity_arcsec
    da1 = ctx.subtract(ctx.multiply(ctx.add(decimal_cos(eps), ctx.multiply(ctx.multiply(decimal_sin(eps),
                                                                                    decimal_sin(ar)), td)), dpsi),
                       ctx.multiply(ctx.multiply(decimal_cos(ar), td), deps))
    dd1 = ctx.add(ctx.multiply(ctx.multiply(decimal_sin(eps), decimal_cos(ar)), dpsi),
                  ctx.multiply(decimal_sin(ar), deps))
    rot_da = ctx.subtract(a_t, prec.right_ascension_deg)
    rot_da = ctx.subtract(rot_da, ctx.multiply(Decimal(360), (rot_da / Decimal(360)).to_integral_value()))
    rot_dd = ctx.subtract(d_t, prec.declination_deg)
    checks = (*prec.checks, *nut.checks, *ab.checks,
              compare_abs("nutación en α: rotación = Meeus 23.1",
                          ctx.multiply(ctx.subtract(ctx.multiply(rot_da, _ARCSEC_PER_DEG), da1), decimal_cos(dr)),
                          Decimal(0), Decimal("0.01")),
              compare_abs("nutación en δ: rotación = Meeus 23.1",
                          ctx.subtract(ctx.multiply(rot_dd, _ARCSEC_PER_DEG), dd1), Decimal(0), Decimal("0.01")))
    return ApparentPlace(a_app, d_app, prec.right_ascension_deg, prec.declination_deg, nut, ab, checks)
