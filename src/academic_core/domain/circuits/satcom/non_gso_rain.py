"""Estadística de lluvia a largo plazo en trayectos no GSO, P.618-14 §8 (``ae-non-gso-rain/1``).

P.618-14 §8, pasos a)-f): se divide el margen operativo de elevaciones en incrementos; para cada
incremento se toma el % de tiempo con el satélite visible en él (dato: distribución temporal de la
elevación), se halla el % de tiempo en que se excede el nivel de degradación a esa elevación, se
multiplican ambos y se divide por 100, y se suman los resultados.

Lo que §8 no fija y este motor declara como supuesto (es lo que hace la hoja de validación oficial
«P.618-14 A_Rain (non-GSO)» del ITU-R SG3; ver la documentación de validación):

* la elevación de cada incremento es su punto medio;
* el producto de e) usa el % visible tal cual (dato c), sin renormalizar): el tiempo con el satélite
  bajo la elevación mínima operativa no suma excedencia. Se devuelve también, como informativo, la
  distribución renormalizada a 100 % sobre los incrementos operativos (límite inferior ≥ elevación
  mínima); un incremento que cruza el límite es UNSUPPORTED (ambiguo);
* el nivel de degradación es el margen del sistema en el cénit corregido por la pérdida en espacio
  libre: M(θ) = M_cénit − 20·log10(R(θ)/h), con R(θ) el alcance oblicuo sobre una Tierra esférica
  de radio ``earth_radius_km`` (por defecto el semieje WGS 84, 6378,137 km):
  R = √((Re + h)² − (Re·cos θ)²) − Re·sin θ;
* el % excedido es la p de P.618-14 §2.2.1.1 (ec. 8) con A_p(θ) = M(θ), invertida por bisección
  en log10 p dentro de [0,001 %, 5 %] — el dominio del método. Si M(θ) queda fuera de
  [A_5 %, A_0,001 %] el resultado es UNSUPPORTED (el método no da esa p); se supone A_p
  decreciente en p en ese intervalo (forma de la ec. 8; se comprueba en los extremos y el
  residuo final, no se demuestra).

h_R, R0,01 y h_s salen de la cadena ya validada ``rain_attenuation_at_location`` (mapas oficiales).

Diversidad de trayecto entre satélites (último párrafo de §8): ``non_gso_constellation_rain_availability``
toma, en cada instante, el satélite visible de mayor elevación, como permite el texto («an approximate
calculation can be made assuming that the spacecraft with the highest elevation angle is being used»),
construye la distribución de esa elevación y aplica el mismo cálculo. **Sin caso oficial.**
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_log10, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.satcom.itu_grid import _dec
from academic_core.domain.circuits.satcom.look_angles import WGS84_A_KM
from academic_core.domain.circuits.satcom.propagation import slant_path_rain_attenuation
from academic_core.domain.circuits.satcom.rain_location import rain_attenuation_at_location

ENGINE_VERSION = "ae-non-gso-rain/1"

_D = Decimal
_P_MIN = _D("0.001")
_P_MAX = _D(5)
_BISECTION_STEPS = 200            # anchura inicial < 4 décadas → 2^-200·4 ≪ 1E-50
_LEVEL_RESIDUAL_DB = _D("1E-30")  # residuo admitido |A_p − M| tras la bisección (fail-closed)


@dataclass(frozen=True)
class NonGsoIncrement:
    low_deg: Decimal
    high_deg: Decimal
    visible_percent: Decimal          # dato: % de tiempo en el incremento
    normalized_percent: Decimal       # informativo: renormalizado sobre los incrementos operativos
    elevation_deg: Decimal            # punto medio
    slant_range_km: Decimal
    level_db: Decimal                 # margen ajustado a esa elevación
    exceedance_percent: Decimal       # P(A > nivel | θ)
    contribution_percent: Decimal     # % visible (dato c) · excedido / 100, paso e)


@dataclass(frozen=True)
class NonGsoRainAvailability:
    station_height_km: Decimal
    rain_height_km: Decimal
    r001_mm_h: Decimal
    increments: tuple                 # NonGsoIncrement de los incrementos operativos
    exceedance_percent: Decimal       # suma de f)
    availability_percent: Decimal     # 100 − excedido


def spherical_slant_range_km(*, elevation_deg: object, orbital_altitude_km: object,
                             earth_radius_km: object = WGS84_A_KM) -> Decimal:
    """Alcance oblicuo estación–satélite sobre Tierra esférica: √((Re+h)² − (Re·cos θ)²) − Re·sin θ."""
    th = _dec(elevation_deg, "elevación")
    h = _dec(orbital_altitude_km, "altitud orbital")
    re = _dec(earth_radius_km, "radio terrestre")
    if th < 0 or th > 90:
        raise ControlError(ControlStatus.INVALID, "elevación fuera de [0°, 90°]")
    if h <= 0 or re <= 0:
        raise ControlError(ControlStatus.INVALID, "altitud orbital y radio deben ser positivos")
    ctx = make_context()
    rad = ctx.divide(ctx.multiply(th, decimal_pi()), 180)
    rc = ctx.multiply(re, decimal_cos(rad))
    rh = ctx.add(re, h)
    return ctx.subtract(ctx.sqrt(ctx.subtract(ctx.multiply(rh, rh), ctx.multiply(rc, rc))),
                        ctx.multiply(re, decimal_sin(rad)))


def _exceedance_for_level(level: Decimal, attenuation_at) -> Decimal:
    """p (%) con A_p = nivel, bisección en log10 p sobre [0,001, 5] (ver supuestos del módulo)."""
    ctx = make_context()
    a_lo, a_hi = attenuation_at(_P_MIN), attenuation_at(_P_MAX)
    if a_lo is None:                       # h_R ≤ h_s: atenuación nula para todo p
        if level > 0:
            return _D(0)
        raise ControlError(ControlStatus.UNSUPPORTED, "nivel ≤ 0 dB con atenuación nula: p no definida")
    if not a_lo >= level >= a_hi:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           f"nivel {level} dB fuera de [A_5% = {a_hi}, A_0,001% = {a_lo}]: "
                           "la p excedida queda fuera del dominio de P.618-14 (0,001 %-5 %)")
    lo, hi = decimal_log10(_P_MIN), decimal_log10(_P_MAX)
    for _ in range(_BISECTION_STEPS):
        mid = ctx.divide(ctx.add(lo, hi), 2)
        if attenuation_at(ctx.power(_D(10), mid)) > level:
            lo = mid
        else:
            hi = mid
    p = ctx.power(_D(10), ctx.divide(ctx.add(lo, hi), 2))
    residual = abs(ctx.subtract(attenuation_at(p), level))
    if residual > _LEVEL_RESIDUAL_DB:
        raise ControlError(ControlStatus.INCONSISTENT,
                           f"la bisección no cierra |A_p − nivel| = {residual} dB (¿A_p no monótona?)")
    return p


def non_gso_rain_availability(*, latitude_deg: object, longitude_deg: object, frequency_ghz: object,
                              tilt_deg: object, orbital_altitude_km: object, zenith_margin_db: object,
                              minimum_elevation_deg: object, elevation_distribution: tuple,
                              mt_grids: tuple, temperature_monthly_grids: tuple,
                              topo_grid=None, station_height_km: object = None,
                              earth_radius_km: object = WGS84_A_KM) -> NonGsoRainAvailability:
    """P.618-14 §8 para un satélite no GSO, con ``elevation_distribution`` = ((θ_inf, θ_sup, % visible), …)."""
    h = _dec(orbital_altitude_km, "altitud orbital")
    m0 = _dec(zenith_margin_db, "margen en el cénit")
    th_min = _dec(minimum_elevation_deg, "elevación mínima operativa")
    if not elevation_distribution:
        raise ControlError(ControlStatus.INVALID, "distribución de elevaciones vacía")
    rows = []
    for item in elevation_distribution:
        if len(item) != 3:
            raise ControlError(ControlStatus.INVALID, "cada incremento es (θ_inf, θ_sup, % visible)")
        lo, hi, pct = (_dec(item[0], "θ_inf"), _dec(item[1], "θ_sup"), _dec(item[2], "% visible"))
        if not 0 <= lo < hi <= 90 or pct < 0:
            raise ControlError(ControlStatus.INVALID, "incremento con 0 ≤ θ_inf < θ_sup ≤ 90 y % ≥ 0")
        if lo < th_min < hi:
            raise ControlError(ControlStatus.UNSUPPORTED, "incremento que cruza la elevación mínima: ambiguo")
        rows.append((lo, hi, pct))
    ctx = make_context()
    operational = [r for r in rows if r[0] >= th_min]
    total = sum((r[2] for r in operational), _D(0))
    if not operational or total <= 0:
        raise ControlError(ControlStatus.INVALID, "sin tiempo visible en el margen operativo")
    base = rain_attenuation_at_location(latitude_deg=latitude_deg, longitude_deg=longitude_deg,
                                        frequency_ghz=frequency_ghz, elevation_deg=_D(90), tilt_deg=tilt_deg,
                                        percentage=_D("0.01"), mt_grids=mt_grids,
                                        temperature_monthly_grids=temperature_monthly_grids,
                                        topo_grid=topo_grid, station_height_km=station_height_km)
    increments = []
    exceeded = _D(0)
    for lo, hi, pct in operational:
        th = ctx.divide(ctx.add(lo, hi), 2)
        rng = spherical_slant_range_km(elevation_deg=th, orbital_altitude_km=h, earth_radius_km=earth_radius_km)
        level = ctx.subtract(m0, ctx.multiply(20, decimal_log10(ctx.divide(rng, h))))

        def attenuation_at(p, th=th):
            att = slant_path_rain_attenuation(latitude_deg=_dec(latitude_deg, "latitud"),
                                              station_height_km=base.station_height_km,
                                              frequency_ghz=frequency_ghz, elevation_deg=th, tilt_deg=tilt_deg,
                                              percentage=p, rain_height_km=base.rain_height_km,
                                              r001_mm_h=base.r001_mm_h)
            return None if att.zero_reason else att.attenuation_db

        p = _exceedance_for_level(level, attenuation_at)
        norm = ctx.divide(ctx.multiply(100, pct), total)
        contribution = ctx.divide(ctx.multiply(pct, p), 100)
        exceeded = ctx.add(exceeded, contribution)
        increments.append(NonGsoIncrement(lo, hi, pct, norm, th, rng, level, p, contribution))
    return NonGsoRainAvailability(base.station_height_km, base.rain_height_km, base.r001_mm_h,
                                  tuple(increments), exceeded, ctx.subtract(100, exceeded))


def elevation_distribution_from_samples(*, elevation_samples: tuple, increment_deg: object = 1) -> tuple:
    """Distribución temporal de la elevación (§8 c) a partir de muestras equiespaciadas en el tiempo.

    Cada muestra es la elevación (°) del satélite en ese instante, o ``None`` si no es visible
    (también cuenta como no visible una elevación < 0). Devuelve ((θ_inf, θ_sup, % del tiempo), …)
    con incrementos [k·w, (k+1)·w) hasta 90° (90° exacto cae en el último). El % es sobre el total de
    muestras, de modo que el tiempo sin visibilidad no suma a ningún incremento.
    """
    w = _dec(increment_deg, "anchura del incremento")
    ctx = make_context()
    if w <= 0 or ctx.remainder(_D(90), w) != 0:
        raise ControlError(ControlStatus.INVALID, "la anchura del incremento debe ser > 0 y dividir 90°")
    if not elevation_samples:
        raise ControlError(ControlStatus.INVALID, "sin muestras de elevación")
    n_bins = int(ctx.divide(_D(90), w))
    counts = [0] * n_bins
    for s in elevation_samples:
        if s is None:
            continue
        th = _dec(s, "elevación de la muestra")
        if th > 90:
            raise ControlError(ControlStatus.INVALID, "elevación de muestra > 90°")
        if th < 0:
            continue
        k = min(int(ctx.divide_int(th, w)), n_bins - 1)
        counts[k] += 1
    total = _D(len(elevation_samples))
    return tuple((ctx.multiply(k, w), ctx.multiply(k + 1, w), ctx.divide(ctx.multiply(100, c), total))
                 for k, c in enumerate(counts))


def highest_elevation_samples(*, satellite_samples: tuple) -> tuple:
    """§8, constelaciones con diversidad de trayecto: «assuming that the spacecraft with the highest
    elevation angle is being used». ``satellite_samples`` = una serie por satélite, todas con las mismas
    marcas de tiempo; devuelve la serie de la mayor elevación visible (``None`` si ninguno lo es)."""
    if not satellite_samples:
        raise ControlError(ControlStatus.INVALID, "sin satélites")
    lengths = {len(series) for series in satellite_samples}
    if len(lengths) != 1:
        raise ControlError(ControlStatus.INVALID, "todas las series deben tener las mismas muestras")
    out = []
    for instant in zip(*satellite_samples):
        visible = [_dec(v, "elevación") for v in instant if v is not None]
        visible = [v for v in visible if v >= 0]
        out.append(max(visible) if visible else None)
    return tuple(out)


def non_gso_constellation_rain_availability(*, satellite_samples: tuple, increment_deg: object = 1,
                                            **link) -> NonGsoRainAvailability:
    """§8 con diversidad de trayecto entre satélites: distribución de la mayor elevación visible en cada
    instante y, con ella, ``non_gso_rain_availability`` (``link``: el resto de sus argumentos). Es el
    cálculo «aproximado» que permite el texto; sin caso oficial (la hoja de la UIT solo trae un satélite)."""
    dist = elevation_distribution_from_samples(
        elevation_samples=highest_elevation_samples(satellite_samples=satellite_samples),
        increment_deg=increment_deg)
    return non_gso_rain_availability(elevation_distribution=dist, **link)
