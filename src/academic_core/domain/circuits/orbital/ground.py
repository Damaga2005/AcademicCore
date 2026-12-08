# SPDX-License-Identifier: MIT
"""AE geometría tierra–satélite: Sol, sitio, huella, visibilidad, Doppler, cobertura, eclipses.

* ``sun_position``: posición aparente del Sol de baja precisión (Meeus, cap. 25 de la 2.ª ed.):
  longitud aparente λ, ascensión recta α, declinación δ, distancia R y vector unitario ECI (del
  equinoccio de la fecha). Precisión del método ~0,01°.
* ``site_position``: estación en un elipsoide de revolución (a, f) a partir de latitud geodésica,
  longitud y altura → vector fijo a la Tierra (ECEF). ``geodetic_from_ecef`` es la inversa
  (iteración de punto fijo con tolerancia y presupuesto explícitos).
* ``ground_track``: (r ECI, fecha juliana UT) → latitud geocéntrica y geodésica, longitud, altura
  (ECI → ECEF con el GMST de ``orbit_state``; sin precesión/nutación ni movimiento del polo).
* ``look_angles``: alcance, acimut (desde el norte hacia el este), elevación y velocidad radial
  desde una estación (marco SEZ); ``doppler_shift``: f_r − f = −f·ρ̇/c (primer orden).
* ``visibility_windows``: pasos sobre la estación (elevación ≥ máscara) propagando el estado con
  ``state_vector.propagate_state``; barrido de paso fijo y bisección de los cruces.
* ``coverage``: ángulo de nadir η, ángulo central λ y alcance máximo para una elevación mínima.
* ``eclipse_state`` y ``eclipse_fraction``: sombra cilíndrica del cuerpo (sin penumbra).
* ``conical_shadow``: sombra cónica por radios aparentes (sol, penumbra, umbra, anular) y
  fracción visible del disco solar.

Segundo camino (comprobaciones): |SEZ| = alcance, sin(el) = ρ̂·ẑ_local por otro producto, ida y
vuelta geodésica, ley de los cosenos en la cobertura, identidades de la sombra.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.trig import decimal_acos, decimal_asin, decimal_pi
from academic_core.domain.circuits.orbital.lambert import cross, dot, norm, scale, sub
from academic_core.domain.circuits.orbital.orbit_state import gmst_deg
from academic_core.domain.circuits.orbital.state_vector import propagate_state
from academic_core.domain.circuits.orbital.transfers import Check, compare, compare_abs

GROUND_VERSION = "ae-ground/1"
_TINY = Decimal("1E-30")


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _vec(v: object, label: str) -> tuple:
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return tuple(_dec(x, f"{label}[{k}]") for k, x in enumerate(v))


def _rad(deg: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(deg, decimal_pi()), Decimal(180))


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _wrap360(deg: Decimal) -> Decimal:
    ctx = make_context()
    x = ctx.remainder(deg, Decimal(360))
    return ctx.add(x, Decimal(360)) if x < 0 else x


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _rot_z(v: tuple, ang: Decimal) -> tuple:
    """Componentes de v en un marco girado +ang alrededor de z (ECI → ECEF con ang = GMST)."""
    ctx = make_context()
    c, s = decimal_cos(ang), decimal_sin(ang)
    return (ctx.add(ctx.multiply(c, v[0]), ctx.multiply(s, v[1])),
            ctx.subtract(ctx.multiply(c, v[1]), ctx.multiply(s, v[0])), v[2])


# -- Sol --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SunPosition:
    jde: Decimal
    apparent_longitude_deg: Decimal
    right_ascension_deg: Decimal
    declination_deg: Decimal
    distance_au: Decimal
    obliquity_deg: Decimal
    unit_eci: tuple
    checks: tuple
    hypotheses: tuple = ("Meeus cap. 25, baja precisión (~0,01°)", "equinoccio y ecuador de la fecha",
                         "fecha en tiempo dinámico (JDE)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def right_ascension_signed_deg(self) -> Decimal:
        """α en (−180°, 180°], como la escriben algunas fuentes."""
        a = self.right_ascension_deg
        return a - 360 if a > 180 else a


def sun_position(jde: Decimal) -> SunPosition:
    ctx = make_context()
    jd = _dec(jde, "JDE")
    t = ctx.divide(ctx.subtract(jd, Decimal("2451545.0")), Decimal(36525))
    t2 = ctx.multiply(t, t)
    l0 = _wrap360(ctx.add(ctx.add(Decimal("280.46646"), ctx.multiply(Decimal("36000.76983"), t)),
                          ctx.multiply(Decimal("0.0003032"), t2)))
    m = _wrap360(ctx.subtract(ctx.add(Decimal("357.52911"), ctx.multiply(Decimal("35999.05029"), t)),
                              ctx.multiply(Decimal("0.0001537"), t2)))
    e = ctx.subtract(ctx.subtract(Decimal("0.016708634"), ctx.multiply(Decimal("0.000042037"), t)),
                     ctx.multiply(Decimal("0.0000001267"), t2))
    mr = _rad(m)
    c = ctx.add(ctx.add(
        ctx.multiply(ctx.subtract(ctx.subtract(Decimal("1.914602"), ctx.multiply(Decimal("0.004817"), t)),
                                  ctx.multiply(Decimal("0.000014"), t2)), decimal_sin(mr)),
        ctx.multiply(ctx.subtract(Decimal("0.019993"), ctx.multiply(Decimal("0.000101"), t)),
                     decimal_sin(ctx.multiply(Decimal(2), mr)))),
        ctx.multiply(Decimal("0.000289"), decimal_sin(ctx.multiply(Decimal(3), mr))))
    true_lon = ctx.add(l0, c)
    nu = ctx.add(m, c)
    r_au = ctx.divide(ctx.multiply(Decimal("1.000001018"), ctx.subtract(Decimal(1), ctx.multiply(e, e))),
                      ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(_rad(nu)))))
    omega = _rad(ctx.subtract(Decimal("125.04"), ctx.multiply(Decimal("1934.136"), t)))
    lam = _wrap360(ctx.subtract(ctx.subtract(true_lon, Decimal("0.00569")),
                                ctx.multiply(Decimal("0.00478"), decimal_sin(omega))))
    eps0 = ctx.add(Decimal(23), ctx.divide(ctx.add(Decimal(26), ctx.divide(
        ctx.add(ctx.subtract(ctx.subtract(Decimal("21.448"), ctx.multiply(Decimal("46.8150"), t)),
                             ctx.multiply(Decimal("0.00059"), t2)),
                ctx.multiply(Decimal("0.001813"), ctx.multiply(t2, t))), Decimal(60))), Decimal(60)))
    eps = ctx.add(eps0, ctx.multiply(Decimal("0.00256"), decimal_cos(omega)))
    lr, er = _rad(lam), _rad(eps)
    sl, cl, se, ce = decimal_sin(lr), decimal_cos(lr), decimal_sin(er), decimal_cos(er)
    alpha = _wrap360(_deg(decimal_atan2(ctx.multiply(ce, sl), cl)))
    delta = _deg(decimal_asin(ctx.multiply(se, sl)))
    u = (cl, ctx.multiply(ce, sl), ctx.multiply(se, sl))
    ar, dr = _rad(alpha), _rad(delta)
    u2 = (ctx.multiply(decimal_cos(dr), decimal_cos(ar)), ctx.multiply(decimal_cos(dr), decimal_sin(ar)),
          decimal_sin(dr))
    checks = (
        compare("|û_Sol| = 1", norm(u), Decimal(1)),
        compare_abs("û desde (λ, ε) = û desde (α, δ)", norm(sub(u, u2)), Decimal(0), Decimal("1E-30")),
    )
    return SunPosition(jd, lam, alpha, delta, r_au, eps, u, checks)


# -- sitio y huella ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Site:
    latitude_rad: Decimal      # geodésica
    longitude_rad: Decimal     # este positivo
    height_m: Decimal
    equatorial_radius_m: Decimal
    flattening: Decimal
    ecef: tuple
    checks: tuple = ()

    @property
    def verified(self) -> bool:
        return bool(self.checks) and _verified(self.checks)

    @property
    def latitude_deg(self) -> Decimal:
        return _deg(self.latitude_rad)


def site_position(latitude_rad: Decimal, longitude_rad: Decimal, height_m: Decimal,
                  equatorial_radius_m: Decimal, flattening: Decimal = Decimal(0)) -> Site:
    ctx = make_context()
    lat, lon, h = _dec(latitude_rad, "latitud"), _dec(longitude_rad, "longitud"), _dec(height_m, "altura")
    a, f = _pos(equatorial_radius_m, "radio ecuatorial"), _dec(flattening, "achatamiento")
    if not 0 <= f < 1:
        raise ControlError(ControlStatus.INVALID, "0 <= achatamiento < 1")
    if lat.copy_abs() > ctx.divide(decimal_pi(), Decimal(2)):
        raise ControlError(ControlStatus.INVALID, "|latitud| <= 90°")
    e2 = ctx.subtract(ctx.multiply(Decimal(2), f), ctx.multiply(f, f))
    sp, cp = decimal_sin(lat), decimal_cos(lat)
    n = ctx.divide(a, decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(e2, ctx.multiply(sp, sp)))))
    nh = ctx.add(n, h)
    ecef = (ctx.multiply(ctx.multiply(nh, cp), decimal_cos(lon)),
            ctx.multiply(ctx.multiply(nh, cp), decimal_sin(lon)),
            ctx.multiply(ctx.add(ctx.multiply(n, ctx.subtract(Decimal(1), e2)), h), sp))
    return Site(lat, lon, h, a, f, ecef)


@dataclass(frozen=True)
class Geodetic:
    latitude_rad: Decimal
    geocentric_latitude_rad: Decimal
    longitude_rad: Decimal
    height_m: Decimal
    iterations: int
    checks: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def latitude_deg(self) -> Decimal:
        return _deg(self.latitude_rad)

    @property
    def geocentric_latitude_deg(self) -> Decimal:
        return _deg(self.geocentric_latitude_rad)

    @property
    def longitude_deg(self) -> Decimal:
        """Longitud en (−180°, 180°]."""
        return _deg(self.longitude_rad)


def geodetic_from_ecef(r_ecef: tuple, equatorial_radius_m: Decimal, flattening: Decimal = Decimal(0),
                       max_iter: int = 100) -> Geodetic:
    ctx = make_context()
    x, y, z = _vec(r_ecef, "r ECEF")
    a, f = _pos(equatorial_radius_m, "radio ecuatorial"), _dec(flattening, "achatamiento")
    if not 0 <= f < 1:
        raise ControlError(ControlStatus.INVALID, "0 <= achatamiento < 1")
    e2 = ctx.subtract(ctx.multiply(Decimal(2), f), ctx.multiply(f, f))
    rho = decimal_sqrt(ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)))
    r = norm((x, y, z))
    if r == 0:
        raise ControlError(ControlStatus.INVALID, "r no puede ser nulo")
    lon = decimal_atan2(y, x) if rho != 0 else Decimal(0)
    geoc = decimal_atan2(z, rho)
    lat, it = geoc, 0
    for it in range(1, max_iter + 1):
        sp = decimal_sin(lat)
        n = ctx.divide(a, decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(e2, ctx.multiply(sp, sp)))))
        new = decimal_atan2(ctx.add(z, ctx.multiply(ctx.multiply(n, e2), sp)), rho)
        done = ctx.subtract(new, lat).copy_abs() < Decimal("1E-40")
        lat = new
        if done:
            break
    else:
        raise ControlError(ControlStatus.MAX_ITERATIONS, "latitud geodésica sin converger")
    sp, cp = decimal_sin(lat), decimal_cos(lat)
    n = ctx.divide(a, decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(e2, ctx.multiply(sp, sp)))))
    if cp.copy_abs() > Decimal("1E-10"):
        h = ctx.subtract(ctx.divide(rho, cp), n)
    else:
        h = ctx.subtract(ctx.divide(z.copy_abs(), sp.copy_abs()), ctx.multiply(n, ctx.subtract(Decimal(1), e2)))
    back = site_position(lat, lon, h, a, f).ecef
    checks = (compare_abs("ida y vuelta geodésica (|Δr|/|r|)", ctx.divide(norm(sub(back, (x, y, z))), r),
                          Decimal(0), Decimal("1E-30")),)
    return Geodetic(lat, geoc, lon, h, it, checks)


def ground_track(r_eci: tuple, jd_ut: Decimal, equatorial_radius_m: Decimal,
                 flattening: Decimal = Decimal(0)) -> Geodetic:
    """Subpunto del satélite: ECI → ECEF girando el GMST (sin precesión/nutación ni polo)."""
    r = _vec(r_eci, "r ECI")
    theta = _rad(gmst_deg(_dec(jd_ut, "fecha juliana UT")))
    return geodetic_from_ecef(_rot_z(r, theta), equatorial_radius_m, flattening)


# -- ángulos de observación y Doppler ---------------------------------------------------------

@dataclass(frozen=True)
class LookAngles:
    range_m: Decimal
    azimuth_rad: Decimal
    elevation_rad: Decimal
    range_rate_m_s: Decimal | None
    sez: tuple
    checks: tuple
    geometric_elevation_rad: Decimal | None = None
    refraction_arcmin: Decimal | None = None
    units: str = "SI"
    hypotheses: tuple = ("ECI → ECEF por el GMST, o con apparent=True: J2000 → verdadero de la fecha "
                         "(precesión IAU 1976 + nutación IAU 1980) y GAST; sin movimiento del polo",
                         "acimut desde el norte hacia el este",
                         "refracción solo si se pide (Sæmundsson, elevación en [−1°, 90°])")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def azimuth_deg(self) -> Decimal:
        return _deg(self.azimuth_rad)

    @property
    def range(self) -> Decimal:
        """Alcance en las unidades de longitud de ``units`` (m en SI; DU en canónicas)."""
        return self.range_m

    @property
    def ned(self) -> tuple:
        """ρ en ejes locales norte-este-abajo (N, E, D) = (−S, E, −Z)."""
        ctx = make_context()
        return (ctx.minus(self.sez[0]), self.sez[1], ctx.minus(self.sez[2]))

    @property
    def elevation_deg(self) -> Decimal:
        return _deg(self.elevation_rad)


@dataclass(frozen=True)
class Topocentric:
    """Coordenadas topocéntricas U (este), V (norte), W (arriba, normal al elipsoide en el origen)."""
    east_m: Decimal
    north_m: Decimal
    up_m: Decimal
    origin: Geodetic
    point_ecef: tuple
    checks: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks) and self.origin.verified


def _enu_rotation(lat: Decimal, lon: Decimal) -> tuple:
    ctx = make_context()
    sp, cp, sl, cl = decimal_sin(lat), decimal_cos(lat), decimal_sin(lon), decimal_cos(lon)
    return ((ctx.minus(sl), cl, Decimal(0)),
            (ctx.minus(ctx.multiply(sp, cl)), ctx.minus(ctx.multiply(sp, sl)), cp),
            (ctx.multiply(cp, cl), ctx.multiply(cp, sl), sp))


def topocentric(point_ecef: tuple, origin_ecef: tuple, equatorial_radius_m: Decimal,
                flattening: Decimal = Decimal(0)) -> Topocentric:
    """[U V W] = R(φO, λO)·(X − XO); φO, λO del origen por la inversa geodésica (EPSG 9836)."""
    ctx = make_context()
    pt, org = _vec(point_ecef, "punto ECEF"), _vec(origin_ecef, "origen ECEF")
    geo = geodetic_from_ecef(org, equatorial_radius_m, flattening)
    rot = _enu_rotation(geo.latitude_rad, geo.longitude_rad)
    d = sub(pt, org)
    u, v, w = (dot(row, d) for row in rot)
    # Segundos caminos: la rotación conserva la norma, y Rᵀ·[U V W] devuelve el vector diferencia.
    back = tuple(ctx.add(ctx.add(ctx.multiply(rot[0][k], u), ctx.multiply(rot[1][k], v)), ctx.multiply(rot[2][k], w))
                 for k in range(3))
    scale = max(norm(d), Decimal(1))
    checks = (compare_abs("|UVW| = |X − XO|", norm((u, v, w)), norm(d), ctx.multiply(scale, Decimal("1E-40"))),
              compare_abs("Rᵀ·UVW = X − XO", norm(sub(back, d)), Decimal(0), ctx.multiply(scale, Decimal("1E-40"))))
    return Topocentric(u, v, w, geo, pt, checks)


def from_topocentric(enu_m: tuple, origin_ecef: tuple, equatorial_radius_m: Decimal,
                     flattening: Decimal = Decimal(0)) -> Topocentric:
    """Inversa: X = XO + Rᵀ·[U V W]; la posición geodésica del punto sale de ``geodetic_from_ecef``."""
    ctx = make_context()
    u, v, w = _vec(enu_m, "U V W")
    org = _vec(origin_ecef, "origen ECEF")
    geo = geodetic_from_ecef(org, equatorial_radius_m, flattening)
    rot = _enu_rotation(geo.latitude_rad, geo.longitude_rad)
    pt = tuple(ctx.add(org[k], ctx.add(ctx.add(ctx.multiply(rot[0][k], u), ctx.multiply(rot[1][k], v)),
                                       ctx.multiply(rot[2][k], w))) for k in range(3))
    fwd = topocentric(pt, org, equatorial_radius_m, flattening)
    scale = max(norm((u, v, w)), Decimal(1))
    checks = (compare_abs("ida y vuelta UVW → X → UVW", norm(sub((fwd.east_m, fwd.north_m, fwd.up_m), (u, v, w))),
                          Decimal(0), ctx.multiply(scale, Decimal("1E-40"))),)
    return Topocentric(u, v, w, geo, pt, checks + fwd.checks)


def look_angles(r_eci: tuple, jd_ut: Decimal | None, site: Site, v_eci: tuple | None = None,
                rotation_rate_rad_s: Decimal = Decimal(0), *,
                local_sidereal_rad: Decimal | None = None, apparent: bool = False,
                delta_t_s: Decimal | None = None, refraction: tuple | None = None) -> LookAngles:
    """Alcance, acimut y elevación. El giro ECI → ECEF sale de la fecha (GMST) o, si el enunciado
    da el ángulo sidéreo local del sitio θ_L (su ascensión recta), de θ = θ_L − λ (uno de los dos)."""
    ctx = make_context()
    if not isinstance(site, Site):
        raise ControlError(ControlStatus.INVALID, "site: se esperaba Site")
    r = _vec(r_eci, "r ECI")
    if (jd_ut is None) == (local_sidereal_rad is None):
        raise ControlError(ControlStatus.INVALID, "dé la fecha juliana o el ángulo sidéreo local (uno)")
    if jd_ut is not None:
        theta = _rad(gmst_deg(_dec(jd_ut, "fecha juliana UT")))
    else:
        theta = ctx.subtract(_dec(local_sidereal_rad, "ángulo sidéreo local"), site.longitude_rad)
    extra_checks = ()
    if apparent:
        from academic_core.domain.circuits.orbital.astrometry import mean_j2000_to_true_of_date
        if jd_ut is None or delta_t_s is None:
            raise ControlError(ControlStatus.INVALID, "apparent=True necesita la fecha juliana UT y ΔT = TT − UT")
        jde = ctx.add(jd_ut, ctx.divide(_dec(delta_t_s, "ΔT"), Decimal(86400)))
        tod = mean_j2000_to_true_of_date(r, jde)
        if not tod.verified:
            raise ControlError(ControlStatus.INCONSISTENT, "paso J2000 → verdadero de la fecha sin verificar")
        r = tod.r_vec
        theta = ctx.add(theta, tod.equation_of_equinoxes_rad)  # GAST = GMST + Δψ·cos ε
        extra_checks = tod.checks
        if v_eci is not None:
            v_eci = mean_j2000_to_true_of_date(_vec(v_eci, "v ECI"), jde).r_vec
    elif delta_t_s is not None:
        raise ControlError(ControlStatus.INVALID, "ΔT solo tiene sentido con apparent=True")
    r_e = _rot_z(r, theta)
    rho = sub(r_e, site.ecef)
    rng = norm(rho)
    if rng == 0:
        raise ControlError(ControlStatus.INVALID, "el satélite está en la estación")
    sp, cp = decimal_sin(site.latitude_rad), decimal_cos(site.latitude_rad)
    sl, cl = decimal_sin(site.longitude_rad), decimal_cos(site.longitude_rad)
    south = (ctx.multiply(sp, cl), ctx.multiply(sp, sl), ctx.minus(cp))
    east = (ctx.minus(sl), cl, Decimal(0))
    up = (ctx.multiply(cp, cl), ctx.multiply(cp, sl), sp)
    s_, e_, z_ = dot(rho, south), dot(rho, east), dot(rho, up)
    el = decimal_asin(ctx.divide(z_, rng))
    az = decimal_atan2(e_, ctx.minus(s_))
    if az < 0:
        az = ctx.add(az, ctx.multiply(Decimal(2), decimal_pi()))
    rate = None
    if v_eci is not None:
        v = _vec(v_eci, "v ECI")
        w = _dec(rotation_rate_rad_s, "velocidad de rotación")
        v_e = sub(_rot_z(v, theta), cross((Decimal(0), Decimal(0), w), r_e))
        rate = ctx.divide(dot(rho, v_e), rng)
    checks = (
        compare("|(S, E, Z)| = alcance", norm((s_, e_, z_)), rng),
        compare_abs("sin(el) = ρ̂·(ẑ local) por la normal al elipsoide",
                    ctx.subtract(decimal_sin(el), dot(scale(ctx.divide(Decimal(1), rng), rho), up)),
                    Decimal(0), Decimal("1E-30")),
    ) + tuple(extra_checks)
    geometric, r_arcmin = el, None
    if refraction is not None:
        from academic_core.domain.circuits.orbital.astrometry import refraction_from_true
        if not isinstance(refraction, (tuple, list)) or len(refraction) != 2:
            raise ControlError(ControlStatus.INVALID, "refraction: (presión hPa, temperatura K)")
        el_deg = _deg(el)
        if el_deg >= -1:  # por debajo de −1° la fórmula no vale: se deja sin refractar
            ref = refraction_from_true(el_deg, refraction[0], refraction[1])
            if not ref.verified:
                raise ControlError(ControlStatus.INCONSISTENT, "refracción sin verificar")
            r_arcmin = ref.refraction_arcmin
            el = _rad(ref.apparent_altitude_deg)
            checks = checks + ref.checks
    return LookAngles(rng, az, el, rate, (s_, e_, z_), checks, geometric, r_arcmin)


def doppler_shift(frequency_hz: Decimal, range_rate_m_s: Decimal,
                  light_speed_m_s: Decimal = Decimal(299792458)) -> Decimal:
    """f_recibida − f = −f·ρ̇/c (primer orden; ρ̇ > 0 alejándose)."""
    ctx = make_context()
    f = _pos(frequency_hz, "frecuencia")
    return ctx.minus(ctx.divide(ctx.multiply(f, _dec(range_rate_m_s, "ρ̇")), _pos(light_speed_m_s, "c")))


# -- ventanas de visibilidad ------------------------------------------------------------------

@dataclass(frozen=True)
class Pass:
    rise_s: Decimal | None   # None: ya visible al empezar
    set_s: Decimal | None    # None: sigue visible al terminar
    max_elevation_deg: Decimal
    max_elevation_s: Decimal


@dataclass(frozen=True)
class Visibility:
    passes: tuple
    samples: int
    checks: tuple
    hypotheses: tuple = ("dos cuerpos (propagate_state) o J2 secular (propagate_j2_secular)",
                         "barrido de paso fijo + bisección hasta 1E-6 s",
                         "un paso más corto que el barrido puede no detectarse")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


@dataclass(frozen=True)
class J2SecularState:
    r_vec: tuple
    raan_drift_rad: Decimal
    perigee_drift_rad: Decimal
    mean_anomaly_drift_rad: Decimal
    checks: tuple
    mean_semi_major_axis_m: Decimal = Decimal(0)
    hypotheses: tuple = ("J2 secular de primer orden sobre dos cuerpos",
                         "estado inicial osculador: se quita el periodo corto de a (primer orden en J2) "
                         "para el movimiento medio; e, i y la forma de la elipse siguen siendo osculadores",
                         "sin arrastre, otros armónicos ni terceros cuerpos")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def _rot_axis(v: tuple, k: tuple, ang: Decimal) -> tuple:
    """Rodrigues: gira v un ángulo ang alrededor del eje unitario k."""
    ctx = make_context()
    c, s = decimal_cos(ang), decimal_sin(ang)
    kxv = cross(k, v)
    kv = dot(k, v)
    return tuple(ctx.add(ctx.add(ctx.multiply(c, v[i]), ctx.multiply(s, kxv[i])),
                         ctx.multiply(ctx.multiply(kv, ctx.subtract(Decimal(1), c)), k[i])) for i in range(3))


def propagate_j2_secular(r0_eci: tuple, v0_eci: tuple, dt_s: Decimal, mu_m3_s2: Decimal,
                         body_radius_m: Decimal, j2: Decimal, *, initial: str = "osculating") -> J2SecularState:
    """Dos cuerpos + derivas seculares de J2: Ω̇ = −3/2·n·J2·(R/p)²·cos i,
    ω̇ = 3/4·n·J2·(R/p)²·(5cos² i − 1), Ṁ − n = 3/4·n·J2·(R/p)²·√(1 − e²)·(3cos² i − 1).

    La deriva de M se aplica como desplazamiento de tiempo del problema de dos cuerpos; la de ω
    como giro en el plano inicial (alrededor de ĥ₀) y la de Ω como giro alrededor de ẑ. Así no hay
    singularidad en e = 0 ni en i = 0 (sin nodo, Ω̇ y ω̇ se suman en el mismo giro alrededor de ẑ).

    ``initial="osculating"`` (por defecto): el semieje medio ā = a − Δa_sp, con
    Δa_sp = (J2·R²/a)·[(1 − 3/2·sin² i)·((a/r)³ − (1 − e²)^(−3/2)) + 3/2·sin² i·(a/r)³·cos 2u],
    fija el movimiento medio n̄ (la fase a lo largo de la traza). ``initial="mean"`` toma el estado
    tal cual como medio.
    """
    ctx = make_context()
    r0, v0 = _vec(r0_eci, "r0"), _vec(v0_eci, "v0")
    t = _dec(dt_s, "Δt")
    mu, rb, j = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _dec(j2, "J2")
    if j < 0:
        raise ControlError(ControlStatus.INVALID, "J2 debe ser ≥ 0")
    rn = norm(r0)
    energy = ctx.subtract(ctx.divide(dot(v0, v0), Decimal(2)), ctx.divide(mu, rn))
    if energy >= 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "J2 secular solo para órbitas elípticas")
    a = ctx.divide(ctx.minus(mu), ctx.multiply(Decimal(2), energy))
    h = cross(r0, v0)
    hn = norm(h)
    k_hat = tuple(ctx.divide(x, hn) for x in h)
    p = ctx.divide(ctx.multiply(hn, hn), mu)
    e2 = ctx.subtract(Decimal(1), ctx.divide(p, a))
    e2 = e2 if e2 > 0 else Decimal(0)
    ci = k_hat[2]
    if initial not in ("osculating", "mean"):
        raise ControlError(ControlStatus.INVALID, "initial: 'osculating' o 'mean'")
    n_osc = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    a_mean = a
    if initial == "osculating" and j != 0:
        s2 = ctx.subtract(Decimal(1), ctx.multiply(ci, ci))
        z_hat = (Decimal(0), Decimal(0), Decimal(1))
        node = cross(z_hat, k_hat)
        nn = norm(node)
        if nn > Decimal("1E-20"):
            node = tuple(ctx.divide(x, nn) for x in node)
            u = decimal_atan2(dot(cross(node, r0), k_hat), dot(node, r0))
        else:
            u = Decimal(0)  # ecuatorial: s2 = 0 y el término en cos 2u se anula
        ar3 = ctx.power(ctx.divide(a, rn), 3)
        one_e2 = ctx.subtract(Decimal(1), e2)
        inv = ctx.divide(Decimal(1), ctx.multiply(one_e2, decimal_sqrt(one_e2)))
        da = ctx.multiply(ctx.divide(ctx.multiply(j, ctx.multiply(rb, rb)), a), ctx.add(
            ctx.multiply(ctx.subtract(Decimal(1), ctx.multiply(Decimal("1.5"), s2)), ctx.subtract(ar3, inv)),
            ctx.multiply(ctx.multiply(Decimal("1.5"), s2), ctx.multiply(ar3, decimal_cos(ctx.multiply(Decimal(2), u))))))
        a_mean = ctx.subtract(a, da)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a_mean, 3)))
    # Tasas Ω̇, ω̇ y Ṁ_J2 con n y p osculadores: frente al J2 completo integrado (test con scipy) dan la
    # deriva del nodo al 0,03 %; con ā y p̄ empeora a ~0,3 %. ā solo fija la fase media (n̄).
    kk = ctx.multiply(ctx.multiply(n_osc, j), ctx.power(ctx.divide(rb, p), 2))
    c2 = ctx.multiply(ci, ci)
    raan_rate = ctx.multiply(Decimal("-1.5"), ctx.multiply(kk, ci))
    argp_rate = ctx.multiply(Decimal("0.75"), ctx.multiply(kk, ctx.subtract(ctx.multiply(Decimal(5), c2), Decimal(1))))
    m_rate = ctx.multiply(ctx.multiply(Decimal("0.75"), kk),
                          ctx.multiply(decimal_sqrt(ctx.subtract(Decimal(1), e2)),
                                       ctx.subtract(ctx.multiply(Decimal(3), c2), Decimal(1))))
    d_raan, d_argp, d_m = (ctx.multiply(x, t) for x in (raan_rate, argp_rate, m_rate))
    # Fase: M avanza a n̄ + Ṁ_J2; la elipse de dos cuerpos avanza a n_osc → desplazamiento de tiempo.
    shift = ctx.divide(ctx.add(ctx.multiply(ctx.subtract(n, n_osc), t), d_m), n_osc)
    st = propagate_state(r0, v0, ctx.add(t, shift), mu)
    r = _rot_axis(st.r_vec, k_hat, d_argp)
    r = _rot_axis(r, (Decimal(0), Decimal(0), Decimal(1)), d_raan)
    # Segundo camino: el giro conserva |r| y la inclinación del plano (ĥ girado alrededor de ẑ).
    h_new = _rot_axis(k_hat, (Decimal(0), Decimal(0), Decimal(1)), d_raan)
    checks = (
        compare("|r| conservado por los giros", norm(r), norm(st.r_vec)),
        compare_abs("cos i conservado", ctx.subtract(h_new[2], ci), Decimal(0), Decimal("1E-30")),
        compare_abs("r ⟂ ĥ(t)", dot(r, h_new), Decimal(0), ctx.multiply(Decimal("1E-25"), norm(r))),
    )
    return J2SecularState(r, d_raan, d_argp, d_m, checks, a_mean)


def visibility_windows(r0_eci: tuple, v0_eci: tuple, jd0_ut: Decimal, site: Site, duration_s: Decimal,
                       step_s: Decimal, min_elevation_rad: Decimal, mu_m3_s2: Decimal, *,
                       body_radius_m: Decimal | None = None, j2: Decimal | None = None,
                       j2_initial: str = "osculating", apparent: bool = False,
                       delta_t_s: Decimal | None = None, refraction: tuple | None = None,
                       j2_model: str = "secular") -> Visibility:
    """Pasos sobre la estación; con ``body_radius_m`` y ``j2`` propaga con J2: ``j2_model="secular"``
    (derivas medias de primer orden) o ``"numeric"`` (campo J2 completo integrado, j2_numeric)."""
    ctx = make_context()
    r0, v0 = _vec(r0_eci, "r0"), _vec(v0_eci, "v0")
    jd0, dur, step = _dec(jd0_ut, "fecha juliana UT"), _pos(duration_s, "duración"), _pos(step_s, "paso")
    mask, mu = _dec(min_elevation_rad, "máscara"), _pos(mu_m3_s2, "mu")
    if ctx.divide(dur, step) > 100000:
        raise ControlError(ControlStatus.INVALID, "demasiadas muestras (duración/paso > 100 000)")
    if (body_radius_m is None) != (j2 is None):
        raise ControlError(ControlStatus.INVALID, "para J2 dé el radio del cuerpo y J2 (los dos)")
    if j2_model not in ("secular", "numeric"):
        raise ControlError(ControlStatus.INVALID, "j2_model: 'secular' o 'numeric'")
    eph = None
    if j2 is not None and j2_model == "numeric":
        from academic_core.domain.circuits.orbital.j2_numeric import j2_numeric_ephemeris
        eph = j2_numeric_ephemeris(r0, v0, dur, mu, body_radius_m, j2)
        if not eph.verified:
            raise ControlError(ControlStatus.INCONSISTENT, "propagación J2 numérica sin verificar")

    def position(t):
        if eph is not None:
            return eph.position(t)
        if j2 is None:
            return propagate_state(r0, v0, t, mu).r_vec
        st = propagate_j2_secular(r0, v0, t, mu, body_radius_m, j2, initial=j2_initial)
        if not st.verified:
            raise ControlError(ControlStatus.INCONSISTENT, "propagación J2 secular sin verificar")
        return st.r_vec

    def elev(t):
        jd = ctx.add(jd0, ctx.divide(t, Decimal(86400)))
        la = look_angles(position(t), jd, site, apparent=apparent, delta_t_s=delta_t_s, refraction=refraction)
        return ctx.subtract(la.elevation_rad, mask)

    def root(a, fa, b):
        for _ in range(200):
            if ctx.subtract(b, a) <= Decimal("1E-6"):
                break
            mid = ctx.divide(ctx.add(a, b), Decimal(2))
            fm = elev(mid)
            if (fm >= 0) == (fa >= 0):
                a, fa = mid, fm
            else:
                b = mid
        return ctx.divide(ctx.add(a, b), Decimal(2))

    n = int((dur / step).to_integral_value(rounding="ROUND_CEILING"))
    times = [min(ctx.multiply(step, Decimal(k)), dur) for k in range(n + 1)]
    vals = [elev(t) for t in times]
    passes, rise, best, best_t = [], None, None, None
    up = vals[0] >= 0
    if up:
        best, best_t = vals[0], times[0]
    for k in range(1, len(times)):
        a, b, fa, fb = times[k - 1], times[k], vals[k - 1], vals[k]
        if not up and fb >= 0:
            rise, up, best, best_t = root(a, fa, b), True, fb, b
        elif up and fb < 0:
            passes.append(Pass(rise, root(a, fa, b), _deg(ctx.add(best, mask)), best_t))
            up, rise = False, None
        elif up and fb > best:
            best, best_t = fb, b
    if up:
        passes.append(Pass(rise, None, _deg(ctx.add(best, mask)), best_t))
    checks = []
    for p in passes:
        for t in (p.rise_s, p.set_s):
            if t is not None:
                checks.append(compare_abs("elevación = máscara en el cruce", elev(t), Decimal(0), Decimal("1E-8")))
    if not checks:
        checks.append(compare_abs("sin cruces: el signo no cambia en el barrido",
                                  Decimal(0) if all((v >= 0) == up for v in vals) else Decimal(1),
                                  Decimal(0), Decimal(0)))
    return Visibility(tuple(passes), len(times), tuple(checks))


# -- cobertura --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Coverage:
    nadir_angle_rad: Decimal
    central_angle_rad: Decimal
    max_range_m: Decimal
    area_fraction: Decimal
    checks: tuple
    period_s: Decimal | None = None  # periodo de la órbita circular (si se dio mu)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def nadir_angle_deg(self) -> Decimal:
        return _deg(self.nadir_angle_rad)

    @property
    def central_angle_deg(self) -> Decimal:
        return _deg(self.central_angle_rad)

    @property
    def max_pass_fraction(self) -> Decimal:
        """Fracción del periodo del paso más largo (cénit, Tierra sin rotar): 2λ/2π."""
        return make_context().divide(self.central_angle_rad, decimal_pi())

    @property
    def max_pass_percent(self) -> Decimal:
        return make_context().multiply(self.max_pass_fraction, Decimal(100))

    @property
    def max_pass_time_s(self) -> Decimal | None:
        """Duración del paso más largo (cénit, Tierra sin rotar); None sin periodo."""
        if self.period_s is None:
            return None
        return make_context().multiply(self.max_pass_fraction, self.period_s)


def coverage(altitude_m: Decimal, min_elevation_rad: Decimal, body_radius_m: Decimal,
             mu_m3_s2: Decimal | None = None) -> Coverage:
    """Cuerpo esférico: sin η = R·cos ε/(R + h); λ = 90° − ε − η; D = R·sin λ/sin η.
    Con ``mu`` se añade el periodo circular 2π·√(r³/μ) para la duración del paso más largo."""
    ctx = make_context()
    h, eps, rb = _pos(altitude_m, "altitud"), _dec(min_elevation_rad, "elevación mínima"), _pos(body_radius_m, "radio")
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    if not 0 <= eps < half_pi:
        raise ControlError(ControlStatus.INVALID, "0 <= elevación mínima < 90°")
    rs = ctx.add(rb, h)
    eta = decimal_asin(ctx.divide(ctx.multiply(rb, decimal_cos(eps)), rs))
    lam = ctx.subtract(ctx.subtract(half_pi, eps), eta)
    d = ctx.divide(ctx.multiply(rb, decimal_sin(lam)), decimal_sin(eta))
    frac = ctx.divide(ctx.subtract(Decimal(1), decimal_cos(lam)), Decimal(2))
    law = decimal_sqrt(ctx.subtract(ctx.add(ctx.multiply(rb, rb), ctx.multiply(rs, rs)),
                                    ctx.multiply(ctx.multiply(Decimal(2), ctx.multiply(rb, rs)), decimal_cos(lam))))
    checks = (compare("D por la ley de los cosenos", law, d),)
    period = None
    if mu_m3_s2 is not None:
        mu = _pos(mu_m3_s2, "mu")
        period = ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), decimal_sqrt(ctx.divide(ctx.power(rs, 3), mu)))
        # Segundo camino: el arco visible 2λ recorrido a la velocidad angular media n = √(μ/r³).
        checks += (compare("t paso = 2λ/n", ctx.multiply(ctx.divide(lam, decimal_pi()), period),
                           ctx.divide(ctx.multiply(Decimal(2), lam), decimal_sqrt(ctx.divide(mu, ctx.power(rs, 3))))),)
    return Coverage(eta, lam, d, frac, checks, period)


@dataclass(frozen=True)
class MinimumRange:
    """Distancia mínima de una estación a una órbita circular inclinada (cuerpo esférico sin rotar)."""
    central_angle_rad: Decimal
    range_m: Decimal
    checks: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def central_angle_deg(self) -> Decimal:
        return _deg(self.central_angle_rad)

    @property
    def range_km(self) -> Decimal:
        return make_context().divide(self.range_m, Decimal(1000))


def minimum_range(altitude_m: Decimal, inclination_rad: Decimal, latitude_rad: Decimal,
                  body_radius_m: Decimal) -> MinimumRange:
    """La traza alcanza latitudes |φ| <= ι (ι = i, o 180° − i si es retrógrada); el punto más cercano a una
    estación de latitud φ está a λ = max(0, |φ| − ι) de ángulo central, y D = √(R² + r² − 2Rr·cos λ)."""
    ctx = make_context()
    h, inc, lat, rb = (_pos(altitude_m, "altitud"), _dec(inclination_rad, "inclinación"), _dec(latitude_rad, "latitud"),
                       _pos(body_radius_m, "radio"))
    pi = decimal_pi()
    half_pi = ctx.divide(pi, Decimal(2))
    if not 0 <= inc <= pi:
        raise ControlError(ControlStatus.INVALID, "0 <= inclinación <= 180°")
    if lat.copy_abs() > half_pi:
        raise ControlError(ControlStatus.INVALID, "|latitud| <= 90°")
    reach = inc if inc <= half_pi else ctx.subtract(pi, inc)
    lam = max(Decimal(0), ctx.subtract(lat.copy_abs(), reach))
    rs = ctx.add(rb, h)
    d = decimal_sqrt(ctx.subtract(ctx.add(ctx.multiply(rb, rb), ctx.multiply(rs, rs)),
                                  ctx.multiply(ctx.multiply(Decimal(2), ctx.multiply(rb, rs)), decimal_cos(lam))))
    # Segundo camino: vectores en el meridiano común (estación a |φ|, satélite a la latitud más cercana alcanzable).
    sat_lat = min(lat.copy_abs(), reach)
    st = (ctx.multiply(rb, decimal_cos(lat.copy_abs())), ctx.multiply(rb, decimal_sin(lat.copy_abs())))
    sv = (ctx.multiply(rs, decimal_cos(sat_lat)), ctx.multiply(rs, decimal_sin(sat_lat)))
    dx, dy = ctx.subtract(sv[0], st[0]), ctx.subtract(sv[1], st[1])
    checks = (compare("D por vectores en el meridiano", decimal_sqrt(ctx.add(ctx.multiply(dx, dx), ctx.multiply(dy, dy))),
                      d),)
    return MinimumRange(lam, d, checks)


# -- eclipses (sombra cilíndrica) -------------------------------------------------------------

def eclipse_state(r_eci: tuple, sun_unit_eci: tuple, body_radius_m: Decimal) -> bool:
    """True si el satélite está en la sombra cilíndrica (lado nocturno y dentro del cilindro)."""
    ctx = make_context()
    r, s = _vec(r_eci, "r"), _vec(sun_unit_eci, "û Sol")
    rb = _pos(body_radius_m, "radio")
    sn = norm(s)
    if sn == 0:
        raise ControlError(ControlStatus.INVALID, "û Sol nulo")
    s = scale(ctx.divide(Decimal(1), sn), s)
    along = dot(r, s)
    return bool(along < 0 and norm(sub(r, scale(along, s))) < rb)


@dataclass(frozen=True)
class EclipseFraction:
    beta_rad: Decimal
    critical_beta_rad: Decimal
    fraction: Decimal
    duration_s: Decimal
    checks: tuple

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def percent(self) -> Decimal:
        """Fracción en eclipse en % del periodo orbital."""
        return make_context().multiply(self.fraction, Decimal(100))

    @property
    def duration_min(self) -> Decimal:
        return make_context().divide(self.duration_s, Decimal(60))


def eclipse_fraction(altitude_m: Decimal, beta_rad: Decimal, body_radius_m: Decimal,
                     mu_m3_s2: Decimal) -> EclipseFraction:
    """Órbita circular, sombra cilíndrica: f = acos(sqrt(h² + 2Rh)/((R + h) cos β))/π si |β| < β*,
    con sin β* = R/(R + h); 0 en otro caso."""
    ctx = make_context()
    h, beta, rb, mu = _pos(altitude_m, "altitud"), _dec(beta_rad, "β"), _pos(body_radius_m, "radio"), _pos(mu_m3_s2, "mu")
    if beta.copy_abs() > ctx.divide(decimal_pi(), Decimal(2)):
        raise ControlError(ControlStatus.INVALID, "|β| <= 90°")
    rs = ctx.add(rb, h)
    crit = decimal_asin(ctx.divide(rb, rs))
    period = ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), decimal_sqrt(ctx.divide(ctx.power(rs, 3), mu)))
    if beta.copy_abs() >= crit:
        frac = Decimal(0)
    else:
        num = decimal_sqrt(ctx.add(ctx.multiply(h, h), ctx.multiply(Decimal(2), ctx.multiply(rb, h))))
        frac = ctx.divide(decimal_acos(ctx.divide(num, ctx.multiply(rs, decimal_cos(beta)))), decimal_pi())
    # Segundo camino: en β = 0 la sombra es el arco con |r sin θ| < R ⇒ f = asin(R/r)/π
    checks = (compare("f(β=0) = asin(R/r)/π", ctx.divide(
        decimal_acos(ctx.divide(decimal_sqrt(ctx.add(ctx.multiply(h, h), ctx.multiply(Decimal(2), ctx.multiply(rb, h)))), rs)),
        decimal_pi()), ctx.divide(crit, decimal_pi())),)
    return EclipseFraction(beta, crit, frac, ctx.multiply(frac, period), checks)



@dataclass(frozen=True)
class EclipseComparison:
    """La misma órbita circular con dos radios del cuerpo: diferencia de duración del eclipse (2.º − 1.º)."""

    first: EclipseFraction
    second: EclipseFraction
    difference_s: Decimal
    checks: tuple

    @property
    def verified(self) -> bool:
        return self.first.verified and self.second.verified and _verified(self.checks)

    @property
    def difference_min(self) -> Decimal:
        return make_context().divide(self.difference_s, Decimal(60))


def eclipse_comparison(orbit_radius_m: Decimal, beta_rad: Decimal, body_radius_1_m: Decimal,
                       body_radius_2_m: Decimal, mu_m3_s2: Decimal) -> EclipseComparison:
    ctx = make_context()
    rs = _pos(orbit_radius_m, "radio de la órbita")
    r1, r2 = _pos(body_radius_1_m, "radio 1"), _pos(body_radius_2_m, "radio 2")
    if rs <= r1 or rs <= r2:
        raise ControlError(ControlStatus.INVALID, "eclipse: la órbita debe quedar fuera del cuerpo con los dos radios")
    e1 = eclipse_fraction(ctx.subtract(rs, r1), beta_rad, r1, mu_m3_s2)
    e2 = eclipse_fraction(ctx.subtract(rs, r2), beta_rad, r2, mu_m3_s2)
    diff = ctx.subtract(e2.duration_s, e1.duration_s)
    checks = []
    if _dec(beta_rad, "β").is_zero():
        # Segundo camino (β = 0): ΔT = (asin(R2/r) − asin(R1/r))/π · 2π·sqrt(r³/μ)
        period = ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), decimal_sqrt(ctx.divide(ctx.power(rs, 3), mu_m3_s2)))
        alt = ctx.multiply(ctx.divide(ctx.subtract(decimal_asin(ctx.divide(r2, rs)), decimal_asin(ctx.divide(r1, rs))),
                                      decimal_pi()), period)
        checks.append(compare_abs("ΔT(β=0) = (asin(R2/r) − asin(R1/r))·T/π", diff, alt,
                                  ctx.multiply(period, Decimal("1E-40"))))
    else:
        checks.append(compare("ΔT = T2 − T1", ctx.add(e1.duration_s, diff), e2.duration_s))
    return EclipseComparison(e1, e2, diff, tuple(checks))

# -- eclipses (sombra cónica: umbra, penumbra, anular) ----------------------------------------

SUN_RADIUS_M = Decimal("695700000")  # radio solar nominal (IAU 2015, resolución B3)


@dataclass(frozen=True)
class ConicalShadow:
    region: str               # "sol", "penumbra", "umbra" o "anular"
    illuminated_fraction: Decimal  # fracción del disco solar visible (0..1)
    sun_angular_radius_rad: Decimal
    body_angular_radius_rad: Decimal
    separation_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("discos de brillo uniforme (sin oscurecimiento al limbo)",
                         "cuerpo esférico sin atmósfera; Sol esférico",
                         "solapamiento de discos planos en el cielo del satélite")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def conical_shadow(r_sat_m: tuple, r_sun_m: tuple, body_radius_m: Decimal,
                   sun_radius_m: Decimal = SUN_RADIUS_M) -> ConicalShadow:
    """Sombra cónica por radios aparentes (a: Sol, b: cuerpo, c: separación de los centros).

    c >= a + b → sol; c <= b − a → umbra; c <= a − b → anular, ν = 1 − b²/a²; si no, penumbra
    con el área de solapamiento de dos círculos A y ν = 1 − A/(π a²). Vectores desde el centro
    del cuerpo, en metros.
    """
    ctx = make_context()
    r, s = _vec(r_sat_m, "r satélite"), _vec(r_sun_m, "r Sol")
    rb, rsun = _pos(body_radius_m, "radio del cuerpo"), _pos(sun_radius_m, "radio solar")
    rn = norm(r)
    if rn <= rb:
        raise ControlError(ControlStatus.INVALID, "el satélite debe estar fuera del cuerpo")
    d = sub(s, r)
    dn = norm(d)
    if dn <= rsun:
        raise ControlError(ControlStatus.INVALID, "el satélite debe estar fuera del Sol")
    a = decimal_asin(ctx.divide(rsun, dn))
    b = decimal_asin(ctx.divide(rb, rn))
    # c por atan2 (bien condicionado cerca de 0, donde está la sombra); acos queda como control.
    c = decimal_atan2(norm(cross(r, d)), ctx.minus(dot(r, d)))
    cosc = ctx.divide(ctx.minus(dot(r, d)), ctx.multiply(rn, dn))
    pa2 = ctx.multiply(decimal_pi(), ctx.multiply(a, a))
    checks: tuple = ()
    if c >= ctx.add(a, b):
        region, nu = "sol", Decimal(1)
    elif c <= ctx.subtract(b, a):
        region, nu = "umbra", Decimal(0)
    elif c <= ctx.subtract(a, b):
        region = "anular"
        nu = ctx.subtract(Decimal(1), ctx.divide(ctx.multiply(b, b), ctx.multiply(a, a)))
    else:
        region = "penumbra"
        x = ctx.divide(ctx.add(ctx.multiply(c, c), ctx.subtract(ctx.multiply(a, a), ctx.multiply(b, b))),
                       ctx.multiply(Decimal(2), c))
        y = decimal_sqrt(max(Decimal(0), ctx.subtract(ctx.multiply(a, a), ctx.multiply(x, x))))
        ca = max(Decimal(-1), min(Decimal(1), ctx.divide(x, a)))
        cb = max(Decimal(-1), min(Decimal(1), ctx.divide(ctx.subtract(c, x), b)))
        area = ctx.subtract(ctx.add(ctx.multiply(ctx.multiply(a, a), decimal_acos(ca)),
                                    ctx.multiply(ctx.multiply(b, b), decimal_acos(cb))),
                            ctx.multiply(c, y))
        nu = ctx.subtract(Decimal(1), ctx.divide(area, pa2))
        # Segundo camino: la semicuerda común vista desde el disco del cuerpo.
        y_b = decimal_sqrt(max(Decimal(0), ctx.subtract(ctx.multiply(b, b),
                                                        ctx.multiply(ctx.subtract(c, x), ctx.subtract(c, x)))))
        # (tolerancia 1E-20 rad: la raíz amplifica la cancelación cerca del contacto de discos)
        checks = (compare_abs("semicuerda común desde ambos discos", y_b, y, Decimal("1E-20")),
                  Check("0 < ν < 1 en penumbra", Decimal(0) < nu < Decimal(1), Decimal(0), Decimal(0)))
    # Segundo camino general: c por acos del producto escalar (peor condicionado cerca de 0:
    # error ~sqrt(1E-50) = 1E-25 rad, de ahí la tolerancia 1E-20 rad).
    c2 = decimal_acos(max(Decimal(-1), min(Decimal(1), cosc)))
    checks = checks + (compare_abs("separación por acos(−r·d/(|r||d|))", c2, c, Decimal("1E-20")),)
    return ConicalShadow(region, nu, a, b, c, checks)
