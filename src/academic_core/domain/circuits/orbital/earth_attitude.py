# SPDX-License-Identifier: MIT
"""AE orientación de la Tierra: cadena IAU 1976/1980/1982/1994 basada en el equinoccio (NUEVO).

Reproduce el procedimiento clásico (anterior a IAU 2000) de la transformación GCRS → ITRS:

* escalas de tiempo: UTC → TAI (tabla de segundos intercalares del IERS, 1972-2017, válida
  hasta 2028 inclusive como la de SOFA 2023), TT = TAI + 32,184 s, UT1 = UTC + (UT1 − UTC);
* precesión IAU 1976 (Lieske 1977): ζ, z, θ y matriz Rz(−z)·Ry(θ)·Rz(−ζ);
* nutación IAU 1980 completa (106 términos, Wahr/Seidelmann 1982) más las correcciones
  observadas dψ, dε del IERS; oblicuidad media IAU 1980; matriz N = Rx(−ε)·Rz(−Δψ)·Rx(ε0);
* ecuación de los equinoccios IAU 1994 (con los dos términos complementarios en Ω) más dψ·cos ε0;
* GMST IAU 1982 (Aoki et al.) y GAST = GMST + EE;
* movimiento del polo según el IERS 1996: W = Ry(−xp)·Rx(−yp).

Convenciones de rotación como SOFA: R_x(φ) = [[1,0,0],[0,c,s],[0,−s,c]], análogas en y, z.
Coeficientes y algoritmos tomados de la librería ERFA (derivada BSD de IAU SOFA), ficheros
nut80.c, obl80.c, prec76.c, pmat76.c, numat.c, eqeq94.c, gmst82.c y dat.c (consultados el
2026-12-08). Validado contra el ejemplo resuelto del cookbook oficial de la IAU «SOFA Tools for
Earth Attitude» (§5.2); ver ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_SOFA.md``.

Segundos caminos (comprobaciones internas): ortogonalidad de todas las matrices, ángulos de
precesión contra :func:`astrometry.precess_equatorial` (otra implementación de Lieske), nutación
contra la serie de 63 términos de Meeus (cota 0,01″, otros argumentos fundamentales y términos
omitidos) y GMST contra :func:`orbit_state.gmst_deg` (forma de Meeus).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital.transfers import compare_abs

EARTH_ATTITUDE_VERSION = "ae-earth-attitude/1"

_J2000 = Decimal("2451545.0")
_DJC = Decimal(36525)
_DAYSEC = Decimal(86400)
_TURNAS = Decimal(1296000)  # segundos de arco por vuelta
_TT_TAI = Decimal("32.184")
_LAST_VALID_YEAR = 2028

# (año, mes, TAI − UTC en s) desde el 1 de ese mes (IERS; dat.c de ERFA/SOFA).
_LEAP = (
    (1972, 1, 10), (1972, 7, 11), (1973, 1, 12), (1974, 1, 13), (1975, 1, 14), (1976, 1, 15),
    (1977, 1, 16), (1978, 1, 17), (1979, 1, 18), (1980, 1, 19), (1981, 7, 20), (1982, 7, 21),
    (1983, 7, 22), (1985, 7, 23), (1988, 1, 24), (1990, 1, 25), (1991, 1, 26), (1992, 7, 27),
    (1993, 7, 28), (1994, 7, 29), (1996, 1, 30), (1997, 7, 31), (1999, 1, 32), (2006, 1, 33),
    (2009, 1, 34), (2012, 7, 35), (2015, 7, 36), (2017, 1, 37),
)

# Serie de nutación IAU 1980: multiplicadores de l, l', F, D, Ω y coeficientes
# (sen Δψ, sen Δψ·t, cos Δε, cos Δε·t) en 0,1 mas (nut80.c).
_NUT80 = (
    (0, 0, 0, 0, 1, '-171996.0', '-174.2', '92025.0', '8.9'),
    (0, 0, 0, 0, 2, '2062.0', '0.2', '-895.0', '0.5'),
    (-2, 0, 2, 0, 1, '46.0', '0.0', '-24.0', '0.0'),
    (2, 0, -2, 0, 0, '11.0', '0.0', '0.0', '0.0'),
    (-2, 0, 2, 0, 2, '-3.0', '0.0', '1.0', '0.0'),
    (1, -1, 0, -1, 0, '-3.0', '0.0', '0.0', '0.0'),
    (0, -2, 2, -2, 1, '-2.0', '0.0', '1.0', '0.0'),
    (2, 0, -2, 0, 1, '1.0', '0.0', '0.0', '0.0'),
    (0, 0, 2, -2, 2, '-13187.0', '-1.6', '5736.0', '-3.1'),
    (0, 1, 0, 0, 0, '1426.0', '-3.4', '54.0', '-0.1'),
    (0, 1, 2, -2, 2, '-517.0', '1.2', '224.0', '-0.6'),
    (0, -1, 2, -2, 2, '217.0', '-0.5', '-95.0', '0.3'),
    (0, 0, 2, -2, 1, '129.0', '0.1', '-70.0', '0.0'),
    (2, 0, 0, -2, 0, '48.0', '0.0', '1.0', '0.0'),
    (0, 0, 2, -2, 0, '-22.0', '0.0', '0.0', '0.0'),
    (0, 2, 0, 0, 0, '17.0', '-0.1', '0.0', '0.0'),
    (0, 1, 0, 0, 1, '-15.0', '0.0', '9.0', '0.0'),
    (0, 2, 2, -2, 2, '-16.0', '0.1', '7.0', '0.0'),
    (0, -1, 0, 0, 1, '-12.0', '0.0', '6.0', '0.0'),
    (-2, 0, 0, 2, 1, '-6.0', '0.0', '3.0', '0.0'),
    (0, -1, 2, -2, 1, '-5.0', '0.0', '3.0', '0.0'),
    (2, 0, 0, -2, 1, '4.0', '0.0', '-2.0', '0.0'),
    (0, 1, 2, -2, 1, '4.0', '0.0', '-2.0', '0.0'),
    (1, 0, 0, -1, 0, '-4.0', '0.0', '0.0', '0.0'),
    (2, 1, 0, -2, 0, '1.0', '0.0', '0.0', '0.0'),
    (0, 0, -2, 2, 1, '1.0', '0.0', '0.0', '0.0'),
    (0, 1, -2, 2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (0, 1, 0, 0, 2, '1.0', '0.0', '0.0', '0.0'),
    (-1, 0, 0, 1, 1, '1.0', '0.0', '0.0', '0.0'),
    (0, 1, 2, -2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (0, 0, 2, 0, 2, '-2274.0', '-0.2', '977.0', '-0.5'),
    (1, 0, 0, 0, 0, '712.0', '0.1', '-7.0', '0.0'),
    (0, 0, 2, 0, 1, '-386.0', '-0.4', '200.0', '0.0'),
    (1, 0, 2, 0, 2, '-301.0', '0.0', '129.0', '-0.1'),
    (1, 0, 0, -2, 0, '-158.0', '0.0', '-1.0', '0.0'),
    (-1, 0, 2, 0, 2, '123.0', '0.0', '-53.0', '0.0'),
    (0, 0, 0, 2, 0, '63.0', '0.0', '-2.0', '0.0'),
    (1, 0, 0, 0, 1, '63.0', '0.1', '-33.0', '0.0'),
    (-1, 0, 0, 0, 1, '-58.0', '-0.1', '32.0', '0.0'),
    (-1, 0, 2, 2, 2, '-59.0', '0.0', '26.0', '0.0'),
    (1, 0, 2, 0, 1, '-51.0', '0.0', '27.0', '0.0'),
    (0, 0, 2, 2, 2, '-38.0', '0.0', '16.0', '0.0'),
    (2, 0, 0, 0, 0, '29.0', '0.0', '-1.0', '0.0'),
    (1, 0, 2, -2, 2, '29.0', '0.0', '-12.0', '0.0'),
    (2, 0, 2, 0, 2, '-31.0', '0.0', '13.0', '0.0'),
    (0, 0, 2, 0, 0, '26.0', '0.0', '-1.0', '0.0'),
    (-1, 0, 2, 0, 1, '21.0', '0.0', '-10.0', '0.0'),
    (-1, 0, 0, 2, 1, '16.0', '0.0', '-8.0', '0.0'),
    (1, 0, 0, -2, 1, '-13.0', '0.0', '7.0', '0.0'),
    (-1, 0, 2, 2, 1, '-10.0', '0.0', '5.0', '0.0'),
    (1, 1, 0, -2, 0, '-7.0', '0.0', '0.0', '0.0'),
    (0, 1, 2, 0, 2, '7.0', '0.0', '-3.0', '0.0'),
    (0, -1, 2, 0, 2, '-7.0', '0.0', '3.0', '0.0'),
    (1, 0, 2, 2, 2, '-8.0', '0.0', '3.0', '0.0'),
    (1, 0, 0, 2, 0, '6.0', '0.0', '0.0', '0.0'),
    (2, 0, 2, -2, 2, '6.0', '0.0', '-3.0', '0.0'),
    (0, 0, 0, 2, 1, '-6.0', '0.0', '3.0', '0.0'),
    (0, 0, 2, 2, 1, '-7.0', '0.0', '3.0', '0.0'),
    (1, 0, 2, -2, 1, '6.0', '0.0', '-3.0', '0.0'),
    (0, 0, 0, -2, 1, '-5.0', '0.0', '3.0', '0.0'),
    (1, -1, 0, 0, 0, '5.0', '0.0', '0.0', '0.0'),
    (2, 0, 2, 0, 1, '-5.0', '0.0', '3.0', '0.0'),
    (0, 1, 0, -2, 0, '-4.0', '0.0', '0.0', '0.0'),
    (1, 0, -2, 0, 0, '4.0', '0.0', '0.0', '0.0'),
    (0, 0, 0, 1, 0, '-4.0', '0.0', '0.0', '0.0'),
    (1, 1, 0, 0, 0, '-3.0', '0.0', '0.0', '0.0'),
    (1, 0, 2, 0, 0, '3.0', '0.0', '0.0', '0.0'),
    (1, -1, 2, 0, 2, '-3.0', '0.0', '1.0', '0.0'),
    (-1, -1, 2, 2, 2, '-3.0', '0.0', '1.0', '0.0'),
    (-2, 0, 0, 0, 1, '-2.0', '0.0', '1.0', '0.0'),
    (3, 0, 2, 0, 2, '-3.0', '0.0', '1.0', '0.0'),
    (0, -1, 2, 2, 2, '-3.0', '0.0', '1.0', '0.0'),
    (1, 1, 2, 0, 2, '2.0', '0.0', '-1.0', '0.0'),
    (-1, 0, 2, -2, 1, '-2.0', '0.0', '1.0', '0.0'),
    (2, 0, 0, 0, 1, '2.0', '0.0', '-1.0', '0.0'),
    (1, 0, 0, 0, 2, '-2.0', '0.0', '1.0', '0.0'),
    (3, 0, 0, 0, 0, '2.0', '0.0', '0.0', '0.0'),
    (0, 0, 2, 1, 2, '2.0', '0.0', '-1.0', '0.0'),
    (-1, 0, 0, 0, 2, '1.0', '0.0', '-1.0', '0.0'),
    (1, 0, 0, -4, 0, '-1.0', '0.0', '0.0', '0.0'),
    (-2, 0, 2, 2, 2, '1.0', '0.0', '-1.0', '0.0'),
    (-1, 0, 2, 4, 2, '-2.0', '0.0', '1.0', '0.0'),
    (2, 0, 0, -4, 0, '-1.0', '0.0', '0.0', '0.0'),
    (1, 1, 2, -2, 2, '1.0', '0.0', '-1.0', '0.0'),
    (1, 0, 2, 2, 1, '-1.0', '0.0', '1.0', '0.0'),
    (-2, 0, 2, 4, 2, '-1.0', '0.0', '1.0', '0.0'),
    (-1, 0, 4, 0, 2, '1.0', '0.0', '0.0', '0.0'),
    (1, -1, 0, -2, 0, '1.0', '0.0', '0.0', '0.0'),
    (2, 0, 2, -2, 1, '1.0', '0.0', '-1.0', '0.0'),
    (2, 0, 2, 2, 2, '-1.0', '0.0', '0.0', '0.0'),
    (1, 0, 0, 2, 1, '-1.0', '0.0', '0.0', '0.0'),
    (0, 0, 4, -2, 2, '1.0', '0.0', '0.0', '0.0'),
    (3, 0, 2, -2, 2, '1.0', '0.0', '0.0', '0.0'),
    (1, 0, 2, -2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (0, 1, 2, 0, 1, '1.0', '0.0', '0.0', '0.0'),
    (-1, -1, 0, 2, 1, '1.0', '0.0', '0.0', '0.0'),
    (0, 0, -2, 0, 1, '-1.0', '0.0', '0.0', '0.0'),
    (0, 0, 2, -1, 2, '-1.0', '0.0', '0.0', '0.0'),
    (0, 1, 0, 2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (1, 0, -2, -2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (0, -1, 2, 0, 1, '-1.0', '0.0', '0.0', '0.0'),
    (1, 1, 0, -2, 1, '-1.0', '0.0', '0.0', '0.0'),
    (1, 0, -2, 2, 0, '-1.0', '0.0', '0.0', '0.0'),
    (2, 0, 0, 2, 0, '1.0', '0.0', '0.0', '0.0'),
    (0, 0, 2, 4, 2, '-1.0', '0.0', '0.0', '0.0'),
    (0, 1, 0, 1, 0, '1.0', '0.0', '0.0', '0.0'),
)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _as2r(arcsec: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(arcsec, decimal_pi()), Decimal(648000))


def _poly(t: Decimal, coeffs) -> Decimal:
    ctx = make_context()
    acc = Decimal(0)
    for c in reversed(coeffs):
        acc = ctx.add(ctx.multiply(acc, t), Decimal(c))
    return acc


def _centuries(jd: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.subtract(jd, _J2000), _DJC)


# -- matrices (convención SOFA) -------------------------------------------------------------

def _identity() -> tuple:
    one, zero = Decimal(1), Decimal(0)
    return ((one, zero, zero), (zero, one, zero), (zero, zero, one))


def _mul(a: tuple, b: tuple) -> tuple:
    ctx = make_context()
    return tuple(tuple(sum((ctx.multiply(a[i][k], b[k][j]) for k in range(3)), Decimal(0))
                       for j in range(3)) for i in range(3))


def _rot(axis: int, phi: Decimal) -> tuple:
    c, s = decimal_cos(phi), decimal_sin(phi)
    one, zero = Decimal(1), Decimal(0)
    if axis == 0:
        return ((one, zero, zero), (zero, c, s), (zero, -s, c))
    if axis == 1:
        return ((c, zero, -s), (zero, one, zero), (s, zero, c))
    return ((c, s, zero), (-s, c, zero), (zero, zero, one))


def _transpose(m: tuple) -> tuple:
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


def _orthogonality_error(m: tuple) -> Decimal:
    p = _mul(m, _transpose(m))
    return max((p[i][j] - (1 if i == j else 0)).copy_abs() for i in range(3) for j in range(3))


# -- escalas de tiempo -----------------------------------------------------------------------

def tai_minus_utc(year: int, month: int) -> int:
    """TAI − UTC (s) al principio del mes dado (1972-01 … 2028-12)."""
    for v, label in ((year, "año"), (month, "mes")):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ControlError(ControlStatus.INVALID, f"{label} debe ser entero")
    if not 1 <= month <= 12:
        raise ControlError(ControlStatus.INVALID, "mes fuera de 1-12")
    if (year, month) < (1972, 1):
        raise ControlError(ControlStatus.UNSUPPORTED, "UTC anterior a 1972: tabla de saltos no cubierta")
    if year > _LAST_VALID_YEAR:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           f"tabla de segundos intercalares válida hasta {_LAST_VALID_YEAR}")
    value = 10
    for y, m, d in _LEAP:
        if (year, month) >= (y, m):
            value = d
    return value


def _jd(year: int, month: int, day: int, seconds_of_day: Decimal) -> Decimal:
    """Fecha juliana (gregoriano) de un instante, a 50 dígitos (algoritmo de Fliegel–Van Flandern)."""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    jdn = day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    ctx = make_context()
    return ctx.add(Decimal(jdn) - Decimal("0.5"), ctx.divide(seconds_of_day, _DAYSEC))


# -- modelos -----------------------------------------------------------------------------------

def precession_angles_iau1976(jd_tt: Decimal) -> tuple:
    """(ζ, z, θ) en radianes de J2000.0 a la fecha (prec76 con época inicial J2000)."""
    t = _centuries(_dec(jd_tt, "JD(TT)"))
    ctx = make_context()
    w = Decimal("2306.2181")
    zeta = ctx.multiply(ctx.add(w, ctx.multiply(ctx.add(Decimal("0.30188"),
                                                        ctx.multiply(Decimal("0.017998"), t)), t)), t)
    z = ctx.multiply(ctx.add(w, ctx.multiply(ctx.add(Decimal("1.09468"),
                                                     ctx.multiply(Decimal("0.018203"), t)), t)), t)
    theta = ctx.multiply(ctx.add(Decimal("2004.3109"),
                                 ctx.multiply(ctx.add(Decimal("-0.42665"),
                                                      ctx.multiply(Decimal("-0.041833"), t)), t)), t)
    return _as2r(zeta), _as2r(z), _as2r(theta)


def precession_matrix_iau1976(jd_tt: Decimal) -> tuple:
    zeta, z, theta = precession_angles_iau1976(jd_tt)
    return _mul(_rot(2, -z), _mul(_rot(1, theta), _rot(2, -zeta)))


def mean_obliquity_iau1980(jd_tt: Decimal) -> Decimal:
    t = _centuries(_dec(jd_tt, "JD(TT)"))
    return _as2r(_poly(t, ("84381.448", "-46.8150", "-0.00059", "0.001813")))


def _fundamental_iau1980(t: Decimal) -> tuple:
    """l, l', F, D, Ω (rad); los términos de vueltas enteras se suman exactos."""
    ctx = make_context()
    spec = (
        ("485866.733", 1325, "715922.633", "31.310", "0.064"),
        ("1287099.804", 99, "1292581.224", "-0.577", "-0.012"),
        ("335778.877", 1342, "295263.137", "-13.257", "0.011"),
        ("1072261.307", 1236, "1105601.328", "-6.891", "0.019"),
        ("450160.280", -5, "-482890.539", "7.455", "0.008"),
    )
    out = []
    for a0, revs, a1, a2, a3 in spec:
        arcsec = ctx.add(_poly(t, (a0, a1, a2, a3)), ctx.multiply(ctx.multiply(Decimal(revs), _TURNAS), t))
        out.append(_as2r(ctx.remainder(arcsec, _TURNAS)))
    return tuple(out)


def nutation_iau1980(jd_tt: Decimal) -> tuple:
    """(Δψ, Δε) en radianes, serie completa de 106 términos."""
    t = _centuries(_dec(jd_tt, "JD(TT)"))
    ctx = make_context()
    args = _fundamental_iau1980(t)
    dp = de = Decimal(0)
    for row in reversed(_NUT80):
        arg = Decimal(0)
        for k, a in zip(row[:5], args):
            if k:
                arg = ctx.add(arg, ctx.multiply(Decimal(k), a))
        s = ctx.add(Decimal(row[5]), ctx.multiply(Decimal(row[6]), t))
        c = ctx.add(Decimal(row[7]), ctx.multiply(Decimal(row[8]), t))
        if s:
            dp = ctx.add(dp, ctx.multiply(s, decimal_sin(arg)))
        if c:
            de = ctx.add(de, ctx.multiply(c, decimal_cos(arg)))
    u = Decimal("0.0001")  # 0,1 mas → ″
    return _as2r(ctx.multiply(dp, u)), _as2r(ctx.multiply(de, u))


def equation_of_equinoxes_iau1994(jd_tt: Decimal) -> Decimal:
    """EE = Δψ cos ε0 + 0,00264″ sin Ω + 0,000063″ sin 2Ω (rad), sin correcciones del IERS."""
    t = _centuries(_dec(jd_tt, "JD(TT)"))
    ctx = make_context()
    om = _fundamental_iau1980(t)[4]
    dpsi, _ = nutation_iau1980(jd_tt)
    eps0 = mean_obliquity_iau1980(jd_tt)
    return ctx.add(ctx.multiply(dpsi, decimal_cos(eps0)),
                   _as2r(ctx.add(ctx.multiply(Decimal("0.00264"), decimal_sin(om)),
                                 ctx.multiply(Decimal("0.000063"), decimal_sin(ctx.multiply(Decimal(2), om))))))


def gmst_iau1982(jd_ut1: Decimal) -> Decimal:
    """GMST (rad, [0, 2π)) por el modelo IAU 1982 (Aoki et al.), como gmst82."""
    jd = _dec(jd_ut1, "JD(UT1)")
    ctx = make_context()
    t = _centuries(jd)
    frac = ctx.remainder(jd, Decimal(1))
    a = ctx.subtract(Decimal("24110.54841"), ctx.divide(_DAYSEC, Decimal(2)))
    sec = ctx.add(_poly(t, (a, "8640184.812866", "0.093104", "-6.2E-6")), ctx.multiply(_DAYSEC, frac))
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    g = ctx.remainder(ctx.divide(ctx.multiply(sec, two_pi), _DAYSEC), two_pi)
    return g + two_pi if g < 0 else g


@dataclass(frozen=True)
class EarthAttitude:
    jd_utc: Decimal
    jd_tt: Decimal
    jd_ut1: Decimal
    tai_minus_utc_s: int
    dpsi_rad: Decimal
    deps_rad: Decimal
    eps0_rad: Decimal
    gmst_rad: Decimal
    ee_rad: Decimal
    gast_rad: Decimal
    precession: tuple
    nutation: tuple
    npb: tuple
    c2t_no_polar: tuple
    polar_motion: tuple
    c2t: tuple
    checks: tuple
    hypotheses: tuple = ("IAU 1976/1980/1982/1994, basado en el equinoccio (pre-2003)",
                         "UTC con segundos intercalares del IERS (1972-2028)",
                         "dψ, dε, xp, yp, UT1 − UTC son datos del IERS (correcciones observadas)",
                         "movimiento del polo IERS 1996: W = Ry(−xp)·Rx(−yp), sin s′")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def tt_fraction(self) -> Decimal:
        """Parte de JD(TT) tras restar el 0h del día juliano (como «2454195.5 + f» en SOFA)."""
        return self.jd_tt - self._day0(self.jd_tt)

    @property
    def ut1_fraction(self) -> Decimal:
        return self.jd_ut1 - self._day0(self.jd_ut1)

    @staticmethod
    def _day0(jd: Decimal) -> Decimal:
        return (jd - Decimal("0.5")).to_integral_value(rounding="ROUND_FLOOR") + Decimal("0.5")

    @property
    def gast_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.gast_rad, Decimal(180)), decimal_pi())

    @property
    def gast_hms(self) -> tuple:
        """(h, min, s) del GAST."""
        ctx = make_context()
        hours = ctx.divide(self.gast_deg, Decimal(15))
        h = int(hours)
        minutes = ctx.multiply(hours - h, Decimal(60))
        m = int(minutes)
        return h, m, ctx.multiply(minutes - m, Decimal(60))


def earth_attitude_iau1980(year: int, month: int, day: int, hour: int, minute: int,
                           second: Decimal, ut1_minus_utc_s: Decimal, xp_arcsec: Decimal,
                           yp_arcsec: Decimal, dpsi_arcsec: Decimal = Decimal(0),
                           deps_arcsec: Decimal = Decimal(0)) -> EarthAttitude:
    """Matriz GCRS → ITRS (y productos intermedios) en un instante UTC con datos del IERS."""
    for v, label in ((year, "año"), (month, "mes"), (day, "día"), (hour, "hora"), (minute, "minuto")):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ControlError(ControlStatus.INVALID, f"{label} debe ser entero")
    sec = _dec(second, "segundos")
    if not (1 <= day <= 31 and 0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= sec < 60):
        raise ControlError(ControlStatus.INVALID, "fecha u hora fuera de rango (sin segundo 60)")
    import datetime as _dt
    try:
        _dt.date(year, month, day)
    except ValueError:
        raise ControlError(ControlStatus.INVALID, "fecha inexistente") from None
    dut1 = _dec(ut1_minus_utc_s, "UT1 − UTC")
    if dut1.copy_abs() > Decimal("0.9"):
        raise ControlError(ControlStatus.INVALID, "|UT1 − UTC| debe ser <= 0,9 s")
    xp, yp = _as2r(_dec(xp_arcsec, "xp")), _as2r(_dec(yp_arcsec, "yp"))
    ddp, dde = _as2r(_dec(dpsi_arcsec, "dψ")), _as2r(_dec(deps_arcsec, "dε"))
    ctx = make_context()
    dat = tai_minus_utc(year, month)
    sod = ctx.add(ctx.add(Decimal(hour * 3600 + minute * 60), sec), Decimal(0))
    jd_utc = _jd(year, month, day, sod)
    jd_tt = ctx.add(jd_utc, ctx.divide(ctx.add(Decimal(dat), _TT_TAI), _DAYSEC))
    jd_ut1 = ctx.add(jd_utc, ctx.divide(dut1, _DAYSEC))
    rp = precession_matrix_iau1976(jd_tt)
    dp80, de80 = nutation_iau1980(jd_tt)
    dpsi, deps = ctx.add(dp80, ddp), ctx.add(de80, dde)
    eps0 = mean_obliquity_iau1980(jd_tt)
    rn = _mul(_rot(0, -(eps0 + deps)), _mul(_rot(2, -dpsi), _rot(0, eps0)))
    npb = _mul(rn, rp)
    ee = ctx.add(equation_of_equinoxes_iau1994(jd_tt), ctx.multiply(ddp, decimal_cos(eps0)))
    gmst = gmst_iau1982(jd_ut1)
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    gast = ctx.remainder(ctx.add(gmst, ee), two_pi)
    gast = gast + two_pi if gast < 0 else gast
    c2ti = _mul(_rot(2, gast), npb)
    rpom = _mul(_rot(1, -xp), _rot(0, -yp))
    c2t = _mul(rpom, c2ti)
    # Segundos caminos.
    from academic_core.domain.circuits.orbital import astrometry as AM
    from academic_core.domain.circuits.orbital.orbit_state import gmst_deg
    pre = AM.precess_equatorial(Decimal(0), Decimal(0), _J2000, jd_tt)
    zeta, z, theta = precession_angles_iau1976(jd_tt)
    meeus = AM.nutation(jd_tt)
    rad_per_as = _as2r(Decimal(1))
    deg = ctx.divide(decimal_pi(), Decimal(180))
    checks = [compare_abs(f"ortogonalidad de {name}", _orthogonality_error(m), Decimal(0), Decimal("1E-40"))
              for name, m in (("P", rp), ("N", rn), ("NPB", npb), ("C2T", c2t))]
    checks += [
        compare_abs("ζ contra astrometry (Lieske)", zeta, ctx.multiply(pre.zeta_arcsec, rad_per_as), Decimal("1E-30")),
        compare_abs("z contra astrometry (Lieske)", z, ctx.multiply(pre.z_arcsec, rad_per_as), Decimal("1E-30")),
        compare_abs("θ contra astrometry (Lieske)", theta, ctx.multiply(pre.theta_arcsec, rad_per_as),
                    Decimal("1E-30")),
        compare_abs("Δψ contra Meeus 63 términos (≤ 0,01″)", dp80, ctx.multiply(meeus.nutation_longitude_arcsec, rad_per_as),
                    ctx.multiply(Decimal("0.01"), rad_per_as)),
        compare_abs("Δε contra Meeus 63 términos (≤ 0,01″)", de80, ctx.multiply(meeus.nutation_obliquity_arcsec, rad_per_as),
                    ctx.multiply(Decimal("0.01"), rad_per_as)),
        # La forma de Meeus (12.4) redondea los coeficientes: ~5E-9° (1 µs) en 2007; cota 2E-8°.
        compare_abs("GMST contra la forma de Meeus (≤ 2E-8°)", ctx.divide(gmst, deg), gmst_deg(jd_ut1),
                    Decimal("2E-8")),
    ]
    return EarthAttitude(jd_utc, jd_tt, jd_ut1, dat, dpsi, deps, eps0, gmst, ee, gast, rp, rn, npb, c2ti,
                         rpom, c2t, tuple(checks))
