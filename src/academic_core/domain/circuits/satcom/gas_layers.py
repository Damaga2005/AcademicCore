"""Gases en trayecto oblicuo por capas (``ae-gas-layers/1``).

Rec. ITU-R P.676-13 Anexo 1 §2.2.1 (ecs. 13-19c), §2.2.4 (curvatura,
ec. 22) y §2.2.5 (exceso de camino, ec. 23), con:

- la atmósfera de referencia media anual global de Rec. ITU-R P.835-6 §1
  (ecs. 1-8, con la razón de mezcla e/P ≥ 2·10⁻⁶);
- el índice de refracción de Rec. ITU-R P.453 (N = 77,6·pd/T + 72·e/T +
  3,75·10⁵·e/T²);
- γ de cada capa con ``gases.gas_specific_attenuation`` (Anexo 1 §1).

Solo ángulos aparentes ≥ 0 (§2.2.1); el caso negativo (§2.2.2, altura
rasante) no está implementado. Las otras cinco atmósferas de P.835 tampoco.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_asin
from academic_core.domain.circuits.satcom.gases import gas_specific_attenuation

ENGINE_VERSION = "ae-gas-layers/1"

_D = Decimal
EARTH_RADIUS_KM = _D(6371)
TOP_KM = _D(100)
_GEO = _D("6356.766")
_G = _D("34.1632")
_P86 = (_D("95.571899"), _D("-4.011801"), _D("6.424731E-2"), _D("-4.789660E-4"), _D("1.340543E-6"))


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


@dataclass(frozen=True)
class AtmospherePoint:
    """P.835-6 media anual global a la altura geométrica h."""

    height_km: Decimal
    pressure_hpa: Decimal        # total
    temperature_k: Decimal
    vapour_density_g_m3: Decimal
    vapour_pressure_hpa: Decimal
    dry_pressure_hpa: Decimal


def mean_annual_global(height_km: object) -> AtmospherePoint:
    """P.835-6 §1, ecs. (1)-(8); 0 ≤ h ≤ 100 km."""
    h = _dec(height_km, "altura")
    if h < 0 or h > TOP_KM:
        raise _fail(ControlStatus.UNSUPPORTED, "P.835-6 define el perfil de 0 a 100 km")
    ctx = make_context()
    if h < 86:
        hp = ctx.divide(ctx.multiply(_GEO, h), ctx.add(_GEO, h))
        if hp <= 11:
            t = ctx.subtract(_D("288.15"), ctx.multiply(_D("6.5"), hp))
            p = ctx.multiply(_D("1013.25"), ctx.power(ctx.divide(_D("288.15"), t), ctx.divide(-_G, _D("6.5"))))
        elif hp <= 20:
            t = _D("216.65")
            p = ctx.multiply(_D("226.3226"), ctx.exp(ctx.divide(ctx.multiply(-_G, ctx.subtract(hp, 11)), t)))
        elif hp <= 32:
            t = ctx.add(_D("216.65"), ctx.subtract(hp, 20))
            p = ctx.multiply(_D("54.74980"), ctx.power(ctx.divide(_D("216.65"), t), _G))
        elif hp <= 47:
            t = ctx.add(_D("228.65"), ctx.multiply(_D("2.8"), ctx.subtract(hp, 32)))
            p = ctx.multiply(_D("8.680422"), ctx.power(ctx.divide(_D("228.65"), t), ctx.divide(_G, _D("2.8"))))
        elif hp <= 51:
            t = _D("270.65")
            p = ctx.multiply(_D("1.109106"), ctx.exp(ctx.divide(ctx.multiply(-_G, ctx.subtract(hp, 47)), t)))
        elif hp <= 71:
            t = ctx.subtract(_D("270.65"), ctx.multiply(_D("2.8"), ctx.subtract(hp, 51)))
            p = ctx.multiply(_D("0.6694167"), ctx.power(ctx.divide(_D("270.65"), t), ctx.divide(-_G, _D("2.8"))))
        else:
            t = ctx.subtract(_D("214.65"), ctx.multiply(_D("2.0"), ctx.subtract(hp, 71)))
            p = ctx.multiply(_D("0.03956649"), ctx.power(ctx.divide(_D("214.65"), t), ctx.divide(-_G, _D("2.0"))))
    else:
        if h <= 91:
            t = _D("186.8673")
        else:
            z = ctx.divide(ctx.subtract(h, 91), _D("19.9429"))
            t = ctx.subtract(_D("263.1905"), ctx.multiply(_D("76.3232"), ctx.sqrt(ctx.subtract(1, ctx.multiply(z, z)))))
        expo = _D(0)
        for k, a in enumerate(_P86):
            expo = ctx.add(expo, ctx.multiply(a, ctx.power(h, k)))
        p = ctx.exp(expo)
    rho = ctx.multiply(_D("7.5"), ctx.exp(-ctx.divide(h, 2)))
    e = ctx.divide(ctx.multiply(rho, t), _D("216.7"))
    floor_e = ctx.multiply(_D("2E-6"), p)
    if e < floor_e:
        e = floor_e
        rho = ctx.divide(ctx.multiply(e, _D("216.7")), t)
    return AtmospherePoint(h, p, t, rho, e, ctx.subtract(p, e))


def refractive_index(dry_pressure_hpa: Decimal, vapour_pressure_hpa: Decimal, temperature_k: Decimal) -> Decimal:
    """P.453 ecs. (1)-(2): n = 1 + N·10⁻⁶."""
    ctx = make_context()
    t = temperature_k
    n = ctx.add(ctx.add(ctx.divide(ctx.multiply(_D("77.6"), dry_pressure_hpa), t),
                        ctx.divide(ctx.multiply(72, vapour_pressure_hpa), t)),
                ctx.divide(ctx.multiply(_D("3.75E5"), vapour_pressure_hpa), ctx.multiply(t, t)))
    return ctx.add(1, ctx.multiply(n, _D("1E-6")))


@dataclass(frozen=True)
class LayeredSlantGas:
    """Resultado del método por capas."""

    layers: int
    attenuation_db: Decimal
    bending_rad: Decimal
    excess_path_km: Decimal
    first_layer: int
    last_layer: int


def _layer_index(h: Decimal, ctx, ceil: bool) -> int:
    x = ctx.add(ctx.multiply(ctx.multiply(_D("1E4"), h), ctx.subtract(ctx.exp(_D("0.01")), 1)), 1)
    v = ctx.add(ctx.multiply(100, ctx.ln(x)), 1)
    i = int(v.to_integral_value(rounding="ROUND_CEILING" if ceil else "ROUND_FLOOR"))
    return i


def slant_gas_attenuation_layers(*, frequency_ghz: object, apparent_elevation_deg: object,
                                 lower_height_km: object = 0, upper_height_km: object | None = None
                                 ) -> LayeredSlantGas:
    """A_gas = Σ aᵢ·γᵢ (ec. 13), curvatura (ec. 22) y exceso de camino (ec. 23).

    Sin ``upper_height_km`` y con h_lower = 0: capas 1-922 (ecs. 14-15) hasta
    ~100 km. Con alturas dadas: ecs. (16a)-(16d) (el texto avisa de menor
    exactitud si i_upper − i_lower < 50). Ángulo aparente en [0°, 90°].
    """
    f = _dec(frequency_ghz, "frecuencia")
    phi = _dec(apparent_elevation_deg, "ángulo aparente")
    hl = _dec(lower_height_km, "altura inferior")
    if phi < 0 or phi > 90:
        raise _fail(ControlStatus.UNSUPPORTED, "solo ángulos aparentes en [0°, 90°] (§2.2.1)")
    ctx = make_context()
    e1 = ctx.exp(_D("0.01"))
    if upper_height_km is None:
        if hl != 0:
            raise _fail(ControlStatus.INVALID, "sin altura superior, la inferior debe ser 0 (capas 1-922)")
        i_lo, i_hi_excl, m = 1, 923, _D("0.0001")
        base = _D(0)
    else:
        hu = _dec(upper_height_km, "altura superior")
        if not (0 <= hl < hu <= TOP_KM):
            raise _fail(ControlStatus.INVALID, "se exige 0 ≤ h_lower < h_upper ≤ 100 km")
        i_lo = _layer_index(hl, ctx, False)
        i_up = _layer_index(hu, ctx, True)
        m = ctx.multiply(ctx.divide(ctx.subtract(ctx.exp(_D("0.02")), e1),
                                    ctx.subtract(ctx.exp(ctx.divide(i_up, 100)), ctx.exp(ctx.divide(i_lo, 100)))),
                         ctx.subtract(hu, hl))
        i_hi_excl = i_up
        base = hl
    pi = decimal_pi()
    beta1 = ctx.divide(ctx.multiply(ctx.subtract(90, phi), pi), 180)
    s1 = decimal_sin(beta1)
    e_lo = ctx.exp(ctx.divide(i_lo - 1, 100))
    rows = []
    for i in range(i_lo, i_hi_excl):
        ei = ctx.exp(ctx.divide(i - 1, 100))
        delta = ctx.multiply(m, ei)
        hi = ctx.add(base, ctx.divide(ctx.multiply(m, ctx.subtract(ei, e_lo)), ctx.subtract(e1, 1)))
        hm = ctx.add(hi, ctx.divide(delta, 2))
        if hm > TOP_KM:
            raise _fail(ControlStatus.NUMERIC_ERROR, "una capa supera los 100 km del perfil")
        atm = mean_annual_global(hm)
        n = refractive_index(atm.dry_pressure_hpa, atm.vapour_pressure_hpa, atm.temperature_k)
        g = gas_specific_attenuation(f, atm.dry_pressure_hpa, atm.temperature_k,
                                     vapour_pressure_hpa=atm.vapour_pressure_hpa).gamma_db_km
        rows.append((ctx.add(EARTH_RADIUS_KM, hi), delta, n, g))
    if not rows:
        raise _fail(ControlStatus.INVALID, "trayecto sin capas")
    k = ctx.multiply(ctx.multiply(rows[0][2], rows[0][0]), s1)
    total = _D(0)
    excess = _D(0)
    bending = _D(0)
    prev_alpha = None
    for r, d, n, g in rows:
        sb = ctx.divide(k, ctx.multiply(n, r))
        beta = beta1 if prev_alpha is None else decimal_asin(sb)
        if prev_alpha is not None:
            bending = ctx.add(bending, ctx.subtract(beta, prev_alpha))
        cb = decimal_cos(beta)
        a = ctx.add(-ctx.multiply(r, cb), ctx.sqrt(ctx.add(ctx.add(ctx.multiply(ctx.multiply(r, r), ctx.multiply(cb, cb)),
                                                                   ctx.multiply(ctx.multiply(2, r), d)), ctx.multiply(d, d))))
        prev_alpha = decimal_asin(ctx.divide(k, ctx.multiply(n, ctx.add(r, d))))
        total = ctx.add(total, ctx.multiply(a, g))
        excess = ctx.add(excess, ctx.multiply(a, ctx.subtract(n, 1)))
    return LayeredSlantGas(len(rows), total, bending, excess, i_lo, i_hi_excl - 1)
