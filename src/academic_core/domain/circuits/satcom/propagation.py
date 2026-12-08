"""Propagación en trayecto Tierra-espacio: lluvia (``ae-propagation/1``).

Implementa, en ``Decimal`` a 50 cifras:

- Rec. ITU-R P.838-3: coeficientes k y α de la atenuación específica por
  lluvia, ``γR = k·R^α`` (ecs. 1-5, tablas 1-4), de 1 a 1000 GHz.
- Rec. ITU-R P.618-14 §2.2.1.1: atenuación por lluvia en trayecto oblicuo
  excedida el p % de un año medio (pasos 2-10), hasta 55 GHz y para
  0,001 % ≤ p ≤ 5 %.
- Rec. ITU-R P.618-14 §2.4.1: centelleo troposférico (θ ≥ 5°).
- Rec. ITU-R P.618-14 §2.2.4.2: ganancia por diversidad de emplazamiento (d ≤ 20 km).
- Rec. ITU-R P.840-9 §2-3: coeficiente de atenuación del agua líquida de
  nube (doble Debye) y atenuación por nubes en trayecto oblicuo (§3.1/3.2
  con L dado y §3.3 log-normal con mL, sL, PL dados).

Lo que **no** hace (y se dice): no lee los mapas digitales de la UIT.
La altura de lluvia hR (P.839), la intensidad R0.01 (P.837), la altura de
la estación hs (P.1511), Nwet (P.453) y el contenido de agua de nube L o sus
parámetros log-normales (P.840 §4) son **datos de entrada**, como en un
enunciado.

Comprobaciones (``checks``): son invariantes internos del método
(LR = min de sus dos ramas, A0.01 = γ·LR·ν, Ap(0,01 %) = A0.01, k entre kH
y kV), no un segundo modelo físico. La evidencia independiente son los
ejemplos de validación oficiales de la UIT, en los tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.comms.metrics import q_function
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_atan
from academic_core.domain.circuits.orbital.transfers import Check, compare, require_verified

ENGINE_VERSION = "ae-propagation/1"

_D = Decimal
INV_TOL = _D("1E-40")

# P.838-3, tablas 1-4: (a_j, b_j, c_j) y (m, c).
_KH = ((_D("-5.33980"), _D("-0.10008"), _D("1.13098")),
       (_D("-0.35351"), _D("1.26970"), _D("0.45400")),
       (_D("-0.23789"), _D("0.86036"), _D("0.15354")),
       (_D("-0.94158"), _D("0.64552"), _D("0.16817")))
_KH_MC = (_D("-0.18961"), _D("0.71147"))
_KV = ((_D("-3.80595"), _D("0.56934"), _D("0.81061")),
       (_D("-3.44965"), _D("-0.22911"), _D("0.51059")),
       (_D("-0.39902"), _D("0.73042"), _D("0.11899")),
       (_D("0.50167"), _D("1.07319"), _D("0.27195")))
_KV_MC = (_D("-0.16398"), _D("0.63297"))
_AH = ((_D("-0.14318"), _D("1.82442"), _D("-0.55187")),
       (_D("0.29591"), _D("0.77564"), _D("0.19822")),
       (_D("0.32177"), _D("0.63773"), _D("0.13164")),
       (_D("-5.37610"), _D("-0.96230"), _D("1.47828")),
       (_D("16.1721"), _D("-3.29980"), _D("3.43990")))
_AH_MC = (_D("0.67849"), _D("-1.95537"))
_AV = ((_D("-0.07771"), _D("2.33840"), _D("-0.76284")),
       (_D("0.56727"), _D("0.95545"), _D("0.54039")),
       (_D("-0.20238"), _D("1.14520"), _D("0.26809")),
       (_D("-48.2991"), _D("0.791669"), _D("0.116226")),
       (_D("48.5833"), _D("0.791459"), _D("0.116479")))
_AV_MC = (_D("-0.053739"), _D("0.83433"))

EARTH_EFFECTIVE_RADIUS_KM = _D(8500)


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _rad(deg: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(deg, decimal_pi()), 180)


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, 180), decimal_pi())


def _fit(lf: Decimal, table: tuple, mc: tuple) -> Decimal:
    """Σ a_j·exp(-((log f - b_j)/c_j)²) + m·log f + c."""
    ctx = make_context()
    total = ctx.add(ctx.multiply(mc[0], lf), mc[1])
    for a, b, c in table:
        z = ctx.divide(ctx.subtract(lf, b), c)
        total = ctx.add(total, ctx.multiply(a, ctx.exp(ctx.minus(ctx.multiply(z, z)))))
    return total


@dataclass(frozen=True)
class RainCoefficients:
    """P.838-3: kH, αH, kV, αV a la frecuencia dada."""

    frequency_ghz: Decimal
    k_h: Decimal
    alpha_h: Decimal
    k_v: Decimal
    alpha_v: Decimal


def rain_coefficients(frequency_ghz: object) -> RainCoefficients:
    """P.838-3 ecs. (2)-(3); dominio 1 ≤ f ≤ 1000 GHz (fuera: UNSUPPORTED)."""
    f = _dec(frequency_ghz, "frecuencia")
    if f < 1 or f > 1000:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "P.838-3 solo cubre 1 GHz ≤ f ≤ 1000 GHz")
    ctx = make_context()
    lf = ctx.log10(f)
    ten = _D(10)
    k_h = ctx.power(ten, _fit(lf, _KH, _KH_MC))
    k_v = ctx.power(ten, _fit(lf, _KV, _KV_MC))
    return RainCoefficients(f, k_h, _fit(lf, _AH, _AH_MC), k_v, _fit(lf, _AV, _AV_MC))


@dataclass(frozen=True)
class SpecificRainAttenuation:
    """P.838-3 ecs. (1), (4), (5)."""

    coefficients: RainCoefficients
    k: Decimal
    alpha: Decimal
    rain_rate_mm_h: Decimal
    gamma_db_km: Decimal
    checks: tuple


def _angles(elevation_deg: Decimal, tilt_deg: Decimal) -> None:
    if elevation_deg < 0 or elevation_deg > 90:
        raise _fail(ControlStatus.INVALID, "elevación fuera de [0°, 90°]")
    if tilt_deg < -90 or tilt_deg > 90:
        raise _fail(ControlStatus.INVALID, "inclinación de polarización fuera de [-90°, 90°]")


def specific_rain_attenuation(rain_rate_mm_h: object, frequency_ghz: object,
                              elevation_deg: object, tilt_deg: object) -> SpecificRainAttenuation:
    """γR = k·R^α con k y α combinados por la geometría (P.838-3 ecs. 4-5).

    ``tilt_deg`` es la inclinación de la polarización respecto a la
    horizontal: 0 horizontal, 90 vertical, 45 circular.
    """
    r = _dec(rain_rate_mm_h, "intensidad de lluvia")
    if r < 0:
        raise _fail(ControlStatus.INVALID, "intensidad de lluvia negativa")
    th = _dec(elevation_deg, "elevación")
    tau = _dec(tilt_deg, "inclinación de polarización")
    _angles(th, tau)
    co = rain_coefficients(frequency_ghz)
    ctx = make_context()
    c = ctx.multiply(ctx.power(decimal_cos(_rad(th)), 2), decimal_cos(_rad(ctx.multiply(2, tau))))
    k = ctx.divide(ctx.add(ctx.add(co.k_h, co.k_v), ctx.multiply(ctx.subtract(co.k_h, co.k_v), c)), 2)
    kah = ctx.multiply(co.k_h, co.alpha_h)
    kav = ctx.multiply(co.k_v, co.alpha_v)
    alpha = ctx.divide(ctx.add(ctx.add(kah, kav), ctx.multiply(ctx.subtract(kah, kav), c)),
                       ctx.multiply(2, k))
    gamma = _D(0) if r == 0 else ctx.multiply(k, ctx.power(r, alpha))
    lo, hi = min(co.k_h, co.k_v), max(co.k_h, co.k_v)
    checks = (
        Check("k entre kH y kV (invariante de la ec. 4)", lo <= k <= hi, _D(0), _D(0)),
        compare("k·α = combinación de kH·αH y kV·αV (ec. 5 deshecha)",
                ctx.multiply(k, alpha),
                ctx.divide(ctx.add(ctx.add(kah, kav), ctx.multiply(ctx.subtract(kah, kav), c)), 2),
                INV_TOL),
    )
    require_verified(checks, "atenuación específica por lluvia")
    return SpecificRainAttenuation(co, k, alpha, r, gamma, checks)


@dataclass(frozen=True)
class SlantRainAttenuation:
    """P.618-14 §2.2.1.1: pasos 2-10 y atenuación excedida el p %."""

    slant_length_km: Decimal        # Ls
    horizontal_length_km: Decimal   # LG
    specific: SpecificRainAttenuation | None
    r001: Decimal
    zeta_deg: Decimal
    lr_km: Decimal
    chi_deg: Decimal
    nu001: Decimal
    effective_length_km: Decimal    # LE
    a001_db: Decimal
    beta: Decimal
    percentage: Decimal
    attenuation_db: Decimal         # Ap
    zero_reason: str
    checks: tuple


def _zero(ls: Decimal, lg: Decimal, p: Decimal, why: str) -> SlantRainAttenuation:
    z = _D(0)
    return SlantRainAttenuation(ls, lg, None, z, z, z, z, z, z, z, z, p, z, why, ())


def slant_path_rain_attenuation(*, latitude_deg: object, station_height_km: object,
                                frequency_ghz: object, elevation_deg: object,
                                tilt_deg: object, percentage: object,
                                rain_height_km: object, r001_mm_h: object,
                                earth_radius_km: object = EARTH_EFFECTIVE_RADIUS_KM
                                ) -> SlantRainAttenuation:
    """Atenuación por lluvia excedida el ``percentage`` % de un año medio.

    Dominio: f ≤ 55 GHz y 0,001 % ≤ p ≤ 5 % (fuera: UNSUPPORTED, como dice
    la Recomendación); elevación en (0°, 90°]. hR y R0.01 son datos.
    """
    phi = _dec(latitude_deg, "latitud")
    hs = _dec(station_height_km, "altura de la estación")
    f = _dec(frequency_ghz, "frecuencia")
    th = _dec(elevation_deg, "elevación")
    tau = _dec(tilt_deg, "inclinación de polarización")
    p = _dec(percentage, "porcentaje")
    hr = _dec(rain_height_km, "altura de lluvia")
    r001 = _dec(r001_mm_h, "R0.01")
    re = _dec(earth_radius_km, "radio efectivo")
    if phi < -90 or phi > 90:
        raise _fail(ControlStatus.INVALID, "latitud fuera de [-90°, 90°]")
    _angles(th, tau)
    if th == 0:
        raise _fail(ControlStatus.INVALID, "elevación 0°: trayecto rasante fuera del método")
    if f > 55:
        raise _fail(ControlStatus.UNSUPPORTED, "P.618-14 §2.2.1.1 solo vale hasta 55 GHz")
    if p < _D("0.001") or p > 5:
        raise _fail(ControlStatus.UNSUPPORTED, "P.618-14 paso 10 solo vale para 0,001 % ≤ p ≤ 5 %")
    if r001 < 0 or re <= 0:
        raise _fail(ControlStatus.INVALID, "R0.01 negativa o radio efectivo no positivo")
    ctx = make_context()
    s = decimal_sin(_rad(th))
    # θ = 90°: cos θ = 0 exacto (la serie da ±1E-50 y √(LG·γ/f) fallaría con LG < 0)
    cth = _D(0) if th == 90 else decimal_cos(_rad(th))
    dh = ctx.subtract(hr, hs)
    if dh <= 0:
        return _zero(_D(0), _D(0), p, "hR − hs ≤ 0: atenuación nula (paso 2)")
    if th >= 5:
        ls = ctx.divide(dh, s)
    else:
        root = ctx.sqrt(ctx.add(ctx.multiply(s, s), ctx.divide(ctx.multiply(2, dh), re)))
        ls = ctx.divide(ctx.multiply(2, dh), ctx.add(root, s))
    lg = ctx.multiply(ls, cth)
    if r001 == 0:
        return _zero(ls, lg, p, "R0.01 = 0: atenuación nula (paso 4)")
    sp = specific_rain_attenuation(r001, f, th, tau)
    g = sp.gamma_db_km
    one = _D(1)
    r = ctx.divide(one, ctx.subtract(
        ctx.add(one, ctx.multiply(_D("0.78"), ctx.sqrt(ctx.divide(ctx.multiply(lg, g), f)))),
        ctx.multiply(_D("0.38"), ctx.subtract(one, ctx.exp(ctx.multiply(-2, lg))))))
    # LG = 0 (θ = 90°): ζ = atan(+∞) = 90° = θ → rama hR−hs / sin θ, sin dividir por cos θ = 0
    zeta = _D(90) if lg == 0 else _deg(decimal_atan(ctx.divide(dh, ctx.multiply(lg, r))))
    lr = ctx.divide(ctx.multiply(lg, r), cth) if zeta > th else ctx.divide(dh, s)
    lr_b = ctx.divide(dh, s)
    lr_min = lr_b if cth == 0 else min(ctx.divide(ctx.multiply(lg, r), cth), lr_b)
    aphi = ctx.abs(phi)
    chi = ctx.subtract(36, aphi) if aphi < 36 else _D(0)
    e = ctx.exp(ctx.minus(ctx.divide(th, ctx.add(one, chi))))
    inner = ctx.subtract(
        ctx.divide(ctx.multiply(ctx.multiply(31, ctx.subtract(one, e)), ctx.sqrt(ctx.multiply(lr, g))),
                   ctx.multiply(f, f)),
        _D("0.45"))
    nu = ctx.divide(one, ctx.add(one, ctx.multiply(ctx.sqrt(s), inner)))
    le = ctx.multiply(lr, nu)
    a001 = ctx.multiply(g, le)
    if p >= 1 or aphi >= 36:
        beta = _D(0)
    elif th >= 25:
        beta = ctx.multiply(_D("-0.005"), ctx.subtract(aphi, 36))
    else:
        beta = ctx.subtract(ctx.add(ctx.multiply(_D("-0.005"), ctx.subtract(aphi, 36)), _D("1.8")),
                            ctx.multiply(_D("4.25"), s))

    def _ap(pp: Decimal) -> Decimal:
        expo = ctx.minus(ctx.subtract(ctx.add(_D("0.655"), ctx.multiply(_D("0.033"), ctx.ln(pp))),
                             ctx.add(ctx.multiply(_D("0.045"), ctx.ln(a001)),
                                     ctx.multiply(ctx.multiply(beta, ctx.subtract(one, pp)), s))))
        return ctx.multiply(a001, ctx.power(ctx.divide(pp, _D("0.01")), expo))

    ap = _ap(p)
    checks = (
        compare("LR = min(LG·r/cos θ, (hR−hs)/sin θ)", lr, lr_min, INV_TOL),
        compare("A0.01 = γR·LR·ν0.01", a001, ctx.multiply(ctx.multiply(g, lr), nu), INV_TOL),
        compare("ec. (8) en p = 0,01 % devuelve A0.01", _ap(_D("0.01")), a001, INV_TOL),
        Check("LE > 0 y A0.01 > 0", le > 0 and a001 > 0, _D(0), _D(0)),
    )
    require_verified(checks, "atenuación por lluvia en trayecto oblicuo")
    return SlantRainAttenuation(ls, lg, sp, r, zeta, lr, chi, nu, le, a001, beta, p, ap, "", checks)


@dataclass(frozen=True)
class Scintillation:
    """P.618-14 §2.4.1: centelleo troposférico (θ ≥ 5°)."""

    sigma_ref_db: Decimal
    effective_path_m: Decimal       # L
    effective_diameter_m: Decimal   # Deff
    x: Decimal
    g: Decimal
    sigma_db: Decimal
    a_p: Decimal
    percentage: Decimal
    fade_depth_db: Decimal          # A(p)
    zero_reason: str
    checks: tuple


TURBULENT_LAYER_M = _D(1000)


def scintillation_fade_depth(*, frequency_ghz: object, elevation_deg: object,
                             antenna_diameter_m: object, antenna_efficiency: object,
                             percentage: object, n_wet: object,
                             total_attenuation_range: bool = False) -> Scintillation:
    """Profundidad de desvanecimiento por centelleo excedida el p % (pasos 3-9).

    ``total_attenuation_range=True`` es el uso de §2.5: allí A_S(p) se estima «por la ec. (49)» para
    p de 50 % a 0,001 %, así que la ec. (48) se aplica también en 0,001 % ≤ p < 0,01 % (es lo que hace
    la hoja oficial «Att_Tot», bloque de Ginebra). Fuera de §2.5 el dominio sigue siendo el de §2.4.1.

    ``n_wet`` es el término húmedo mediano de la refractividad (P.453): dato.
    Dominio: 4 ≤ f ≤ 55 GHz, θ ≥ 5°, 0,01 ≤ p ≤ 50 % (fuera: UNSUPPORTED; el
    borde 0,01 % lo usa el libro de validación de la UIT aunque el texto diga «<»);
    0 < η ≤ 1, D > 0.
    """
    f = _dec(frequency_ghz, "frecuencia")
    th = _dec(elevation_deg, "elevación")
    d = _dec(antenna_diameter_m, "diámetro")
    eta = _dec(antenna_efficiency, "eficiencia")
    p = _dec(percentage, "porcentaje")
    nw = _dec(n_wet, "Nwet")
    if f < 4 or f > 55:
        raise _fail(ControlStatus.UNSUPPORTED, "P.618-14 §2.4.1 solo vale para 4-55 GHz")
    if th < 5:
        raise _fail(ControlStatus.UNSUPPORTED, "θ < 5°: §2.4.1 no aplica (es §2.4.2/§2.4.3)")
    if th > 90:
        raise _fail(ControlStatus.INVALID, "elevación > 90°")
    # El texto dice 0,01 % < p ≤ 50 %, pero el libro oficial de validación de la
    # UIT (v8.3.0, hoja «P.618-14 A_Scint») evalúa p = 0,01 %: se admite el borde.
    p_min = _D("0.001") if total_attenuation_range else _D("0.01")
    if p < p_min or p > 50:
        raise _fail(ControlStatus.UNSUPPORTED,
                    f"§2.4.1 paso 8 solo vale para 0,01 % ≤ p ≤ 50 % (en §2.5, desde 0,001 %); p = {p}")
    if d <= 0 or eta <= 0 or eta > 1 or nw < 0:
        raise _fail(ControlStatus.INVALID, "D > 0, 0 < η ≤ 1 y Nwet ≥ 0")
    ctx = make_context()
    s = decimal_sin(_rad(th))
    sref = ctx.add(_D("3.6E-3"), ctx.multiply(_D("1E-4"), nw))
    lpath = ctx.divide(ctx.multiply(2, TURBULENT_LAYER_M),
                       ctx.add(ctx.sqrt(ctx.add(ctx.multiply(s, s), _D("2.35E-4"))), s))
    deff = ctx.multiply(ctx.sqrt(eta), d)
    x = ctx.multiply(ctx.multiply(_D("1.22"), ctx.multiply(deff, deff)), ctx.divide(f, lpath))
    arg = ctx.subtract(
        ctx.multiply(ctx.multiply(_D("3.86"), ctx.power(ctx.add(ctx.multiply(x, x), 1), ctx.divide(11, 12))),
                     decimal_sin(ctx.multiply(ctx.divide(11, 6), decimal_atan(ctx.divide(1, x))))),
        ctx.multiply(_D("7.08"), ctx.power(x, ctx.divide(5, 6))))
    lp = ctx.log10(p)
    a_p = ctx.add(ctx.add(ctx.multiply(_D("-0.061"), ctx.power(lp, 3)), ctx.multiply(_D("0.072"), ctx.multiply(lp, lp))),
                  ctx.add(ctx.multiply(_D("-1.71"), lp), 3))
    if arg < 0:
        z = _D(0)
        return Scintillation(sref, lpath, deff, x, z, z, a_p, p, z,
                             "argumento de la raíz de g(x) negativo (x ≳ 7): centelleo nulo (paso 6)", ())
    g = ctx.sqrt(arg)
    sigma = ctx.divide(ctx.multiply(ctx.multiply(sref, ctx.power(f, ctx.divide(7, 12))), g), ctx.power(s, _D("1.2")))
    a = ctx.multiply(a_p, sigma)
    checks = (
        compare("L·(√(sin²θ+2,35E-4)+sin θ) = 2·hL", ctx.multiply(lpath, ctx.add(ctx.sqrt(
            ctx.add(ctx.multiply(s, s), _D("2.35E-4"))), s)), ctx.multiply(2, TURBULENT_LAYER_M), INV_TOL),
        Check("0 < g(x) < 1 (g(0) = √(3,86·sin 165°) ≈ 0,9995 y g decrece)", 0 < g < 1, _D(0), _D(0)),
        Check("A(p) > 0", a > 0, _D(0), _D(0)),
    )
    require_verified(checks, "centelleo troposférico")
    return Scintillation(sref, lpath, deff, x, g, sigma, a_p, p, a, "", checks)


# --- P.840-9: nubes -----------------------------------------------------------

_KL_A = (_D("0.1522"), _D("11.51"), _D("-10.4912"))
_KL_F = (_D("-23.9589"), _D("219.2096"))
_KL_S = (_D("3.2991E3"), _D("2.7595E6"))
CLOUD_TEMPERATURE_K = _D("273.75")


@dataclass(frozen=True)
class CloudCoefficient:
    """P.840-9 ecs. (2)-(10): permitividad del agua (doble Debye) y Kl."""

    frequency_ghz: Decimal
    temperature_k: Decimal
    eps_real: Decimal
    eps_imag: Decimal
    eta: Decimal
    k_l: Decimal       # (dB/km)/(g/m³)


def cloud_liquid_coefficient(frequency_ghz: object, temperature_k: object) -> CloudCoefficient:
    """Kl(f, T) = 0,819·f / (ε''·(1+η²)); válido de 1 a 200 GHz (Rayleigh)."""
    f = _dec(frequency_ghz, "frecuencia")
    t = _dec(temperature_k, "temperatura")
    if f < 1 or f > 200:
        raise _fail(ControlStatus.UNSUPPORTED, "P.840-9 solo cubre 1-200 GHz")
    if t <= 0:
        raise _fail(ControlStatus.INVALID, "temperatura no positiva")
    ctx = make_context()
    th = ctx.subtract(ctx.divide(300, t), 1)
    e0 = ctx.add(_D("77.66"), ctx.multiply(_D("103.3"), th))
    e1 = ctx.multiply(_D("0.0671"), e0)
    e2 = _D("3.52")
    fp = ctx.add(ctx.subtract(_D("20.20"), ctx.multiply(146, th)), ctx.multiply(316, ctx.multiply(th, th)))
    fs = ctx.multiply(_D("39.8"), fp)
    up = ctx.add(1, ctx.power(ctx.divide(f, fp), 2))
    us = ctx.add(1, ctx.power(ctx.divide(f, fs), 2))
    eim = ctx.add(ctx.divide(ctx.multiply(f, ctx.subtract(e0, e1)), ctx.multiply(fp, up)),
                  ctx.divide(ctx.multiply(f, ctx.subtract(e1, e2)), ctx.multiply(fs, us)))
    ere = ctx.add(ctx.add(ctx.divide(ctx.subtract(e0, e1), up), ctx.divide(ctx.subtract(e1, e2), us)), e2)
    eta = ctx.divide(ctx.add(2, ere), eim)
    kl = ctx.divide(ctx.multiply(_D("0.819"), f), ctx.multiply(eim, ctx.add(1, ctx.multiply(eta, eta))))
    return CloudCoefficient(f, t, ere, eim, eta, kl)


def cloud_mass_absorption(frequency_ghz: object) -> Decimal:
    """K_L(f) = Kl(f, 273,75 K)·(A1·e^(−(f−f1)²/σ1) + A2·e^(−(f−f2)²/σ2) + A3), dB/(kg/m²)."""
    co = cloud_liquid_coefficient(frequency_ghz, CLOUD_TEMPERATURE_K)
    ctx = make_context()
    f = co.frequency_ghz
    s = _KL_A[2]
    for a, f0, sg in ((_KL_A[0], _KL_F[0], _KL_S[0]), (_KL_A[1], _KL_F[1], _KL_S[1])):
        d = ctx.subtract(f, f0)
        s = ctx.add(s, ctx.multiply(a, ctx.exp(ctx.minus(ctx.divide(ctx.multiply(d, d), sg)))))
    return ctx.multiply(co.k_l, s)


def _theta_cloud(elevation_deg: object) -> Decimal:
    th = _dec(elevation_deg, "elevación")
    if th < 5 or th > 90:
        raise _fail(ControlStatus.UNSUPPORTED, "P.840-9 pide 5° ≤ θ ≤ 90°")
    return th


def cloud_attenuation(frequency_ghz: object, elevation_deg: object, liquid_water_kg_m2: object) -> Decimal:
    """P.840-9 ecs. (11)/(13): Ac = K_L(f)·L/sin θ (L instantáneo o L(p))."""
    th = _theta_cloud(elevation_deg)
    lw = _dec(liquid_water_kg_m2, "contenido de agua líquida")
    if lw < 0:
        raise _fail(ControlStatus.INVALID, "contenido de agua líquida negativo")
    ctx = make_context()
    return ctx.divide(ctx.multiply(cloud_mass_absorption(frequency_ghz), lw), decimal_sin(_rad(th)))


def inverse_q(prob: object) -> Decimal:
    """Q⁻¹(y) para 0 < y < 1 por Newton sobre Q (``comms.metrics.q_function``).

    Falla cerrado (MAX_ITERATIONS) si no converge; el resultado se comprueba
    sustituyendo: |Q(x) − y| ≤ 1E-30·y.
    """
    y = _dec(prob, "probabilidad")
    if y <= 0 or y >= 1:
        raise _fail(ControlStatus.INVALID, "Q⁻¹ exige 0 < y < 1")
    ctx = make_context()
    root2pi = ctx.sqrt(ctx.multiply(2, decimal_pi()))
    x = _D(0)
    for _ in range(200):
        phi = ctx.divide(ctx.exp(ctx.minus(ctx.divide(ctx.multiply(x, x), 2))), root2pi)
        step = ctx.divide(ctx.subtract(q_function(x), y), phi)
        cap = _D(2)
        if step > cap:
            step = cap
        elif step < -cap:
            step = ctx.minus(cap)
        x = ctx.add(x, step)
        if ctx.abs(step) < _D("1E-40"):
            break
    else:
        raise _fail(ControlStatus.MAX_ITERATIONS, "Q⁻¹: Newton no converge")
    if ctx.abs(ctx.subtract(q_function(x), y)) > ctx.multiply(_D("1E-30"), y):
        raise _fail(ControlStatus.INCONSISTENT, "Q⁻¹: la sustitución Q(x) = y no cuadra")
    return x


@dataclass(frozen=True)
class LognormalCloud:
    """P.840-9 §3.3."""

    k_l_mass: Decimal
    lognormal_term: Decimal     # e^(mL + sL·Q⁻¹(p/PL)), kg/m²
    zenith_db: Decimal
    attenuation_db: Decimal


def cloud_attenuation_lognormal(frequency_ghz: object, elevation_deg: object, percentage: object,
                                m_l: object, s_l: object, p_l: object) -> LognormalCloud:
    """Ac(f, p) = K_L·e^(mL + sL·Q⁻¹(p/PL))/sin θ para p < PL; 0 si p ≥ PL (ec. 15).

    p y PL en %, 0 < p ≤ 100, 0 < PL ≤ 100; sL ≥ 0.
    """
    th = _theta_cloud(elevation_deg)
    p = _dec(percentage, "porcentaje")
    ml = _dec(m_l, "mL")
    sl = _dec(s_l, "sL")
    pl = _dec(p_l, "PL")
    if p <= 0 or p > 100 or pl <= 0 or pl > 100 or sl < 0:
        raise _fail(ControlStatus.INVALID, "0 < p ≤ 100, 0 < PL ≤ 100 y sL ≥ 0")
    kl = cloud_mass_absorption(frequency_ghz)
    ctx = make_context()
    if p >= pl:
        z = _D(0)
        return LognormalCloud(kl, z, z, z)
    term = ctx.exp(ctx.add(ml, ctx.multiply(sl, inverse_q(ctx.divide(p, pl)))))
    zen = ctx.multiply(kl, term)
    return LognormalCloud(kl, term, zen, ctx.divide(zen, decimal_sin(_rad(th))))


# --- P.618-14 §2.5: atenuación total ------------------------------------------

def total_attenuation(*, percentage: object, gas_db: object, cloud_db: object,
                      rain_db: object, scintillation_db: object) -> Decimal:
    """P.618-14 ecs. (65)-(66): combinación de lluvia, gases, nubes y centelleo.

    AT = AG + √((AR + AC)² + AS²) si 0,001 % ≤ p ≤ 5 %;
    AT = AG + √(AC² + AS²)        si 5 % < p ≤ 50 % (la lluvia no entra).
    Las ecs. (67)-(68) (AC y AG tomados en 5 % para p < 5 %) son
    responsabilidad de quien da los datos: aquí entran ya evaluados.
    """
    p = _dec(percentage, "porcentaje")
    vals = [_dec(v, n) for v, n in ((gas_db, "AG"), (cloud_db, "AC"), (rain_db, "AR"), (scintillation_db, "AS"))]
    if any(v < 0 for v in vals):
        raise _fail(ControlStatus.INVALID, "las atenuaciones deben ser ≥ 0 dB")
    if p < _D("0.001") or p > 50:
        raise _fail(ControlStatus.UNSUPPORTED, "P.618-14 §2.5 solo vale para 0,001 % ≤ p ≤ 50 %")
    ag, ac, ar, asc = vals
    ctx = make_context()
    wet = ctx.add(ar, ac) if p <= 5 else ac
    return ctx.add(ag, ctx.sqrt(ctx.add(ctx.multiply(wet, wet), ctx.multiply(asc, asc))))


# --- P.618-14 §4.1: XPD por hidrometeoros --------------------------------------

_SIGMA_BY_P = {_D(1): _D(0), _D("0.1"): _D(5), _D("0.01"): _D(10), _D("0.001"): _D(15)}


@dataclass(frozen=True)
class RainXpd:
    """P.618-14 §4.1, pasos 1-8."""

    c_f: Decimal
    v_f: Decimal
    c_a: Decimal
    c_tau: Decimal
    c_theta: Decimal
    c_sigma: Decimal
    xpd_rain_db: Decimal
    c_ice_db: Decimal
    xpd_db: Decimal


def rain_xpd(*, percentage: object, frequency_ghz: object, elevation_deg: object,
             tilt_deg: object, rain_attenuation_db: object) -> RainXpd:
    """XPD no excedida el p % a partir de Ap (CPA), ecs. (71)-(78).

    Dominio: 6 ≤ f ≤ 55 GHz, θ ≤ 60°, Ap > 0 y p ∈ {1; 0,1; 0,01; 0,001} %,
    los únicos para los que el texto da σ (fuera: UNSUPPORTED).
    Supuesto de frontera (el texto impreso no deja ver los signos ≤/<):
    cada tramo de Cf y V(f) incluye su extremo inferior; el último, también
    el superior (55 GHz). En 9, 20, 36 y 40 GHz las ramas no coinciden.
    """
    p = _dec(percentage, "porcentaje")
    f = _dec(frequency_ghz, "frecuencia")
    th = _dec(elevation_deg, "elevación")
    tau = _dec(tilt_deg, "inclinación de polarización")
    ap = _dec(rain_attenuation_db, "Ap")
    if f < 6 or f > 55:
        raise _fail(ControlStatus.UNSUPPORTED, "§4.1 vale para 6-55 GHz (por debajo, escalado §4.3)")
    if th < 0 or th > 60:
        raise _fail(ControlStatus.UNSUPPORTED, "§4.1 vale para 0° ≤ θ ≤ 60°")
    if tau < -90 or tau > 90:
        raise _fail(ControlStatus.INVALID, "inclinación de polarización fuera de [-90°, 90°]")
    if ap <= 0:
        raise _fail(ControlStatus.INVALID, "Ap debe ser > 0 dB (log Ap)")
    sigma = _SIGMA_BY_P.get(p.normalize())
    if sigma is None:
        raise _fail(ControlStatus.UNSUPPORTED, "σ solo está definido para p = 1; 0,1; 0,01; 0,001 %")
    ctx = make_context()
    lf = ctx.log10(f)
    if f < 9:
        cf = ctx.subtract(ctx.multiply(60, lf), _D("28.3"))
        v = ctx.multiply(_D("30.8"), ctx.power(f, _D("-0.21")))
    elif f < 36:
        cf = ctx.add(ctx.multiply(26, lf), _D("4.1"))
        v = (ctx.multiply(_D("12.8"), ctx.power(f, _D("0.19"))) if f < 20 else _D("22.6"))
    else:
        cf = ctx.subtract(ctx.multiply(_D("35.9"), lf), _D("11.3"))
        v = _D("22.6") if f < 40 else ctx.multiply(_D("13.0"), ctx.power(f, _D("0.15")))
    ca = ctx.multiply(v, ctx.log10(ap))
    ctau = ctx.minus(ctx.multiply(10, ctx.log10(ctx.subtract(1, ctx.multiply(_D("0.484"), ctx.add(1, decimal_cos(_rad(ctx.multiply(4, tau)))))))))
    cth = ctx.minus(ctx.multiply(40, ctx.log10(decimal_cos(_rad(th)))))
    cs = ctx.multiply(_D("0.0053"), ctx.multiply(sigma, sigma))
    xr = ctx.add(ctx.add(ctx.subtract(cf, ca), ctau), ctx.add(cth, cs))
    cice = ctx.divide(ctx.multiply(xr, ctx.add(_D("0.3"), ctx.multiply(_D("0.1"), ctx.log10(p)))), 2)
    return RainXpd(cf, v, ca, ctau, cth, cs, xr, cice, ctx.subtract(xr, cice))


def xpd_frequency_polarization_scaling(*, xpd1_db: object, f1_ghz: object, tilt1_deg: object,
                                       f2_ghz: object, tilt2_deg: object) -> Decimal:
    """P.618-14 §4.3, ec. (79): XPD2 = XPD1 − 20·log[f2·√(1 − 0,484(1 + cos 4τ2)) /
    (f1·√(1 − 0,484(1 + cos 4τ1)))], con 4 ≤ f1, f2 ≤ 30 GHz.

    Sin caso oficial en el libro de validación de la UIT (no hay hoja de §4.3):
    solo se verifican identidades y dominio.
    """
    x1 = _dec(xpd1_db, "XPD1")
    f1 = _dec(f1_ghz, "f1")
    f2 = _dec(f2_ghz, "f2")
    t1 = _dec(tilt1_deg, "τ1")
    t2 = _dec(tilt2_deg, "τ2")
    for f in (f1, f2):
        if not (4 <= f <= 30):
            raise _fail(ControlStatus.UNSUPPORTED, "la ec. (79) vale para 4 ≤ f ≤ 30 GHz")
    ctx = make_context()

    def g(tau: Decimal) -> Decimal:
        return ctx.sqrt(ctx.subtract(1, ctx.multiply(_D("0.484"), ctx.add(1, decimal_cos(_rad(ctx.multiply(4, tau)))))))

    return ctx.subtract(x1, ctx.multiply(20, ctx.log10(ctx.divide(ctx.multiply(f2, g(t2)), ctx.multiply(f1, g(t1))))))


# --- P.618-14 §2.4.2-2.4.3: centelleo/multitrayecto a θ < 5° ---------------------------------

def _geoclimatic_kw(p_l: Decimal, c0: Decimal, lat: Decimal, ctx) -> Decimal:
    """Ec. (50)-(53): K_w = pL^1,5 · 10^((C0 + C_Lat)/10)."""
    a = ctx.abs(lat)
    clat = _D(0) if a <= 53 else (ctx.add(-53, a) if a <= 60 else _D(7))
    return ctx.multiply(ctx.power(p_l, _D("1.5")), ctx.power(10, ctx.divide(ctx.add(c0, clat), 10)))


def _nu(lat: Decimal, ctx) -> Decimal:
    """Ec. (55): ν = −1,8 − 5,6·log10(1,1 ± |cos 2ψ|^0,7); + si |ψ| ≤ 45°, − si > 45°."""
    c = ctx.power(ctx.abs(decimal_cos(_rad(ctx.multiply(2, lat)))), _D("0.7"))
    inner = ctx.add(_D("1.1"), c) if ctx.abs(lat) <= 45 else ctx.subtract(_D("1.1"), c)
    return ctx.subtract(_D("-1.8"), ctx.multiply(_D("5.6"), ctx.log10(inner)))


def _low_angle_inputs(latitude_deg, p_l_percent, c0, frequency_ghz, apparent_elevation_deg, percentage,
                      cap_5deg: bool = True):
    lat = _dec(latitude_deg, "latitud")
    pl = _dec(p_l_percent, "pL")
    c = _dec(c0, "C0")
    f = _dec(frequency_ghz, "frecuencia")
    th = _dec(apparent_elevation_deg, "ángulo aparente")
    p = _dec(percentage, "porcentaje")
    if not (-90 <= lat <= 90) or pl <= 0 or pl > 100:
        raise _fail(ControlStatus.INVALID, "latitud en [−90°, 90°] y 0 < pL ≤ 100 %")
    if not (70 <= c <= 82):
        raise _fail(ControlStatus.INVALID, "C0 de la Tabla 3: entre 70 y 76 + 6 = 82")
    if not (0 < p <= 50):
        raise _fail(ControlStatus.UNSUPPORTED, "se exige 0 < p ≤ 50 %")
    if f < 1 or f > 45:
        raise _fail(ControlStatus.UNSUPPORTED, "§2.4.2-2.4.3: se espera validez de 1 a 45 GHz")
    if th <= 0 or (cap_5deg and th > 5):
        raise _fail(ControlStatus.UNSUPPORTED, "§2.4.2 es para ángulos aparentes en (0°, 5°]")
    return lat, pl, c, f, th, p


@dataclass(frozen=True)
class DeepScintillation:
    """§2.4.2: profundidad de desvanecimiento ≥ 25 dB a θ < 5°."""

    apparent_elevation_mrad: Decimal
    nu: Decimal
    kw: Decimal
    fade_depth_db: Decimal
    worst_month: bool


def scintillation_deep_fade(*, latitude_deg: object, p_l_percent: object, c0: object, frequency_ghz: object,
                            apparent_elevation_deg: object, percentage: object,
                            worst_month: bool = False) -> DeepScintillation:
    """Ecs. (50)-(56). ``apparent_elevation_deg`` es el ángulo aparente (paso 1,
    P.834 §4: dato, no se calcula); pL (P.453) y C0 (Tabla 3, tipo de trayecto)
    son datos. Año medio (ec. 54) o mes peor (ec. 56). Si A(p) < 25 dB el método
    no aplica (texto: válidas para A ≥ 25 dB): UNSUPPORTED.
    """
    lat, pl, c, f, th, p = _low_angle_inputs(latitude_deg, p_l_percent, c0, frequency_ghz,
                                             apparent_elevation_deg, percentage)
    ctx = make_context()
    mrad = ctx.multiply(_rad(th), 1000)
    kw = _geoclimatic_kw(pl, c, lat, ctx)
    nu = _nu(lat, ctx)
    base = ctx.add(ctx.multiply(10, ctx.log10(kw)), ctx.multiply(9, ctx.log10(f)))
    if worst_month:
        a = ctx.subtract(ctx.subtract(base, ctx.multiply(55, ctx.log10(ctx.add(1, mrad)))),
                         ctx.multiply(10, ctx.log10(p)))
    else:
        a = ctx.subtract(ctx.subtract(ctx.subtract(base, nu), ctx.multiply(_D("59.5"), ctx.log10(ctx.add(1, mrad)))),
                         ctx.multiply(10, ctx.log10(p)))
    if a < 25:
        raise _fail(ControlStatus.UNSUPPORTED, "A(p) < 25 dB: fuera del dominio de §2.4.2 (usar §2.4.3)")
    return DeepScintillation(mrad, nu, kw, a, worst_month)


@dataclass(frozen=True)
class ShallowScintillation:
    """§2.4.3: interpolación cúbica-exponencial entre (θ1, A1, A1') y (θ2, A2, A2')."""

    theta1_mrad: Decimal
    a1_prime: Decimal
    g_prime: Decimal       # numerador de la ec. (61)
    g: Decimal             # denominador de la ec. (61)
    dx_dtheta: Decimal     # ec. (62), tal como está escrita (f en GHz)
    a2_prime: Decimal
    alpha: Decimal
    beta: Decimal
    gamma: Decimal
    apparent_elevation_mrad: Decimal
    fade_depth_db: Decimal


def scintillation_shallow_fade(*, latitude_deg: object, p_l_percent: object, c0: object, frequency_ghz: object,
                               apparent_elevation_deg: object, percentage: object, antenna_diameter_m: object,
                               antenna_efficiency: object, a2_db: object, theta2_mrad: object,
                               worst_month: bool = False) -> ShallowScintillation:
    """Ecs. (57)-(64). ``a2_db`` (A_s(p) de §2.4.1 a 5° en espacio libre, que exige
    Nwet de los mapas de P.453) y ``theta2_mrad`` (ángulo aparente de 5° por
    P.834 ec. 12, que exige la altitud) son DATOS: el motor no los calcula, así
    que un caso que los transcriba es parcial. Dominio: θ1 ≤ θ ≤ θ2, 0 < p ≤ 50 %.
    """
    # el ángulo aparente puede superar 5° (θ2 lo es de 5° en espacio libre): el tope es θ2
    lat, pl, c, f, th, p = _low_angle_inputs(latitude_deg, p_l_percent, c0, frequency_ghz,
                                             apparent_elevation_deg, percentage, cap_5deg=False)
    d = _dec(antenna_diameter_m, "diámetro")
    eta = _dec(antenna_efficiency, "eficiencia")
    a2 = _dec(a2_db, "A2")
    th2 = _dec(theta2_mrad, "θ2")
    if d <= 0 or eta <= 0 or eta > 1 or a2 <= 0 or th2 <= 0:
        raise _fail(ControlStatus.INVALID, "D > 0, 0 < η ≤ 1, A2 > 0 y θ2 > 0")
    ctx = make_context()
    a1 = _D(25)
    kw = _geoclimatic_kw(pl, c, lat, ctx)
    fp = ctx.power(f, _D("0.9"))
    den = ctx.multiply(p, ctx.power(10, ctx.divide(a1, 10)))
    log_e = ctx.log10(ctx.exp(1))
    if worst_month:
        th1 = ctx.subtract(ctx.power(ctx.divide(ctx.multiply(kw, fp), den), ctx.divide(1, _D("5.5"))), 1)
        a1p = ctx.minus(ctx.divide(ctx.multiply(55, log_e), ctx.add(1, th1)))
    else:
        nu = _nu(lat, ctx)
        num = ctx.multiply(ctx.multiply(kw, ctx.power(10, ctx.minus(ctx.divide(nu, 10)))), fp)
        th1 = ctx.subtract(ctx.power(ctx.divide(num, den), ctx.divide(1, _D("5.95"))), 1)
        a1p = ctx.minus(ctx.divide(ctx.multiply(_D("59.5"), log_e), ctx.add(1, th1)))
    # A2' a θ = 5° en espacio libre (ecs. 60-63) con x, Deff y hL de §2.4.1
    s5 = decimal_sin(_rad(_D(5)))
    c5 = decimal_cos(_rad(_D(5)))
    root = ctx.sqrt(ctx.add(ctx.multiply(s5, s5), _D("2.35E-4")))
    lpath = ctx.divide(ctx.multiply(2, TURBULENT_LAYER_M), ctx.add(root, s5))
    deff2 = ctx.multiply(eta, ctx.multiply(d, d))
    x = ctx.multiply(ctx.multiply(_D("1.22"), deff2), ctx.divide(f, lpath))
    zeta = ctx.multiply(ctx.divide(11, 6), decimal_atan(ctx.divide(1, x)))
    sz = decimal_sin(zeta)
    cz = decimal_cos(zeta)
    x2 = ctx.add(ctx.multiply(x, x), 1)
    x16 = ctx.power(x, ctx.divide(1, 6))
    x2_1112 = ctx.power(x2, ctx.divide(11, 12))
    g_num = ctx.add(ctx.multiply(1770, x2),
                    ctx.multiply(ctx.multiply(ctx.multiply(2123, x16), x2_1112), ctx.subtract(cz, ctx.multiply(x, sz))))
    g_den = ctx.multiply(ctx.multiply(ctx.multiply(12, x16), x2),
                         ctx.subtract(ctx.multiply(354, ctx.power(x, ctx.divide(5, 6))),
                                      ctx.multiply(ctx.multiply(193, x2_1112), sz)))
    dxdt = ctx.multiply(ctx.divide(ctx.multiply(ctx.multiply(_D("1.22"), deff2), f), ctx.multiply(2, TURBULENT_LAYER_M)),
                        ctx.multiply(ctx.add(ctx.divide(s5, root), 1), c5))
    a2p = ctx.divide(ctx.multiply(a2, ctx.subtract(ctx.multiply(ctx.divide(g_num, g_den), dxdt),
                                                   ctx.divide(_D("1.2"), ctx.divide(s5, c5)))), 1000)
    mrad = ctx.multiply(_rad(th), 1000)
    if not (th1 <= mrad <= th2):
        raise _fail(ControlStatus.UNSUPPORTED, "§2.4.3 solo interpola para θ1 ≤ θ ≤ θ2")
    delta = ctx.subtract(th2, th1)
    alpha = ctx.divide(a1p, a1)
    beta = ctx.divide(ctx.subtract(ctx.ln(ctx.divide(a2, a1)), ctx.multiply(alpha, delta)), ctx.multiply(delta, delta))
    gamma = ctx.divide(ctx.subtract(a2p, ctx.multiply(a2, ctx.add(alpha, ctx.multiply(ctx.multiply(2, beta), delta)))),
                       ctx.multiply(a2, ctx.multiply(delta, delta)))
    u = ctx.subtract(mrad, th1)
    expo = ctx.add(ctx.add(ctx.multiply(alpha, u), ctx.multiply(beta, ctx.multiply(u, u))),
                   ctx.multiply(gamma, ctx.multiply(ctx.multiply(u, u), ctx.subtract(mrad, th2))))
    return ShallowScintillation(th1, a1p, g_num, g_den, dxdt, a2p, alpha, beta, gamma, mrad,
                                ctx.multiply(a1, ctx.exp(expo)))


# --- P.618-14 §2.2.4.2: ganancia por diversidad de emplazamiento -----------------------------

@dataclass(frozen=True)
class SiteDiversityGain:
    """Términos de las ecs. del §2.2.4.2 y resultado (dB)."""

    a: Decimal
    b: Decimal
    gd: Decimal
    gf: Decimal
    g_theta: Decimal
    g_psi: Decimal
    gain_db: Decimal
    joint_attenuation_db: Decimal


def site_diversity_gain(*, separation_km: object, single_site_attenuation_db: object, frequency_ghz: object,
                        elevation_deg: object, baseline_angle_deg: object) -> SiteDiversityGain:
    """P.618-14 §2.2.4.2 (método alternativo para separaciones < 20 km):

    a = 0,78A − 1,94(1 − e^(−0,11A)), b = 0,59(1 − e^(−0,1A)), Gd = a(1 − e^(−bd)),
    Gf = e^(−0,025f), Gθ = 1 + 0,006θ, Gψ = 1 + 0,002ψ, G = Gd·Gf·Gθ·Gψ (dB).

    Devuelve además la atenuación conjunta A − G. Dominio: 0 < d ≤ 20 km (la hoja de
    validación de la UIT evalúa d = 20 km, el extremo; el texto dice «menos de 20 km»),
    A ≥ 0, f > 0, 0 < θ ≤ 90°, 0 ≤ ψ ≤ 90°. El intervalo de frecuencias en que la
    Recomendación da por válido el método no se ha contrastado con su texto: no se
    restringe f más allá de f > 0.
    """
    d = _dec(separation_km, "d")
    a_db = _dec(single_site_attenuation_db, "A")
    f = _dec(frequency_ghz, "f")
    th = _dec(elevation_deg, "θ")
    psi = _dec(baseline_angle_deg, "ψ")
    if not (0 < d <= 20):
        raise _fail(ControlStatus.UNSUPPORTED, "el método del §2.2.4.2 es para separaciones de hasta 20 km")
    if a_db < 0 or f <= 0:
        raise _fail(ControlStatus.INVALID, "A ≥ 0 dB y f > 0")
    if not (0 < th <= 90) or not (0 <= psi <= 90):
        raise _fail(ControlStatus.INVALID, "0 < θ ≤ 90° y 0 ≤ ψ ≤ 90°")
    ctx = make_context()
    a = ctx.subtract(ctx.multiply(_D("0.78"), a_db),
                     ctx.multiply(_D("1.94"), ctx.subtract(1, ctx.exp(ctx.multiply(_D("-0.11"), a_db)))))
    b = ctx.multiply(_D("0.59"), ctx.subtract(1, ctx.exp(ctx.multiply(_D("-0.1"), a_db))))
    gd = ctx.multiply(a, ctx.subtract(1, ctx.exp(ctx.minus(ctx.multiply(b, d)))))
    gf = ctx.exp(ctx.multiply(_D("-0.025"), f))
    gt = ctx.add(1, ctx.multiply(_D("0.006"), th))
    gp = ctx.add(1, ctx.multiply(_D("0.002"), psi))
    g = ctx.multiply(ctx.multiply(gd, gf), ctx.multiply(gt, gp))
    return SiteDiversityGain(a, b, gd, gf, gt, gp, g, ctx.subtract(a_db, g))
