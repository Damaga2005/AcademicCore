"""Gases en trayecto oblicuo por capas (``ae-gas-layers/1``).

Rec. ITU-R P.676-13 Anexo 1 §2.2.1 (ecs. 13-19c), §2.2.4 (curvatura,
ec. 22) y §2.2.5 (exceso de camino, ec. 23), con:

- la atmósfera de referencia media anual global de Rec. ITU-R P.835-6 §1
  (ecs. 1-8, con la razón de mezcla e/P ≥ 2·10⁻⁶);
- el índice de refracción de Rec. ITU-R P.453 (N = 77,6·pd/T + 72·e/T +
  3,75·10⁵·e/T²);
- γ de cada capa con ``gases.gas_specific_attenuation`` (Anexo 1 §1).

También §2.2.2 (ángulos aparentes negativos desde una estación elevada: altura
rasante por la ec. 20 y suma de los trayectos 1 y 2 a 0°) y §2.2.3
(reciprocidad Espacio-Tierra, ecs. 21a-21b). Para §2.2.2-2.2.3 la hoja de
validación ITU no trae ejemplos: se verifican con oráculos independientes, no
contra soluciones oficiales. Las cinco atmósferas estacionales de P.835-6 (§2-§4) también, sin caso oficial.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_acos, decimal_asin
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
    rho = ctx.multiply(_D("7.5"), ctx.exp(ctx.minus(ctx.divide(h, 2))))
    e = ctx.divide(ctx.multiply(rho, t), _D("216.7"))
    floor_e = ctx.multiply(_D("2E-6"), p)
    if e < floor_e:
        e = floor_e
        rho = ctx.divide(ctx.multiply(e, _D("216.7")), t)
    return AtmospherePoint(h, p, t, rho, e, ctx.subtract(p, e))


# P.835-6 §2-§4: perfiles estacionales. Cada tramo de T es (desde_km, tipo, parámetros) y
# vale en [desde, siguiente desde); el último incluye 100 km. Tipos: "poly" (coeficientes
# en h), "lin" (a + (h − h0)·s), "exp" (a·exp((h − h0)·k)), "sat" (a + (1 − exp((h − h0)·k))·c).
# P: polinomio en [0, 10], P10·exp(−k1(h − 10)) en (10, 72] y P72·exp(−k2(h − 72)) en (72, 100].
# ρ: c·exp(polinomio en h) en [0, h_ρ] y 0 por encima (sin el suelo de razón de mezcla de §1.2,
# que la Recomendación solo da para la atmósfera media anual global).
_S = _D
_SEASONAL = {
    "low_latitude": (
        ((0, "poly", (_S("300.4222"), _S("-6.3533"), _S("0.005886"))),
         (17, "lin", (194, 17, _S("2.533"))),
         (47, "poly", (270,)),
         (52, "lin", (270, 52, _S("-3.0714"))),
         (80, "poly", (184,))),
        (_S("1012.0306"), _S("-109.0338"), _S("3.6316")), _S("0.147"), _S("0.165"),
        _S("19.6542"), (0, _S("-0.2313"), _S("-0.1122"), _S("0.01351"), _S("-0.0005923")), 15),
    "mid_latitude_summer": (
        ((0, "poly", (_S("294.9838"), _S("-5.2159"), _S("-0.07109"))),
         (13, "poly", (_S("215.15"),)),
         (17, "exp", (_S("215.15"), 17, _S("0.008128"))),
         (47, "poly", (275,)),
         (53, "sat", (275, 53, _S("0.06"), 20)),
         (80, "poly", (175,))),
        (_S("1012.8186"), _S("-111.5569"), _S("3.8646")), _S("0.147"), _S("0.165"),
        _S("14.3542"), (0, _S("-0.4174"), _S("-0.02290"), _S("0.001007")), 15),
    "mid_latitude_winter": (
        ((0, "poly", (_S("272.7241"), _S("-3.6217"), _S("-0.1759"))),
         (10, "poly", (218,)),
         (33, "lin", (218, 33, _S("3.3571"))),
         (47, "poly", (265,)),
         (53, "lin", (265, 53, _S("-2.0370"))),
         (80, "poly", (210,))),
        (_S("1018.8627"), _S("-124.2954"), _S("4.8307")), _S("0.147"), _S("0.155"),
        _S("3.4742"), (0, _S("-0.2697"), _S("-0.03604"), _S("0.0004489")), 10),
    "high_latitude_summer": (
        ((0, "poly", (_S("286.8374"), _S("-4.7805"), _S("-0.1402"))),
         (10, "poly", (225,)),
         (23, "exp", (225, 23, _S("0.008317"))),
         (48, "poly", (277,)),
         (53, "lin", (277, 53, _S("-4.0769"))),
         (79, "poly", (171,))),
        (_S("1008.0278"), _S("-113.2494"), _S("3.9408")), _S("0.140"), _S("0.165"),
        _S("8.988"), (0, _S("-0.3614"), _S("-0.005402"), _S("-0.001955")), 15),
    "high_latitude_winter": (
        ((0, "poly", (_S("257.4345"), _S("2.3474"), _S("-1.5479"), _S("0.08473"))),
         (_S("8.5"), "poly", (_S("217.5"),)),
         (30, "lin", (_S("217.5"), 30, _S("2.125"))),
         (50, "poly", (260,)),
         (54, "lin", (260, 54, _S("-1.667")))),
        (_S("1010.8828"), _S("-122.2411"), _S("4.554")), _S("0.147"), _S("0.150"),
        _S("1.2319"), (0, _S("0.07481"), _S("-0.0981"), _S("0.00281")), 10),
}
ATMOSPHERES = ("mean_annual_global",) + tuple(_SEASONAL)


def _poly(coeffs, h, ctx) -> Decimal:
    acc = _D(0)
    for c in reversed(coeffs):
        acc = ctx.add(ctx.multiply(acc, h), c)
    return acc


def reference_atmosphere(atmosphere: str, height_km: object) -> AtmospherePoint:
    """Perfil de referencia de P.835-6 a la altura geométrica h (0-100 km).

    ``atmosphere``: uno de ``ATMOSPHERES``. La media anual global es
    ``mean_annual_global`` (§1). Las estacionales (§2-§4) se evalúan tal como
    las escribe la Recomendación, con saltos en algunos límites de tramo (p. ej.
    18,9 K en 80 km en verano de latitud media), que los tests fijan.
    """
    if atmosphere == "mean_annual_global":
        return mean_annual_global(height_km)
    if atmosphere not in _SEASONAL:
        raise _fail(ControlStatus.INVALID, f"atmósfera desconocida: {atmosphere!r}")
    h = _dec(height_km, "altura")
    if h < 0 or h > TOP_KM:
        raise _fail(ControlStatus.UNSUPPORTED, "P.835-6 define los perfiles entre 0 y 100 km")
    t_pieces, p_poly, k1, k2, rho0, rho_poly, h_rho = _SEASONAL[atmosphere]
    ctx = make_context()
    piece = t_pieces[0]
    for candidate in t_pieces:
        if h >= candidate[0]:
            piece = candidate
    _, kind, par = piece
    if kind == "poly":
        t = _poly(par, h, ctx)
    elif kind == "lin":
        t = ctx.add(par[0], ctx.multiply(ctx.subtract(h, par[1]), par[2]))
    elif kind == "exp":
        t = ctx.multiply(par[0], ctx.exp(ctx.multiply(ctx.subtract(h, par[1]), par[2])))
    else:
        t = ctx.add(par[0], ctx.multiply(ctx.subtract(1, ctx.exp(ctx.multiply(ctx.subtract(h, par[1]), par[2]))),
                                         par[3]))
    if h <= 10:
        p = _poly(p_poly, h, ctx)
    else:
        p10 = _poly(p_poly, _D(10), ctx)
        if h <= 72:
            p = ctx.multiply(p10, ctx.exp(ctx.minus(ctx.multiply(k1, ctx.subtract(h, 10)))))
        else:
            p72 = ctx.multiply(p10, ctx.exp(ctx.minus(ctx.multiply(k1, 62))))
            p = ctx.multiply(p72, ctx.exp(ctx.minus(ctx.multiply(k2, ctx.subtract(h, 72)))))
    rho = ctx.multiply(rho0, ctx.exp(_poly(rho_poly, h, ctx))) if h <= h_rho else _D(0)
    e = ctx.divide(ctx.multiply(rho, t), _D("216.7"))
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
                                 lower_height_km: object = 0, upper_height_km: object | None = None,
                                 atmosphere: str = "mean_annual_global") -> LayeredSlantGas:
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
        atm = reference_atmosphere(atmosphere, hm)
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
        a = ctx.add(ctx.minus(ctx.multiply(r, cb)), ctx.sqrt(ctx.add(ctx.add(ctx.multiply(ctx.multiply(r, r), ctx.multiply(cb, cb)),
                                                                   ctx.multiply(ctx.multiply(2, r), d)), ctx.multiply(d, d))))
        prev_alpha = decimal_asin(ctx.divide(k, ctx.multiply(n, ctx.add(r, d))))
        total = ctx.add(total, ctx.multiply(a, g))
        excess = ctx.add(excess, ctx.multiply(a, ctx.subtract(n, 1)))
    return LayeredSlantGas(len(rows), total, bending, excess, i_lo, i_hi_excl - 1)


_ACOS_LIMIT = _D("1." + "0" * 44 + "1")   # 1 + 1E-45 exacto (sin pasar por el contexto global)


def _clamp_rounding(x: Decimal) -> Decimal:
    """Argumento de arcocoseno: 1 < x ≤ 1 + 1E-45 se toma como 1 (φ = 0).

    Con 50 cifras el ida y vuelta (21a)→(21b) en φ = 0 da x = 1 + 1E-49 por
    redondeo; la cota 1E-45 deja margen de algunas operaciones y equivale a
    |φ| ≲ 1,4E-21 rad. Por encima se mantiene el fallo cerrado."""
    if 1 < x <= _ACOS_LIMIT:
        return _D(1)
    return x


def _n_at(h: Decimal, atmosphere: str = "mean_annual_global") -> Decimal:
    atm = reference_atmosphere(atmosphere, h)
    return refractive_index(atm.dry_pressure_hpa, atm.vapour_pressure_hpa, atm.temperature_k)


def grazing_height_km(*, station_height_km: object, apparent_elevation_deg: object,
                      atmosphere: str = "mean_annual_global") -> Decimal:
    """Altura rasante h_G de la ec. (20): n(h_G)(R_E+h_G) = n(h1)(R_E+h1)·sen β1.

    β1 = 90° − φ, con φ < 0. Se resuelve por bisección en [0, h1]: con las
    atmósferas de P.835 n(h)(R_E+h) crece con h (no hay conductos, §2.2.1), lo
    que se comprueba en los extremos. Si el invariante es menor que n(0)·R_E,
    el rayo corta la Tierra antes de rasar: UNSUPPORTED.
    """
    h1 = _dec(station_height_km, "altura de la estación")
    phi = _dec(apparent_elevation_deg, "ángulo aparente")
    if not (-90 < phi < 0):
        raise _fail(ControlStatus.INVALID, "§2.2.2 exige un ángulo aparente en (−90°, 0°)")
    if not (0 < h1 <= TOP_KM):
        raise _fail(ControlStatus.INVALID, "§2.2.2 exige una estación elevada: 0 < h1 ≤ 100 km")
    ctx = make_context()
    pi = decimal_pi()
    k = ctx.multiply(ctx.multiply(_n_at(h1, atmosphere), ctx.add(EARTH_RADIUS_KM, h1)),
                     decimal_cos(ctx.divide(ctx.multiply(phi, pi), 180)))

    def g(h: Decimal) -> Decimal:
        return ctx.subtract(ctx.multiply(_n_at(h, atmosphere), ctx.add(EARTH_RADIUS_KM, h)), k)

    lo, hi = _D(0), h1
    if g(lo) > 0:
        raise _fail(ControlStatus.UNSUPPORTED, "el rayo corta la superficie terrestre antes de rasar")
    if g(hi) < 0:
        raise _fail(ControlStatus.NUMERIC_ERROR, "invariante de Snell no acotado en [0, h1]")
    tol = _D("1E-30")
    for _ in range(200):
        if ctx.subtract(hi, lo) <= tol:
            break
        mid = ctx.divide(ctx.add(lo, hi), 2)
        if g(mid) > 0:
            hi = mid
        else:
            lo = mid
    else:
        raise _fail(ControlStatus.MAX_ITERATIONS, "bisección de la altura rasante sin converger")
    return ctx.divide(ctx.add(lo, hi), 2)


@dataclass(frozen=True)
class NegativeSlantGas:
    """§2.2.2: trayecto 1 (h_G→h1 a 0°) + trayecto 2 (h_G→100 km a 0°)."""

    grazing_height_km: Decimal
    path1: LayeredSlantGas
    path2: LayeredSlantGas
    attenuation_db: Decimal
    path1_reduced_accuracy: bool   # i_upper − i_lower < 50 en el trayecto 1 (aviso de la ec. 16)


def slant_gas_attenuation_negative(*, frequency_ghz: object, station_height_km: object,
                                   apparent_elevation_deg: object,
                                   atmosphere: str = "mean_annual_global") -> NegativeSlantGas:
    """A_gas para ángulo aparente negativo desde una estación a h1 (§2.2.2)."""
    h1 = _dec(station_height_km, "altura de la estación")
    hg = grazing_height_km(station_height_km=h1, apparent_elevation_deg=apparent_elevation_deg,
                           atmosphere=atmosphere)
    if not hg < h1:
        raise _fail(ControlStatus.NUMERIC_ERROR, "altura rasante no inferior a la de la estación")
    p1 = slant_gas_attenuation_layers(frequency_ghz=frequency_ghz, apparent_elevation_deg=0,
                                      lower_height_km=hg, upper_height_km=h1, atmosphere=atmosphere)
    p2 = slant_gas_attenuation_layers(frequency_ghz=frequency_ghz, apparent_elevation_deg=0,
                                      lower_height_km=hg, upper_height_km=TOP_KM, atmosphere=atmosphere)
    ctx = make_context()
    return NegativeSlantGas(hg, p1, p2, ctx.add(p1.attenuation_db, p2.attenuation_db),
                            p1.last_layer + 1 - p1.first_layer < 50)


def _station_n(h: Decimal, atmosphere: str) -> Decimal:
    return _D(1) if h > TOP_KM else _n_at(h, atmosphere)


def space_station_elevation_deg(*, earth_height_km: object, earth_elevation_deg: object,
                                space_height_km: object, atmosphere: str = "mean_annual_global") -> Decimal:
    """Ec. (21a): φ_s = −acos(r_e n_e /(r_s n_s) · cos φ_e); n_s = 1 si h_s > 100 km."""
    he = _dec(earth_height_km, "altura de la estación terrena")
    phe = _dec(earth_elevation_deg, "ángulo aparente en tierra")
    hs = _dec(space_height_km, "altura de la estación espacial")
    if not (0 <= he <= TOP_KM and hs > he and -90 <= phe <= 90):
        raise _fail(ControlStatus.INVALID, "se exige 0 ≤ h_e ≤ 100 km, h_s > h_e y |φ_e| ≤ 90°")
    ctx = make_context()
    pi = decimal_pi()
    x = ctx.divide(ctx.multiply(ctx.multiply(ctx.add(EARTH_RADIUS_KM, he), _n_at(he, atmosphere)),
                                decimal_cos(ctx.divide(ctx.multiply(phe, pi), 180))),
                   ctx.multiply(ctx.add(EARTH_RADIUS_KM, hs), _station_n(hs, atmosphere)))
    x = _clamp_rounding(x)
    if x > 1:
        raise _fail(ControlStatus.UNSUPPORTED, "argumento del arcocoseno > 1 (rayo con conducto)")
    return ctx.minus(ctx.divide(ctx.multiply(decimal_acos(x, ctx), 180), pi))


def earth_station_elevation_deg(*, earth_height_km: object, space_height_km: object,
                                space_elevation_deg: object, atmosphere: str = "mean_annual_global") -> Decimal:
    """Ec. (21b): φ_e = acos(r_s n_s /(r_e n_e) · cos φ_s); si el argumento > 1 el
    trayecto Espacio-Tierra no intercepta la Tierra (UNSUPPORTED)."""
    he = _dec(earth_height_km, "altura de la estación terrena")
    hs = _dec(space_height_km, "altura de la estación espacial")
    phs = _dec(space_elevation_deg, "ángulo aparente en el espacio")
    if not (0 <= he <= TOP_KM and hs > he and -90 <= phs < 0):
        raise _fail(ControlStatus.INVALID, "se exige 0 ≤ h_e ≤ 100 km, h_s > h_e y φ_s en [−90°, 0°)")
    ctx = make_context()
    pi = decimal_pi()
    x = ctx.divide(ctx.multiply(ctx.multiply(ctx.add(EARTH_RADIUS_KM, hs), _station_n(hs, atmosphere)),
                                decimal_cos(ctx.divide(ctx.multiply(phs, pi), 180))),
                   ctx.multiply(ctx.add(EARTH_RADIUS_KM, he), _n_at(he, atmosphere)))
    x = _clamp_rounding(x)
    if x > 1:
        raise _fail(ControlStatus.UNSUPPORTED, "el trayecto Espacio-Tierra no intercepta la Tierra")
    return ctx.divide(ctx.multiply(decimal_acos(x, ctx), 180), pi)
