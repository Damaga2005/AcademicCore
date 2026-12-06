# SPDX-License-Identifier: MIT
"""AE estado orbital: elipse por ápsides o por perigeo, órbita desde el
apagado, orientación del plano en el lanzamiento, tiempo y propagación por
Kepler, estado en una anomalía, hipérbolas y tiempo hiperbólico, nodos de
intersección y perturbaciones de primer orden (NUEVO).

Modelo: dos cuerpos salvo en las perturbaciones, que son tasas seculares
medias de primer orden (J2 y aproximación lunisolar de Wertz). Cada
resultado lleva comprobaciones por segundo camino (``checks``) y
``verified``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.trig import decimal_acosh, decimal_asin, decimal_sinh
from academic_core.domain.circuits.orbital.kepler import (
    eccentric_from_mean_rad,
    eccentric_from_true_rad,
    mean_from_eccentric_rad,
    true_from_eccentric_rad,
)
from academic_core.domain.circuits.orbital.transfers import acos, compare, compare_abs

ORBIT_STATE_VERSION = "ae-orbit-state/1"

_ANG_TOL = Decimal("1E-24")


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _km(m: Decimal | None) -> Decimal | None:
    return None if m is None else make_context().divide(m, Decimal(1000))


def _clip1(x: Decimal) -> Decimal:
    return min(Decimal(1), max(Decimal(-1), x))


def _two_pi() -> Decimal:
    return make_context().multiply(Decimal(2), decimal_pi())


# -- elipse -------------------------------------------------------------------------

@dataclass(frozen=True)
class Ellipse:
    """Órbita elíptica por sus ápsides (radios desde el centro del cuerpo)."""

    rp_m: Decimal
    ra_m: Decimal
    a_m: Decimal
    e: Decimal
    mu_m3_s2: Decimal | None
    vp_m_s: Decimal | None
    va_m_s: Decimal | None
    period_s: Decimal | None
    body_radius_m: Decimal | None
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "órbita elíptica (0 <= e < 1)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def rp_km(self) -> Decimal:
        return _km(self.rp_m)

    @property
    def ra_km(self) -> Decimal:
        return _km(self.ra_m)

    @property
    def perigee_altitude_km(self) -> Decimal:
        if self.body_radius_m is None:
            raise ControlError(ControlStatus.INVALID, "altitud: falta el radio del cuerpo")
        return _km(make_context().subtract(self.rp_m, self.body_radius_m))

    @property
    def apogee_altitude_km(self) -> Decimal:
        if self.body_radius_m is None:
            raise ControlError(ControlStatus.INVALID, "altitud: falta el radio del cuerpo")
        return _km(make_context().subtract(self.ra_m, self.body_radius_m))


def _ellipse(rp: Decimal, ra: Decimal, mu: Decimal | None, body_radius: Decimal | None,
             extra: tuple = ()) -> Ellipse:
    ctx = make_context()
    if ra < rp:
        raise ControlError(ControlStatus.INVALID, "el apogeo no puede ser menor que el perigeo")
    a = ctx.divide(ctx.add(rp, ra), Decimal(2))
    e = ctx.divide(ctx.subtract(ra, rp), ctx.add(ra, rp))
    checks = [compare("rp = a(1 - e)", rp, ctx.multiply(a, ctx.subtract(Decimal(1), e))),
              compare("ra = a(1 + e)", ra, ctx.multiply(a, ctx.add(Decimal(1), e)))]
    vp = va = period = None
    if mu is not None:
        s = ctx.add(ra, rp)
        vp = decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), mu), ra),
                                     ctx.multiply(rp, s)))
        va = decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), mu), rp),
                                     ctx.multiply(ra, s)))
        period = ctx.multiply(_two_pi(), decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))
        eps = ctx.divide(ctx.minus(mu), ctx.multiply(Decimal(2), a))
        checks += [
            compare("momento angular rp·vp = ra·va", ctx.multiply(rp, vp), ctx.multiply(ra, va)),
            compare("energía en el perigeo = -mu/(2a)",
                    ctx.subtract(ctx.divide(ctx.multiply(vp, vp), Decimal(2)), ctx.divide(mu, rp)),
                    eps),
        ]
    return Ellipse(rp, ra, a, e, mu, vp, va, period, body_radius, tuple(checks) + extra)


def ellipse_from_apsides(rp_m: Decimal, ra_m: Decimal, mu_m3_s2: Decimal | None = None,
                         body_radius_m: Decimal | None = None) -> Ellipse:
    """Elipse por radios de perigeo y apogeo; velocidades en los ápsides si se da mu."""
    rp = _pos(rp_m, "rp")
    ra = _pos(ra_m, "ra")
    mu = None if mu_m3_s2 is None else _pos(mu_m3_s2, "mu")
    rb = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    return _ellipse(rp, ra, mu, rb)


def ellipse_from_perigee(rp_m: Decimal, vp_m_s: Decimal, mu_m3_s2: Decimal,
                         body_radius_m: Decimal | None = None) -> Ellipse:
    """Elipse por radio y velocidad en el perigeo."""
    rp = _pos(rp_m, "rp")
    vp = _pos(vp_m_s, "vp")
    mu = _pos(mu_m3_s2, "mu")
    rb = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    ctx = make_context()
    k = ctx.divide(ctx.multiply(Decimal(2), mu), ctx.multiply(rp, ctx.multiply(vp, vp)))
    if k <= 1:
        raise ControlError(ControlStatus.INVALID,
                           "la velocidad alcanza o supera la de escape: no es una elipse")
    if k > 2:
        raise ControlError(ControlStatus.INVALID,
                           "la velocidad es menor que la circular: el punto no es el perigeo")
    ra = ctx.divide(rp, ctx.subtract(k, Decimal(1)))
    e_alt = ctx.subtract(ctx.divide(ctx.multiply(rp, ctx.multiply(vp, vp)), mu), Decimal(1))
    res = _ellipse(rp, ra, mu, rb)
    extra = (compare_abs("e = rp·vp²/mu - 1", res.e, e_alt, Decimal("1E-30")),
             compare("vp recalculada", res.vp_m_s, vp))
    return Ellipse(*[getattr(res, f) for f in ("rp_m", "ra_m", "a_m", "e", "mu_m3_s2", "vp_m_s",
                                               "va_m_s", "period_s", "body_radius_m")],
                   res.checks + extra)


def ellipse_from_elements(a_m: Decimal, e: Decimal, mu_m3_s2: Decimal | None = None,
                          body_radius_m: Decimal | None = None) -> Ellipse:
    """Elipse por semieje mayor y excentricidad."""
    a = _pos(a_m, "a")
    ecc = _dec(e, "e")
    if ecc < 0 or ecc >= 1:
        raise ControlError(ControlStatus.INVALID, "la excentricidad debe cumplir 0 <= e < 1")
    ctx = make_context()
    rp = ctx.multiply(a, ctx.subtract(Decimal(1), ecc))
    ra = ctx.multiply(a, ctx.add(Decimal(1), ecc))
    mu = None if mu_m3_s2 is None else _pos(mu_m3_s2, "mu")
    rb = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    return _ellipse(rp, ra, mu, rb)


# -- órbita desde el apagado ------------------------------------------------------------

@dataclass(frozen=True)
class BurnoutOrbit:
    r_m: Decimal
    v_m_s: Decimal
    zenith_rad: Decimal
    c: Decimal
    rp_over_r: Decimal
    ra_over_r: Decimal
    ellipse: Ellipse
    true_anomaly_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "ángulo cenital medido desde la vertical local")

    @property
    def verified(self) -> bool:
        return self.ellipse.verified and _verified(self.checks)

    @property
    def true_anomaly_deg(self) -> Decimal:
        return _deg(self.true_anomaly_rad)


def burnout_orbit(r_m: Decimal, v_m_s: Decimal, zenith_rad: Decimal, mu_m3_s2: Decimal,
                  body_radius_m: Decimal | None = None) -> BurnoutOrbit:
    """Órbita resultante del apagado a radio r con velocidad v y ángulo cenital γ."""
    r = _pos(r_m, "r")
    v = _pos(v_m_s, "v")
    g = _dec(zenith_rad, "ángulo cenital")
    mu = _pos(mu_m3_s2, "mu")
    pi = decimal_pi()
    if g <= 0 or g >= pi:
        raise ControlError(ControlStatus.INVALID, "el ángulo cenital debe estar en (0°, 180°)")
    ctx = make_context()
    c = ctx.divide(ctx.multiply(Decimal(2), mu), ctx.multiply(r, ctx.multiply(v, v)))
    if c <= 1:
        raise ControlError(ControlStatus.INVALID, "v alcanza la de escape: no es una elipse")
    sg = decimal_sin(g)
    cg = decimal_cos(g)
    # Camino principal: momento angular y energía.
    h = ctx.multiply(ctx.multiply(r, v), sg)
    eps = ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))
    e = decimal_sqrt(ctx.add(Decimal(1), ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), eps),
                                                                  ctx.multiply(h, h)),
                                                     ctx.multiply(mu, mu))))
    if e <= Decimal("1E-30"):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "órbita circular: el perigeo y la anomalía verdadera no están definidos "
                           "(usa la órbita circular)")
    p = ctx.divide(ctx.multiply(h, h), mu)
    rp = ctx.divide(p, ctx.add(Decimal(1), e))
    ra = ctx.divide(p, ctx.subtract(Decimal(1), e))
    k = ctx.divide(ctx.multiply(r, ctx.multiply(v, v)), mu)
    nu = decimal_atan2(ctx.multiply(ctx.multiply(k, sg), cg),
                       ctx.subtract(ctx.multiply(k, ctx.multiply(sg, sg)), Decimal(1)))
    if nu < 0:
        nu = ctx.add(nu, _two_pi())
    rb = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    ell = _ellipse(rp, ra, mu, rb)
    # Segundo camino: raíces de la ecuación (4.26) de Braeunig y elementos por fórmulas cerradas.
    one_c = ctx.subtract(Decimal(1), c)
    disc = ctx.add(ctx.multiply(c, c), ctx.multiply(ctx.multiply(Decimal(4), one_c),
                                                    ctx.multiply(sg, sg)))
    sq = decimal_sqrt(disc)
    den = ctx.multiply(Decimal(2), one_c)
    q1 = ctx.divide(ctx.add(ctx.minus(c), sq), den)
    q2 = ctx.divide(ctx.subtract(ctx.minus(c), sq), den)
    lo, hi = min(q1, q2), max(q1, q2)
    e_alt = decimal_sqrt(ctx.add(ctx.multiply(ctx.multiply(ctx.subtract(k, Decimal(1)),
                                                          ctx.subtract(k, Decimal(1))),
                                             ctx.multiply(sg, sg)),
                                ctx.multiply(cg, cg)))
    nu_alt = acos(_clip1(ctx.divide(ctx.subtract(ctx.divide(p, r), Decimal(1)), e)))
    if cg < 0:
        nu_alt = ctx.subtract(_two_pi(), nu_alt)
    checks = (
        compare("rp/r por la ecuación cuadrática (Braeunig 4.26)", ctx.divide(rp, r), lo),
        compare("ra/r por la ecuación cuadrática (Braeunig 4.26)", ctx.divide(ra, r), hi),
        compare_abs("e por la fórmula cerrada (Braeunig 4.27)", e, e_alt, Decimal("1E-30")),
        compare_abs("ν por la ecuación de la órbita", nu, nu_alt, Decimal("1E-20")),
    )
    return BurnoutOrbit(r, v, g, c, lo, hi, ell, nu, checks)


# -- orientación del plano en el lanzamiento ------------------------------------------

def julian_date(year: int, month: int, day: int, hour: int = 0, minute: int = 0,
                second: Decimal = Decimal(0)) -> Decimal:
    """Fecha juliana (calendario gregoriano, UT) por el algoritmo de Meeus (cap. 7)."""
    for v, label in ((year, "año"), (month, "mes"), (day, "día"), (hour, "hora"),
                     (minute, "minuto")):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ControlError(ControlStatus.INVALID, f"{label} debe ser entero")
    if not 1 <= month <= 12 or not 1 <= day <= 31 or not 0 <= hour < 24 or not 0 <= minute < 60:
        raise ControlError(ControlStatus.INVALID, "fecha u hora fuera de rango")
    if year < 1583:
        raise ControlError(ControlStatus.UNSUPPORTED, "solo calendario gregoriano (año >= 1583)")
    ctx = make_context()
    y, m = (year - 1, month + 12) if month <= 2 else (year, month)
    a = y // 100
    b = 2 - a + a // 4
    frac = ctx.divide(ctx.add(ctx.add(Decimal(hour * 3600 + minute * 60), _dec(second, "segundo")),
                              Decimal(0)), Decimal(86400))
    jd0 = Decimal(int(Decimal("365.25") * (y + 4716)) + int(Decimal("30.6001") * (m + 1))
                  + day + b) - Decimal("1524.5")
    return ctx.add(jd0, frac)


def gmst_deg(jd_ut: Decimal) -> Decimal:
    """Tiempo sidéreo medio de Greenwich (grados, [0, 360)), fórmula IAU 1982 en la forma de Meeus (12.4)."""
    ctx = make_context()
    d = ctx.subtract(_dec(jd_ut, "fecha juliana"), Decimal("2451545.0"))
    t = ctx.divide(d, Decimal(36525))
    th = ctx.add(ctx.add(Decimal("280.46061837"), ctx.multiply(Decimal("360.98564736629"), d)),
                 ctx.subtract(ctx.multiply(Decimal("0.000387933"), ctx.multiply(t, t)),
                              ctx.divide(ctx.power(t, 3), Decimal(38710000))))
    th = ctx.remainder(th, Decimal(360))
    return ctx.add(th, Decimal(360)) if th < 0 else th


@dataclass(frozen=True)
class LaunchOrientation:
    inclination_rad: Decimal
    arg_latitude_rad: Decimal
    arg_perigee_rad: Decimal
    delta_longitude_rad: Decimal
    node_longitude_rad: Decimal
    sidereal_time_deg: Decimal | None
    raan_deg: Decimal | None
    checks: tuple
    hypotheses: tuple = ("Tierra esférica", "acimut desde el norte hacia el este",
                         "nodo ascendente al oeste del sitio (paso ascendente)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)

    @property
    def arg_latitude_deg(self) -> Decimal:
        return _deg(self.arg_latitude_rad)

    @property
    def arg_perigee_deg(self) -> Decimal:
        return _deg(self.arg_perigee_rad)

    @property
    def delta_longitude_deg(self) -> Decimal:
        return _deg(self.delta_longitude_rad)

    @property
    def node_longitude_deg(self) -> Decimal:
        return _deg(self.node_longitude_rad)


def launch_orientation(latitude_rad: Decimal, longitude_rad: Decimal, azimuth_rad: Decimal,
                       true_anomaly_rad: Decimal, jd_ut: Decimal | None = None) -> LaunchOrientation:
    """Inclinación, argumento del perigeo y nodo ascendente desde el punto de apagado.

    ``cos i = cos δ·sin β``, ``tan u = tan δ/cos β``, ``ω = u - ν``,
    ``tan Δλ = sin δ·tan β``, ``λ_nodo = λ - Δλ`` y, si se da la fecha,
    ``Ω = TSMG + λ_nodo``.
    """
    lat = _dec(latitude_rad, "latitud")
    lon = _dec(longitude_rad, "longitud")
    az = _dec(azimuth_rad, "acimut")
    nu = _dec(true_anomaly_rad, "anomalía verdadera")
    ctx = make_context()
    pi = decimal_pi()
    half_pi = ctx.divide(pi, Decimal(2))
    if lat <= ctx.minus(half_pi) or lat >= half_pi:
        raise ControlError(ControlStatus.INVALID, "la latitud debe estar en (-90°, 90°)")
    if az <= 0 or az >= pi:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "solo lanzamientos con componente hacia el este (0° < acimut < 180°)")
    sd, cd = decimal_sin(lat), decimal_cos(lat)
    sb, cb = decimal_sin(az), decimal_cos(az)
    inc = acos(_clip1(ctx.multiply(cd, sb)))
    u = decimal_atan2(sd, ctx.multiply(cd, cb))
    omega = ctx.subtract(u, nu)
    dlon = decimal_atan2(ctx.multiply(sd, sb), cb)
    node = ctx.subtract(lon, dlon)
    gst = raan = None
    if jd_ut is not None:
        gst = gmst_deg(jd_ut)
        raan = ctx.remainder(ctx.add(gst, _deg(node)), Decimal(360))
        if raan < 0:
            raan = ctx.add(raan, Decimal(360))
    # Segundo camino: trigonometría esférica del triángulo nodo-sitio-polo.
    si = decimal_sin(inc)
    checks = (
        compare_abs("sin δ = sin i·sin u", sd, ctx.multiply(si, decimal_sin(u)), Decimal("1E-30")),
        compare_abs("cos u = cos δ·cos Δλ", decimal_cos(u), ctx.multiply(cd, decimal_cos(dlon)),
                    Decimal("1E-30")),
    )
    return LaunchOrientation(inc, u, omega, dlon, node, gst, raan, checks)


# -- Kepler: tiempo y propagación -------------------------------------------------------

@dataclass(frozen=True)
class KeplerTime:
    a_m: Decimal
    e: Decimal
    mean_motion_rad_s: Decimal
    eccentric_0_rad: Decimal
    eccentric_rad: Decimal
    mean_0_rad: Decimal
    mean_rad: Decimal
    true_0_rad: Decimal
    true_rad: Decimal
    dt_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "órbita elíptica")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def true_deg(self) -> Decimal:
        return _deg(self.true_rad)

    @property
    def true_series_rad(self) -> Decimal:
        """ν por la serie de baja precisión desde la M final (comparación didáctica)."""
        return true_anomaly_series(self.mean_rad, self.e)

    @property
    def true_series_deg(self) -> Decimal:
        return _deg(self.true_series_rad)


def _ecc_check(e: Decimal) -> Decimal:
    if e < 0 or e >= 1:
        raise ControlError(ControlStatus.INVALID, "la excentricidad debe cumplir 0 <= e < 1")
    return e


def time_between_true_anomalies(a_m: Decimal, e: Decimal, nu0_rad: Decimal, nu_rad: Decimal,
                                mu_m3_s2: Decimal) -> KeplerTime:
    """Tiempo de vuelo de ν0 a ν (sentido del movimiento, menos de una vuelta)."""
    a = _pos(a_m, "a")
    ecc = _ecc_check(_dec(e, "e"))
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    two_pi = _two_pi()
    nu0 = ctx.remainder(_dec(nu0_rad, "ν0"), two_pi)
    nu = ctx.remainder(_dec(nu_rad, "ν"), two_pi)
    nu0 = ctx.add(nu0, two_pi) if nu0 < 0 else nu0
    nu = ctx.add(nu, two_pi) if nu < 0 else nu
    e0 = eccentric_from_true_rad(nu0, ecc)
    e1 = eccentric_from_true_rad(nu, ecc)
    m0 = mean_from_eccentric_rad(e0, ecc)
    m1 = mean_from_eccentric_rad(e1, ecc)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    dm = ctx.subtract(m1, m0)
    if dm < 0:
        dm = ctx.add(dm, two_pi)
    dt = ctx.divide(dm, n)
    # Segundo camino: E por acos((e + cos ν)/(1 + e cos ν)) en la mitad correspondiente.

    def e_by_acos(v: Decimal) -> Decimal:
        x = acos(_clip1(ctx.divide(ctx.add(ecc, decimal_cos(v)),
                                   ctx.add(Decimal(1), ctx.multiply(ecc, decimal_cos(v))))))
        return x if v <= decimal_pi() else ctx.subtract(two_pi, x)

    checks = (compare_abs("E0 por acos", e0, e_by_acos(nu0), _ANG_TOL),
              compare_abs("E por acos", e1, e_by_acos(nu), _ANG_TOL))
    return KeplerTime(a, ecc, n, e0, e1, m0, m1, nu0, nu, dt, checks)


def propagate_true_anomaly(a_m: Decimal, e: Decimal, nu0_rad: Decimal, dt_s: Decimal,
                           mu_m3_s2: Decimal) -> KeplerTime:
    """Anomalía verdadera tras Δt (Kepler por Newton, :mod:`.kepler`)."""
    a = _pos(a_m, "a")
    ecc = _ecc_check(_dec(e, "e"))
    mu = _pos(mu_m3_s2, "mu")
    dt = _dec(dt_s, "Δt")
    ctx = make_context()
    two_pi = _two_pi()
    nu0 = ctx.remainder(_dec(nu0_rad, "ν0"), two_pi)
    nu0 = ctx.add(nu0, two_pi) if nu0 < 0 else nu0
    e0 = eccentric_from_true_rad(nu0, ecc)
    m0 = mean_from_eccentric_rad(e0, ecc)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    m1 = ctx.add(m0, ctx.multiply(n, dt))
    e1 = eccentric_from_mean_rad(m1, ecc)
    nu = true_from_eccentric_rad(e1, ecc)
    m1r = ctx.remainder(m1, two_pi)
    m1r = ctx.add(m1r, two_pi) if m1r < 0 else m1r
    checks = (compare_abs("Kepler: E - e sin E = M", mean_from_eccentric_rad(e1, ecc), m1r,
                          Decimal("1E-35")),
              compare_abs("ν → E de vuelta", eccentric_from_true_rad(nu, ecc), e1, _ANG_TOL))
    return KeplerTime(a, ecc, n, e0, e1, m0, m1, nu0, nu, dt, checks)


def true_anomaly_series(mean_rad: Decimal, e: Decimal) -> Decimal:
    """Aproximación de baja precisión ν ≈ M + 2e sin M + 1,25 e² sin 2M (error O(e³))."""
    m = _dec(mean_rad, "M")
    ecc = _ecc_check(_dec(e, "e"))
    ctx = make_context()
    return ctx.add(ctx.add(m, ctx.multiply(ctx.multiply(Decimal(2), ecc), decimal_sin(m))),
                   ctx.multiply(ctx.multiply(Decimal("1.25"), ctx.multiply(ecc, ecc)),
                                decimal_sin(ctx.multiply(Decimal(2), m))))


# -- estado en una anomalía (elipse o hipérbola) ---------------------------------------

@dataclass(frozen=True)
class ConicState:
    a_m: Decimal
    e: Decimal
    true_anomaly_rad: Decimal
    r_m: Decimal
    flight_path_angle_rad: Decimal
    v_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def flight_path_angle_deg(self) -> Decimal:
        return _deg(self.flight_path_angle_rad)


def state_at_true_anomaly(a_m: Decimal, e: Decimal, nu_rad: Decimal,
                          mu_m3_s2: Decimal) -> ConicState:
    """r, ángulo de trayectoria (desde la horizontal) y v en la anomalía ν.

    Elipse: a > 0, 0 <= e < 1. Hipérbola: a < 0, e > 1 y ν dentro de las
    asíntotas.
    """
    a = _dec(a_m, "a")
    ecc = _dec(e, "e")
    nu = _dec(nu_rad, "ν")
    mu = _pos(mu_m3_s2, "mu")
    if a == 0 or ecc < 0 or ecc == 1 or (a > 0) != (ecc < 1):
        raise ControlError(ControlStatus.INVALID,
                           "cónica no válida: elipse (a > 0, e < 1) o hipérbola (a < 0, e > 1)")
    ctx = make_context()
    one_e_cos = ctx.add(Decimal(1), ctx.multiply(ecc, decimal_cos(nu)))
    if one_e_cos <= 0:
        raise ControlError(ControlStatus.INVALID, "ν fuera de las asíntotas de la hipérbola")
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    r = ctx.divide(p, one_e_cos)
    phi = decimal_atan2(ctx.multiply(ecc, decimal_sin(nu)), one_e_cos)
    v = decimal_sqrt(ctx.multiply(mu, ctx.subtract(ctx.divide(Decimal(2), r), ctx.divide(Decimal(1), a))))
    checks = (compare("h = r·v·cos φ = sqrt(mu·p)", ctx.multiply(ctx.multiply(r, v), decimal_cos(phi)),
                      decimal_sqrt(ctx.multiply(mu, p))),)
    return ConicState(a, ecc, nu, r, phi, v, checks)


# -- hipérbola de sobrevuelo --------------------------------------------------------------

@dataclass(frozen=True)
class Hyperbola:
    mu_m3_s2: Decimal
    r_m: Decimal
    v_m_s: Decimal
    flight_path_angle_rad: Decimal
    e: Decimal
    a_m: Decimal
    turning_angle_rad: Decimal
    asymptote_angle_rad: Decimal
    true_anomaly_rad: Decimal
    impact_parameter_m: Decimal
    periapsis_m: Decimal
    p_m: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "trayectoria hiperbólica (energía > 0)",
                         "ángulo de trayectoria desde la horizontal local; negativo al acercarse")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def turning_angle_deg(self) -> Decimal:
        return _deg(self.turning_angle_rad)

    @property
    def asymptote_angle_deg(self) -> Decimal:
        return _deg(self.asymptote_angle_rad)

    @property
    def true_anomaly_deg(self) -> Decimal:
        return _deg(self.true_anomaly_rad)

    @property
    def impact_parameter_km(self) -> Decimal:
        return _km(self.impact_parameter_m)

    @property
    def periapsis_km(self) -> Decimal:
        return _km(self.periapsis_m)

    @property
    def p_km(self) -> Decimal:
        return _km(self.p_m)


def hyperbola_from_state(r_m: Decimal, v_m_s: Decimal, flight_path_angle_rad: Decimal,
                         mu_m3_s2: Decimal) -> Hyperbola:
    """Elementos de una hipérbola desde r, v y ángulo de trayectoria."""
    r = _pos(r_m, "r")
    v = _pos(v_m_s, "v")
    phi = _dec(flight_path_angle_rad, "ángulo de trayectoria")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    if ctx.abs(phi) >= half_pi:
        raise ControlError(ControlStatus.INVALID, "|ángulo de trayectoria| debe ser < 90°")
    k = ctx.divide(ctx.multiply(r, ctx.multiply(v, v)), mu)
    if k <= 2:
        raise ControlError(ControlStatus.INVALID, "energía <= 0: no es una hipérbola")
    cp, sp = decimal_cos(phi), decimal_sin(phi)
    km1 = ctx.subtract(k, Decimal(1))
    e = decimal_sqrt(ctx.add(ctx.multiply(ctx.multiply(km1, km1), ctx.multiply(cp, cp)),
                             ctx.multiply(sp, sp)))
    a = ctx.divide(Decimal(1), ctx.subtract(ctx.divide(Decimal(2), r), ctx.divide(ctx.multiply(v, v), mu)))
    turning = ctx.multiply(Decimal(2), decimal_asin(ctx.divide(Decimal(1), e)))
    eta = acos(ctx.divide(Decimal(-1), e))
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e)))
    nu = acos(_clip1(ctx.divide(ctx.subtract(p, r), ctx.multiply(e, r))))
    if phi < 0:
        nu = ctx.minus(nu)
    b = ctx.divide(ctx.minus(a), decimal_sin(ctx.divide(turning, Decimal(2))))
    b = ctx.multiply(b, decimal_cos(ctx.divide(turning, Decimal(2))))
    rp = ctx.multiply(a, ctx.subtract(Decimal(1), e))
    # Segundo camino: momento angular y V∞.
    h = ctx.multiply(ctx.multiply(r, v), cp)
    v_inf = decimal_sqrt(ctx.divide(ctx.minus(mu), a))
    eps = ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))
    checks = (
        compare("p = h²/mu", p, ctx.divide(ctx.multiply(h, h), mu)),
        compare("e² = 1 + 2εh²/mu²", ctx.multiply(e, e),
                ctx.add(Decimal(1), ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), eps),
                                                            ctx.multiply(h, h)),
                                               ctx.multiply(mu, mu)))),
        compare("b = h/V∞", b, ctx.divide(h, v_inf)),
        compare("r(ν) por la ecuación de la órbita",
                ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(nu)))), r),
    )
    return Hyperbola(mu, r, v, phi, e, a, turning, eta, nu, b, rp, p, checks)


@dataclass(frozen=True)
class HyperbolicTime:
    a_m: Decimal
    e: Decimal
    f0: Decimal
    f1: Decimal
    dt_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "trayectoria hiperbólica")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def dt_h(self) -> Decimal:
        return make_context().divide(self.dt_s, Decimal(3600))


def _hyperbolic_anomaly(nu: Decimal, e: Decimal) -> Decimal:
    ctx = make_context()
    c = decimal_cos(nu)
    x = ctx.divide(ctx.add(e, c), ctx.add(Decimal(1), ctx.multiply(e, c)))
    f = decimal_acosh(x)
    return ctx.minus(f) if decimal_sin(nu) < 0 else f


def hyperbolic_time(a_m: Decimal, e: Decimal, nu0_rad: Decimal, nu_rad: Decimal,
                    mu_m3_s2: Decimal) -> HyperbolicTime:
    """Tiempo de vuelo en una hipérbola entre dos anomalías verdaderas."""
    a = _dec(a_m, "a")
    ecc = _dec(e, "e")
    mu = _pos(mu_m3_s2, "mu")
    if a >= 0 or ecc <= 1:
        raise ControlError(ControlStatus.INVALID, "hipérbola: a < 0 y e > 1")
    ctx = make_context()
    lim = acos(ctx.divide(Decimal(-1), ecc))
    nus = []
    for v, label in ((nu0_rad, "ν0"), (nu_rad, "ν")):
        v = _dec(v, label)
        if ctx.abs(v) >= lim:
            raise ControlError(ControlStatus.INVALID, f"{label} fuera de las asíntotas")
        nus.append(v)
    f0 = _hyperbolic_anomaly(nus[0], ecc)
    f1 = _hyperbolic_anomaly(nus[1], ecc)

    def mh(f: Decimal) -> Decimal:
        return ctx.subtract(ctx.multiply(ecc, decimal_sinh(f)), f)

    scale = decimal_sqrt(ctx.divide(ctx.power(ctx.minus(a), 3), mu))
    dt = ctx.multiply(scale, ctx.subtract(mh(f1), mh(f0)))
    # Segundo camino: F por tanh(F/2) = sqrt((e-1)/(e+1))·tan(ν/2).
    k = decimal_sqrt(ctx.divide(ctx.subtract(ecc, Decimal(1)), ctx.add(ecc, Decimal(1))))

    def f_alt(v: Decimal) -> Decimal:
        t = ctx.multiply(k, ctx.divide(decimal_sin(ctx.divide(v, Decimal(2))),
                                       decimal_cos(ctx.divide(v, Decimal(2)))))
        # F = 2·atanh(t) = ln((1+t)/(1-t))
        return ctx.ln(ctx.divide(ctx.add(Decimal(1), t), ctx.subtract(Decimal(1), t)))

    checks = (compare_abs("F0 por tanh(F/2)", f0, f_alt(nus[0]), Decimal("1E-24")),
              compare_abs("F por tanh(F/2)", f1, f_alt(nus[1]), Decimal("1E-24")))
    return HyperbolicTime(a, ecc, f0, f1, dt, checks)


# -- nodos de intersección entre dos planos -----------------------------------------------

@dataclass(frozen=True)
class IntersectionNodes:
    latitude_1_rad: Decimal
    longitude_1_rad: Decimal
    latitude_2_rad: Decimal
    longitude_2_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("esfera celeste; longitudes medidas como la longitud del nodo ascendente",
                         "nodo 1: el de latitud positiva")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def latitude_1_deg(self) -> Decimal:
        return _deg(self.latitude_1_rad)

    @property
    def longitude_1_deg(self) -> Decimal:
        return _deg(self.longitude_1_rad)

    @property
    def latitude_2_deg(self) -> Decimal:
        return _deg(self.latitude_2_rad)

    @property
    def longitude_2_deg(self) -> Decimal:
        return _deg(self.longitude_2_rad)


def intersection_nodes(i1_rad: Decimal, raan1_rad: Decimal, i2_rad: Decimal,
                       raan2_rad: Decimal) -> IntersectionNodes:
    """Latitud y longitud de los dos puntos en que se cortan dos planos orbitales."""
    ctx = make_context()
    i1, o1 = _dec(i1_rad, "i1"), _dec(raan1_rad, "Ω1")
    i2, o2 = _dec(i2_rad, "i2"), _dec(raan2_rad, "Ω2")

    def normal(i, o):
        si = decimal_sin(i)
        return (ctx.multiply(si, decimal_sin(o)), ctx.minus(ctx.multiply(si, decimal_cos(o))),
                decimal_cos(i))

    a, b = normal(i1, o1), normal(i2, o2)
    c = (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
         ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
         ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))
    norm = decimal_sqrt(ctx.add(ctx.add(ctx.multiply(c[0], c[0]), ctx.multiply(c[1], c[1])),
                                ctx.multiply(c[2], c[2])))
    if norm < Decimal("1E-30"):
        raise ControlError(ControlStatus.INVALID, "los dos planos coinciden: no hay nodos únicos")
    if c[2] < 0:
        c = tuple(ctx.minus(x) for x in c)
    horiz = decimal_sqrt(ctx.add(ctx.multiply(c[0], c[0]), ctx.multiply(c[1], c[1])))
    lat1 = decimal_atan2(c[2], horiz)
    lon1 = decimal_atan2(c[1], c[0])
    two_pi = _two_pi()
    lon1 = ctx.add(lon1, two_pi) if lon1 < 0 else lon1
    lon2 = ctx.remainder(ctx.add(lon1, decimal_pi()), two_pi)
    # Segundo camino: el punto está en los dos planos (n·x = 0).
    cl, sl = decimal_cos(lat1), decimal_sin(lat1)
    x = (ctx.multiply(cl, decimal_cos(lon1)), ctx.multiply(cl, decimal_sin(lon1)), sl)

    def dot(u, w):
        return ctx.add(ctx.add(ctx.multiply(u[0], w[0]), ctx.multiply(u[1], w[1])),
                       ctx.multiply(u[2], w[2]))

    checks = (compare_abs("nodo en el plano 1", dot(a, x), Decimal(0), Decimal("1E-30")),
              compare_abs("nodo en el plano 2", dot(b, x), Decimal(0), Decimal("1E-30")))
    return IntersectionNodes(lat1, lon1, ctx.minus(lat1), lon2, checks)


# -- perturbaciones de primer orden ----------------------------------------------------------

@dataclass(frozen=True)
class SecularRates:
    """Tasas seculares (grados por día) del nodo y del argumento del perigeo."""

    raan_rate_deg_day: Decimal
    perigee_rate_deg_day: Decimal
    checks: tuple
    hypotheses: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def j2_rates(a_m: Decimal, e: Decimal, inclination_rad: Decimal, mu_m3_s2: Decimal,
             body_radius_m: Decimal, j2: Decimal) -> SecularRates:
    """Ω̇ = -3/2·n·J2·(R/p)²·cos i, ω̇ = 3/4·n·J2·(R/p)²·(4 - 5 sin² i), en °/día."""
    a = _pos(a_m, "a")
    ecc = _ecc_check(_dec(e, "e"))
    inc = _dec(inclination_rad, "i")
    mu = _pos(mu_m3_s2, "mu")
    rb = _pos(body_radius_m, "radio del cuerpo")
    j = _pos(j2, "J2")
    ctx = make_context()
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    k = ctx.multiply(ctx.multiply(n, j), ctx.power(ctx.divide(rb, p), 2))
    to_deg_day = ctx.divide(ctx.multiply(Decimal(86400), Decimal(180)), decimal_pi())
    si = decimal_sin(inc)
    raan = ctx.multiply(ctx.multiply(Decimal("-1.5"), ctx.multiply(k, decimal_cos(inc))), to_deg_day)
    argp = ctx.multiply(ctx.multiply(Decimal("0.75"),
                                     ctx.multiply(k, ctx.subtract(Decimal(4), ctx.multiply(
                                         Decimal(5), ctx.multiply(si, si))))), to_deg_day)
    # Segundo camino: relación ω̇/Ω̇ = -(4 - 5 sin² i)/(2 cos i) (si cos i ≠ 0).
    ci = decimal_cos(inc)
    checks = ((compare("ω̇/Ω̇ = -(4 - 5 sin² i)/(2 cos i)", ctx.divide(argp, raan),
                       ctx.divide(ctx.minus(ctx.subtract(Decimal(4), ctx.multiply(Decimal(5),
                                                                                  ctx.multiply(si, si)))),
                                  ctx.multiply(Decimal(2), ci))),)
              if ci != 0 and raan != 0 else
              (compare_abs("Ω̇ = 0 en órbita polar", raan, Decimal(0), Decimal("1E-30")),))
    return SecularRates(raan, argp, checks,
                        ("solo J2, efecto secular medio de primer orden",
                         "elementos medios; sin otros armónicos ni terceros cuerpos"))


@dataclass(frozen=True)
class LunisolarRates:
    n_rev_day: Decimal
    raan_moon_deg_day: Decimal
    raan_sun_deg_day: Decimal
    perigee_moon_deg_day: Decimal
    perigee_sun_deg_day: Decimal
    checks: tuple
    hypotheses: tuple = ("órbita casi circular", "aproximación de Wertz (coeficientes empíricos)",
                         "n en revoluciones por día solar medio (86 400 s)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def lunisolar_rates(inclination_rad: Decimal, period_s: Decimal) -> LunisolarRates:
    """Tasas lunisolares aproximadas (°/día): Ω̇ = -k·cos i/n, ω̇ = k'·(4 - 5 sin² i)/n."""
    inc = _dec(inclination_rad, "i")
    t = _pos(period_s, "periodo")
    ctx = make_context()
    n = ctx.divide(Decimal(86400), t)
    ci = decimal_cos(inc)
    si = decimal_sin(inc)
    g = ctx.subtract(Decimal(4), ctx.multiply(Decimal(5), ctx.multiply(si, si)))
    rm = ctx.divide(ctx.multiply(Decimal("-0.00338"), ci), n)
    rs = ctx.divide(ctx.multiply(Decimal("-0.00154"), ci), n)
    pm = ctx.divide(ctx.multiply(Decimal("0.00169"), g), n)
    ps = ctx.divide(ctx.multiply(Decimal("0.00077"), g), n)
    # Coherencia: Luna/Sol en la misma proporción para Ω̇ y para ω̇ (338/154 frente a 169/77).
    checks = ((compare("ω̇_Luna·n = 0,00169·(4 - 5 sin² i) (coherencia)", ctx.multiply(pm, n),
                       ctx.multiply(Decimal("0.00169"), g)),))
    return LunisolarRates(n, rm, rs, pm, ps, checks)


@dataclass(frozen=True)
class DragDecay:
    v_m_s: Decimal
    da_per_rev_m: Decimal
    dp_per_rev_s: Decimal
    dv_per_rev_m_s: Decimal
    lifetime_rev: Decimal
    checks: tuple
    hypotheses: tuple = ("órbita circular", "densidad y altura de escala dadas (no se modela la atmósfera)",
                         "variación pequeña por vuelta")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def drag_decay(a_m: Decimal, mu_m3_s2: Decimal, area_m2: Decimal, mass_kg: Decimal, cd: Decimal,
               density_kg_m3: Decimal, scale_height_m: Decimal) -> DragDecay:
    """Decaimiento por vuelta de una órbita circular por arrastre y vida estimada L ≈ -H/Δa."""
    a = _pos(a_m, "a")
    mu = _pos(mu_m3_s2, "mu")
    area = _pos(area_m2, "área")
    m = _pos(mass_kg, "masa")
    c = _pos(cd, "C_D")
    rho = _pos(density_kg_m3, "densidad")
    h = _pos(scale_height_m, "altura de escala")
    ctx = make_context()
    pi = decimal_pi()
    v = decimal_sqrt(ctx.divide(mu, a))
    q = ctx.multiply(ctx.multiply(c, area), rho)
    da = ctx.divide(ctx.multiply(ctx.multiply(Decimal(-2), pi), ctx.multiply(q, ctx.multiply(a, a))), m)
    dp = ctx.divide(ctx.multiply(ctx.multiply(Decimal(-6), ctx.multiply(pi, pi)),
                                 ctx.multiply(q, ctx.multiply(a, a))), ctx.multiply(m, v))
    dv = ctx.divide(ctx.multiply(pi, ctx.multiply(q, ctx.multiply(a, v))), m)
    life = ctx.divide(ctx.minus(h), da)
    # Segundo camino: ΔP/P = (3/2)·Δa/a y Δv/v = -(1/2)·Δa/a (Kepler circular).
    period = ctx.multiply(ctx.multiply(Decimal(2), pi), ctx.divide(a, v))
    checks = (compare("ΔP/P = 3/2·Δa/a", ctx.divide(dp, period),
                      ctx.multiply(Decimal("1.5"), ctx.divide(da, a))),
              compare("Δv/v = -1/2·Δa/a", ctx.divide(dv, v),
                      ctx.multiply(Decimal("-0.5"), ctx.divide(da, a))))
    return DragDecay(v, da, dp, dv, life, checks)

