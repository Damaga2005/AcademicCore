"""Geometría orbital de comunicaciones por satélite al nivel del enunciado (``ae-satcom-geometry/2``).

Funciones que reciben los datos como los da un enunciado de un curso de
comunicaciones por satélite (km, grados, GHz) y devuelven la magnitud pedida.
Modelo común: dos cuerpos, Tierra esférica de radio dado, sin J2 ni rotación
terrestre salvo donde se dice (deriva de la traza).

Constantes: μ⊕ = 398 600,4418 km³/s² (la del paquete ``orbital``) y día sidéreo
medio = 86 164,0905 s. El radio terrestre siempre es un dato (los enunciados lo
fijan: 6378 km, 6400 km…).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_acos, decimal_atan

ENGINE_VERSION = "ae-satcom-geometry/2"

_D = Decimal
MU_EARTH_KM3_S2 = _D("398600.4418")
SIDEREAL_DAY_S = _D("86164.0905")
SOLAR_DAY_S = _D(86400)
SPEED_OF_LIGHT_M_S = _D(299792458)   # exacta (SI)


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


def _rad(deg: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(deg, decimal_pi()), 180)


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, 180), decimal_pi())


def geostationary_radius_km(mu_km3_s2: object = None) -> Decimal:
    """Radio de la órbita circular con periodo de un día sidéreo: (μT²/4π²)^(1/3)."""
    mu = MU_EARTH_KM3_S2 if mu_km3_s2 is None else _pos(mu_km3_s2, "μ")
    ctx = make_context()
    two_pi = ctx.multiply(2, decimal_pi())
    x = ctx.divide(ctx.multiply(mu, ctx.multiply(SIDEREAL_DAY_S, SIDEREAL_DAY_S)), ctx.multiply(two_pi, two_pi))
    return ctx.power(x, ctx.divide(_D(1), _D(3)))


def circular_altitude_from_period_km(*, period_s: object, body_radius_km: object, mu_km3_s2: object = None) -> Decimal:
    """Altitud de la órbita circular de periodo T: (μT²/4π²)^(1/3) − R."""
    t = _pos(period_s, "T")
    r_body = _pos(body_radius_km, "R")
    mu = MU_EARTH_KM3_S2 if mu_km3_s2 is None else _pos(mu_km3_s2, "μ")
    ctx = make_context()
    two_pi = ctx.multiply(2, decimal_pi())
    r = ctx.power(ctx.divide(ctx.multiply(mu, ctx.multiply(t, t)), ctx.multiply(two_pi, two_pi)),
                  ctx.divide(_D(1), _D(3)))
    if r <= r_body:
        raise _fail(ControlStatus.INCONSISTENT, "la órbita quedaría por debajo de la superficie")
    return ctx.subtract(r, r_body)


def apsis_velocity_ratio(*, perigee_altitude_km: object, apogee_altitude_km: object, body_radius_km: object) -> Decimal:
    """v_perigeo / v_apogeo = r_apogeo / r_perigeo (conservación del momento angular)."""
    hp = _dec(perigee_altitude_km, "h perigeo")
    ha = _dec(apogee_altitude_km, "h apogeo")
    r_body = _pos(body_radius_km, "R")
    if hp < 0 or ha < hp:
        raise _fail(ControlStatus.INVALID, "0 ≤ h perigeo ≤ h apogeo")
    ctx = make_context()
    return ctx.divide(ctx.add(r_body, ha), ctx.add(r_body, hp))


@dataclass(frozen=True)
class ApogeeFromSemimajor:
    apogee_radius_km: Decimal
    apogee_altitude_km: Decimal
    eccentricity: Decimal


def ellipse_from_semimajor_and_perigee(*, semimajor_km: object, perigee_radius_km: object,
                                       body_radius_km: object) -> ApogeeFromSemimajor:
    """r_a = 2a − r_p, h_a = r_a − R, e = (r_a − r_p)/(r_a + r_p)."""
    a = _pos(semimajor_km, "a")
    rp = _pos(perigee_radius_km, "r perigeo")
    r_body = _pos(body_radius_km, "R")
    if rp > a:
        raise _fail(ControlStatus.INVALID, "el perigeo no puede superar el semieje mayor")
    if rp < r_body:
        raise _fail(ControlStatus.INCONSISTENT, "el perigeo queda bajo la superficie")
    ctx = make_context()
    ra = ctx.subtract(ctx.multiply(2, a), rp)
    return ApogeeFromSemimajor(ra, ctx.subtract(ra, r_body), ctx.divide(ctx.subtract(ra, rp), ctx.add(ra, rp)))


@dataclass(frozen=True)
class EllipseFromApsisAltitudes:
    apogee_altitude_km: Decimal
    perigee_altitude_km: Decimal
    semimajor_km: Decimal
    eccentricity: Decimal


def ellipse_from_apsis_altitude_sum_and_difference(*, altitude_sum_km: object, altitude_difference_km: object,
                                                   body_radius_km: object) -> EllipseFromApsisAltitudes:
    """Elipse a partir de S = h_a + h_p y Δ = h_a − h_p (alturas sobre la superficie).

    h_a = (S + Δ)/2, h_p = (S − Δ)/2, a = R + S/2, e = (r_a − r_p)/(r_a + r_p) = Δ/(2R + S).
    Exige 0 ≤ Δ ≤ S (perigeo no bajo la superficie)."""
    total = _pos(altitude_sum_km, "h_a + h_p")
    diff = _dec(altitude_difference_km, "h_a − h_p")
    r_body = _pos(body_radius_km, "R")
    if diff < 0 or diff > total:
        raise _fail(ControlStatus.INVALID, "0 ≤ h_a − h_p ≤ h_a + h_p")
    ctx = make_context()
    ha = ctx.divide(ctx.add(total, diff), 2)
    hp = ctx.divide(ctx.subtract(total, diff), 2)
    a = ctx.add(r_body, ctx.divide(total, 2))
    e = ctx.divide(diff, ctx.add(ctx.multiply(2, r_body), total))
    return EllipseFromApsisAltitudes(ha, hp, a, e)


def subsatellite_drift_deg_per_solar_day(*, period_s: object) -> Decimal:
    """Deriva del punto subsatélite de una órbita circular ecuatorial progresiva de periodo T,
    en grados por día solar: 360·(86 400/T) − 360·(86 400/T_sidéreo). Negativa = hacia el oeste."""
    t = _pos(period_s, "T")
    ctx = make_context()
    sat = ctx.multiply(360, ctx.divide(SOLAR_DAY_S, t))
    earth = ctx.multiply(360, ctx.divide(SOLAR_DAY_S, SIDEREAL_DAY_S))
    return ctx.subtract(sat, earth)


@dataclass(frozen=True)
class VisibilityArc:
    half_angle_deg: Decimal
    west_longitude_deg: Decimal
    east_longitude_deg: Decimal


def _wrap180(x: Decimal) -> Decimal:
    ctx = make_context()
    y = ctx.remainder(ctx.add(x, 180), 360)
    if y < 0:
        y = ctx.add(y, 360)
    return ctx.subtract(y, 180)


def geostationary_visibility_arc(*, satellite_longitude_deg: object, body_radius_km: object,
                                 min_elevation_deg: object = 0, orbit_radius_km: object = None) -> VisibilityArc:
    """Arco del ecuador desde el que se ve un satélite geoestacionario con elevación ≥ ε:
    semiángulo central λ = arccos(R·cos ε / r) − ε; extremos λ_sat ± λ (longitudes en
    (−180°, 180°], este positivo). r por defecto = radio geoestacionario del motor."""
    lon = _dec(satellite_longitude_deg, "longitud")
    r_body = _pos(body_radius_km, "R")
    eps = _dec(min_elevation_deg, "ε")
    r = geostationary_radius_km() if orbit_radius_km is None else _pos(orbit_radius_km, "r")
    if not (0 <= eps < 90):
        raise _fail(ControlStatus.INVALID, "0 ≤ ε < 90°")
    if r <= r_body:
        raise _fail(ControlStatus.INCONSISTENT, "la órbita queda bajo la superficie")
    ctx = make_context()
    lam = ctx.subtract(_deg(decimal_acos(ctx.divide(ctx.multiply(r_body, decimal_cos(_rad(eps))), r))), eps)
    return VisibilityArc(lam, _wrap180(ctx.subtract(lon, lam)), _wrap180(ctx.add(lon, lam)))


@dataclass(frozen=True)
class GeoLookAngles:
    elevation_deg: Decimal
    azimuth_deg: Decimal
    range_km: Decimal
    central_angle_deg: Decimal


def geostationary_look_angles(*, station_latitude_deg: object, station_longitude_deg: object,
                              satellite_longitude_deg: object, body_radius_km: object,
                              orbit_altitude_km: object) -> GeoLookAngles:
    """Elevación, acimut (desde el norte, por el este) y distancia a un satélite geoestacionario
    desde una estación en Tierra esférica (altura de la estación nula):
    cos γ = cos φ·cos Δλ, El = atan((cos γ − R/r)/sin γ), d = √(R² + r² − 2Rr cos γ),
    Az desde el triángulo esférico estación–subsatélite–polo. Satélite bajo el horizonte → UNSUPPORTED."""
    phi = _dec(station_latitude_deg, "latitud")
    lon_e = _dec(station_longitude_deg, "longitud estación")
    lon_s = _dec(satellite_longitude_deg, "longitud satélite")
    r_body = _pos(body_radius_km, "R")
    h = _pos(orbit_altitude_km, "h")
    if not (-90 < phi < 90):
        raise _fail(ControlStatus.INVALID, "−90° < φ < 90°")
    ctx = make_context()
    r = ctx.add(r_body, h)
    dl = _wrap180(ctx.subtract(lon_s, lon_e))
    cg = ctx.multiply(decimal_cos(_rad(phi)), decimal_cos(_rad(dl)))
    if cg >= 1:
        raise _fail(ControlStatus.UNSUPPORTED, "estación en el punto subsatélite (acimut indefinido)")
    sg = ctx.sqrt(ctx.subtract(1, ctx.multiply(cg, cg)))
    num = ctx.subtract(cg, ctx.divide(r_body, r))
    if num < 0:
        raise _fail(ControlStatus.UNSUPPORTED, "el satélite está bajo el horizonte de la estación")
    el = _deg(decimal_atan(ctx.divide(num, sg)))
    d = ctx.sqrt(ctx.subtract(ctx.add(ctx.multiply(r_body, r_body), ctx.multiply(r, r)),
                              ctx.multiply(ctx.multiply(2, ctx.multiply(r_body, r)), cg)))
    # Acimut: ángulo en la estación del triángulo esférico con el polo norte.
    # sin A = sin Δλ / sin γ ; cos A = (−sin φ cos γ) / (cos φ sin γ) (lado del subsatélite en el ecuador).
    sa = ctx.divide(decimal_sin(_rad(dl)), sg)
    ca = ctx.divide(ctx.minus(ctx.multiply(decimal_sin(_rad(phi)), cg)), ctx.multiply(decimal_cos(_rad(phi)), sg))
    az = _deg(decimal_acos(max(min(ca, _D(1)), _D(-1))))
    if sa < 0:
        az = ctx.subtract(360, az)
    return GeoLookAngles(el, az, d, _deg(decimal_acos(cg)))


def max_doppler_at_horizon_hz(*, altitude_km: object, frequency_ghz: object, body_radius_km: object,
                              mu_km3_s2: object = None) -> Decimal:
    """Doppler máximo de una órbita circular vista desde una estación en su plano, al salir por
    el horizonte (ε = 0): v_r = v·R/r con v = √(μ/r); Δf = f·v_r/c (positivo al acercarse).
    Sin rotación terrestre ni corrección relativista."""
    h = _pos(altitude_km, "h")
    f = _pos(frequency_ghz, "f")
    r_body = _pos(body_radius_km, "R")
    mu = MU_EARTH_KM3_S2 if mu_km3_s2 is None else _pos(mu_km3_s2, "μ")
    ctx = make_context()
    r = ctx.add(r_body, h)
    v_km_s = ctx.sqrt(ctx.divide(mu, r))
    vr_m_s = ctx.multiply(ctx.multiply(v_km_s, ctx.divide(r_body, r)), 1000)
    return ctx.divide(ctx.multiply(ctx.multiply(f, _D("1E9")), vr_m_s), SPEED_OF_LIGHT_M_S)


@dataclass(frozen=True)
class GtoInjection:
    inclination_deg: Decimal
    apogee_speed_km_s: Decimal
    geo_speed_km_s: Decimal
    delta_v_km_s: Decimal


def gto_apogee_injection_delta_v(*, launch_latitude_deg: object, launch_azimuth_deg: object,
                                 perigee_altitude_km: object, body_radius_km: object,
                                 apogee_radius_km: object = None, mu_km3_s2: object = None) -> GtoInjection:
    """Δv mínimo en el apogeo de una GTO para circularizar en la órbita geoestacionaria y anular
    la inclinación en un solo impulso. Inclinación de lanzamiento directo: cos i = cos φ·sin Az.
    Δv = √(v_a² + v_GEO² − 2 v_a v_GEO cos i). Apogeo por defecto = radio geoestacionario."""
    phi = _dec(launch_latitude_deg, "latitud")
    az = _dec(launch_azimuth_deg, "acimut")
    hp = _pos(perigee_altitude_km, "h perigeo")
    r_body = _pos(body_radius_km, "R")
    mu = MU_EARTH_KM3_S2 if mu_km3_s2 is None else _pos(mu_km3_s2, "μ")
    ra = geostationary_radius_km(mu) if apogee_radius_km is None else _pos(apogee_radius_km, "r apogeo")
    if not (-90 < phi < 90) or not (0 <= az < 360):
        raise _fail(ControlStatus.INVALID, "−90° < φ < 90° y 0 ≤ Az < 360°")
    ctx = make_context()
    ci = ctx.multiply(decimal_cos(_rad(phi)), decimal_sin(_rad(az)))
    if ci <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "acimut retrógrado u oeste: no se modela")
    inc = _deg(decimal_acos(min(ci, _D(1))))
    rp = ctx.add(r_body, hp)
    if rp >= ra:
        raise _fail(ControlStatus.INVALID, "el perigeo debe estar por debajo del apogeo")
    a = ctx.divide(ctx.add(rp, ra), 2)
    va = ctx.sqrt(ctx.multiply(mu, ctx.subtract(ctx.divide(2, ra), ctx.divide(1, a))))
    vg = ctx.sqrt(ctx.divide(mu, ra))
    dv = ctx.sqrt(ctx.subtract(ctx.add(ctx.multiply(va, va), ctx.multiply(vg, vg)),
                               ctx.multiply(ctx.multiply(2, ctx.multiply(va, vg)), ci)))
    return GtoInjection(inc, va, vg, dv)
