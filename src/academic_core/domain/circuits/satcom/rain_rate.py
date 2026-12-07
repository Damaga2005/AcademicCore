"""Intensidad de lluvia superada un p % del año medio, Rec. ITU-R P.837-7 Anexo 1 (``ae-rain-rate/1``).

Entradas: las doce lluvias totales mensuales medias MT_ii (mm) y las doce temperaturas medias
mensuales en superficie T_ii (en K o en °C), que el Anexo 1 (pasos 2 y 3) toma de datos locales
fiables a largo plazo o, en su defecto, de los mapas de P.837-7 y P.1510. Con los mapas (descargados
y verificados por ``infrastructure.itu_maps``) ``rain_rate_at_location`` hace el método desde lat/lon.

Pasos 4-8: t_ii (°C); r_ii = 0,5874·e^(0,0883·t_ii) si t_ii ≥ 0 y 0,5874 si no (ec. 1);
P0_ii = 100·MT_ii/(24·N_ii·r_ii) (ec. 2), con P0_ii ≤ 70 % y entonces r_ii = 100·MT_ii/(70·24·N_ii)
(paso 6b); P0_anual = Σ N_ii·P0_ii / 365,25 (ec. 3); si p > P0_anual, R_p = 0; si no, R_p es la raíz
de P(R > R_p) = p con P(R > R) = Σ N_ii·P0_ii·Q((ln R + 0,7938 − ln r_ii)/1,26) / 365,25 (ecs. 4-5).

La Recomendación acepta cualquier R con |P/p − 1| < 1E-5 (paso 8); el motor resuelve mucho más
fino (Newton en ln R salvaguardado por bisección, hasta |Δ ln R| < 1E-40), así que su R_p es único al nivel de 50 cifras.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import q_function
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi as _pi, make_context

ENGINE_VERSION = "ae-rain-rate/1"

_D = Decimal
DAYS_IN_MONTH = tuple(_D(x) for x in ("31", "28.25", "31", "30", "31", "30", "31", "31", "30", "31", "30", "31"))
_YEAR_DAYS = _D("365.25")
_KELVIN = _D("273.15")


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _twelve(values: object, label: str) -> tuple:
    if not isinstance(values, (tuple, list)) or len(values) != 12:
        raise _fail(ControlStatus.INVALID, f"{label}: doce valores mensuales (enero…diciembre)")
    return tuple(_dec(v, f"{label}[{i + 1}]") for i, v in enumerate(values))


@dataclass(frozen=True)
class MonthlyRainParameters:
    temperature_c: tuple
    r_mm_h: tuple
    p0_percent: tuple
    p0_annual_percent: Decimal


@dataclass(frozen=True)
class RainRate:
    parameters: MonthlyRainParameters
    probability_percent: Decimal
    rain_rate_mm_h: Decimal


def monthly_rain_parameters(*, monthly_total_mm: object, monthly_temperature_k: object = None,
                            monthly_temperature_c: object = None) -> MonthlyRainParameters:
    """Pasos 4-7 del Anexo 1: t_ii, r_ii, P0_ii y P0_anual. T en K **o** en °C (uno de los dos)."""
    mt = _twelve(monthly_total_mm, "MT")
    if (monthly_temperature_k is None) == (monthly_temperature_c is None):
        raise _fail(ControlStatus.INVALID, "da la temperatura mensual en K o en °C (exactamente una)")
    ctx = make_context()
    if monthly_temperature_k is not None:
        tk = _twelve(monthly_temperature_k, "T (K)")
        if any(t <= 0 for t in tk):
            raise _fail(ControlStatus.INVALID, "T (K) > 0")
        tc = tuple(ctx.subtract(t, _KELVIN) for t in tk)
    else:
        tc = _twelve(monthly_temperature_c, "T (°C)")
        if any(t <= ctx.minus(_KELVIN) for t in tc):
            raise _fail(ControlStatus.INVALID, "T (°C) > −273,15")
    if any(m < 0 for m in mt):
        raise _fail(ControlStatus.INVALID, "MT ≥ 0 mm")
    rs, p0s = [], []
    for m, t, n in zip(mt, tc, DAYS_IN_MONTH):
        r = ctx.multiply(_D("0.5874"), ctx.exp(ctx.multiply(_D("0.0883"), t))) if t >= 0 else _D("0.5874")
        p0 = ctx.divide(ctx.multiply(100, m), ctx.multiply(ctx.multiply(24, n), r))
        if p0 > 70:
            p0 = _D(70)
            r = ctx.divide(ctx.multiply(100, m), ctx.multiply(ctx.multiply(70, 24), n))
        rs.append(r)
        p0s.append(p0)
    annual = ctx.divide(sum((ctx.multiply(n, p) for n, p in zip(DAYS_IN_MONTH, p0s)), _D(0)), _YEAR_DAYS)
    return MonthlyRainParameters(tc, tuple(rs), tuple(p0s), annual)


def exceedance_probability_percent(parameters: MonthlyRainParameters, rain_rate_mm_h: object) -> Decimal:
    """Ecs. (4)-(5): P(R > R) en % del año medio, R > 0."""
    rr = _dec(rain_rate_mm_h, "R")
    if rr <= 0:
        raise _fail(ControlStatus.INVALID, "R > 0 mm/h")
    ctx = make_context()
    ln_r = ctx.ln(rr)
    total = _D(0)
    for n, p0, r in zip(DAYS_IN_MONTH, parameters.p0_percent, parameters.r_mm_h):
        if p0 == 0:
            continue
        x = ctx.divide(ctx.subtract(ctx.add(ln_r, _D("0.7938")), ctx.ln(r)), _D("1.26"))
        total = ctx.add(total, ctx.multiply(ctx.multiply(n, p0), q_function(x)))
    return ctx.divide(total, _YEAR_DAYS)


def rain_rate_exceeded(*, probability_percent: object, monthly_total_mm: object,
                       monthly_temperature_k: object = None, monthly_temperature_c: object = None) -> RainRate:
    """P.837-7 Anexo 1: R_p (mm/h) superada el p % del año medio, a partir de MT_ii y T_ii."""
    p = _dec(probability_percent, "p")
    if not (0 < p < 100):
        raise _fail(ControlStatus.INVALID, "0 < p < 100 %")
    params = monthly_rain_parameters(monthly_total_mm=monthly_total_mm, monthly_temperature_k=monthly_temperature_k,
                                     monthly_temperature_c=monthly_temperature_c)
    if p > params.p0_annual_percent:
        return RainRate(params, p, _D(0))
    ctx = make_context()
    # f(u) = P(R > e^u) − p decrece con u = ln R. Newton salvaguardado por una horquilla en
    # [ln 1E-6, ln 1E4] mm/h: si el paso sale de la horquilla se biseca.
    lo, hi = ctx.ln(_D("1E-6")), ctx.ln(_D("1E4"))
    if exceedance_probability_percent(params, ctx.exp(lo)) < p or exceedance_probability_percent(params, ctx.exp(hi)) > p:
        raise _fail(ControlStatus.UNSUPPORTED, "R_p fuera de [1E-6, 1E4] mm/h")
    u = ctx.ln(_D(10))
    for _ in range(200):
        f, df = _f_and_slope(params, u, p)
        if f > 0:
            lo = u
        else:
            hi = u
        step = ctx.divide(f, df) if df != 0 else _D(0)
        new = ctx.subtract(u, step)
        if df == 0 or not (lo < new < hi):
            new = ctx.divide(ctx.add(lo, hi), 2)
        if ctx.subtract(new, u).copy_abs() < _D("1E-40") or ctx.subtract(hi, lo) < _D("1E-40"):
            u = new
            break
        u = new
    else:
        raise _fail(ControlStatus.MAX_ITERATIONS, "R_p sin converger")
    return RainRate(params, p, ctx.exp(u))


def _f_and_slope(params: MonthlyRainParameters, u: Decimal, p: Decimal) -> tuple:
    """f(u) = P(R > e^u) − p y df/du = −Σ N·P0·φ(x)/(1,26·365,25), x = (u + 0,7938 − ln r)/1,26."""
    ctx = make_context()
    root2pi = ctx.sqrt(ctx.multiply(2, _pi()))
    total = _D(0)
    slope = _D(0)
    for n, p0, r in zip(DAYS_IN_MONTH, params.p0_percent, params.r_mm_h):
        if p0 == 0:
            continue
        x = ctx.divide(ctx.subtract(ctx.add(u, _D("0.7938")), ctx.ln(r)), _D("1.26"))
        w = ctx.multiply(n, p0)
        total = ctx.add(total, ctx.multiply(w, q_function(x)))
        phi = ctx.divide(ctx.exp(ctx.minus(ctx.divide(ctx.multiply(x, x), 2))), root2pi)
        slope = ctx.subtract(slope, ctx.divide(ctx.multiply(w, phi), _D("1.26")))
    return ctx.subtract(ctx.divide(total, _YEAR_DAYS), p), ctx.divide(slope, _YEAR_DAYS)


# --- Mapas del Anexo 1 (el texto llega de ``infrastructure.itu_maps``) -----------------------

def p837_mt_grid(text: str, month: int):
    """Mapa MT_ii: latitud −90,125…90,125 y longitud −180,125…180,125 con paso 0,25° (722 × 1442)."""
    from academic_core.domain.circuits.satcom.itu_grid import ItuGrid
    return ItuGrid(text=text, lat_first=_D("-90.125"), lat_step=_D("0.25"), lon_first=_D("-180.125"),
                   lon_step=_D("0.25"), rows=722, columns=1442, name=f"P.837 MT mes {month}")


def p837_r001_grid(text: str):
    """Mapa R0,01 precalculado: latitud −90…90 y longitud −180…180 con paso 0,125° (1441 × 2881)."""
    from academic_core.domain.circuits.satcom.itu_grid import ItuGrid
    return ItuGrid(text=text, lat_first=-90, lat_step=_D("0.125"), lon_first=-180, lon_step=_D("0.125"),
                   rows=1441, columns=2881, name="P.837 R0,01")


def monthly_total_rainfall_mm(*, mt_grids: tuple, latitude_deg: object, longitude_deg: object) -> tuple:
    """Paso 3: MT_ii en (lat, lon) por bilineal en los doce mapas."""
    if not isinstance(mt_grids, tuple) or len(mt_grids) != 12:
        raise _fail(ControlStatus.INVALID, "P.837: doce mapas MT_ii")
    return tuple(g.interpolate(latitude_deg, longitude_deg) for g in mt_grids)


def rain_rate_r001_map_mm_h(*, r001_grid, latitude_deg: object, longitude_deg: object) -> Decimal:
    """Nota 1: R0,01 del mapa precalculado (bilineal). La Recomendación lo da como aproximación del
    método completo (|Δ| < 0,3 mm/h en > 99,9 % de la superficie)."""
    return r001_grid.interpolate(latitude_deg, longitude_deg)


def rain_rate_at_location(*, probability_percent: object, latitude_deg: object, longitude_deg: object,
                          mt_grids: tuple, temperature_monthly_grids: tuple) -> RainRate:
    """Anexo 1 completo desde (lat, lon): MT_ii de los mapas de P.837-7 y T_ii (K) de los de P.1510-1."""
    mt = monthly_total_rainfall_mm(mt_grids=mt_grids, latitude_deg=latitude_deg, longitude_deg=longitude_deg)
    if not isinstance(temperature_monthly_grids, tuple) or len(temperature_monthly_grids) != 12:
        raise _fail(ControlStatus.INVALID, "P.1510: doce mapas mensuales de temperatura")
    tk = tuple(g.interpolate(latitude_deg, longitude_deg) for g in temperature_monthly_grids)
    return rain_rate_exceeded(probability_percent=probability_percent, monthly_total_mm=mt, monthly_temperature_k=tk)
