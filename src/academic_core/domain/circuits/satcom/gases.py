"""Atenuación específica por gases atmosféricos (``ae-gases/1``).

Rec. ITU-R P.676-13 (08/2022), Anexo 1 §1, ecs. (1)-(9): suma línea a
línea de 44 líneas de oxígeno (Tabla 1) y 35 de vapor de agua (Tabla 2, la
última es la pseudolínea de 1780 GHz del continuo húmedo), más el continuo
seco (Debye + nitrógeno). Válido de 1 a 1000 GHz, en ``Decimal``.

Lo que **no** hace: la integración en trayecto oblicuo por capas (§2.2,
con refracción y el perfil de P.835) ni los métodos estadísticos del
Anexo 2. Presión, temperatura y densidad de vapor son datos de entrada.

Comprobaciones: invariantes internos (γ = γo + γw; con ρ = 0, γw = 0; la
forma de línea es par en el signo de la anchura), no un segundo modelo; la
evidencia independiente son los ejemplos de validación de la UIT (tests).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare, require_verified

ENGINE_VERSION = "ae-gases/1"

_D = Decimal
INV_TOL = _D("1E-40")

# Tabla 1 (oxígeno): f0, a1..a6.  Tabla 2 (vapor de agua): f0, b1..b6.
_OXYGEN = (
    (_D("50.474214"), _D("0.975"), _D("9.651"), _D("6.690"), _D("0.0"), _D("2.566"), _D("6.850")),
    (_D("50.987745"), _D("2.529"), _D("8.653"), _D("7.170"), _D("0.0"), _D("2.246"), _D("6.800")),
    (_D("51.503360"), _D("6.193"), _D("7.709"), _D("7.640"), _D("0.0"), _D("1.947"), _D("6.729")),
    (_D("52.021429"), _D("14.320"), _D("6.819"), _D("8.110"), _D("0.0"), _D("1.667"), _D("6.640")),
    (_D("52.542418"), _D("31.240"), _D("5.983"), _D("8.580"), _D("0.0"), _D("1.388"), _D("6.526")),
    (_D("53.066934"), _D("64.290"), _D("5.201"), _D("9.060"), _D("0.0"), _D("1.349"), _D("6.206")),
    (_D("53.595775"), _D("124.600"), _D("4.474"), _D("9.550"), _D("0.0"), _D("2.227"), _D("5.085")),
    (_D("54.130025"), _D("227.300"), _D("3.800"), _D("9.960"), _D("0.0"), _D("3.170"), _D("3.750")),
    (_D("54.671180"), _D("389.700"), _D("3.182"), _D("10.370"), _D("0.0"), _D("3.558"), _D("2.654")),
    (_D("55.221384"), _D("627.100"), _D("2.618"), _D("10.890"), _D("0.0"), _D("2.560"), _D("2.952")),
    (_D("55.783815"), _D("945.300"), _D("2.109"), _D("11.340"), _D("0.0"), _D("-1.172"), _D("6.135")),
    (_D("56.264774"), _D("543.400"), _D("0.014"), _D("17.030"), _D("0.0"), _D("3.525"), _D("-0.978")),
    (_D("56.363399"), _D("1331.800"), _D("1.654"), _D("11.890"), _D("0.0"), _D("-2.378"), _D("6.547")),
    (_D("56.968211"), _D("1746.600"), _D("1.255"), _D("12.230"), _D("0.0"), _D("-3.545"), _D("6.451")),
    (_D("57.612486"), _D("2120.100"), _D("0.910"), _D("12.620"), _D("0.0"), _D("-5.416"), _D("6.056")),
    (_D("58.323877"), _D("2363.700"), _D("0.621"), _D("12.950"), _D("0.0"), _D("-1.932"), _D("0.436")),
    (_D("58.446588"), _D("1442.100"), _D("0.083"), _D("14.910"), _D("0.0"), _D("6.768"), _D("-1.273")),
    (_D("59.164204"), _D("2379.900"), _D("0.387"), _D("13.530"), _D("0.0"), _D("-6.561"), _D("2.309")),
    (_D("59.590983"), _D("2090.700"), _D("0.207"), _D("14.080"), _D("0.0"), _D("6.957"), _D("-0.776")),
    (_D("60.306056"), _D("2103.400"), _D("0.207"), _D("14.150"), _D("0.0"), _D("-6.395"), _D("0.699")),
    (_D("60.434778"), _D("2438.000"), _D("0.386"), _D("13.390"), _D("0.0"), _D("6.342"), _D("-2.825")),
    (_D("61.150562"), _D("2479.500"), _D("0.621"), _D("12.920"), _D("0.0"), _D("1.014"), _D("-0.584")),
    (_D("61.800158"), _D("2275.900"), _D("0.910"), _D("12.630"), _D("0.0"), _D("5.014"), _D("-6.619")),
    (_D("62.411220"), _D("1915.400"), _D("1.255"), _D("12.170"), _D("0.0"), _D("3.029"), _D("-6.759")),
    (_D("62.486253"), _D("1503.000"), _D("0.083"), _D("15.130"), _D("0.0"), _D("-4.499"), _D("0.844")),
    (_D("62.997984"), _D("1490.200"), _D("1.654"), _D("11.740"), _D("0.0"), _D("1.856"), _D("-6.675")),
    (_D("63.568526"), _D("1078.000"), _D("2.108"), _D("11.340"), _D("0.0"), _D("0.658"), _D("-6.139")),
    (_D("64.127775"), _D("728.700"), _D("2.617"), _D("10.880"), _D("0.0"), _D("-3.036"), _D("-2.895")),
    (_D("64.678910"), _D("461.300"), _D("3.181"), _D("10.380"), _D("0.0"), _D("-3.968"), _D("-2.590")),
    (_D("65.224078"), _D("274.000"), _D("3.800"), _D("9.960"), _D("0.0"), _D("-3.528"), _D("-3.680")),
    (_D("65.764779"), _D("153.000"), _D("4.473"), _D("9.550"), _D("0.0"), _D("-2.548"), _D("-5.002")),
    (_D("66.302096"), _D("80.400"), _D("5.200"), _D("9.060"), _D("0.0"), _D("-1.660"), _D("-6.091")),
    (_D("66.836834"), _D("39.800"), _D("5.982"), _D("8.580"), _D("0.0"), _D("-1.680"), _D("-6.393")),
    (_D("67.369601"), _D("18.560"), _D("6.818"), _D("8.110"), _D("0.0"), _D("-1.956"), _D("-6.475")),
    (_D("67.900868"), _D("8.172"), _D("7.708"), _D("7.640"), _D("0.0"), _D("-2.216"), _D("-6.545")),
    (_D("68.431006"), _D("3.397"), _D("8.652"), _D("7.170"), _D("0.0"), _D("-2.492"), _D("-6.600")),
    (_D("68.960312"), _D("1.334"), _D("9.650"), _D("6.690"), _D("0.0"), _D("-2.773"), _D("-6.650")),
    (_D("118.750334"), _D("940.300"), _D("0.010"), _D("16.640"), _D("0.0"), _D("-0.439"), _D("0.079")),
    (_D("368.498246"), _D("67.400"), _D("0.048"), _D("16.400"), _D("0.0"), _D("0.000"), _D("0.000")),
    (_D("424.763020"), _D("637.700"), _D("0.044"), _D("16.400"), _D("0.0"), _D("0.000"), _D("0.000")),
    (_D("487.249273"), _D("237.400"), _D("0.049"), _D("16.000"), _D("0.0"), _D("0.000"), _D("0.000")),
    (_D("715.392902"), _D("98.100"), _D("0.145"), _D("16.000"), _D("0.0"), _D("0.000"), _D("0.000")),
    (_D("773.839490"), _D("572.300"), _D("0.141"), _D("16.200"), _D("0.0"), _D("0.000"), _D("0.000")),
    (_D("834.145546"), _D("183.100"), _D("0.145"), _D("14.700"), _D("0.0"), _D("0.000"), _D("0.000")),
)
_WATER = (
    (_D("22.235080"), _D("0.1079"), _D("2.144"), _D("26.38"), _D("0.76"), _D("5.087"), _D("1.00")),
    (_D("67.803960"), _D("0.0011"), _D("8.732"), _D("28.58"), _D("0.69"), _D("4.930"), _D("0.82")),
    (_D("119.995940"), _D("0.0007"), _D("8.353"), _D("29.48"), _D("0.70"), _D("4.780"), _D("0.79")),
    (_D("183.310087"), _D("2.273"), _D("0.668"), _D("29.06"), _D("0.77"), _D("5.022"), _D("0.85")),
    (_D("321.225630"), _D("0.0470"), _D("6.179"), _D("24.04"), _D("0.67"), _D("4.398"), _D("0.54")),
    (_D("325.152888"), _D("1.514"), _D("1.541"), _D("28.23"), _D("0.64"), _D("4.893"), _D("0.74")),
    (_D("336.227764"), _D("0.0010"), _D("9.825"), _D("26.93"), _D("0.69"), _D("4.740"), _D("0.61")),
    (_D("380.197353"), _D("11.67"), _D("1.048"), _D("28.11"), _D("0.54"), _D("5.063"), _D("0.89")),
    (_D("390.134508"), _D("0.0045"), _D("7.347"), _D("21.52"), _D("0.63"), _D("4.810"), _D("0.55")),
    (_D("437.346667"), _D("0.0632"), _D("5.048"), _D("18.45"), _D("0.60"), _D("4.230"), _D("0.48")),
    (_D("439.150807"), _D("0.9098"), _D("3.595"), _D("20.07"), _D("0.63"), _D("4.483"), _D("0.52")),
    (_D("443.018343"), _D("0.1920"), _D("5.048"), _D("15.55"), _D("0.60"), _D("5.083"), _D("0.50")),
    (_D("448.001085"), _D("10.41"), _D("1.405"), _D("25.64"), _D("0.66"), _D("5.028"), _D("0.67")),
    (_D("470.888999"), _D("0.3254"), _D("3.597"), _D("21.34"), _D("0.66"), _D("4.506"), _D("0.65")),
    (_D("474.689092"), _D("1.260"), _D("2.379"), _D("23.20"), _D("0.65"), _D("4.804"), _D("0.64")),
    (_D("488.490108"), _D("0.2529"), _D("2.852"), _D("25.86"), _D("0.69"), _D("5.201"), _D("0.72")),
    (_D("503.568532"), _D("0.0372"), _D("6.731"), _D("16.12"), _D("0.61"), _D("3.980"), _D("0.43")),
    (_D("504.482692"), _D("0.0124"), _D("6.731"), _D("16.12"), _D("0.61"), _D("4.010"), _D("0.45")),
    (_D("547.676440"), _D("0.9785"), _D("0.158"), _D("26.00"), _D("0.70"), _D("4.500"), _D("1.00")),
    (_D("552.020960"), _D("0.1840"), _D("0.158"), _D("26.00"), _D("0.70"), _D("4.500"), _D("1.00")),
    (_D("556.935985"), _D("497.0"), _D("0.159"), _D("30.86"), _D("0.69"), _D("4.552"), _D("1.00")),
    (_D("620.700807"), _D("5.015"), _D("2.391"), _D("24.38"), _D("0.71"), _D("4.856"), _D("0.68")),
    (_D("645.766085"), _D("0.0067"), _D("8.633"), _D("18.00"), _D("0.60"), _D("4.000"), _D("0.50")),
    (_D("658.005280"), _D("0.2732"), _D("7.816"), _D("32.10"), _D("0.69"), _D("4.140"), _D("1.00")),
    (_D("752.033113"), _D("243.4"), _D("0.396"), _D("30.86"), _D("0.68"), _D("4.352"), _D("0.84")),
    (_D("841.051732"), _D("0.0134"), _D("8.177"), _D("15.90"), _D("0.33"), _D("5.760"), _D("0.45")),
    (_D("859.965698"), _D("0.1325"), _D("8.055"), _D("30.60"), _D("0.68"), _D("4.090"), _D("0.84")),
    (_D("899.303175"), _D("0.0547"), _D("7.914"), _D("29.85"), _D("0.68"), _D("4.530"), _D("0.90")),
    (_D("902.611085"), _D("0.0386"), _D("8.429"), _D("28.65"), _D("0.70"), _D("5.100"), _D("0.95")),
    (_D("906.205957"), _D("0.1836"), _D("5.110"), _D("24.08"), _D("0.70"), _D("4.700"), _D("0.53")),
    (_D("916.171582"), _D("8.400"), _D("1.441"), _D("26.73"), _D("0.70"), _D("5.150"), _D("0.78")),
    (_D("923.112692"), _D("0.0079"), _D("10.293"), _D("29.00"), _D("0.70"), _D("5.000"), _D("0.80")),
    (_D("970.315022"), _D("9.009"), _D("1.919"), _D("25.50"), _D("0.64"), _D("4.940"), _D("0.67")),
    (_D("987.926764"), _D("134.6"), _D("0.257"), _D("29.85"), _D("0.68"), _D("4.550"), _D("0.90")),
    (_D("1780.000000"), _D("17506"), _D("0.952"), _D("196.3"), _D("2.00"), _D("24.15"), _D("5.00")),
)


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def water_vapour_pressure_hpa(density_g_m3: object, temperature_k: object) -> Decimal:
    """P.676-13 ec. (4): e = ρ·T / 216,7."""
    rho = _dec(density_g_m3, "densidad de vapor")
    t = _dec(temperature_k, "temperatura")
    if rho < 0 or t <= 0:
        raise _fail(ControlStatus.INVALID, "densidad de vapor negativa o temperatura no positiva")
    ctx = make_context()
    return ctx.divide(ctx.multiply(rho, t), _D("216.7"))


def _shape(f: Decimal, fi: Decimal, df: Decimal, delta: Decimal) -> Decimal:
    """Ec. (5)."""
    ctx = make_context()
    a = ctx.subtract(fi, f)
    b = ctx.add(fi, f)
    t1 = ctx.divide(ctx.subtract(df, ctx.multiply(delta, a)), ctx.add(ctx.multiply(a, a), ctx.multiply(df, df)))
    t2 = ctx.divide(ctx.subtract(df, ctx.multiply(delta, b)), ctx.add(ctx.multiply(b, b), ctx.multiply(df, df)))
    return ctx.multiply(ctx.divide(f, fi), ctx.add(t1, t2))


@dataclass(frozen=True)
class GasSpecificAttenuation:
    """γo, γw y γ (dB/km) y las partes imaginarias de la refractividad."""

    frequency_ghz: Decimal
    dry_pressure_hpa: Decimal
    vapour_pressure_hpa: Decimal
    temperature_k: Decimal
    n_oxygen: Decimal
    n_water: Decimal
    n_dry_continuum: Decimal
    gamma_oxygen_db_km: Decimal
    gamma_water_db_km: Decimal
    gamma_db_km: Decimal
    checks: tuple


def _oxygen(f: Decimal, p: Decimal, e: Decimal, th: Decimal) -> tuple:
    ctx = make_context()
    total = _D(0)
    for f0, a1, a2, a3, a4, a5, a6 in _OXYGEN:
        s = ctx.multiply(ctx.multiply(ctx.multiply(a1, _D("1E-7")), p),
                         ctx.multiply(ctx.power(th, 3), ctx.exp(ctx.multiply(a2, ctx.subtract(1, th)))))
        df = ctx.multiply(ctx.multiply(a3, _D("1E-4")),
                          ctx.add(ctx.multiply(p, ctx.power(th, ctx.subtract(_D("0.8"), a4))),
                                  ctx.multiply(ctx.multiply(_D("1.1"), e), th)))
        df = ctx.sqrt(ctx.add(ctx.multiply(df, df), _D("2.25E-6")))
        delta = ctx.multiply(ctx.multiply(ctx.add(a5, ctx.multiply(a6, th)), _D("1E-4")),
                             ctx.multiply(ctx.add(p, e), ctx.power(th, _D("0.8"))))
        total = ctx.add(total, ctx.multiply(s, _shape(f, f0, df, delta)))
    d = ctx.multiply(_D("5.6E-4"), ctx.multiply(ctx.add(p, e), ctx.power(th, _D("0.8"))))
    fd = ctx.divide(f, d)
    debye = ctx.divide(_D("6.14E-5"), ctx.multiply(d, ctx.add(1, ctx.multiply(fd, fd))))
    n2 = ctx.divide(ctx.multiply(ctx.multiply(_D("1.4E-12"), p), ctx.power(th, _D("1.5"))),
                    ctx.add(1, ctx.multiply(_D("1.9E-5"), ctx.power(f, _D("1.5")))))
    nd = ctx.multiply(ctx.multiply(ctx.multiply(f, p), ctx.multiply(th, th)), ctx.add(debye, n2))
    return ctx.add(total, nd), nd


def _water(f: Decimal, p: Decimal, e: Decimal, th: Decimal) -> Decimal:
    ctx = make_context()
    total = _D(0)
    for f0, b1, b2, b3, b4, b5, b6 in _WATER:
        s = ctx.multiply(ctx.multiply(ctx.multiply(b1, _D("0.1")), e),
                         ctx.multiply(ctx.power(th, _D("3.5")), ctx.exp(ctx.multiply(b2, ctx.subtract(1, th)))))
        df = ctx.multiply(ctx.multiply(b3, _D("1E-4")),
                          ctx.add(ctx.multiply(p, ctx.power(th, b4)),
                                  ctx.multiply(ctx.multiply(b5, e), ctx.power(th, b6))))
        df = ctx.add(ctx.multiply(_D("0.535"), df),
                     ctx.sqrt(ctx.add(ctx.multiply(_D("0.217"), ctx.multiply(df, df)),
                                      ctx.divide(ctx.multiply(_D("2.1316E-12"), ctx.multiply(f0, f0)), th))))
        total = ctx.add(total, ctx.multiply(s, _shape(f, f0, df, _D(0))))
    return total


def gas_specific_attenuation(frequency_ghz: object, dry_pressure_hpa: object,
                             temperature_k: object, *, vapour_density_g_m3: object | None = None,
                             vapour_pressure_hpa: object | None = None) -> GasSpecificAttenuation:
    """P.676-13 Anexo 1 ec. (1): γ = γo + γw = 0,1820·f·(N''O + N''W) dB/km.

    ``dry_pressure_hpa`` es la presión del aire seco p (la total es p + e).
    El vapor se da como densidad ρ (g/m³, se convierte con la ec. 4) o como
    presión parcial e (hPa): exactamente uno de los dos.
    """
    f = _dec(frequency_ghz, "frecuencia")
    p = _dec(dry_pressure_hpa, "presión seca")
    t = _dec(temperature_k, "temperatura")
    if f < 1 or f > 1000:
        raise _fail(ControlStatus.UNSUPPORTED, "P.676-13 Anexo 1 solo cubre 1-1000 GHz")
    if p < 0 or t <= 0:
        raise _fail(ControlStatus.INVALID, "presión negativa o temperatura no positiva")
    if (vapour_density_g_m3 is None) == (vapour_pressure_hpa is None):
        raise _fail(ControlStatus.INVALID, "dar exactamente uno: densidad de vapor o presión de vapor")
    if vapour_density_g_m3 is not None:
        e = water_vapour_pressure_hpa(vapour_density_g_m3, t)
    else:
        e = _dec(vapour_pressure_hpa, "presión de vapor")
        if e < 0:
            raise _fail(ControlStatus.INVALID, "presión de vapor negativa")
    if p + e == 0:
        raise _fail(ControlStatus.INVALID, "presión total nula: fuera del modelo (vacío)")
    ctx = make_context()
    th = ctx.divide(300, t)
    n_o, n_d = _oxygen(f, p, e, th)
    n_w = _water(f, p, e, th)
    k = ctx.multiply(_D("0.1820"), f)
    g_o = ctx.multiply(k, n_o)
    g_w = ctx.multiply(k, n_w)
    g = ctx.add(g_o, g_w)
    checks = (
        compare("γ = 0,1820·f·(N''O + N''W)", g, ctx.multiply(k, ctx.add(n_o, n_w)), INV_TOL),
        Check("γo ≥ 0 y γw ≥ 0", g_o >= 0 and g_w >= 0, _D(0), _D(0)),
        Check("e = 0 ⇒ γw = 0", e != 0 or g_w == 0, _D(0), _D(0)),
    )
    require_verified(checks, "atenuación específica por gases")
    return GasSpecificAttenuation(f, p, e, t, n_o, n_w, n_d, g_o, g_w, g, checks)


# --- Anexo 2: trayecto oblicuo instantáneo (§1.1 oxígeno, §2.1 vapor) ---------

def _part1() -> tuple:
    from academic_core.domain.circuits.satcom.p676_part1 import P676_PART1
    return tuple(tuple(_D(x) for x in row) for row in P676_PART1)


_HW_A = _D("5.6585E-5")
_HW_B = _D("1.8348")
_HW_LINES = ((_D("22.235080"), _D("2.6846"), _D("2.7649")),
             (_D("183.310087"), _D("5.8905"), _D("4.9219")),
             (_D("325.152888"), _D("2.9810"), _D("3.0748")))


def oxygen_height_coefficients(frequency_ghz: object) -> tuple:
    """(ao, bo, co, do) por interpolación lineal en el fichero Part 1 (1-350 GHz)."""
    f = _dec(frequency_ghz, "frecuencia")
    if f < 1 or f > 350:
        raise _fail(ControlStatus.UNSUPPORTED, "Part 1 de P.676-13 solo cubre 1-350 GHz")
    table = _part1()
    ctx = make_context()
    for lo, hi in zip(table, table[1:]):
        if lo[0] <= f <= hi[0]:
            w = ctx.divide(ctx.subtract(f, lo[0]), ctx.subtract(hi[0], lo[0]))
            return tuple(ctx.add(a, ctx.multiply(w, ctx.subtract(b, a))) for a, b in zip(lo[1:], hi[1:]))
    raise _fail(ControlStatus.NUMERIC_ERROR, "frecuencia no encontrada en Part 1")


def water_equivalent_height_km(frequency_ghz: object) -> Decimal:
    """Ec. (37): hw(f) = A·f + B + Σ ai/((f − fi)² + bi), km."""
    f = _dec(frequency_ghz, "frecuencia")
    ctx = make_context()
    h = ctx.add(ctx.multiply(_HW_A, f), _HW_B)
    for fi, a, b in _HW_LINES:
        d = ctx.subtract(f, fi)
        h = ctx.add(h, ctx.divide(a, ctx.add(ctx.multiply(d, d), b)))
    return h


@dataclass(frozen=True)
class SlantGasAttenuation:
    """P.676-13 Anexo 2 ecs. (29)-(31) y (35)-(37)."""

    vapour_pressure_hpa: Decimal
    dry_pressure_hpa: Decimal
    surface: GasSpecificAttenuation
    oxygen_height_km: Decimal
    water_height_km: Decimal
    oxygen_zenith_db: Decimal
    water_zenith_db: Decimal
    oxygen_db: Decimal
    water_db: Decimal
    total_db: Decimal


def slant_gas_attenuation_instantaneous(*, frequency_ghz: object, total_pressure_hpa: object,
                                        temperature_k: object, vapour_density_g_m3: object,
                                        elevation_deg: object) -> SlantGasAttenuation:
    """Ao + Aw en trayecto oblicuo con datos de superficie instantáneos.

    es = ρws·Ts/216,7; ps = Ps − es; γo y γw del Anexo 1 en superficie;
    Ao = γo·ho/sin θ con ho de la ec. (31); Aw = γw·hw/sin θ (método 1).
    Dominio: 1-350 GHz (Part 1); 0° < θ ≤ 90° (el Anexo 2 no da límite
    inferior: con θ pequeño, 1/sin θ crece sin límite; se exige θ ≥ 5°,
    como P.618/P.840, y fuera se responde UNSUPPORTED).
    """
    from academic_core.domain.circuits.math import decimal_pi, decimal_sin
    f = _dec(frequency_ghz, "frecuencia")
    ps_tot = _dec(total_pressure_hpa, "presión total")
    t = _dec(temperature_k, "temperatura")
    th = _dec(elevation_deg, "elevación")
    if th < 5 or th > 90:
        raise _fail(ControlStatus.UNSUPPORTED, "se exige 5° ≤ θ ≤ 90° (supuesto documentado)")
    e = water_vapour_pressure_hpa(vapour_density_g_m3, t)
    rho = _dec(vapour_density_g_m3, "densidad de vapor")
    ctx = make_context()
    p = ctx.subtract(ps_tot, e)
    if p < 0:
        raise _fail(ControlStatus.INVALID, "presión de vapor mayor que la total")
    ao, bo, co, do = oxygen_height_coefficients(f)
    surf = gas_specific_attenuation(f, p, t, vapour_pressure_hpa=e)
    ho = ctx.add(ctx.add(ao, ctx.multiply(bo, t)), ctx.add(ctx.multiply(co, ps_tot), ctx.multiply(do, rho)))
    hw = water_equivalent_height_km(f)
    s = decimal_sin(ctx.divide(ctx.multiply(th, decimal_pi()), 180))
    oz = ctx.multiply(surf.gamma_oxygen_db_km, ho)
    wz = ctx.multiply(surf.gamma_water_db_km, hw)
    a_o = ctx.divide(oz, s)
    a_w = ctx.divide(wz, s)
    return SlantGasAttenuation(e, p, surf, ho, hw, oz, wz, a_o, a_w, ctx.add(a_o, a_w))


# --- Anexo 2 §2.2-2.4: vapor con contenido integrado (K_V, fichero Part 2) ----

def _part2() -> tuple:
    from academic_core.domain.circuits.satcom.p676_part2 import P676_PART2
    return tuple(tuple(_D(x) for x in row) for row in P676_PART2)


def _interp(table: tuple, f: Decimal) -> tuple:
    ctx = make_context()
    for lo, hi in zip(table, table[1:]):
        if lo[0] <= f <= hi[0]:
            w = ctx.divide(ctx.subtract(f, lo[0]), ctx.subtract(hi[0], lo[0]))
            return tuple(ctx.add(a, ctx.multiply(w, ctx.subtract(b, a))) for a, b in zip(lo[1:], hi[1:]))
    raise _fail(ControlStatus.NUMERIC_ERROR, "frecuencia no encontrada en la tabla")


def water_kv_coefficient(frequency_ghz: object, total_pressure_hpa: object, temperature_k: object,
                         vapour_density_g_m3: object) -> tuple:
    """K_V = aV + bV·ρ + cV·T + dV·P (ecs. 39/41/43); devuelve (aV, bV, cV, dV, K_V)."""
    f = _dec(frequency_ghz, "frecuencia")
    p = _dec(total_pressure_hpa, "presión total")
    t = _dec(temperature_k, "temperatura")
    rho = _dec(vapour_density_g_m3, "densidad de vapor")
    if f < 1 or f > 350:
        raise _fail(ControlStatus.UNSUPPORTED, "Part 2 de P.676-13 solo cubre 1-350 GHz")
    if p <= 0 or t <= 0 or rho < 0:
        raise _fail(ControlStatus.INVALID, "P > 0, T > 0 y ρ ≥ 0")
    a, b, c, d = _interp(_part2(), f)
    ctx = make_context()
    kv = ctx.add(ctx.add(a, ctx.multiply(b, rho)), ctx.add(ctx.multiply(c, t), ctx.multiply(d, p)))
    return a, b, c, d, kv


@dataclass(frozen=True)
class WaterVapourSlant:
    """Aw cenital y en trayecto oblicuo (θ = None si no se da elevación)."""

    k_v: Decimal
    integrated_vapour_kg_m2: Decimal
    zenith_db: Decimal
    slant_db: Decimal | None


def _slant(zen: Decimal, elevation_deg: object | None) -> Decimal | None:
    if elevation_deg is None:
        return None
    from academic_core.domain.circuits.math import decimal_pi, decimal_sin
    th = _dec(elevation_deg, "elevación")
    if th < 5 or th > 90:
        raise _fail(ControlStatus.UNSUPPORTED, "se exige 5° ≤ θ ≤ 90° (supuesto documentado)")
    ctx = make_context()
    return ctx.divide(zen, decimal_sin(ctx.divide(ctx.multiply(th, decimal_pi()), 180)))


def water_vapour_attenuation_integrated(*, frequency_ghz: object, total_pressure_hpa: object,
                                        temperature_k: object, vapour_density_g_m3: object,
                                        integrated_vapour_kg_m2: object,
                                        elevation_deg: object | None = None) -> WaterVapourSlant:
    """Ecs. (38)/(40): Aw = K_V·V/sin θ (V instantáneo o V(p), en kg/m²)."""
    v = _dec(integrated_vapour_kg_m2, "contenido integrado de vapor")
    if v < 0:
        raise _fail(ControlStatus.INVALID, "contenido integrado de vapor negativo")
    kv = water_kv_coefficient(frequency_ghz, total_pressure_hpa, temperature_k, vapour_density_g_m3)[4]
    zen = make_context().multiply(kv, v)
    return WaterVapourSlant(kv, v, zen, _slant(zen, elevation_deg))


def water_vapour_attenuation_weibull(*, frequency_ghz: object, total_pressure_hpa: object,
                                     temperature_k: object, vapour_density_g_m3: object,
                                     percentage: object, scale: object, shape: object,
                                     elevation_deg: object | None = None) -> WaterVapourSlant:
    """Ec. (42): Aw = λ·K_V·[−ln(p/100)]^(1/k) / sin θ; 0 < p < 100, λ ≥ 0, k > 0.

    λ y k (parámetros de Weibull del vapor en superficie) son datos (mapas de
    P.2145, no implementados). Sin elevación se devuelve solo el cenital.
    """
    p = _dec(percentage, "porcentaje")
    lam = _dec(scale, "λ")
    k = _dec(shape, "k")
    if p <= 0 or p >= 100 or lam < 0 or k <= 0:
        raise _fail(ControlStatus.INVALID, "0 < p < 100, λ ≥ 0 y k > 0")
    kv = water_kv_coefficient(frequency_ghz, total_pressure_hpa, temperature_k, vapour_density_g_m3)[4]
    ctx = make_context()
    v = ctx.multiply(lam, ctx.power(ctx.minus(ctx.ln(ctx.divide(p, 100))), ctx.divide(1, k)))
    zen = ctx.multiply(kv, v)
    return WaterVapourSlant(kv, v, zen, _slant(zen, elevation_deg))


@dataclass(frozen=True)
class SlantGasStatistical:
    """P.676-13 Anexo 2 ecs. (32)-(34) (oxígeno) y (40)-(41) (vapor)."""

    mean_vapour_pressure_hpa: Decimal
    mean_dry_pressure_hpa: Decimal
    gamma_oxygen_db_km: Decimal
    oxygen_height_km: Decimal
    oxygen_zenith_db: Decimal
    oxygen_db: Decimal
    k_v: Decimal
    water_zenith_db: Decimal
    water_db: Decimal
    total_db: Decimal


def slant_gas_attenuation_statistical(*, frequency_ghz: object, mean_pressure_hpa: object,
                                      mean_temperature_k: object, mean_vapour_density_g_m3: object,
                                      pressure_p_hpa: object, temperature_p_k: object,
                                      vapour_density_p_g_m3: object, integrated_vapour_p_kg_m2: object,
                                      elevation_deg: object) -> SlantGasStatistical:
    """Atenuación por gases excedida el p %: γo con las medias, ho con los valores en p,
    Aw = K_V(medias)·V(p)/sin θ. Las medias y los valores en p son datos (mapas P.2145)."""
    f = _dec(frequency_ghz, "frecuencia")
    pm = _dec(mean_pressure_hpa, "presión media")
    tm = _dec(mean_temperature_k, "temperatura media")
    rm = _dec(mean_vapour_density_g_m3, "densidad media de vapor")
    pp = _dec(pressure_p_hpa, "presión en p")
    tp = _dec(temperature_p_k, "temperatura en p")
    rp = _dec(vapour_density_p_g_m3, "densidad de vapor en p")
    em = water_vapour_pressure_hpa(rm, tm)
    ctx = make_context()
    dry = ctx.subtract(pm, em)
    if dry < 0:
        raise _fail(ControlStatus.INVALID, "presión de vapor media mayor que la total")
    if pp <= 0 or tp <= 0 or rp < 0:
        raise _fail(ControlStatus.INVALID, "P(p) > 0, T(p) > 0 y ρ(p) ≥ 0")
    surf = gas_specific_attenuation(f, dry, tm, vapour_pressure_hpa=em)
    ao, bo, co, do = oxygen_height_coefficients(f)
    ho = ctx.add(ctx.add(ao, ctx.multiply(bo, tp)), ctx.add(ctx.multiply(co, pp), ctx.multiply(do, rp)))
    oz = ctx.multiply(surf.gamma_oxygen_db_km, ho)
    a_o = _slant(oz, elevation_deg)
    w = water_vapour_attenuation_integrated(frequency_ghz=f, total_pressure_hpa=pm, temperature_k=tm,
                                            vapour_density_g_m3=rm,
                                            integrated_vapour_kg_m2=integrated_vapour_p_kg_m2,
                                            elevation_deg=elevation_deg)
    return SlantGasStatistical(em, dry, surf.gamma_oxygen_db_km, ho, oz, a_o, w.k_v, w.zenith_db, w.slant_db,
                               ctx.add(a_o, w.slant_db))
