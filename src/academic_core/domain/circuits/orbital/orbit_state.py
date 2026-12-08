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
from academic_core.domain.circuits.math.trig import decimal_acosh, decimal_asin, decimal_cosh, decimal_sinh
from academic_core.domain.circuits.orbital.kepler import (
    eccentric_from_mean_rad,
    eccentric_from_true_rad,
    mean_from_eccentric_rad,
    true_from_eccentric_rad,
)
from academic_core.domain.circuits.orbital.transfers import acos, compare, compare_abs

ORBIT_STATE_VERSION = "ae-orbit-state/4"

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
    def a_km(self) -> Decimal:
        return _km(self.a_m)

    @property
    def period_h(self) -> Decimal:
        if self.period_s is None:
            raise ControlError(ControlStatus.INVALID, "periodo: falta mu")
        return make_context().divide(self.period_s, Decimal(3600))

    @property
    def period_min(self) -> Decimal:
        return make_context().multiply(self.period_h, Decimal(60))

    @property
    def rp_km(self) -> Decimal:
        return _km(self.rp_m)

    @property
    def va_km_s(self) -> Decimal:
        if self.va_m_s is None:
            raise ControlError(ControlStatus.INVALID, "velocidad: falta mu")
        return _km(self.va_m_s)

    @property
    def vp_km_s(self) -> Decimal:
        if self.vp_m_s is None:
            raise ControlError(ControlStatus.INVALID, "velocidad: falta mu")
        return _km(self.vp_m_s)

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
    units: str = "SI"
    du_m: Decimal | None = None

    @property
    def verified(self) -> bool:
        return self.ellipse.verified and _verified(self.checks)

    @property
    def true_anomaly_deg(self) -> Decimal:
        return _deg(self.true_anomaly_rad)

    @property
    def ra_km_from_du(self) -> Decimal:
        """r_max en km desde el resultado canónico y la DU del enunciado."""
        if self.du_m is None:
            raise ControlError(ControlStatus.INVALID, "sin DU fijada por el enunciado")
        return _km(make_context().multiply(self.ellipse.ra_m, self.du_m))

    @property
    def flight_path_deg(self) -> Decimal:
        """φ = 90° − ángulo cenital."""
        return make_context().subtract(Decimal(90), _deg(self.zenith_rad))

    @property
    def energy(self) -> Decimal:
        """En = v²/2 − μ/r (unidades de ``units``: m²/s² en SI, DU²/TU² en canónicas)."""
        ctx = make_context()
        return ctx.subtract(ctx.divide(ctx.multiply(self.v_m_s, self.v_m_s), Decimal(2)),
                            ctx.divide(self.ellipse.mu_m3_s2, self.r_m))

    @property
    def energy_km2_s2(self) -> Decimal:
        if self.units != "SI":
            raise ControlError(ControlStatus.INVALID, "energía en km²/s² solo con datos SI")
        return make_context().divide(self.energy, Decimal(1000000))

    @property
    def h_km2_s(self) -> Decimal:
        if self.units != "SI":
            raise ControlError(ControlStatus.INVALID, "h en km²/s solo con datos SI")
        return make_context().divide(self.h, Decimal(1000000))

    @property
    def h(self) -> Decimal:
        """h = r·v·sen(γ) = r·v·cos(φ)."""
        ctx = make_context()
        return ctx.multiply(ctx.multiply(self.r_m, self.v_m_s), decimal_sin(self.zenith_rad))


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



@dataclass(frozen=True)
class LaunchAzimuth:
    """Acimutes de lanzamiento para una inclinación dada desde una latitud (problema inverso de AS-04).

    Dos soluciones con componente hacia el este: paso ascendente (β₁ = asin(cos i/cos δ), 0 < β₁ ≤ 90°)
    y descendente (β₂ = 180° − β₁). Δλ es el ángulo, medido en el ecuador, del nodo ascendente al sitio;
    con Ω dado, el tiempo sidéreo local del lanzamiento es θ = Ω + Δλ."""

    inclination_rad: Decimal
    latitude_rad: Decimal
    azimuths_rad: tuple
    delta_longitudes_rad: tuple
    raan_deg: Decimal | None
    checks: tuple
    hypotheses: tuple = ("Tierra esférica sin rotación (acimut inercial)", "acimut desde el norte hacia el este",
                         "i ≥ |δ| (si no, la latitud no se alcanza con esa inclinación)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def azimuths_deg(self) -> tuple:
        return tuple(_deg(b) for b in self.azimuths_rad)

    @property
    def delta_longitudes_deg(self) -> tuple:
        return tuple(_deg(x) for x in self.delta_longitudes_rad)

    @property
    def local_sidereal_deg(self) -> tuple | None:
        if self.raan_deg is None:
            return None
        ctx = make_context()
        out = []
        for x in self.delta_longitudes_deg:
            t = ctx.remainder(ctx.add(self.raan_deg, x), Decimal(360))
            out.append(ctx.add(t, Decimal(360)) if t < 0 else t)
        return tuple(out)


def launch_azimuth(inclination_rad: Decimal, latitude_rad: Decimal,
                   raan_deg: Decimal | None = None) -> LaunchAzimuth:
    inc, lat = _dec(inclination_rad, "inclinación"), _dec(latitude_rad, "latitud")
    ctx = make_context()
    pi = decimal_pi()
    half_pi = ctx.divide(pi, Decimal(2))
    if lat <= ctx.minus(half_pi) or lat >= half_pi:
        raise ControlError(ControlStatus.INVALID, "la latitud debe estar en (-90°, 90°)")
    if inc <= 0 or inc >= half_pi:
        raise ControlError(ControlStatus.UNSUPPORTED, "solo órbitas directas no ecuatoriales (0° < i < 90°)")
    ratio = ctx.divide(decimal_cos(inc), decimal_cos(lat))
    if ratio > 1:
        raise ControlError(ControlStatus.INVALID, "i < |latitud|: esa inclinación no pasa por el sitio")
    b1 = decimal_asin(ratio)
    b2 = ctx.subtract(pi, b1)
    sd = decimal_sin(lat)
    dls = tuple(decimal_atan2(ctx.multiply(sd, decimal_sin(b)), decimal_cos(b)) for b in (b1, b2))
    checks = []
    si = decimal_sin(inc)
    for b, dl in zip((b1, b2), dls):
        # Segundo camino: el problema directo (launch_orientation) devuelve la i pedida y el mismo Δλ,
        # y la regla del triángulo rectángulo cos Δλ = cos β / sin i.
        fwd = launch_orientation(lat, Decimal(0), b, Decimal(0))
        checks.append(compare_abs("i directa = i pedida", fwd.inclination_rad, inc, Decimal("1E-30")))
        checks.append(compare_abs("Δλ directa = Δλ", fwd.delta_longitude_rad, dl, Decimal("1E-30")))
        checks.append(compare_abs("cos Δλ = cos β / sin i", decimal_cos(dl), ctx.divide(decimal_cos(b), si),
                                  Decimal("1E-30")))
    return LaunchAzimuth(inc, lat, (b1, b2), dls, raan_deg, tuple(checks))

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
    def r_m(self) -> Decimal:
        """Radio en ν: a(1 − e cos E)."""
        ctx = make_context()
        return ctx.multiply(self.a_m, ctx.subtract(Decimal(1), ctx.multiply(self.e, decimal_cos(self.eccentric_rad))))

    @property
    def v_m_s(self) -> Decimal:
        """Velocidad en ν por vis-viva, con μ = n²a³."""
        ctx = make_context()
        mu = ctx.multiply(ctx.multiply(self.mean_motion_rad_s, self.mean_motion_rad_s), ctx.power(self.a_m, 3))
        return decimal_sqrt(ctx.multiply(mu, ctx.subtract(ctx.divide(Decimal(2), self.r_m),
                                                          ctx.divide(Decimal(1), self.a_m))))

    @property
    def r_km(self) -> Decimal:
        return make_context().divide(self.r_m, Decimal(1000))

    @property
    def v_km_s(self) -> Decimal:
        return make_context().divide(self.v_m_s, Decimal(1000))

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def true_deg(self) -> Decimal:
        return _deg(self.true_rad)

    @property
    def dt_h(self) -> Decimal:
        return make_context().divide(self.dt_s, Decimal(3600))

    @property
    def period_h(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.divide(_two_pi(), self.mean_motion_rad_s), Decimal(3600))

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
    mu_m3_s2: Decimal | None = None

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def dt_h(self) -> Decimal:
        return make_context().divide(self.dt_s, Decimal(3600))

    @property
    def mean_0_rad(self) -> Decimal:
        """Anomalía media hiperbólica en ν0: e·sinh F0 − F0."""
        return _hyperbolic_mean(self.e, self.f0)

    @property
    def mean_rad(self) -> Decimal:
        """Anomalía media hiperbólica en ν: e·sinh F − F."""
        return _hyperbolic_mean(self.e, self.f1)

    @property
    def mean_motion_rad_s(self) -> Decimal:
        if self.mu_m3_s2 is None:
            raise ControlError(ControlStatus.INVALID, "movimiento medio: falta mu")
        return _hyperbolic_mean_motion(self.a_m, self.mu_m3_s2)


def _hyperbolic_mean(e: Decimal, f: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.subtract(ctx.multiply(e, decimal_sinh(f)), f)


def _hyperbolic_mean_motion(a_m: Decimal, mu: Decimal) -> Decimal:
    ctx = make_context()
    return decimal_sqrt(ctx.divide(mu, ctx.power(ctx.minus(a_m), 3)))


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
    return HyperbolicTime(a, ecc, f0, f1, dt, checks, mu_m3_s2=mu)


# -- propagación de la anomalía en una hipérbola --------------------------------------------

@dataclass(frozen=True)
class HyperbolicPropagation:
    mu_m3_s2: Decimal
    a_m: Decimal
    e: Decimal
    true_0_rad: Decimal
    f0: Decimal
    f1: Decimal
    true_rad: Decimal
    dt_s: Decimal
    r_m: Decimal
    v_m_s: Decimal
    iterations: int
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "trayectoria hiperbólica (a < 0, e > 1)",
                         "Newton en F: |ΔF| <= 1E-40·max(1, |F|), como mucho 200 iteraciones")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def true_deg(self) -> Decimal:
        return _deg(self.true_rad)

    @property
    def r_km(self) -> Decimal:
        return _km(self.r_m)

    @property
    def v_km_s(self) -> Decimal:
        return make_context().divide(self.v_m_s, Decimal(1000))

    @property
    def dt_h(self) -> Decimal:
        return make_context().divide(self.dt_s, Decimal(3600))

    @property
    def mean_motion_rad_s(self) -> Decimal:
        return _hyperbolic_mean_motion(self.a_m, self.mu_m3_s2)

    @property
    def mean_rad(self) -> Decimal:
        """Anomalía media hiperbólica en el punto final: e·sinh F − F."""
        return _hyperbolic_mean(self.e, self.f1)


def _solve_hyperbolic_kepler(mh: Decimal, ecc: Decimal, max_iter: int = 200) -> tuple:
    """e sinh F − F = Mh por Newton (arranque F = asinh(Mh/e))."""
    ctx = make_context()
    x = ctx.divide(mh, ecc)
    f = ctx.ln(ctx.add(x, decimal_sqrt(ctx.add(ctx.multiply(x, x), Decimal(1)))))
    for it in range(1, max_iter + 1):
        g = ctx.subtract(ctx.subtract(ctx.multiply(ecc, decimal_sinh(f)), f), mh)
        dg = ctx.subtract(ctx.multiply(ecc, decimal_cosh(f)), Decimal(1))
        step = ctx.divide(g, dg)
        f = ctx.subtract(f, step)
        if step.copy_abs() <= Decimal("1E-40") * max(Decimal(1), f.copy_abs()):
            return f, it
    raise ControlError(ControlStatus.INCONSISTENT, "Kepler hiperbólico: Newton no converge")


def _true_from_hyperbolic(f: Decimal, ecc: Decimal) -> Decimal:
    ctx = make_context()
    k = decimal_sqrt(ctx.divide(ctx.add(ecc, Decimal(1)), ctx.subtract(ecc, Decimal(1))))
    half = ctx.divide(f, Decimal(2))
    th = ctx.divide(decimal_sinh(half), decimal_cosh(half))
    return ctx.multiply(Decimal(2), decimal_atan2(ctx.multiply(k, th), Decimal(1)))


def propagate_hyperbolic_anomaly(a_m: Decimal, e: Decimal, nu0_rad: Decimal, dt_s: Decimal,
                                 mu_m3_s2: Decimal) -> HyperbolicPropagation:
    """Anomalía verdadera tras Δt en una hipérbola (Kepler hiperbólico por Newton), y r, v allí."""
    a = _dec(a_m, "a")
    ecc = _dec(e, "e")
    mu = _pos(mu_m3_s2, "mu")
    dt = _dec(dt_s, "Δt")
    if a >= 0 or ecc <= 1:
        raise ControlError(ControlStatus.INVALID, "hipérbola: a < 0 y e > 1")
    ctx = make_context()
    lim = acos(ctx.divide(Decimal(-1), ecc))
    nu0 = _dec(nu0_rad, "ν0")
    if ctx.abs(nu0) >= lim:
        raise ControlError(ControlStatus.INVALID, "ν0 fuera de las asíntotas")
    f0 = _hyperbolic_anomaly(nu0, ecc)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(ctx.minus(a), 3)))
    mh = ctx.add(ctx.subtract(ctx.multiply(ecc, decimal_sinh(f0)), f0), ctx.multiply(n, dt))
    f1, it = _solve_hyperbolic_kepler(mh, ecc)
    nu = _true_from_hyperbolic(f1, ecc)
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    r = ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(ecc, decimal_cos(nu))))
    v = decimal_sqrt(ctx.multiply(mu, ctx.subtract(ctx.divide(Decimal(2), r), ctx.divide(Decimal(1), a))))
    # Segundos caminos: r = a(1 − e cosh F) y el tiempo de vuelo de vuelta por hyperbolic_time.
    back = hyperbolic_time(a, ecc, nu0, nu, mu)
    checks = (
        compare_abs("Kepler hiperbólico: e sinh F − F = Mh",
                    ctx.subtract(ctx.multiply(ecc, decimal_sinh(f1)), f1), mh, Decimal("1E-35")),
        compare("r = a(1 − e cosh F)", r, ctx.multiply(a, ctx.subtract(Decimal(1),
                                                                        ctx.multiply(ecc, decimal_cosh(f1))))),
        compare_abs("Δt de vuelta (tiempo hiperbólico entre ν0 y ν)", back.dt_s, dt,
                    Decimal("1E-20") * max(Decimal(1), dt.copy_abs())),
    )
    return HyperbolicPropagation(mu, a, ecc, nu0, f0, f1, nu, dt, r, v, it, checks)


# -- cónica desde (r, v, ν) y propagación con la anomalía universal ---------------------------

@dataclass(frozen=True)
class UniversalAnomalyPropagation:
    mu_m3_s2: Decimal
    r0_m: Decimal
    v0_m_s: Decimal
    true_0_rad: Decimal
    a_m: Decimal
    e: Decimal
    p_m: Decimal
    radial_velocity_0_m_s: Decimal
    dt_s: Decimal
    chi: Decimal
    anomaly_0: Decimal
    anomaly: Decimal
    true_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "movimiento directo: v_r = (mu/h)·e·sin ν",
                         "e es la única raíz de a·e² + r·cos ν·e + (r − a) = 0 compatible con la cónica",
                         "anomaly_0/anomaly: F (hipérbola) o E (elipse)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def a_km(self) -> Decimal:
        return _km(self.a_m)

    @property
    def radial_velocity_0_km_s(self) -> Decimal:
        return make_context().divide(self.radial_velocity_0_m_s, Decimal(1000))

    @property
    def chi_sqrt_km(self) -> Decimal:
        """χ en √km (el motor trabaja en √m)."""
        return make_context().divide(self.chi, decimal_sqrt(Decimal(1000)))

    @property
    def true_deg(self) -> Decimal:
        return _deg(self.true_rad)


def propagate_from_radius_speed_anomaly(r_m: Decimal, v_m_s: Decimal, nu0_rad: Decimal,
                                        dt_s: Decimal, mu_m3_s2: Decimal) -> UniversalAnomalyPropagation:
    """De (r0, v0, ν0) y Δt a ν: a por la energía, e por la ecuación de la órbita, χ y ν.

    χ = √(−a)·(F − F0) en la hipérbola y √a·(E − E0) en la elipse (Curtis §3.7). El segundo
    camino propaga el vector de estado plano (r0, 0, 0), (v_r, h/r0, 0) con
    :func:`state_vector.propagate_state` y compara χ y el ángulo barrido.
    """
    from academic_core.domain.circuits.orbital.state_vector import propagate_state

    r0 = _pos(r_m, "r0")
    v0 = _pos(v_m_s, "v0")
    nu0 = _dec(nu0_rad, "ν0")
    dt = _dec(dt_s, "Δt")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    inv_a = ctx.subtract(ctx.divide(Decimal(2), r0), ctx.divide(ctx.multiply(v0, v0), mu))
    if inv_a == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "órbita parabólica")
    a = ctx.divide(Decimal(1), inv_a)
    c = decimal_cos(nu0)
    disc = ctx.subtract(ctx.multiply(ctx.multiply(r0, r0), ctx.multiply(c, c)),
                        ctx.multiply(ctx.multiply(Decimal(4), a), ctx.subtract(r0, a)))
    if disc < 0:
        raise ControlError(ControlStatus.INVALID, "no hay cónica con esos r, v y ν")
    sq = decimal_sqrt(disc)
    roots = [ctx.divide(ctx.add(ctx.minus(ctx.multiply(r0, c)), sgn * sq), ctx.multiply(Decimal(2), a))
             for sgn in (1, -1)]
    valid = sorted({x for x in roots
                    if x >= 0 and x != 1 and (x < 1) == (a > 0)
                    and ctx.add(Decimal(1), ctx.multiply(x, c)) > 0})
    if not valid:
        raise ControlError(ControlStatus.INVALID, "no hay cónica con esos r, v y ν")
    if len(valid) > 1:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "dos excentricidades posibles: el enunciado no fija la cónica")
    ecc = valid[0]
    if ecc < Decimal("1E-30"):
        raise ControlError(ControlStatus.UNSUPPORTED, "órbita circular: ν no definida")
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    h = decimal_sqrt(ctx.multiply(mu, p))
    vr = ctx.multiply(ctx.divide(mu, h), ctx.multiply(ecc, decimal_sin(nu0)))
    vt = ctx.divide(h, r0)
    if ecc > 1:
        prop = propagate_hyperbolic_anomaly(a, ecc, nu0, dt, mu)
        an0, an1, nu = prop.f0, prop.f1, prop.true_rad
        chi = ctx.multiply(decimal_sqrt(ctx.minus(a)), ctx.subtract(an1, an0))
    else:
        prop = propagate_true_anomaly(a, ecc, nu0, dt, mu)
        an0, nu = prop.eccentric_0_rad, prop.true_rad
        # ΔE sin reducir: ΔE − e(sin E − sin E0) = n·Δt.
        d_e = ctx.add(ctx.multiply(prop.mean_motion_rad_s, dt),
                      ctx.multiply(ecc, ctx.subtract(decimal_sin(prop.eccentric_rad),
                                                     decimal_sin(an0))))
        an1 = ctx.add(an0, d_e)
        chi = ctx.multiply(decimal_sqrt(a), d_e)
    two_pi = _two_pi()
    universal = propagate_state((r0, Decimal(0), Decimal(0)), (vr, vt, Decimal(0)), dt, mu)
    swept = decimal_atan2(universal.r_vec[1], universal.r_vec[0])
    d_nu = ctx.remainder(ctx.subtract(ctx.subtract(nu, nu0), swept), two_pi)
    checks = (
        compare("v0² = v_r² + (h/r0)²", ctx.multiply(v0, v0),
                ctx.add(ctx.multiply(vr, vr), ctx.multiply(vt, vt))),
        compare("r0 = p/(1 + e cos ν0)", r0, ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(ecc, c)))),
        compare_abs("χ por variables universales (vector de estado plano)", chi, universal.chi,
                    Decimal("1E-20") * max(Decimal(1), chi.copy_abs())),
        compare_abs("ángulo barrido = ν − ν0 (mód. 2π)", decimal_cos(d_nu), Decimal(1), Decimal("1E-28")),
    )
    return UniversalAnomalyPropagation(mu, r0, v0, nu0, a, ecc, p, vr, dt, chi, an0, an1, nu, checks)


# -- sombra con la línea de ápsides paralela a la línea Tierra–Sol ---------------------------

@dataclass(frozen=True)
class ApseLineShadow:
    rp_m: Decimal
    ra_m: Decimal
    body_radius_m: Decimal
    mu_m3_s2: Decimal
    a_m: Decimal
    e: Decimal
    period_s: Decimal
    nu_b_rad: Decimal
    nu_c_rad: Decimal
    t_b_s: Decimal
    t_c_s: Decimal
    shadow_sun_at_apogee_s: Decimal
    shadow_sun_at_perigee_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "sombra cilíndrica (Sol en el infinito, sin penumbra)",
                         "Sol en el plano de la órbita, en la dirección de la línea de ápsides",
                         "ν_b (lado del perigeo) y ν_c (lado del apogeo): |r sin ν| = R")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def a_km(self) -> Decimal:
        return _km(self.a_m)

    @property
    def period_h(self) -> Decimal:
        return make_context().divide(self.period_s, Decimal(3600))

    @property
    def nu_b_deg(self) -> Decimal:
        return _deg(self.nu_b_rad)

    @property
    def nu_c_deg(self) -> Decimal:
        return _deg(self.nu_c_rad)

    @property
    def t_b_min(self) -> Decimal:
        return make_context().divide(self.t_b_s, Decimal(60))

    @property
    def shadow_sun_at_apogee_min(self) -> Decimal:
        """Sol hacia el apogeo: sombra en torno al perigeo, de −ν_b a ν_b."""
        return make_context().divide(self.shadow_sun_at_apogee_s, Decimal(60))

    @property
    def shadow_sun_at_perigee_min(self) -> Decimal:
        """Sol hacia el perigeo: sombra en torno al apogeo, de ν_c a 2π − ν_c."""
        return make_context().divide(self.shadow_sun_at_perigee_s, Decimal(60))


def apse_line_shadow(rp_m: Decimal, ra_m: Decimal, body_radius_m: Decimal,
                     mu_m3_s2: Decimal) -> ApseLineShadow:
    """Entrada/salida de la sombra cilíndrica y su duración (Curtis, ej. 3.2).

    Con la línea de ápsides paralela a la línea Tierra–Sol, el borde de la sombra cumple
    r·sin ν = R, es decir p·sin ν − R·e·cos ν = R: ν = φ + asin(R/ρ) y ν = φ + π − asin(R/ρ),
    con ρ = √(p² + R²e²) y φ = atan2(R·e, p).
    """
    rp = _pos(rp_m, "radio del perigeo")
    ra = _pos(ra_m, "radio del apogeo")
    rb = _pos(body_radius_m, "radio del cuerpo")
    mu = _pos(mu_m3_s2, "mu")
    if ra < rp:
        raise ControlError(ControlStatus.INVALID, "el apogeo debe ser >= perigeo")
    if rp <= rb:
        raise ControlError(ControlStatus.INVALID, "el perigeo debe estar fuera del cuerpo")
    ctx = make_context()
    a = ctx.divide(ctx.add(rp, ra), Decimal(2))
    ecc = ctx.divide(ctx.subtract(ra, rp), ctx.add(ra, rp))
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    re = ctx.multiply(rb, ecc)
    rho = decimal_sqrt(ctx.add(ctx.multiply(p, p), ctx.multiply(re, re)))
    phi = decimal_atan2(re, p)
    s = decimal_asin(ctx.divide(rb, rho))
    nu_b = ctx.add(phi, s)
    nu_c = ctx.subtract(ctx.add(phi, decimal_pi()), s)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    period = ctx.divide(_two_pi(), n)
    t_b = time_between_true_anomalies(a, ecc, Decimal(0), nu_b, mu).dt_s
    t_c = time_between_true_anomalies(a, ecc, Decimal(0), nu_c, mu).dt_s
    sh_apo = ctx.multiply(Decimal(2), t_b)
    sh_peri = ctx.subtract(period, ctx.multiply(Decimal(2), t_c))
    # Segundos caminos: r·sin ν = R en cada borde (ecuación de la órbita), raíces por bisección
    # de f(ν) = p sin ν − R e cos ν − R y el arco de apogeo directamente de ν_c a 2π − ν_c.

    def f(v: Decimal) -> Decimal:
        return ctx.subtract(ctx.subtract(ctx.multiply(p, decimal_sin(v)),
                                         ctx.multiply(re, decimal_cos(v))), rb)

    def bisect(lo: Decimal, hi: Decimal) -> Decimal:
        flo = f(lo)
        for _ in range(200):
            mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
            fm = f(mid)
            if (fm > 0) == (flo > 0):
                lo, flo = mid, fm
            else:
                hi = mid
        return ctx.divide(ctx.add(lo, hi), Decimal(2))

    top = ctx.add(phi, ctx.divide(decimal_pi(), Decimal(2)))  # máximo de f

    def r_of(v: Decimal) -> Decimal:
        return ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(ecc, decimal_cos(v))))

    arc_peri = time_between_true_anomalies(a, ecc, nu_c, ctx.subtract(_two_pi(), nu_c), mu).dt_s
    checks = (
        compare("r(ν_b)·sin ν_b = R", ctx.multiply(r_of(nu_b), decimal_sin(nu_b)), rb),
        compare("r(ν_c)·sin ν_c = R", ctx.multiply(r_of(nu_c), decimal_sin(nu_c)), rb),
        compare_abs("ν_b por bisección", bisect(Decimal(0), top), nu_b, Decimal("1E-30")),
        compare_abs("ν_c por bisección", bisect(decimal_pi(), top), nu_c, Decimal("1E-30")),
        compare("sombra en el apogeo: de ν_c a 2π − ν_c", arc_peri, sh_peri),
    )
    return ApseLineShadow(rp, ra, rb, mu, a, ecc, period, nu_b, nu_c, t_b, t_c, sh_apo, sh_peri,
                          checks)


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
    planes: tuple | None = None      # (i1, Ω1, i2, Ω2) en rad

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    def _arg_latitude(self, k: int) -> Decimal:
        """u del nodo 1 medido en la órbita k desde su nodo ascendente (sentido del movimiento)."""
        if self.planes is None:
            raise ControlError(ControlStatus.INVALID, "faltan los planos")
        i, o = self.planes[2 * (k - 1)], self.planes[2 * (k - 1) + 1]
        si = decimal_sin(i)
        if si.copy_abs() < Decimal("1E-30"):
            raise ControlError(ControlStatus.UNSUPPORTED, f"órbita {k} ecuatorial: u no está definido")
        ctx = make_context()
        cl = decimal_cos(self.latitude_1_rad)
        # x·N = cos u (N: nodo ascendente); z = sen i · sen u
        cos_u = ctx.multiply(cl, decimal_cos(ctx.subtract(self.longitude_1_rad, o)))
        sin_u = ctx.divide(decimal_sin(self.latitude_1_rad), si)
        return decimal_atan2(sin_u, cos_u)     # nodo 1: latitud > 0 ⇒ sen u > 0 ⇒ u ∈ (0, π)

    @property
    def arg_latitude_1_orbit_1_rad(self) -> Decimal:
        return self._arg_latitude(1)

    @property
    def arg_latitude_1_orbit_1_deg(self) -> Decimal:
        return _deg(self._arg_latitude(1))

    @property
    def cos_arg_latitude_1_orbit_1(self) -> Decimal:
        return decimal_cos(self._arg_latitude(1))

    @property
    def arg_latitude_1_orbit_2_rad(self) -> Decimal:
        return self._arg_latitude(2)

    @property
    def arg_latitude_1_orbit_2_deg(self) -> Decimal:
        return _deg(self._arg_latitude(2))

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
    return IntersectionNodes(lat1, lon1, ctx.minus(lat1), lon2, checks, planes=(i1, o1, i2, o2))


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



# -- Trayectoria parabólica: ecuación de Barker (AS-29) ------------------------------------

def _cbrt(x: Decimal) -> Decimal:
    """Raíz cúbica real con signo (exp/ln y dos pasos de Newton)."""
    ctx = make_context()
    if x == 0:
        return Decimal(0)
    a = x.copy_abs()
    y = ctx.exp(ctx.divide(ctx.ln(a), Decimal(3)))
    for _ in range(3):
        y = ctx.subtract(y, ctx.divide(ctx.subtract(ctx.multiply(ctx.multiply(y, y), y), a),
                                       ctx.multiply(Decimal(3), ctx.multiply(y, y))))
    return y if x > 0 else -y


@dataclass(frozen=True)
class ParabolicMotion:
    """Movimiento en una parábola (e = 1) desde el perigeo.

    Unidades neutras: las del sistema en que se dan ``mu`` y ``r_perigee``
    (SI o canónicas DU/TU); ``units`` lo dice. ``dt`` es el tiempo desde el
    paso por el perigeo (negativo antes de él).
    """

    r_perigee: Decimal
    mu: Decimal
    true_rad: Decimal
    dt: Decimal
    r: Decimal
    v: Decimal
    flight_path_rad: Decimal
    units: str
    checks: tuple

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def p(self) -> Decimal:
        return make_context().multiply(Decimal(2), self.r_perigee)

    @property
    def true_deg(self) -> Decimal:
        return _deg(self.true_rad)

    @property
    def flight_path_deg(self) -> Decimal:
        return _deg(self.flight_path_rad)


def _half_tan(nu: Decimal) -> Decimal:
    """D = tan(ν/2) por el semiángulo (sin la cancelación de 1 + cos ν cerca de 180°)."""
    half = make_context().divide(nu, Decimal(2))
    return make_context().divide(decimal_sin(half), decimal_cos(half))


def _parabolic_validate(r_perigee: Decimal, mu: Decimal) -> None:
    if not (r_perigee.is_finite() and mu.is_finite()) or r_perigee <= 0 or mu <= 0:
        raise ControlError(ControlStatus.INVALID, "parábola: r_p y mu deben ser finitos y > 0")


def _barker_time(r_perigee: Decimal, mu: Decimal, d: Decimal) -> Decimal:
    """t − τ = ½ √(p³/μ) (D + D³/3), D = tan(ν/2), p = 2 r_p."""
    ctx = make_context()
    p = ctx.multiply(Decimal(2), r_perigee)
    k = decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(p, p), p), mu))
    return ctx.multiply(ctx.divide(k, Decimal(2)),
                        ctx.add(d, ctx.divide(ctx.multiply(ctx.multiply(d, d), d), Decimal(3))))


def _parabolic_state(r_perigee: Decimal, mu: Decimal, nu: Decimal, dt: Decimal, units: str,
                     extra: list) -> ParabolicMotion:
    ctx = make_context()
    p = ctx.multiply(Decimal(2), r_perigee)
    c, s = decimal_cos(nu), decimal_sin(nu)
    ch = decimal_cos(ctx.divide(nu, Decimal(2)))
    r = ctx.divide(p, ctx.multiply(Decimal(2), ctx.multiply(ch, ch)))   # p/(1+cosν) sin cancelación
    v = decimal_sqrt(ctx.divide(ctx.multiply(Decimal(2), mu), r))
    gamma = ctx.divide(nu, Decimal(2))
    h = decimal_sqrt(ctx.multiply(mu, p))
    checks = list(extra) + [
        # energía nula: v²/2 − μ/r = 0
        compare_abs("energía específica nula", ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)),
                                                            ctx.divide(mu, r)), Decimal(0),
                    Decimal("1E-40") * max(Decimal(1), ctx.divide(mu, r))),
        # γ = atan2(e sinν, 1 + e cosν) con e = 1 (vía independiente de ν/2)
        compare_abs("ángulo de trayectoria = ν/2", decimal_atan2(s, ctx.add(Decimal(1), c)), gamma,
                    _ANG_TOL),
        # h = r v cos γ
        compare("h = r·v·cosγ", ctx.multiply(ctx.multiply(r, v), decimal_cos(gamma)), h),
    ]
    return ParabolicMotion(r_perigee, mu, nu, dt, r, v, gamma, units, tuple(checks))


def parabolic_time(r_perigee: Decimal, true_rad: Decimal, mu: Decimal,
                   units: str = "SI") -> ParabolicMotion:
    """Tiempo desde el perigeo hasta ν en una parábola (ecuación de Barker)."""
    _parabolic_validate(r_perigee, mu)
    ctx = make_context()
    pi = decimal_pi()
    if not true_rad.is_finite() or true_rad.copy_abs() >= pi:
        raise ControlError(ControlStatus.INVALID, "parábola: |ν| debe ser < 180°")
    d = _half_tan(true_rad)
    dt = _barker_time(r_perigee, mu, d)
    # Comprobación independiente: Barker invertida en forma cerrada devuelve ν.
    back = _barker_inverse(r_perigee, mu, dt)
    return _parabolic_state(r_perigee, mu, true_rad, dt, units,
                            [compare_abs("Barker inversa devuelve ν", back, true_rad, Decimal("1E-30"))])


def _barker_inverse(r_perigee: Decimal, mu: Decimal, dt: Decimal) -> Decimal:
    """ν desde t − τ: D³ + 3D − 6 n̄ (t−τ) = 0, solución de Cardano (única raíz real)."""
    ctx = make_context()
    p = ctx.multiply(Decimal(2), r_perigee)
    nbar = decimal_sqrt(ctx.divide(mu, ctx.multiply(ctx.multiply(p, p), p)))
    big_r = ctx.multiply(ctx.multiply(Decimal(3), nbar), dt)
    q = decimal_sqrt(ctx.add(ctx.multiply(big_r, big_r), Decimal(1)))
    # R − √(R²+1) = −1/(R + √(R²+1)): evita la cancelación para R grande.
    plus = ctx.add(big_r, q) if big_r >= 0 else ctx.divide(Decimal(-1), ctx.subtract(big_r, q))
    minus = ctx.divide(Decimal(-1), plus)
    d = ctx.add(_cbrt(plus), _cbrt(minus))
    return ctx.multiply(Decimal(2), decimal_atan2(d, Decimal(1)))


def parabolic_anomaly_after(r_perigee: Decimal, dt: Decimal, mu: Decimal,
                            units: str = "SI") -> ParabolicMotion:
    """ν, r, v y γ tras t − τ desde el perigeo (Barker inversa, Cardano)."""
    _parabolic_validate(r_perigee, mu)
    if not dt.is_finite():
        raise ControlError(ControlStatus.INVALID, "parábola: t − τ debe ser finito")
    nu = _barker_inverse(r_perigee, mu, dt)
    ctx = make_context()
    d = _half_tan(nu)
    fwd = _barker_time(r_perigee, mu, d)
    scale = max(Decimal(1), dt.copy_abs())
    return _parabolic_state(r_perigee, mu, nu, dt, units,
                            [compare_abs("Barker directa devuelve t − τ", fwd, dt, Decimal("1E-35") * scale)])


# -- Tiempo sidéreo local con GMST a 0 h UT1 (AS-03) -------------------------------------

SOLAR_TO_SIDEREAL = Decimal("1.002737909350795")


@dataclass(frozen=True)
class SiderealTime:
    """GMST a 0 h UT1 (polinomio IAU 1982 en T del día) más la rotación desde medianoche."""

    jd: Decimal
    jd0: Decimal
    t_ut1: Decimal          # siglos julianos de JD0 desde J2000
    gmst0_deg: Decimal
    gmst_deg: Decimal
    longitude_deg: Decimal | None
    lst_deg: Decimal | None
    checks: tuple

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @staticmethod
    def _hms(deg: Decimal) -> tuple:
        ctx = make_context()
        h_total = ctx.divide(deg, Decimal(15))
        h = int(h_total)
        m_total = ctx.multiply(ctx.subtract(h_total, Decimal(h)), Decimal(60))
        m = int(m_total)
        return h, m, ctx.multiply(ctx.subtract(m_total, Decimal(m)), Decimal(60))

    @property
    def lst_hms(self) -> tuple:
        return self._hms(self.lst_deg)

    @property
    def gmst_hms(self) -> tuple:
        return self._hms(self.gmst_deg)


def _wrap360(x: Decimal) -> Decimal:
    ctx = make_context()
    r = ctx.remainder(x, Decimal(360))
    return ctx.add(r, Decimal(360)) if r < 0 else r


def sidereal_time(jd_ut1: Decimal, longitude_deg: Decimal | None = None) -> SiderealTime:
    """θgST0 = 100,4606184 + 36000,77005361·T + 0,00038793·T² − 2,6·10⁻⁸·T³, con T = (JD0 − 2451545)/36525.

    Después θgST = θgST0 + 360·1,002737909350795·(UT1/día) y θLST = θgST + λ (λ > 0 al este).
    Segundo camino: ``gmst_deg`` (fórmula continua de Meeus 12.4), con tolerancia de 1E-6°.
    """
    ctx = make_context()
    jd = _dec(jd_ut1, "fecha juliana")
    jd0 = ctx.subtract(ctx.add(jd, Decimal("0.5")).to_integral_value(rounding="ROUND_FLOOR"), Decimal("0.5"))
    frac = ctx.subtract(jd, jd0)
    t = ctx.divide(ctx.subtract(jd0, Decimal("2451545.0")), Decimal(36525))
    g0 = ctx.add(ctx.add(Decimal("100.4606184"), ctx.multiply(Decimal("36000.77005361"), t)),
                 ctx.subtract(ctx.multiply(Decimal("0.00038793"), ctx.multiply(t, t)),
                              ctx.multiply(Decimal("2.6E-8"), ctx.power(t, 3))))
    g0 = _wrap360(g0)
    g = _wrap360(ctx.add(g0, ctx.multiply(ctx.multiply(Decimal(360), SOLAR_TO_SIDEREAL), frac)))
    lon = None if longitude_deg is None else _dec(longitude_deg, "longitud")
    if lon is not None and not (Decimal(-180) <= lon <= Decimal(360)):
        raise ControlError(ControlStatus.INVALID, "longitud fuera de [−180°, 360°]")
    lst = None if lon is None else _wrap360(ctx.add(g, lon))
    diff = ctx.subtract(g, gmst_deg(jd))
    if diff > 180:
        diff -= 360
    elif diff < -180:
        diff += 360
    checks = (compare_abs("GMST frente a Meeus 12.4", diff, Decimal(0), Decimal("1E-6")),)
    return SiderealTime(jd, jd0, t, g0, g, lon, lst, checks)


@dataclass(frozen=True)
class SiderealFromEpoch:
    """θgST = θgST(época) + 1,002737909350795·ED·360 y θLST = θgST + λ (método de días transcurridos)."""

    elapsed_days: Decimal
    gst_unwrapped_deg: Decimal
    gst_deg: Decimal
    lst_deg: Decimal | None
    checks: tuple

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def lst_hms(self) -> tuple:
        return SiderealTime._hms(self.lst_deg)


def sidereal_time_from_epoch(gst_epoch_deg: Decimal, jd_epoch: Decimal, jd_ut1: Decimal,
                             longitude_deg: Decimal | None = None) -> SiderealFromEpoch:
    """Tiempo sidéreo desde un θgST conocido en una época (dato del enunciado).

    Segundo camino: ``gmst_deg`` en la época y en la fecha da la misma rotación, ED·360·k, con 1E-6°
    (si el θgST de la época es el GMST verdadero de esa época).
    """
    ctx = make_context()
    g_ep = _dec(gst_epoch_deg, "θgST de la época")
    ed = ctx.subtract(_dec(jd_ut1, "fecha juliana"), _dec(jd_epoch, "época"))
    if ed < 0:
        raise ControlError(ControlStatus.INVALID, "la fecha debe ser posterior a la época")
    raw = ctx.add(g_ep, ctx.multiply(ctx.multiply(SOLAR_TO_SIDEREAL, ed), Decimal(360)))
    g = _wrap360(raw)
    lst = None if longitude_deg is None else _wrap360(ctx.add(g, _dec(longitude_deg, "longitud")))
    rot = _wrap360(ctx.subtract(gmst_deg(jd_ut1), gmst_deg(jd_epoch)))
    mine = _wrap360(ctx.subtract(raw, g_ep))
    d = ctx.subtract(rot, mine)
    if d > 180:
        d -= 360
    elif d < -180:
        d += 360
    checks = (compare_abs("rotación ED frente a Meeus 12.4", d, Decimal(0), Decimal("1E-4")),)
    return SiderealFromEpoch(ed, raw, g, lst, checks)


# -- Impulso tangencial en un ápside (AM-08) ------------------------------------------

@dataclass(frozen=True)
class TangentialImpulse:
    """Órbita tras un Δv tangencial en un punto de velocidad perpendicular al radio (ápside o circular).

    Unidades neutras (SI o canónicas), según ``units``.
    """

    r: Decimal
    v_before: Decimal
    v_after: Decimal
    energy: Decimal
    h: Decimal
    a: Decimal
    e: Decimal
    r_apoapsis: Decimal
    r_periapsis: Decimal
    units: str
    checks: tuple

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)


def tangential_impulse(r: Decimal, v_before: Decimal, dv: Decimal, mu: Decimal, units: str = "SI") -> TangentialImpulse:
    """v' = v + Δv en un ápside: E = v'²/2 − μ/r, h = r·v', a = −μ/(2E), e = √(1 + 2h²E/μ²)."""
    for x, lab in ((r, "r"), (v_before, "v"), (mu, "mu")):
        if not x.is_finite() or x <= 0:
            raise ControlError(ControlStatus.INVALID, f"{lab} debe ser finito y > 0")
    if not dv.is_finite():
        raise ControlError(ControlStatus.INVALID, "Δv debe ser finito")
    ctx = make_context()
    v = ctx.add(v_before, dv)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, "Δv deja la velocidad ≤ 0")
    en = ctx.subtract(ctx.divide(ctx.multiply(v, v), 2), ctx.divide(mu, r))
    if en >= 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "la órbita resultante no es elíptica (E ≥ 0)")
    h = ctx.multiply(r, v)
    a = ctx.divide(ctx.minus(mu), ctx.multiply(2, en))
    disc = ctx.add(1, ctx.divide(ctx.multiply(ctx.multiply(2, ctx.multiply(h, h)), en), ctx.multiply(mu, mu)))
    e = decimal_sqrt(max(disc, Decimal(0)))
    ra, rp = ctx.multiply(a, ctx.add(1, e)), ctx.multiply(a, ctx.subtract(1, e))
    # el punto del impulso es un ápside de la nueva órbita (ra o rp coincide con r)
    apse = min(ctx.subtract(ra, r).copy_abs(), ctx.subtract(rp, r).copy_abs())
    checks = (compare_abs("el impulso queda en un ápside", apse, Decimal(0), Decimal("1E-30") * max(Decimal(1), r)),
              compare("h² = μ·a·(1 − e²)", ctx.multiply(h, h), ctx.multiply(ctx.multiply(mu, a), ctx.subtract(1, ctx.multiply(e, e)))))
    return TangentialImpulse(r, v_before, v, en, h, a, e, ra, rp, units, checks)


# -- ecuación de la energía: velocidad en otro radio y lanzamiento vertical (Lutze cap. 3) ----

@dataclass(frozen=True)
class EnergyState:
    r0: Decimal
    v0: Decimal
    mu: Decimal
    energy: Decimal
    r: Decimal | None
    v_at_r: Decimal | None
    r_max_vertical: Decimal | None
    v_inf: Decimal | None
    v_escape_r0: Decimal
    body_radius: Decimal | None
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "sin atmósfera: la energía específica se conserva",
                         "la dirección del lanzamiento no interviene en la velocidad (sí en si se alcanza r)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def energy_km2_s2(self) -> Decimal:
        return make_context().divide(self.energy, Decimal(1000000))

    @property
    def v_at_r_km_s(self) -> Decimal:
        if self.v_at_r is None:
            raise ControlError(ControlStatus.INVALID, "no se pidió un radio de destino")
        return make_context().divide(self.v_at_r, Decimal(1000))

    @property
    def r_max_vertical_km(self) -> Decimal:
        if self.r_max_vertical is None:
            raise ControlError(ControlStatus.INVALID, "energía ≥ 0: el lanzamiento vertical no tiene altura máxima")
        return _km(self.r_max_vertical)

    @property
    def max_altitude_vertical_km(self) -> Decimal:
        if self.body_radius is None:
            raise ControlError(ControlStatus.INVALID, "altitud: falta el radio del cuerpo")
        return make_context().subtract(self.r_max_vertical_km, _km(self.body_radius))

    @property
    def v_inf_km_s(self) -> Decimal:
        if self.v_inf is None:
            raise ControlError(ControlStatus.INVALID, "energía ≤ 0: no hay exceso hiperbólico")
        return make_context().divide(self.v_inf, Decimal(1000))

    @property
    def v_escape_r0_km_s(self) -> Decimal:
        return make_context().divide(self.v_escape_r0, Decimal(1000))


def energy_state(r0_m: Decimal, v0_m_s: Decimal, mu_m3_s2: Decimal, r_m: Decimal | None = None,
                 body_radius_m: Decimal | None = None) -> EnergyState:
    """En = v0²/2 − μ/r0. Con r: v(r) = √(2(En + μ/r)) (INVALID si no se alcanza).

    Lanzamiento vertical (En < 0): r_max = −μ/En. Escape (En > 0): V∞ = √(2En)."""
    r0, mu = _pos(r0_m, "r0"), _pos(mu_m3_s2, "mu")
    v0 = _dec(v0_m_s, "v0")
    if v0 < 0:
        raise ControlError(ControlStatus.INVALID, "v0 debe ser ≥ 0")
    rb = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    ctx = make_context()
    two = Decimal(2)
    en = ctx.subtract(ctx.divide(ctx.multiply(v0, v0), two), ctx.divide(mu, r0))
    v_r = rr = None
    checks = [compare("v_esc(r0)² = 2μ/r0 y En = (v0² − v_esc²)/2",
                      ctx.divide(ctx.subtract(ctx.multiply(v0, v0), ctx.divide(ctx.multiply(two, mu), r0)), two),
                      en) if en != 0 else compare_abs("En = 0", en, Decimal(0), Decimal("1E-30"))]
    if r_m is not None:
        rr = _pos(r_m, "r")
        v2 = ctx.multiply(two, ctx.add(en, ctx.divide(mu, rr)))
        if v2 < 0:
            raise ControlError(ControlStatus.INVALID, "con esa energía no se alcanza ese radio")
        v_r = decimal_sqrt(v2)
        checks.append(compare_abs("energía conservada en r",
                                  ctx.subtract(ctx.divide(ctx.multiply(v_r, v_r), two), ctx.divide(mu, rr)), en,
                                  ctx.multiply(Decimal("1E-30"), ctx.divide(mu, r0))))
    rmax = ctx.divide(mu, ctx.minus(en)) if en < 0 else None
    vinf = decimal_sqrt(ctx.multiply(two, en)) if en > 0 else None
    if rmax is not None:
        checks.append(compare_abs("v = 0 en r_max (vertical)", ctx.subtract(en, ctx.minus(ctx.divide(mu, rmax))),
                                  Decimal(0), ctx.multiply(Decimal("1E-30"), ctx.divide(mu, r0))))
    vesc = decimal_sqrt(ctx.divide(ctx.multiply(two, mu), r0))
    return EnergyState(r0, v0, mu, en, rr, v_r, rmax, vinf, vesc, rb, tuple(checks))


# -- punto de equilibrio gravitatorio entre dos cuerpos ------------------------------------

@dataclass(frozen=True)
class GravityEquilibrium:
    """Punto de la recta entre dos masas puntuales donde sus atracciones se igualan (sin aceleración
    centrífuga ni atracción mutua de los cuerpos)."""
    mu_1_m3_s2: Decimal
    mu_2_m3_s2: Decimal
    distance_m: Decimal
    x_from_1_m: Decimal
    checks: tuple
    hypotheses: tuple = ("masas puntuales", "solo atracción gravitatoria (sin términos centrífugos)",
                         "punto entre los dos cuerpos")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def x_from_1_km(self) -> Decimal:
        return _km(self.x_from_1_m)

    @property
    def x_from_2_km(self) -> Decimal:
        return _km(make_context().subtract(self.distance_m, self.x_from_1_m))


def gravity_equilibrium(mu_1_m3_s2: Decimal, mu_2_m3_s2: Decimal, distance_m: Decimal) -> GravityEquilibrium:
    """x desde el cuerpo 1 con μ1/x² = μ2/(d − x)²: x = d/(1 + √(μ2/μ1))."""
    mu1 = _pos(mu_1_m3_s2, "μ1")
    mu2 = _pos(mu_2_m3_s2, "μ2")
    d = _pos(distance_m, "distancia")
    ctx = make_context()
    x = ctx.divide(d, ctx.add(Decimal(1), decimal_sqrt(ctx.divide(mu2, mu1))))
    a1 = ctx.divide(mu1, ctx.multiply(x, x))
    y = ctx.subtract(d, x)
    a2 = ctx.divide(mu2, ctx.multiply(y, y))
    checks = (compare("μ1/x² = μ2/(d − x)²", a1, a2, Decimal("1E-30")),)
    return GravityEquilibrium(mu1, mu2, d, x, checks)
