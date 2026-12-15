"""Constelaciones de Walker, parseo TLE y propagacion secular.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.orbital.orbit_state import j2_rates
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _dec, _dot, _fail, _pos, _unit


@dataclass(frozen=True)
class WalkerSatellite:
    index: int
    plane: int
    slot_in_plane: int
    a_m: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    mean_anomaly_rad: Decimal

def walker_constellation(*, total_satellites: int, num_planes: int, altitude_m: object,
                         inclination_rad: object, pattern: str, phasing: int,
                         body_radius_m: object) -> tuple:
    """Constelación de Walker T/P/S (T total, P planos, S por plano = T/P, F = phasing):
    ΔΩ = 2π/P (delta) o π/P (estrella, planos sobre 180°); M0(p,s) = 2πs/S + F·2πp/T.
    Circular a la altitud dada. Devuelve los elementos por satélite."""
    for label, val in (("total", total_satellites), ("planos", num_planes),
                       ("phasing", phasing)):
        if isinstance(val, bool) or not isinstance(val, int):
            raise _fail(ControlStatus.INVALID, f"{label}: entero")
    if pattern not in ("delta", "star"):
        raise _fail(ControlStatus.INVALID, "pattern: 'delta' o 'star'")
    if num_planes < 1 or total_satellites < num_planes or total_satellites % num_planes:
        raise _fail(ControlStatus.INVALID, "T debe ser múltiplo de P y ≥ P")
    if not (0 <= phasing < num_planes):
        raise _fail(ControlStatus.INVALID, "F en [0, P)")
    alt = _pos(altitude_m, "altitud")
    rb = _pos(body_radius_m, "radio del cuerpo")
    inc = _dec(inclination_rad, "inclinación")
    ctx = make_context()
    if inc < 0 or inc > decimal_pi():
        raise _fail(ControlStatus.INVALID, "inclinación en [0, π]")
    per_plane = total_satellites // num_planes
    a = ctx.add(rb, alt)
    span = decimal_pi() if pattern == "star" else ctx.multiply(2, decimal_pi())
    draan = ctx.divide(span, num_planes)
    sats = []
    idx = 0
    for p in range(num_planes):
        for s in range(per_plane):
            m0 = ctx.add(ctx.divide(ctx.multiply(ctx.multiply(2, decimal_pi()), s), per_plane),
                         ctx.divide(ctx.multiply(ctx.multiply(
                             ctx.multiply(2, decimal_pi()), phasing), p), total_satellites))
            sats.append(WalkerSatellite(idx, p, s, a, inc, ctx.multiply(draan, p),
                                        ctx.remainder(m0, ctx.multiply(2, decimal_pi()))))
            idx += 1
    return tuple(sats)

def walker_satellite_position_m(sat: WalkerSatellite) -> tuple:
    """Posición ECI de un satélite Walker circular en el epoch (M = M0, selección ω=0)."""
    ctx = make_context()
    r = sat.a_m
    u = sat.mean_anomaly_rad
    co, so = decimal_cos(sat.raan_rad), decimal_sin(sat.raan_rad)
    ci, si = decimal_cos(sat.inclination_rad), decimal_sin(sat.inclination_rad)
    cu, su = decimal_cos(u), decimal_sin(u)
    return (
        ctx.multiply(r, ctx.subtract(ctx.multiply(co, cu),
                                     ctx.multiply(ctx.multiply(so, su), ci))),
        ctx.multiply(r, ctx.add(ctx.multiply(so, cu),
                                ctx.multiply(ctx.multiply(co, su), ci))),
        ctx.multiply(r, ctx.multiply(su, si)),
    )

def walker_coverage_fraction(satellites: tuple, *, altitude_m: object,
                             body_radius_m: object, min_elevation_rad: object,
                             latitude_step_deg: object = 5,
                             longitude_step_deg: object = 5) -> Decimal:
    """Fracción muestreada de la esfera cubierta en el epoch (instantánea): rejilla
    lat/lon inercial con el paso dado; un punto está cubierto si algún satélite está a
    ángulo central ≤ λmax (de ``ground.coverage`` para la elevación mínima)."""
    from academic_core.domain.circuits.orbital.ground import coverage as _coverage
    alt = _pos(altitude_m, "altitud")
    rb = _pos(body_radius_m, "radio")
    elev = _dec(min_elevation_rad, "elevación mínima")
    lat_step = _pos(latitude_step_deg, "paso de latitud")
    lon_step = _pos(longitude_step_deg, "paso de longitud")
    ctx = make_context()
    lam_max = _coverage(alt, elev, rb).central_angle_rad
    cos_lam = decimal_cos(lam_max)
    sat_units = []
    for sat in satellites:
        pos = walker_satellite_position_m(sat)
        sat_units.append(_unit(ctx, pos, "satélite"))
    deg = ctx.divide(decimal_pi(), 180)
    n_lat = int(ctx.divide(_D(160), lat_step)) + 1
    n_lon = int(ctx.divide(_D(360), lon_step))
    covered = total = 0
    for ilat in range(n_lat):
        lat_deg = ctx.add(_D(-80), ctx.multiply(_D(ilat), lat_step))
        if lat_deg > 80:
            break
        lat = ctx.multiply(lat_deg, deg)
        clat, slat = decimal_cos(lat), decimal_sin(lat)
        for ilon in range(n_lon):
            lon = ctx.multiply(ctx.multiply(_D(ilon), lon_step), deg)
            point = (ctx.multiply(clat, decimal_cos(lon)),
                     ctx.multiply(clat, decimal_sin(lon)), slat)
            total += 1
            if any(_dot(ctx, point, s) >= cos_lam for s in sat_units):
                covered += 1
    if total == 0:
        raise _fail(ControlStatus.INVALID, "rejilla vacía")
    return ctx.divide(_D(covered), total)

@dataclass(frozen=True)
class TleElements:
    epoch_julian_date: Decimal
    epoch_year: int
    mean_motion_rev_day: Decimal
    eccentricity: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    arg_perigee_rad: Decimal
    mean_anomaly_rad: Decimal
    bstar_1_per_earth_radius: Decimal

def _jdn(year: int, month: int, day: int) -> int:
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045

def _parse_bstar(field: str) -> Decimal:
    f = field.strip()
    if not f:
        return _D(0)
    exp_marker = len(f) - 2
    mantissa_digits = f[:exp_marker].replace(".", "").replace("+", "").replace("-", "")
    sign = _D(-1) if f.startswith("-") else _D(1)
    exponent = int(f[exp_marker:exp_marker + 2])
    ctx = make_context()
    return ctx.multiply(sign, ctx.multiply(
        _D(int(mantissa_digits)) / _D(100000), ctx.power(_D(10), exponent)))

def parse_tle(line1: str, line2: str) -> TleElements:
    """Parseo TLE por columnas estándar (epoch, movimiento medio, e, i, Ω, ω, M, Bstar).
    Bstar: notación implícita ±0.ddddd×10^±e. Año de 2 dígitos: 57–99 → 19xx, 00–56 → 20xx."""
    if len(line1) < 61 or len(line2) < 63:
        raise _fail(ControlStatus.INVALID, "líneas TLE demasiado cortas")
    ctx = make_context()
    deg2rad = ctx.divide(decimal_pi(), 180)
    year2 = int(line1[18:20])
    year = 1900 + year2 if year2 >= 57 else 2000 + year2
    doy = _D(line1[20:32].strip())
    epoch_jd = _D(_jdn(year, 1, 1)) - _D("0.5") + (doy - 1)
    ecc = _D("0." + line2[26:33].strip())
    return TleElements(
        epoch_julian_date=epoch_jd,
        epoch_year=year,
        mean_motion_rev_day=_D(line2[52:63].strip()),
        eccentricity=ecc,
        inclination_rad=ctx.multiply(_D(line2[8:16].strip()), deg2rad),
        raan_rad=ctx.multiply(_D(line2[17:25].strip()), deg2rad),
        arg_perigee_rad=ctx.multiply(_D(line2[34:42].strip()), deg2rad),
        mean_anomaly_rad=ctx.multiply(_D(line2[43:51].strip()), deg2rad),
        bstar_1_per_earth_radius=_parse_bstar(line1[53:61]),
    )

@dataclass(frozen=True)
class SecularElements:
    """Elementos tras propagación secular J2 (SGP4-lite): a de Kepler del movimiento
    medio del TLE, Ω/ω por tasas seculares de primer orden (``j2_rates``), M a ritmo
    kepleriano. Sin cortoperiódicos, sin arrastre (Bstar no aplicado), sin resonancia."""
    a_m: Decimal
    eccentricity: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    arg_perigee_rad: Decimal
    mean_anomaly_rad: Decimal

def _cbrt(x: Decimal) -> Decimal:
    """Raíz cúbica real: potencia fraccionaria Decimal + Newton sobre |x| (12 pasos)."""
    ctx = make_context()
    if x == 0:
        return _D(0)
    ax = ctx.abs(x)
    y = ctx.power(ax, _D("0.3333333333333333333333333333333333333333333333333333"))
    for _ in range(12):
        y = ctx.divide(ctx.add(ctx.multiply(2, y), ctx.divide(ax, ctx.multiply(y, y))), 3)
    return y if x > 0 else ctx.minus(y)

def tle_secular_propagate(tle: TleElements, *, dt_s: object, mu_m3_s2: object,
                          j2: object, body_radius_m: object) -> SecularElements:
    """Secular J2 sobre los elementos medios del TLE (ver ``SecularElements``)."""
    dt = _dec(dt_s, "dt")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    n_rev_day = _pos(tle.mean_motion_rev_day, "movimiento medio")
    n = ctx.divide(ctx.multiply(ctx.multiply(2, decimal_pi()), n_rev_day), 86400)
    a = _cbrt(ctx.divide(mu, ctx.multiply(n, n)))
    rates = j2_rates(a, tle.eccentricity, tle.inclination_rad, mu,
                     _pos(body_radius_m, "radio"), _pos(j2, "J2"))
    deg2rad = ctx.divide(decimal_pi(), 180)
    days = ctx.divide(dt, 86400)
    two_pi = ctx.multiply(2, decimal_pi())

    def wrap(x: Decimal) -> Decimal:
        y = ctx.remainder(x, two_pi)
        return ctx.add(y, two_pi) if y < 0 else y

    raan = wrap(ctx.add(tle.raan_rad, ctx.multiply(
        ctx.multiply(rates.raan_rate_deg_day, deg2rad), days)))
    argp = wrap(ctx.add(tle.arg_perigee_rad, ctx.multiply(
        ctx.multiply(rates.perigee_rate_deg_day, deg2rad), days)))
    mean_anom = wrap(ctx.add(tle.mean_anomaly_rad, ctx.multiply(n, dt)))
    return SecularElements(a, tle.eccentricity, tle.inclination_rad, raan, argp, mean_anom)

def sgp4_propagate_tle_lines(*, line1: str, line2: str, dt_s: object,
                             whichconst: str = "wgs72"):
    """SGP4 desde las dos líneas TLE en texto (parseo + propagación del motor)."""
    from academic_core.domain.circuits.orbital.sgp4 import sgp4_propagate_tle

    return sgp4_propagate_tle(parse_tle(line1, line2), dt_s=dt_s,
                              whichconst=whichconst)
