"""Problemas de enlace al nivel del enunciado (``ae-link-problems/1``).

Funciones que reciben los datos tal como los da un enunciado típico de balance
de enlace, ruido y acceso múltiple (con sus unidades: GHz, km, MHz, dBW, dBm…)
y devuelven la magnitud pedida. Se apoyan en las primitivas de ``satcom``
(λ = c/f, k exacta, G = 4πA/λ², Friis) y en ``comms.metrics`` (dB).

Cada función declara su modelo y supuestos; ninguna conoce un ejercicio
concreto. Las que interpretan una convención (p. ej. «área de apertura» como
apertura efectiva) lo dicen en su docstring.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import ber_bfsk, ber_bpsk, ber_ook, ber_qpsk, from_db10, shannon_capacity, to_db10
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_asin
from academic_core.domain.circuits.math.trig import decimal_acos
from academic_core.domain.circuits.satcom.antennas import circular_area_m2, gain_linear_from_aperture
from academic_core.domain.circuits.satcom.constants import speed_of_light, wavelength_m
from academic_core.domain.circuits.satcom.metrics import k_dbw_per_k_hz, required_cn_db
from academic_core.domain.circuits.satcom.noise import MAX_FRIIS_STAGES, boltzmann_k, friis_temperature, noise_psd_w_hz
from academic_core.domain.circuits.satcom.synthesis import required_ebno_from_ber

ENGINE_VERSION = "ae-link-problems/1"

_D = Decimal
_T0 = _D(290)
_GHZ = _D("1E9")
_MHZ = _D("1E6")
_KHZ = _D("1E3")
_KM = _D(1000)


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


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser ≥ 0")
    return v


def _binomial(n: int, k: int) -> int:
    """Exact integer C(n, k) (no ``math``: satcom is Decimal/integer only, P5-037)."""
    if k < 0 or k > n:
        return 0
    k = min(k, n - k)
    out = 1
    for i in range(1, k + 1):
        out = out * (n - k + i) // i
    return out


def _fspl_db(distance_m: Decimal, freq_hz: Decimal) -> Decimal:
    """20·log10(4πd/λ), from the canonical ``satcom.link.free_space_path_loss_db`` (AE-12)."""
    from academic_core.domain.circuits.satcom.link import free_space_path_loss_db

    return free_space_path_loss_db(distance_m, wavelength_m(freq_hz))


# --- Antenas y PIRE -------------------------------------------------------------------------


def gain_from_diameter_db(*, diameter_m: object, efficiency: object, frequency_ghz: object) -> Decimal:
    """Ganancia de una parábola desde el diámetro: G = η·4πA/λ² con A = πD²/4 (dBi)."""
    diam = _pos(diameter_m, "diámetro")
    eff = _dec(efficiency, "eficiencia")
    if not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "eficiencia en (0, 1]")
    f = _pos(frequency_ghz, "frecuencia")
    ctx = make_context()
    return to_db10(gain_linear_from_aperture(circular_area_m2(diam), wavelength_m(ctx.multiply(f, _GHZ)), eff))

def eirp_at_contour_dbw(*, tx_power_dbw: object, peak_gain_dbi: object, feeder_loss_db: object,
                        contour_db: object) -> Decimal:
    """PIRE en un contorno de la huella: P + G_pico − L_alim + contorno (contorno ≤ 0 dB)."""
    p = _dec(tx_power_dbw, "potencia")
    g = _dec(peak_gain_dbi, "ganancia")
    lf = _nonneg(feeder_loss_db, "pérdida de alimentador")
    c = _dec(contour_db, "contorno")
    if c > 0:
        raise _fail(ControlStatus.INVALID, "el contorno se da en dB relativos al pico (≤ 0)")
    ctx = make_context()
    return ctx.add(ctx.subtract(ctx.add(p, g), lf), c)


def gain_factor_for_contour_change(*, contour_from_db: object, contour_to_db: object) -> Decimal:
    """Factor lineal en que debe cambiar la ganancia receptora para mantener C/N al pasar
    de un contorno a otro (pérdida de trayecto igual): 10^((c_from − c_to)/10); > 1 = aumentar."""
    a = _dec(contour_from_db, "contorno inicial")
    b = _dec(contour_to_db, "contorno final")
    if a > 0 or b > 0:
        raise _fail(ControlStatus.INVALID, "contornos ≤ 0 dB")
    return from_db10(make_context().subtract(a, b))


def eirp_from_effective_aperture_dbw(*, effective_area_m2: object, frequency_ghz: object,
                                     input_power_w: object) -> Decimal:
    """PIRE = 10·log10(P·4πAe/λ²) (apertura efectiva: η ya incluida)."""
    ae = _pos(effective_area_m2, "apertura efectiva")
    f = _pos(frequency_ghz, "frecuencia")
    p = _pos(input_power_w, "potencia")
    ctx = make_context()
    g = gain_linear_from_aperture(ae, wavelength_m(ctx.multiply(f, _GHZ)), _D(1))
    return to_db10(ctx.multiply(p, g))


def transmit_antenna_diameter_m(*, frequency_ghz: object, received_power_dbw: object, tx_power_w: object,
                                rx_gain_dbi: object, path_loss_db: object, efficiency: object) -> Decimal:
    """Diámetro de la antena transmisora que da la potencia recibida pedida:
    G_t = P_r − P_t − G_r + L (dB) y D = (λ/π)·√(G_t/η)."""
    f = _pos(frequency_ghz, "frecuencia")
    pr = _dec(received_power_dbw, "potencia recibida")
    pt = _pos(tx_power_w, "potencia transmitida")
    gr = _dec(rx_gain_dbi, "ganancia receptora")
    lp = _nonneg(path_loss_db, "pérdida de trayecto")
    eta = _pos(efficiency, "eficiencia")
    if eta > 1:
        raise _fail(ControlStatus.INVALID, "eficiencia en (0, 1]")
    ctx = make_context()
    gt_db = ctx.add(ctx.subtract(ctx.subtract(pr, to_db10(pt)), gr), lp)
    lam = wavelength_m(ctx.multiply(f, _GHZ))
    return ctx.multiply(ctx.divide(lam, decimal_pi()), ctx.sqrt(ctx.divide(from_db10(gt_db), eta)))


def earth_station_gain_for_saturation_dbi(*, rf_power_w: object, sfd_dbw_m2: object, distance_km: object) -> Decimal:
    """Ganancia de la estación que satura el transpondedor: PIRE = SFD + 10·log10(4πd²),
    G = PIRE − 10·log10(P)."""
    p = _pos(rf_power_w, "potencia")
    sfd = _dec(sfd_dbw_m2, "SFD")
    d = _pos(distance_km, "distancia")
    ctx = make_context()
    dm = ctx.multiply(d, _KM)
    spread = to_db10(ctx.multiply(ctx.multiply(4, decimal_pi()), ctx.multiply(dm, dm)))
    return ctx.subtract(ctx.add(sfd, spread), to_db10(p))


# --- Ruido ---------------------------------------------------------------------------------

def receiver_noise_psd_dbw_hz(*, noise_figure_db: object, reference_temperature_k: object = 290) -> Decimal:
    """Densidad de ruido del receptor k·Te con Te = T0·(F − 1) (dBW/Hz)."""
    nf = _nonneg(noise_figure_db, "figura de ruido")
    t0 = _pos(reference_temperature_k, "T0")
    ctx = make_context()
    te = ctx.multiply(t0, ctx.subtract(from_db10(nf), 1))
    if te <= 0:
        raise _fail(ControlStatus.INVALID, "F = 0 dB: receptor sin ruido, k·Te = 0 (−∞ dB)")
    return to_db10(noise_psd_w_hz(te))


def system_noise_temperature_k(*, antenna_temperature_k: object, feeder_loss_db: object,
                               receiver_temperature_k: object, reference_temperature_k: object = 290) -> Decimal:
    """T_sys a la entrada del receptor: Ta/L + T0·(1 − 1/L) + Te (alimentador pasivo a T0)."""
    ta = _nonneg(antenna_temperature_k, "T antena")
    lf = _nonneg(feeder_loss_db, "pérdida")
    te = _nonneg(receiver_temperature_k, "Te receptor")
    t0 = _pos(reference_temperature_k, "T0")
    ctx = make_context()
    l_lin = from_db10(lf)
    return ctx.add(ctx.add(ctx.divide(ta, l_lin), ctx.multiply(t0, ctx.subtract(1, ctx.divide(1, l_lin)))), te)


@dataclass(frozen=True)
class NoiseFactor:
    linear: Decimal
    db: Decimal
    temperature_k: Decimal


def cascade_noise_factor(*, first_gain_db: object, first_noise_figure_db: object, second_temperature_k: object,
                         reference_temperature_k: object = 290) -> NoiseFactor:
    """Figura de ruido de dos etapas por Friis: Te = T0(F1 − 1) + T2/G1; F = 1 + Te/T0."""
    g1 = _dec(first_gain_db, "ganancia 1")
    nf1 = _nonneg(first_noise_figure_db, "NF 1")
    t2 = _pos(second_temperature_k, "Te 2")
    t0 = _pos(reference_temperature_k, "T0")
    ctx = make_context()
    te1 = ctx.multiply(t0, ctx.subtract(from_db10(nf1), 1))
    if te1 <= 0:
        raise _fail(ControlStatus.INVALID, "NF 1 debe ser > 0 dB")
    te = friis_temperature(((from_db10(g1), te1), (_D(1), t2)))
    f = ctx.add(1, ctx.divide(te, t0))
    return NoiseFactor(f, to_db10(f), te)


@dataclass(frozen=True)
class YFactorResult:
    y_linear: Decimal
    amplifier_temperature_k: Decimal
    output_noise_dbm: Decimal


def y_factor_output_noise_dbm(*, gain_db: object, bandwidth_ghz: object, hot_k: object, hot_output_dbm: object,
                              cold_k: object, cold_output_dbm: object, source_k: object) -> YFactorResult:
    """Método del factor Y: Y = N1/N2, Te = (T1 − Y·T2)/(Y − 1); salida k(Ts + Te)·B·G (dBm)."""
    g = _dec(gain_db, "ganancia")
    b = _pos(bandwidth_ghz, "ancho de banda")
    t1 = _pos(hot_k, "T caliente")
    t2 = _pos(cold_k, "T fría")
    n1 = _dec(hot_output_dbm, "N1")
    n2 = _dec(cold_output_dbm, "N2")
    ts = _pos(source_k, "T fuente")
    if not t1 > t2 or not n1 > n2:
        raise _fail(ControlStatus.INVALID, "se exige T1 > T2 y N1 > N2")
    ctx = make_context()
    y = from_db10(ctx.subtract(n1, n2))
    te = ctx.divide(ctx.subtract(t1, ctx.multiply(y, t2)), ctx.subtract(y, 1))
    if te <= 0:
        raise _fail(ControlStatus.INCONSISTENT, "Te ≤ 0: medidas Y incoherentes")
    out_w = ctx.multiply(ctx.multiply(noise_psd_w_hz(ctx.add(ts, te)), ctx.multiply(b, _GHZ)), from_db10(g))
    return YFactorResult(y, te, ctx.add(to_db10(out_w), 30))



def spillover_temperature_k(*, ground_temperature_k: object, spillover_fraction: object) -> Decimal:
    """Temperatura de spillover: fracción de la potencia del diagrama que ve el suelo a su
    temperatura física, T_spill = η_spill · T_suelo (K), con η_spill ∈ [0, 1] como dato."""
    tg = _nonneg(ground_temperature_k, "temperatura del suelo")
    frac = _dec(spillover_fraction, "fracción de spillover")
    if not (0 <= frac <= 1):
        raise _fail(ControlStatus.INVALID, "fracción de spillover fuera de [0, 1]")
    return make_context().multiply(frac, tg)


def antenna_temperature_k(*, sky_temperature_k: object, spillover_k: object,
                          cosmic_temperature_k: object, sun_temperature_k: object = 0) -> Decimal:
    """Temperatura de antena como suma de componentes dadas: cielo (absorción del trayecto,
    ver sky_temperature_from_attenuation_k) + spillover + fondo cósmico + Sol (K). El término
    solar lo calcula sun_noise_temperature_k del flujo dado (0 por defecto: sin Sol en el
    haz); ningún componente se inventa aquí."""
    ctx = make_context()
    total = _nonneg(sky_temperature_k, "T cielo")
    total = ctx.add(total, _nonneg(spillover_k, "T spillover"))
    total = ctx.add(total, _nonneg(cosmic_temperature_k, "T cósmica"))
    return ctx.add(total, _nonneg(sun_temperature_k, "T Sol"))


@dataclass(frozen=True)
class FriisCascadeDb:
    factor_linear: Decimal
    factor_db: Decimal
    equivalent_temperature_k: Decimal


def friis_cascade_from_db(*, stages: object, reference_temperature_k: object = 290) -> FriisCascadeDb:
    """Cascada Friis desde la entrada habitual de enunciado: pares (ganancia dB, NF dB) por
    etapa, ≤ 8. Te = Σ Te_i/Π_{j<i}G_j con Te_i = T0(F_i − 1) (una etapa con NF = 0 dB
    contribuye 0 pero su ganancia sí cuenta en el denominador); F = 1 + Te/T0."""
    if not isinstance(stages, (tuple, list)) or len(stages) == 0:
        raise _fail(ControlStatus.INVALID, "cascada Friis: 1..8 etapas (ganancia dB, NF dB)")
    if len(stages) > MAX_FRIIS_STAGES:
        raise _fail(ControlStatus.INVALID, "cascada Friis: máximo 8 etapas")
    t0 = _pos(reference_temperature_k, "T0")
    ctx = make_context()
    te_total = _D(0)
    gain_product = _D(1)
    for stage in stages:
        if not isinstance(stage, (tuple, list)) or len(stage) != 2:
            raise _fail(ControlStatus.INVALID, "etapa Friis: par (ganancia dB, NF dB)")
        g_db = _dec(stage[0], "ganancia de etapa")
        nf_db = _nonneg(stage[1], "NF de etapa")
        te_i = ctx.multiply(t0, ctx.subtract(from_db10(nf_db), 1))
        if te_i > 0:
            te_total = ctx.add(te_total, ctx.divide(te_i, gain_product))
        gain_product = ctx.multiply(gain_product, from_db10(g_db))
    factor = ctx.add(1, ctx.divide(te_total, t0))
    return FriisCascadeDb(factor, to_db10(factor), te_total)



def sun_noise_temperature_k(*, solar_flux_density_w_m2_hz: object, effective_area_m2: object) -> Decimal:
    """Temperatura de antena por el Sol (una polarización): T = S·Ae/(2k), con S la densidad
    de flujo solar en W/m²/Hz y Ae la apertura efectiva en m². El factor 2 es el de una sola
    polarización ante radiación no polarizada; el flujo lo da el enunciado/efeméride."""
    s = _nonneg(solar_flux_density_w_m2_hz, "densidad de flujo solar")
    ae = _pos(effective_area_m2, "apertura efectiva")
    ctx = make_context()
    return ctx.divide(ctx.multiply(s, ae), ctx.multiply(2, boltzmann_k()))


def angular_separation_deg(*, azimuth1_deg: object, elevation1_deg: object,
                           azimuth2_deg: object, elevation2_deg: object) -> Decimal:
    """Separación angular entre dos direcciones (azimut/elevación, grados):
    cos γ = sen el1·sen el2 + cos el1·cos el2·cos(Δaz). Δaz se reduce módulo 360°."""
    ctx = make_context()

    def _sin_cos(az: Decimal, el: Decimal):
        azr = ctx.divide(ctx.multiply(az, decimal_pi()), 180)
        elr = ctx.divide(ctx.multiply(el, decimal_pi()), 180)
        return decimal_sin(elr), decimal_cos(elr), azr

    s1, c1, a1 = _sin_cos(_dec(azimuth1_deg, "azimut 1"), _dec(elevation1_deg, "elevación 1"))
    s2, c2, a2 = _sin_cos(_dec(azimuth2_deg, "azimut 2"), _dec(elevation2_deg, "elevación 2"))
    cos_d = decimal_cos(ctx.subtract(a1, a2))
    cos_g = ctx.add(ctx.multiply(s1, s2), ctx.multiply(ctx.multiply(c1, c2), cos_d))
    cos_g = max(_D(-1), min(_D(1), cos_g))
    return ctx.divide(ctx.multiply(decimal_acos(cos_g, ctx), 180), decimal_pi())


def sun_antenna_temperature_k(*, solar_flux_density_w_m2_hz: object, effective_area_m2: object,
                              separation_deg: object, beamwidth_3db_deg: object) -> Decimal:
    """Temperatura de Sol vista por la antena fuera del eje: la de boresight
    (sun_noise_temperature_k) atenuada por la ganancia relativa del lóbulo principal
    aproximado, 10^(−L_apunt(γ)/10) con L de pointing_loss_db. El Sol se trata como fuente
    puntual para la atenuación por patrón; el flujo sigue siendo dato del enunciado."""
    on_axis = sun_noise_temperature_k(solar_flux_density_w_m2_hz=solar_flux_density_w_m2_hz,
                                      effective_area_m2=effective_area_m2)
    loss = pointing_loss_db(off_axis_deg=separation_deg, beamwidth_3db_deg=beamwidth_3db_deg)
    ctx = make_context()
    return ctx.multiply(on_axis, from_db10(ctx.minus(loss)))

def cascade_output_noise_power_dbw(*, stage_gains_db: object, equivalent_temperature_k: object,
                                   source_temperature_k: object, bandwidth_hz: object) -> Decimal:
    """Potencia de ruido disponible a la salida de una cascada (dBW): N0 = G_total·k·(Ts + Teq)·B,
    con G_total = producto de las ganancias por etapa (dB, sumadas aquí), Teq la temperatura
    equivalente de la cascada y Ts la de la fuente de entrada."""
    if not isinstance(stage_gains_db, (tuple, list)) or len(stage_gains_db) == 0:
        raise _fail(ControlStatus.INVALID, "ganancias por etapa: tupla no vacía en dB")
    teq = _nonneg(equivalent_temperature_k, "temperatura equivalente")
    ts = _nonneg(source_temperature_k, "temperatura de la fuente")
    b = _pos(bandwidth_hz, "ancho de banda")
    ctx = make_context()
    total_db = _D(0)
    for g in stage_gains_db:
        total_db = ctx.add(total_db, _dec(g, "ganancia de etapa"))
    noise = ctx.multiply(from_db10(total_db),
                         ctx.multiply(noise_psd_w_hz(ctx.add(ts, teq)), b))
    return to_db10(noise)

def g_over_t_by_comparison(*, reference_gt_dbk: object, reference_cn0_dbhz: object, cn0_dbhz: object) -> Decimal:
    """G/T de una estación midiendo la misma baliza que otra de G/T conocida en el mismo
    lugar (misma PIRE y trayecto): G/T = G/T_ref + (C/N0 − C/N0_ref)."""
    ctx = make_context()
    return ctx.add(_dec(reference_gt_dbk, "G/T ref"),
                   ctx.subtract(_dec(cn0_dbhz, "C/N0"), _dec(reference_cn0_dbhz, "C/N0 ref")))


def sky_temperature_from_attenuation_k(*, mean_atmospheric_temperature_k: object,
                                          attenuation_db: object) -> Decimal:
    """Temperatura de cielo por absorción atmosférica: T = Tm·(1 − 10^(−A/10)) (K), con Tm la
    temperatura media de la atmósfera en el trayecto y A la atenuación del trayecto en dB
    (lluvia/gases, la que dé el enunciado). Es solo esa componente: la temperatura de antena
    total suma además las componentes que dé el enunciado (suelo/spillover, cósmica, Sol),
    que aquí no se inventan."""
    tm = _pos(mean_atmospheric_temperature_k, "Tm")
    a = _nonneg(attenuation_db, "atenuación")
    ctx = make_context()
    return ctx.multiply(tm, ctx.subtract(1, from_db10(ctx.minus(a))))


# --- Relaciones de potencia ------------------------------------------------------------------

def combine_ratios_db(*ratios_db: object) -> Decimal:
    """(C/X)_total = [Σ (C/X)ᵢ⁻¹]⁻¹ en dB (C/N, C/I de tramos en serie)."""
    if len(ratios_db) < 1:
        raise _fail(ControlStatus.INVALID, "al menos una relación")
    ctx = make_context()
    inv = _D(0)
    for r in ratios_db:
        inv = ctx.add(inv, ctx.divide(1, from_db10(_dec(r, "relación"))))
    return to_db10(ctx.divide(1, inv))


def snr_with_interferers_db(*, noise_dbw: object, signal_dbw_each: object, satellites_visible: int) -> Decimal:
    """SNR de un satélite cuando los otros n − 1 visibles (misma potencia) son interferencia:
    S/(N + (n − 1)·S)."""
    n = satellites_visible
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise _fail(ControlStatus.INVALID, "número de satélites entero ≥ 1")
    ctx = make_context()
    s = from_db10(_dec(signal_dbw_each, "S"))
    noise = from_db10(_dec(noise_dbw, "N"))
    return to_db10(ctx.divide(s, ctx.add(noise, ctx.multiply(n - 1, s))))


# --- Enlaces --------------------------------------------------------------------------------

def uplink_cn_margin_db(*, eirp_dbw: object, distance_km: object, frequency_ghz: object, atmospheric_loss_db: object,
                        receive_aperture_m2: object, system_temperature_k: object, bandwidth_mhz: object,
                        threshold_cn_db: object) -> Decimal:
    """Margen = C/N − umbral, con C = PIRE − FSPL − L_atm + G_r, G_r = 4πA/λ² y N = k·T·B.

    Supuesto: el «área de apertura» del enunciado se toma como apertura efectiva
    (η = 1), porque no se da eficiencia.
    """
    eirp = _dec(eirp_dbw, "PIRE")
    d = _pos(distance_km, "distancia")
    f = _pos(frequency_ghz, "frecuencia")
    la = _nonneg(atmospheric_loss_db, "atenuación")
    a = _pos(receive_aperture_m2, "apertura")
    t = _pos(system_temperature_k, "T sistema")
    b = _pos(bandwidth_mhz, "ancho de banda")
    th = _dec(threshold_cn_db, "umbral")
    ctx = make_context()
    fhz = ctx.multiply(f, _GHZ)
    gr = to_db10(gain_linear_from_aperture(a, wavelength_m(fhz), _D(1)))
    c = ctx.add(ctx.subtract(ctx.subtract(eirp, _fspl_db(ctx.multiply(d, _KM), fhz)), la), gr)
    n = to_db10(ctx.multiply(noise_psd_w_hz(t), ctx.multiply(b, _MHZ)))
    return ctx.subtract(ctx.subtract(c, n), th)



@dataclass(frozen=True)
class StatementLinkBudget:
    eirp_dbw: Decimal
    fspl_db: Decimal
    received_power_dbw: Decimal
    cn0_dbhz: Decimal
    cn_db: Decimal
    ebno_db: Decimal
    required_ebno_db: Decimal
    margin_db: Decimal


def statement_link_budget(*, tx_power_dbw: object, tx_gain_dbi: object, tx_feeder_loss_db: object,
                          distance_km: object, frequency_ghz: object, misc_loss_db: object,
                          rx_gain_dbi: object, system_temperature_k: object, bandwidth_mhz: object,
                          bit_rate_bps: object, scheme: object, target_ber: object) -> StatementLinkBudget:
    """Presupuesto completo desde datos de enunciado (unidades de enlace): PIRE con
    alimentador, FSPL(d, f), potencia recibida, C/N0, C/N, Eb/N0 y margen contra la Eb/N0
    requerida por la curva exacta del esquema para la BER objetivo (inversión por bisección
    de synthesis). Esquema sin curva exacta -> UNSUPPORTED heredado de synthesis."""
    ptx = _dec(tx_power_dbw, "potencia TX")
    gtx = _dec(tx_gain_dbi, "ganancia TX")
    ltx = _nonneg(tx_feeder_loss_db, "pérdida de alimentador TX")
    d = _pos(distance_km, "distancia")
    f = _pos(frequency_ghz, "frecuencia")
    lm = _nonneg(misc_loss_db, "pérdidas varias")
    grx = _dec(rx_gain_dbi, "ganancia RX")
    t = _pos(system_temperature_k, "T sistema")
    b = _pos(bandwidth_mhz, "ancho de banda")
    rb = _pos(bit_rate_bps, "tasa binaria")
    ber = _dec(target_ber, "BER objetivo")
    if not isinstance(scheme, str):
        raise _fail(ControlStatus.INVALID, "esquema: str (bpsk/qpsk/bfsk/ook)")
    ctx = make_context()
    fhz = ctx.multiply(f, _GHZ)
    eirp = ctx.subtract(ctx.add(ptx, gtx), ltx)
    fspl = _fspl_db(ctx.multiply(d, _KM), fhz)
    received = ctx.add(ctx.subtract(ctx.subtract(eirp, fspl), lm), grx)
    cn0 = ctx.subtract(received, to_db10(noise_psd_w_hz(t)))
    cn = ctx.subtract(cn0, to_db10(ctx.multiply(b, _MHZ)))
    ebno = ctx.subtract(cn0, to_db10(rb))
    req_db = to_db10(required_ebno_from_ber(scheme, ber))
    return StatementLinkBudget(eirp, fspl, received, cn0, cn, ebno, req_db, ctx.subtract(ebno, req_db))

def rain_attenuation_uniform_db(*, specific_attenuation_db_km: object, rain_height_km: object,
                                elevation_deg: object, station_height_km: object = 0) -> Decimal:
    """Lluvia uniforme hasta la altura de lluvia: A = γ·(h_R − h_s)/sen θ (modelo plano,
    sin el factor de reducción de P.618)."""
    g = _nonneg(specific_attenuation_db_km, "γ")
    hr = _dec(rain_height_km, "altura de lluvia")
    hs = _dec(station_height_km, "altura de la estación")
    th = _dec(elevation_deg, "elevación")
    if not (0 < th <= 90):
        raise _fail(ControlStatus.INVALID, "elevación en (0°, 90°]")
    ctx = make_context()
    if hr <= hs:
        return _D(0)
    s = decimal_sin(ctx.divide(ctx.multiply(th, decimal_pi()), 180))
    return ctx.divide(ctx.multiply(g, ctx.subtract(hr, hs)), s)


@dataclass(frozen=True)
class TransponderCn0:
    uplink_cn0_dbhz: Decimal
    downlink_eirp_dbw: Decimal
    downlink_cn0_dbhz: Decimal
    total_cn0_dbhz: Decimal


def transponder_total_cn0_dbhz(*, sfd_dbw_m2: object, saturated_eirp_dbw: object, input_backoff_db: object,
                               output_backoff_per_input_db: object, satellite_gt_dbk: object, uplink_ghz: object,
                               downlink_ghz: object, range_km: object, earth_station_gt_dbk: object) -> TransponderCn0:
    """C/N0 total de un transpondedor con reducción de entrada (IBO).

    Subida por densidad de flujo: Φ = SFD − IBO, (C/N0)u = Φ + G/T_sat + 10·log10(λu²/4π) − k.
    Bajada: PIRE = PIRE_sat − OBO, OBO = (dB de OBO por dB de IBO)·IBO,
    (C/N0)d = PIRE − FSPL(d, fd) + G/T_es − k. Total por suma de inversos.
    """
    sfd = _dec(sfd_dbw_m2, "SFD")
    eirp_sat = _dec(saturated_eirp_dbw, "PIRE saturada")
    ibo = _nonneg(input_backoff_db, "IBO")
    ratio = _nonneg(output_backoff_per_input_db, "OBO/IBO")
    gt_sat = _dec(satellite_gt_dbk, "G/T satélite")
    fu = _pos(uplink_ghz, "f subida")
    fd = _pos(downlink_ghz, "f bajada")
    r = _pos(range_km, "distancia")
    gt_es = _dec(earth_station_gt_dbk, "G/T estación")
    ctx = make_context()
    k = k_dbw_per_k_hz()
    lam_u = wavelength_m(ctx.multiply(fu, _GHZ))
    iso = to_db10(ctx.divide(ctx.multiply(lam_u, lam_u), ctx.multiply(4, decimal_pi())))
    up = ctx.subtract(ctx.add(ctx.add(ctx.subtract(sfd, ibo), gt_sat), iso), k)
    eirp_d = ctx.subtract(eirp_sat, ctx.multiply(ratio, ibo))
    down = ctx.subtract(ctx.add(ctx.subtract(eirp_d, _fspl_db(ctx.multiply(r, _KM), ctx.multiply(fd, _GHZ))), gt_es), k)
    return TransponderCn0(up, eirp_d, down, combine_ratios_db(up, down))



@dataclass(frozen=True)
class DeepSpaceMargin:
    tx_gain_dbi: Decimal
    eirp_dbw: Decimal
    fspl_db: Decimal
    cn0_dbhz: Decimal
    margin_db: Decimal



@dataclass(frozen=True)
class FriisReceivedPower:
    fspl_db: Decimal
    received_power_dbw: Decimal


def friis_received_power_dbw(*, eirp_dbw: object, distance_km: object, frequency_ghz: object,
                             other_losses_db: object, rx_gain_dbi: object) -> FriisReceivedPower:
    """Potencia recibida de Friis desde el enunciado: Wr = PIRE − FSPL(d, f) − ΣL + Gr,
    con las pérdidas extraordinarias como tupla de componentes que suma el motor."""
    eirp = _dec(eirp_dbw, "PIRE")
    d = _pos(distance_km, "distancia")
    f = _pos(frequency_ghz, "frecuencia")
    grx = _dec(rx_gain_dbi, "ganancia RX")
    total_loss = _sum_losses(other_losses_db, "pérdida")
    ctx = make_context()
    fspl = _fspl_db(ctx.multiply(d, _KM), ctx.multiply(f, _GHZ))
    received = ctx.add(ctx.subtract(ctx.subtract(eirp, fspl), total_loss), grx)
    return FriisReceivedPower(fspl, received)

def deep_space_margin_db(*, tx_power_dbw: object, tx_diameter_m: object, tx_efficiency: object,
                         frequency_ghz: object, distance_km: object, misc_loss_db: object,
                         rx_g_over_t_dbk: object, required_cn0_dbhz: object) -> DeepSpaceMargin:
    """Margen de espacio profundo desde el enunciado: la ganancia TX se calcula del diámetro
    y la eficiencia (G = η·4πA/λ²), y el resto es el presupuesto habitual PIRE − FSPL − L +
    G/T − k. Sin preset de misión ni de red DSN: distancias, G/T y pérdidas son datos."""
    ptx = _dec(tx_power_dbw, "potencia TX")
    diam = _pos(tx_diameter_m, "diámetro TX")
    eff = _dec(tx_efficiency, "eficiencia TX")
    if not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "eficiencia TX en (0, 1]")
    f = _pos(frequency_ghz, "frecuencia")
    d = _pos(distance_km, "distancia")
    lm = _nonneg(misc_loss_db, "pérdidas varias")
    gt = _dec(rx_g_over_t_dbk, "G/T RX")
    req = _dec(required_cn0_dbhz, "C/N0 requerida")
    ctx = make_context()
    fhz = ctx.multiply(f, _GHZ)
    gain_db = to_db10(gain_linear_from_aperture(circular_area_m2(diam), wavelength_m(fhz), eff))
    eirp = ctx.add(ptx, gain_db)
    fspl = _fspl_db(ctx.multiply(d, _KM), fhz)
    cn0 = ctx.subtract(ctx.subtract(ctx.subtract(ctx.add(eirp, gt), fspl), lm), k_dbw_per_k_hz())
    return DeepSpaceMargin(gain_db, eirp, fspl, cn0, ctx.subtract(cn0, req))

@dataclass(frozen=True)
class RegenerativeBudget:
    uplink_modcod_name: str | None
    uplink_rate_bps: Decimal
    downlink_cn0_dbhz: Decimal
    downlink_esno_db: Decimal
    downlink_modcod_name: str | None
    delivered_rate_bps: Decimal
    uplink_margin_db: Decimal | None
    downlink_margin_db: Decimal | None
    bottleneck: str


def regenerative_transponder_budget(*, symbol_rate_msps: object, rolloff: object,
                                    uplink_esno_db: object, link_margin_db: object = 0,
                                    downlink_sat_eirp_dbw: object,
                                    downlink_distance_km: object,
                                    downlink_frequency_ghz: object,
                                    earth_g_over_t_dbk: object) -> RegenerativeBudget:
    """Cadena regenerativa end-to-end: demodulación a bordo (selección ACM por
    la Es/N0 de subida dada), regeneración de los bits con el MODCOD de subida
    y remodulación en bajada con su propio presupuesto (EIRP del satélite,
    FSPL, G/T terrena). La tasa entregada es el mínimo de ambos enlaces en
    eficiencia espectral (misma tasa de símbolos); el cuello de botella se
    declara. Sin MODCOD viable en un enlace, tasa entregada cero en ese
    cuello (nunca recortada)."""
    rs_msps = _pos(symbol_rate_msps, "tasa de símbolos")
    alpha = _dec(rolloff, "rolloff")
    if alpha < 0 or alpha > 1:
        raise _fail(ControlStatus.INVALID, "rolloff en [0, 1]")
    up_esno = _dec(uplink_esno_db, "Es/N0 de subida")
    margin = _nonneg(link_margin_db, "margen de enlace")
    eirp_sat = _dec(downlink_sat_eirp_dbw, "EIRP del satélite (bajada)")
    d_km = _pos(downlink_distance_km, "distancia de bajada")
    f_ghz = _pos(downlink_frequency_ghz, "frecuencia de bajada")
    gt = _dec(earth_g_over_t_dbk, "G/T terrena")
    ctx = make_context()
    rs_sym = ctx.divide(ctx.multiply(rs_msps, _MHZ), ctx.add(1, alpha))
    up_sel = acm_select_modcod(available_esno_db=up_esno, link_margin_db=margin)
    fspl = _fspl_db(ctx.multiply(d_km, _KM), ctx.multiply(f_ghz, _GHZ))
    cn0_down = ctx.subtract(ctx.add(ctx.subtract(eirp_sat, fspl), gt),
                            k_dbw_per_k_hz())
    esno_down = ctx.subtract(cn0_down, to_db10(rs_sym))
    down_sel = acm_select_modcod(available_esno_db=esno_down, link_margin_db=margin)
    if up_sel.modcod is None or down_sel.modcod is None:
        bottleneck = "uplink" if up_sel.modcod is None else "downlink"
        return RegenerativeBudget(
            None if up_sel.modcod is None else up_sel.modcod.name,
            Decimal(0), cn0_down, esno_down,
            None if down_sel.modcod is None else down_sel.modcod.name,
            Decimal(0), up_sel.effective_margin_db, down_sel.effective_margin_db,
            bottleneck)
    eta_up = up_sel.modcod.spectral_efficiency_bps_per_symbol
    eta_down = down_sel.modcod.spectral_efficiency_bps_per_symbol
    rate_up = ctx.multiply(eta_up, rs_sym)
    rate_down = ctx.multiply(eta_down, rs_sym)
    if eta_up < eta_down:
        bottleneck, delivered = "uplink", rate_up
    elif eta_down < eta_up:
        bottleneck, delivered = "downlink", rate_down
    else:
        bottleneck, delivered = "equal", rate_up
    return RegenerativeBudget(up_sel.modcod.name, rate_up, cn0_down, esno_down,
                              down_sel.modcod.name, delivered,
                              up_sel.effective_margin_db,
                              down_sel.effective_margin_db, bottleneck)

@dataclass(frozen=True)
class AcmProfile:
    """Perfil ACM versionado (AE-TEL-003 básico): pincha la tabla MODCOD
    embebida con su procedencia normativa y la política de selección
    (margen e histéresis declarados del perfil, no de la norma)."""

    name: str
    version: str
    provenance: str
    hysteresis_db: Decimal
    link_margin_db: Decimal
    modcods: tuple | None = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise _fail(ControlStatus.INVALID, "perfil ACM: nombre no vacío")
        if not isinstance(self.version, str) or not self.version.strip():
            raise _fail(ControlStatus.INVALID, "versión del perfil no vacía")
        if not isinstance(self.provenance, str) or not self.provenance.strip():
            raise _fail(ControlStatus.INVALID, "procedencia del perfil no vacía")
        _nonneg(self.hysteresis_db, "histéresis del perfil")
        _nonneg(self.link_margin_db, "margen del perfil")
        if self.modcods is not None and (not isinstance(self.modcods, tuple)
                                         or not self.modcods
                                         or any(not isinstance(m, Modcod)
                                                for m in self.modcods)):
            raise _fail(ControlStatus.INVALID, "perfil ACM: tabla MODCOD no válida")


_ACM_PROFILES_CACHE = None


def _acm_profiles():
    global _ACM_PROFILES_CACHE
    if _ACM_PROFILES_CACHE is None:
        _ACM_PROFILES_CACHE = {
            "dvb-s2x-tr102376-2-v1.2.1": AcmProfile(
                "dvb-s2x-tr102376-2-v1.2.1", "ETSI TR 102 376-2 V1.2.1 Table 1",
                DVBS2X_MODCOD_PROVENANCE, Decimal("0.5"), Decimal("1.0")),
            "dvb-s2-tr102376-1-v1.2.1": AcmProfile(
                "dvb-s2-tr102376-1-v1.2.1", "ETSI TR 102 376-1 V1.2.1 Table D.2",
                DVBS2_MODCOD_PROVENANCE, Decimal("0.5"), Decimal("1.0"),
                DVBS2_MODCODS),
        }
    return _ACM_PROFILES_CACHE


def acm_profile(name: object) -> AcmProfile:
    profiles = _acm_profiles()
    if not isinstance(name, str) or name not in profiles:
        raise _fail(ControlStatus.INVALID, f"perfil ACM desconocido: {name!r}")
    return profiles[name]


def acm_select_with_profile(*, available_esno_db: object, profile_name: object,
                            previous_modcod_name: object = None) -> AcmSelection:
    """Selección ACM bajo un perfil versionado: sin MODCOD previo, selección
    directa con el margen del perfil; con previo, histéresis del perfil."""
    prof = acm_profile(profile_name)
    table = DVBS2X_MODCODS if prof.modcods is None else prof.modcods
    if previous_modcod_name is None:
        return acm_select_modcod(available_esno_db=available_esno_db,
                                 link_margin_db=prof.link_margin_db,
                                 modcods=table)
    return acm_select_with_hysteresis(
        available_esno_db=available_esno_db,
        previous_modcod_name=previous_modcod_name,
        link_margin_db=prof.link_margin_db,
        hysteresis_db=prof.hysteresis_db, modcods=table)


def required_eirp_for_cn0_dbhz(*, required_cn0_dbhz: object, rx_g_over_t_dbk: object,
                               distance_km: object, frequency_ghz: object,
                               misc_loss_db: object) -> Decimal:
    """PIRE requerida para un C/N0 dado: EIRP = C/N0_req + FSPL(d, f) + L_misc − G/T + k
    (inversa cerrada de la cadena de bajada, con FSPL calculado de la distancia)."""
    req = _dec(required_cn0_dbhz, "C/N0 requerida")
    gt = _dec(rx_g_over_t_dbk, "G/T RX")
    d = _pos(distance_km, "distancia")
    f = _pos(frequency_ghz, "frecuencia")
    lm = _nonneg(misc_loss_db, "pérdidas varias")
    ctx = make_context()
    fspl = _fspl_db(ctx.multiply(d, _KM), ctx.multiply(f, _GHZ))
    return ctx.add(ctx.subtract(ctx.add(ctx.add(req, fspl), lm), gt), k_dbw_per_k_hz())


@dataclass(frozen=True)
class GtLinkMargin:
    eirp_dbw: Decimal
    fspl_db: Decimal
    polarization_loss_db: Decimal
    total_loss_db: Decimal
    cn0_dbhz: Decimal
    cn_db: Decimal
    margin_db: Decimal


def _gt_cn0_dbhz(*, tx_power_dbw: object, tx_gain_dbi: object, tx_feeder_loss_db: object,
                 distance_km: object, frequency_ghz: object, total_loss_db: Decimal,
                 pol_loss_db: Decimal, rx_g_over_t_dbk: object):
    """Núcleo común por G/T: PIRE − FSPL − pérdidas totales − polarización + G/T − k."""
    ptx = _dec(tx_power_dbw, "potencia TX")
    gtx = _dec(tx_gain_dbi, "ganancia TX")
    ltx = _nonneg(tx_feeder_loss_db, "pérdida de alimentador TX")
    d = _pos(distance_km, "distancia")
    f = _pos(frequency_ghz, "frecuencia")
    gt = _dec(rx_g_over_t_dbk, "G/T RX")
    ctx = make_context()
    eirp = ctx.subtract(ctx.add(ptx, gtx), ltx)
    fspl = _fspl_db(ctx.multiply(d, _KM), ctx.multiply(f, _GHZ))
    cn0 = ctx.subtract(ctx.subtract(ctx.subtract(ctx.add(eirp, gt), fspl), total_loss_db), pol_loss_db)
    cn0 = ctx.subtract(cn0, k_dbw_per_k_hz())
    return ctx, eirp, fspl, gt, cn0


def _sum_losses(losses: object, label: str) -> Decimal:
    if not isinstance(losses, (tuple, list)):
        raise _fail(ControlStatus.INVALID, f"{label}: tupla de pérdidas en dB")
    ctx = make_context()
    total = _D(0)
    for v in losses:
        total = ctx.add(total, _nonneg(v, label))
    return total


def link_margin_gt_db(*, tx_power_dbw: object, tx_gain_dbi: object, tx_feeder_loss_db: object,
                      distance_km: object, frequency_ghz: object, other_losses_db: object,
                      polarization_mismatch_deg: object, rx_g_over_t_dbk: object,
                      bandwidth_mhz: object, required_cn_db: object) -> GtLinkMargin:
    """Margen por G/T desde componentes de enunciado: suma las pérdidas dadas (fade, otras,
    borde de cobertura, implementación…), calcula la pérdida de polarización del ángulo dado
    y aplica M = PIRE − FSPL − L_total + G/T − k − 10·log10(B) − C/N_req."""
    total_loss = _sum_losses(other_losses_db, "pérdida")
    pol = polarization_loss_db(mismatch_deg=polarization_mismatch_deg)
    b = _pos(bandwidth_mhz, "ancho de banda")
    req = _dec(required_cn_db, "C/N requerida")
    ctx, eirp, fspl, _gt, cn0 = _gt_cn0_dbhz(
        tx_power_dbw=tx_power_dbw, tx_gain_dbi=tx_gain_dbi, tx_feeder_loss_db=tx_feeder_loss_db,
        distance_km=distance_km, frequency_ghz=frequency_ghz, total_loss_db=total_loss,
        pol_loss_db=pol, rx_g_over_t_dbk=rx_g_over_t_dbk)
    cn = ctx.subtract(cn0, to_db10(ctx.multiply(b, _MHZ)))
    return GtLinkMargin(eirp, fspl, pol, total_loss, cn0, cn, ctx.subtract(cn, req))


@dataclass(frozen=True)
class DownlinkEbnoMargin:
    eirp_dbw: Decimal
    fspl_db: Decimal
    polarization_loss_db: Decimal
    cn0_dbhz: Decimal
    ebno_db: Decimal
    margin_db: Decimal


def downlink_ebno_margin_db(*, tx_power_dbw: object, tx_gain_dbi: object, tx_feeder_loss_db: object,
                            distance_km: object, frequency_ghz: object, atmospheric_loss_db: object,
                            pointing_loss_db: object, polarization_mismatch_deg: object,
                            rx_g_over_t_dbk: object, bit_rate_bps: object,
                            required_ebno_db: object) -> DownlinkEbnoMargin:
    """Margen Eb/N0 de bajada por G/T con pérdidas por componentes nombradas (atmosférica,
    apuntamiento y polarización calculada del ángulo de desajuste): el motor suma y calcula;
    el enunciado solo da cada componente."""
    atm = _nonneg(atmospheric_loss_db, "pérdida atmosférica")
    ptg = _nonneg(pointing_loss_db, "pérdida de apuntamiento")
    pol = polarization_loss_db(mismatch_deg=polarization_mismatch_deg)
    rb = _pos(bit_rate_bps, "tasa binaria")
    req = _dec(required_ebno_db, "Eb/N0 requerida")
    ctx, eirp, fspl, _gt, cn0 = _gt_cn0_dbhz(
        tx_power_dbw=tx_power_dbw, tx_gain_dbi=tx_gain_dbi, tx_feeder_loss_db=tx_feeder_loss_db,
        distance_km=distance_km, frequency_ghz=frequency_ghz, total_loss_db=make_context().add(atm, ptg),
        pol_loss_db=pol, rx_g_over_t_dbk=rx_g_over_t_dbk)
    ebno = ctx.subtract(cn0, to_db10(rb))
    return DownlinkEbnoMargin(eirp, fspl, pol, cn0, ebno, ctx.subtract(ebno, req))

def propagation_delay_s(*, distance_km: object) -> Decimal:
    """Retardo de propagación en un trayecto de distancia d: τ = d/c (s, c exacta del SI).
    Es solo el tiempo de vuelo en el vacío: sin retardo de procesado ni de cola."""
    d = _pos(distance_km, "distancia")
    ctx = make_context()
    return ctx.divide(ctx.multiply(d, _KM), speed_of_light())


def round_trip_delay_s(*, distance_km: object) -> Decimal:
    """RTT ideal sobre la misma distancia: 2·d/c (s). Un salto usuario–satélite–usuario es
    2 por el trayecto oblicuo; aquí la distancia es la de un trayecto, no el doble."""
    return make_context().multiply(2, propagation_delay_s(distance_km=distance_km))


def pointing_loss_db(*, off_axis_deg: object, beamwidth_3db_deg: object) -> Decimal:
    """Pérdida por apuntamiento, aproximación parabólica del lóbulo principal:
    L = 12·(θ/θ_3dB)² dB (θ = desviación del eje, θ_3dB = ancho de haz a −3 dB). En
    θ = θ_3dB/2 da 3 dB por construcción. Fuera del lóbulo principal la aproximación no
    vale; el valor no se recorta."""
    theta = _nonneg(off_axis_deg, "desviación del eje")
    bw = _pos(beamwidth_3db_deg, "ancho de haz a -3 dB")
    ctx = make_context()
    ratio = ctx.divide(theta, bw)
    return ctx.multiply(12, ctx.multiply(ratio, ratio))


def polarization_loss_db(*, mismatch_deg: object) -> Decimal:
    """Pérdida por desajuste de polarización lineal ideal: PLF = cos²φ,
    L = −10·log10(cos²φ) dB, con φ el ángulo entre polarizaciones. En φ = ±90° (polarizaciones
    cruzadas) la pérdida ideal es infinita: UNSUPPORTED, nunca un número recortado."""
    phi = _dec(mismatch_deg, "desajuste de polarización")
    ctx = make_context()
    if ctx.abs(phi) > 90:
        raise _fail(ControlStatus.INVALID, "desajuste de polarización fuera de [-90°, 90°]")
    if ctx.abs(phi) == 90:
        raise _fail(ControlStatus.UNSUPPORTED, "polarizaciones cruzadas: pérdida ideal infinita")
    c = decimal_cos(ctx.divide(ctx.multiply(phi, decimal_pi()), 180))
    return ctx.minus(to_db10(ctx.multiply(c, c)))



def rayleigh_outage_probability(*, fade_margin_db: object) -> Decimal:
    """Probabilidad de outage con desvanecimiento Rayleigh y margen M (dB):
    P = 1 − exp(−10^(−M/10)). M puede ser cualquier dB finito (negativo = outage > 63%)."""
    m = _dec(fade_margin_db, "margen de desvanecimiento")
    ctx = make_context()
    return ctx.subtract(1, ctx.exp(ctx.minus(from_db10(ctx.minus(m)))))


def rayleigh_fade_margin_db(*, outage_probability: object) -> Decimal:
    """Margen Rayleigh (dB) para una probabilidad de outage P ∈ (0, 1):
    M = −10·log10(−ln(1−P)). P ≥ 1 exigiría margen infinito: INVALID, nunca recortado."""
    p = _dec(outage_probability, "probabilidad de outage")
    if not (0 < p < 1):
        raise _fail(ControlStatus.INVALID, "probabilidad de outage en (0, 1)")
    ctx = make_context()
    return ctx.minus(to_db10(ctx.minus(ctx.ln(ctx.subtract(1, p)))))

# --- Acceso múltiple -------------------------------------------------------------------------

def processing_gain_db(*, chip_rate: object, bit_rate: object) -> Decimal:
    """Ganancia de procesado DS-CDMA = 10·log10(Rc/Rb) (mismas unidades)."""
    return to_db10(make_context().divide(_pos(chip_rate, "Rc"), _pos(bit_rate, "Rb")))


def cdma_required_processing_gain_db(*, ebn0_db: object, interference_to_carrier_ratio: object) -> Decimal:
    """Eb/N0 = Gp·C/I ⇒ Gp = Eb/N0 + 10·log10(I/C) (dB), interferencia dominante."""
    ratio = _pos(interference_to_carrier_ratio, "I/C")
    return make_context().add(_dec(ebn0_db, "Eb/N0"), to_db10(_D(ratio)))


@dataclass(frozen=True)
class FdmaCarriers:
    carriers: int
    power_limited: Decimal
    bandwidth_limited: Decimal
    available_cn0_dbhz: Decimal


def fdma_carriers_supported(*, transponder_bandwidth_mhz: object, eirp_dbw: object, gt_dbk: object,
                            free_space_loss_db: object, misc_loss_db: object, carrier_bandwidth_khz: object,
                            cn0_required_dbhz: object) -> FdmaCarriers:
    """Portadoras FDMA iguales: C/N0 disponible = PIRE + G/T − L − L_misc − k; por potencia
    N_p = 10^((C/N0_disp − C/N0_req)/10), por banda N_b = B_T/B_c; resultado ⌊min⌋."""
    bt = _pos(transponder_bandwidth_mhz, "B transpondedor")
    eirp = _dec(eirp_dbw, "PIRE")
    gt = _dec(gt_dbk, "G/T")
    lfs = _nonneg(free_space_loss_db, "pérdida")
    lm = _nonneg(misc_loss_db, "pérdidas varias")
    bc = _pos(carrier_bandwidth_khz, "B portadora")
    req = _dec(cn0_required_dbhz, "C/N0 requerida")
    ctx = make_context()
    avail = ctx.subtract(ctx.subtract(ctx.subtract(ctx.add(eirp, gt), lfs), lm), k_dbw_per_k_hz())
    np_ = from_db10(ctx.subtract(avail, req))
    nb = ctx.divide(ctx.multiply(bt, _MHZ), ctx.multiply(bc, _KHZ))
    n = int(min(np_, nb).to_integral_value(rounding="ROUND_FLOOR"))
    return FdmaCarriers(n, np_, nb, avail)


def tdma_frame_efficiency(*, bit_rate_mbps: object, frame_ms: object, overhead_bits: object) -> Decimal:
    """Eficiencia de trama TDMA = 1 − bits de cabecera / bits por trama (Rb·T_F)."""
    rb = _pos(bit_rate_mbps, "Rb")
    tf = _pos(frame_ms, "T trama")
    oh = _nonneg(overhead_bits, "cabecera")
    ctx = make_context()
    total = ctx.multiply(ctx.multiply(rb, _MHZ), ctx.divide(tf, 1000))
    if oh > total:
        raise _fail(ControlStatus.INVALID, "la cabecera supera los bits de la trama")
    return ctx.subtract(1, ctx.divide(oh, total))


def aloha_offered_load(*, arrival_rate_per_s: object, packet_duration_ms: object) -> Decimal:
    """Carga ofrecida ALOHA G = λ·Tp (adimensional): tasa de llegada λ (paquetes/s) por duración
    del paquete Tp (ms). Sin retardo de acceso: el retardo depende de la política de
    retransmisión, que el enunciado debe dar."""
    lam = _nonneg(arrival_rate_per_s, "tasa de llegada")
    tp = _pos(packet_duration_ms, "duración del paquete")
    ctx = make_context()
    return ctx.multiply(lam, ctx.divide(tp, 1000))


def _aloha_slotted(slotted: object) -> bool:
    if not isinstance(slotted, bool):
        raise _fail(ControlStatus.INVALID, "ranurado: bool (True = ranurado, False = puro)")
    return slotted


def aloha_throughput(*, offered_load: object, slotted: object) -> Decimal:
    """Throughput ALOHA (paquetes útiles por tiempo de paquete, como G): ranurado
    S = G·exp(−G) (periodo vulnerable Tp) y puro S = G·exp(−2G) (periodo vulnerable 2Tp)."""
    g = _nonneg(offered_load, "carga ofrecida G")
    k = 1 if _aloha_slotted(slotted) else 2
    ctx = make_context()
    return ctx.multiply(g, ctx.exp(ctx.minus(ctx.multiply(k, g))))


def aloha_expected_transmissions(*, offered_load: object, slotted: object) -> Decimal:
    """Intentos esperados por paquete entregado en el modelo ALOHA sin límite de reintentos
    (G incluye las retransmisiones): 1/P(éxito) = exp(G) ranurado y exp(2G) puro.
    No es un retardo temporal: sin política de back-off no hay tiempo que calcular."""
    g = _nonneg(offered_load, "carga ofrecida G")
    k = 1 if _aloha_slotted(slotted) else 2
    ctx = make_context()
    return ctx.exp(ctx.multiply(k, g))


def aloha_max_throughput(*, slotted: object) -> Decimal:
    """Máximo teórico del throughput ALOHA: ranurado 1/e (en G = 1) y puro 1/(2e) (en G = 1/2)."""
    k = 1 if _aloha_slotted(slotted) else 2
    ctx = make_context()
    return ctx.divide(1, ctx.multiply(k, ctx.exp(1)))


def link_occupied_bandwidth_mhz(*, symbol_rate_msps: object, rolloff: object) -> Decimal:
    """Ancho ocupado de enlace (pasobanda) B = (1+α)·Rs en MHz, con Rs en Msímbolos/s y
    α ∈ [0, 1]. Es el doble de la primitiva de frontera comms/pulse (banda base (1+α)·Rs/2),
    calculada aquí directamente: la guarda de capas F8-P5 solo permite a satcom importar
    comms.metrics/bits, no comms.pulse."""
    rs = _pos(symbol_rate_msps, "Rs")
    alpha = _dec(rolloff, "roll-off")
    if alpha < 0 or alpha > 1:
        raise _fail(ControlStatus.INVALID, "roll-off fuera de [0, 1]")
    ctx = make_context()
    return ctx.multiply(ctx.add(1, alpha), rs)




def aloha_max_throughput_frames_per_s(*, channel_bit_rate_bps: object, frame_bits: object,
                                     slotted: object) -> Decimal:
    """Throughput máximo ALOHA en tramas/s: (tasa del canal / bits por trama) × S_max del modo
    (1/(2e) puro, 1/e ranurado)."""
    rb = _pos(channel_bit_rate_bps, "tasa del canal")
    bits = _pos(frame_bits, "bits por trama")
    ctx = make_context()
    return ctx.multiply(ctx.divide(rb, bits), aloha_max_throughput(slotted=slotted))


def aloha_empty_slot_probability(*, offered_load: object) -> Decimal:
    """Proporción de slots vacíos en ALOHA ranurado: P0 = exp(−G) (Poisson de llegadas por slot)."""
    g = _nonneg(offered_load, "carga ofrecida G")
    ctx = make_context()
    return ctx.exp(ctx.minus(g))

def aloha_expected_delay_ms(*, offered_load: object, slotted: object, packet_duration_ms: object,
                            backoff_interval_ms: object) -> Decimal:
    """Retardo esperado ALOHA bajo un modelo declarado: E[intentos] transmisiones de duración
    Tp más (E[intentos] − 1) esperas fijas de back-off Tb (ms). Sin back-off fijo dado por el
    enunciado no hay retardo temporal calculable; el modelo no impone política alguna."""
    tp = _pos(packet_duration_ms, "duración del paquete")
    tb = _nonneg(backoff_interval_ms, "intervalo de back-off")
    attempts = aloha_expected_transmissions(offered_load=offered_load, slotted=slotted)
    ctx = make_context()
    return ctx.add(ctx.multiply(attempts, tp),
                   ctx.multiply(ctx.subtract(attempts, 1), tb))


def spectral_efficiency_bps_per_hz(*, bit_rate_bps: object, occupied_bandwidth_mhz: object) -> Decimal:
    """Eficiencia espectral de enlace η = Rb/B (bit/s·Hz), con B el ancho ocupado en MHz."""
    rb = _pos(bit_rate_bps, "tasa binaria")
    b = _pos(occupied_bandwidth_mhz, "ancho ocupado")
    return make_context().divide(rb, make_context().multiply(b, _MHZ))


def shannon_max_rate_bps(*, bandwidth_hz: object, snr_linear: object) -> Decimal:
    """Capacidad de Shannon C = B·log2(1 + SNR) en bit/s, con B en Hz y la SNR lineal como
    dato del enunciado (primitiva comms.metrics)."""
    b = _pos(bandwidth_hz, "ancho de banda")
    snr = _nonneg(snr_linear, "SNR lineal")
    return shannon_capacity(b, snr).value



def shannon_min_ebno_db() -> Decimal:
    """Límite de Shannon de Eb/N0: mín{10·log10(2^η − 1) − 10·log10(η)} cuando η → 0,
    igual a 10·log10(ln 2) ≈ −1,59 dB (por debajo no hay comunicación fiable a ningún η)."""
    ctx = make_context()
    return to_db10(ctx.ln(2))

def shannon_required_cn_db(*, spectral_efficiency: object) -> Decimal:
    """C/N requerida por Shannon para una eficiencia η (bit/s·Hz): 10·log10(2^η − 1) dB
    (primitiva satcom.metrics). η = 1 -> 0 dB por definición."""
    return required_cn_db(_pos(spectral_efficiency, "eficiencia espectral"))

def power_shared_carriers(*, transponder_power_dbw: object, fixed_carrier_dbw: object, fixed_carriers: int,
                          carrier_dbw: object) -> int:
    """Transpondedor linealizado repartido en potencia: tras reservar ``fixed_carriers``
    portadoras de ``fixed_carrier_dbw``, ⌊(P_T − n_f·P_f)/P_c⌋ portadoras de ``carrier_dbw``
    (potencias en W sumadas linealmente; sin back-off ni intermodulación)."""
    pt = from_db10(_dec(transponder_power_dbw, "P transpondedor"))
    pf = from_db10(_dec(fixed_carrier_dbw, "P portadora fija"))
    pc = from_db10(_dec(carrier_dbw, "P portadora"))
    if isinstance(fixed_carriers, bool) or not isinstance(fixed_carriers, int) or fixed_carriers < 0:
        raise _fail(ControlStatus.INVALID, "número de portadoras fijas: entero ≥ 0")
    ctx = make_context()
    rest = ctx.subtract(pt, ctx.multiply(fixed_carriers, pf))
    if rest < 0:
        raise _fail(ControlStatus.INCONSISTENT, "las portadoras fijas superan la potencia del transpondedor")
    return int(ctx.divide(rest, pc).to_integral_value(rounding="ROUND_FLOOR"))


def coupler_main_line_power_dbw(*, coupled_power_w: object, coupling_db: object) -> Decimal:
    """Potencia en la línea principal medida a través de un acoplador direccional:
    P = P_acoplada(dBW) + acoplamiento (dB); acoplamiento ≥ 0, pérdida de inserción ignorada."""
    p = _pos(coupled_power_w, "potencia acoplada")
    c = _nonneg(coupling_db, "acoplamiento")
    return make_context().add(to_db10(p), c)


def joint_site_attenuation_db(*, single_site_attenuation_db: object, diversity_gain_db: object) -> Decimal:
    """Atenuación conjunta con diversidad de emplazamiento: A_conj = A_1 − G_div (0 ≤ G ≤ A)."""
    a = _nonneg(single_site_attenuation_db, "A")
    g = _nonneg(diversity_gain_db, "G")
    if g > a:
        raise _fail(ControlStatus.INCONSISTENT, "la ganancia de diversidad no puede superar la atenuación")
    return make_context().subtract(a, g)


def joint_site_attenuation_from_geometry(
    *,
    single_site_attenuation_db: object,
    separation_km: object,
    frequency_ghz: object,
    elevation_deg: object,
    baseline_angle_deg: object = 0,
) -> tuple[Decimal, Decimal]:
    """Calcula en un solo paso la ganancia de diversidad (ITU-R P.618) y la atenuación conjunta (EN-13).

    Devuelve ``(diversity_gain_db, joint_attenuation_db)``.
    """
    from .propagation import site_diversity_gain
    a = _nonneg(single_site_attenuation_db, "A")
    g = site_diversity_gain(
        separation_km=separation_km,
        single_site_attenuation_db=a,
        frequency_ghz=frequency_ghz,
        elevation_deg=elevation_deg,
        baseline_angle_deg=baseline_angle_deg,
    )
    g_val = g.gain_db if hasattr(g, "gain_db") else _nonneg(g, "G")
    g_clamped = min(g_val, a)
    return g_clamped, joint_site_attenuation_db(single_site_attenuation_db=a, diversity_gain_db=g_clamped)


def composite_cn_ci_db(*, cn_db: object, ci_db: object) -> Decimal:
    """Relación compuesta portadora a ruido + interferencia: (C/(N+I))⁻¹ = (C/N)⁻¹ + (C/I)⁻¹ en dB (EN-20)."""
    cn_lin = from_db10(_dec(cn_db, "C/N"))
    ci_lin = from_db10(_dec(ci_db, "C/I"))
    ctx = make_context()
    inv = ctx.add(ctx.divide(_D(1), cn_lin), ctx.divide(_D(1), ci_lin))
    return to_db10(ctx.divide(_D(1), inv))


def link_budget_steps(**kwargs) -> tuple[tuple[str, str], ...]:
    """Desglose paso a paso E0 del presupuesto de enlace (EN-23) desde ``statement_link_budget``."""
    res = statement_link_budget(**kwargs)
    return (
        ("PIRE", f"{res.eirp_dbw:.3f} dBW"),
        ("FSPL", f"{res.fspl_db:.3f} dB"),
        ("Pr", f"{res.received_power_dbw:.3f} dBW"),
        ("C/N0", f"{res.cn0_dbhz:.3f} dB·Hz"),
        ("C/N", f"{res.cn_db:.3f} dB"),
        ("Eb/N0", f"{res.ebno_db:.3f} dB"),
        ("Eb/N0 req.", f"{res.required_ebno_db:.3f} dB"),
        ("Margen", f"{res.margin_db:.3f} dB"),
    )


def earth_station_sidelobe_envelope_dbi(*, off_axis_deg: object, d_over_lambda: object) -> Decimal:
    """Envolvente de lóbulos laterales de estación terrena, Rec. ITU-R S.580-6 recomienda 1:
    G = 29 − 25·log10 φ dBi (objetivo que no debe superar al menos el 90 % de los picos), para
    φ entre max(1°, 100λ/D) y 20°; Nota 3: solo D/λ ≥ 50.

    Texto contrastado con S.580-6 (2003, SHA-256 en ``AEROSPACE_VALIDACION_OFICIAL_ITU.md``).
    Fuera de ese tramo → UNSUPPORTED: la Recomendación remite a S.465 más allá de 20° (y su
    Nota 5, −3,5 dBi en 20°–26,3°, es condicional a una discontinuidad con S.465) y a RR Ap. 7
    por debajo; nada de eso está implementado. Sin caso oficial que lo valide (NPTEL S5-P10
    pide la propia fórmula y queda excluida por circular)."""
    phi = _dec(off_axis_deg, "φ")
    dl = _pos(d_over_lambda, "D/λ")
    if dl < 50:
        raise _fail(ControlStatus.UNSUPPORTED, "S.580 Nota 3: solo D/λ ≥ 50")
    ctx = make_context()
    lower = max(_D(1), ctx.divide(100, dl))
    if not (lower <= phi <= 20):
        raise _fail(ControlStatus.UNSUPPORTED, f"S.580: solo max(1°, 100λ/D) = {lower}° ≤ φ ≤ 20°")
    return ctx.subtract(29, ctx.multiply(25, ctx.log10(phi)))


def earth_station_reference_pattern_dbi(*, off_axis_deg: object, d_over_lambda: object,
                                        pre_1993_network: bool = False, receiving_coordination: bool = False) -> Decimal:
    """Diagrama de referencia de estación terrena del SFS, Rec. ITU-R S.465-6 (2010), recomienda 2.

    - G = 32 − 25·log10 φ dBi, para φmin ≤ φ < 48°.
    - G = −10 dBi, para 48° ≤ φ ≤ 180°.
    - φmin = max(1°, 100λ/D) si D/λ ≥ 50; φmin = max(2°, 114·(D/λ)^−1,09) si D/λ < 50.
    - Nota 4 (``pre_1993_network``, solo D/λ ≤ 100): G = 52 − 10·log(D/λ) − 25·log φ entre 100λ/D y 48°,
      y 10 − 10·log(D/λ) entre 48° y 180°.
    - Nota 5 (``receiving_coordination``, D/λ < 33,3, fuera de la Nota 4): φmin = 2,5°.

    Por debajo de φmin (lóbulo principal) la Recomendación no da diagrama: UNSUPPORTED. Para el lóbulo
    principal, el diagrama del Apéndice 8 del RR está en ``appendix8_earth_station_pattern``. Sin caso oficial numérico.
    """
    phi = _dec(off_axis_deg, "φ")
    dl = _pos(d_over_lambda, "D/λ")
    if phi < 0 or phi > 180:
        raise _fail(ControlStatus.INVALID, "φ debe estar en [0°, 180°]")
    ctx = make_context()
    if pre_1993_network:
        if dl > 100:
            raise _fail(ControlStatus.UNSUPPORTED, "S.465 Nota 4: solo D/λ ≤ 100")
        lower = ctx.divide(100, dl)
        if phi < lower:
            raise _fail(ControlStatus.UNSUPPORTED, f"S.465 Nota 4: sin diagrama por debajo de {lower}°")
        if phi < 48:
            return ctx.subtract(ctx.subtract(52, ctx.multiply(10, ctx.log10(dl))), ctx.multiply(25, ctx.log10(phi)))
        return ctx.subtract(10, ctx.multiply(10, ctx.log10(dl)))
    if dl >= 50:
        lower = max(_D(1), ctx.divide(100, dl))
    else:
        lower = max(_D(2), ctx.multiply(114, ctx.power(dl, _D("-1.09"))))
    if receiving_coordination and dl < _D("33.3"):
        lower = _D("2.5")
    if phi < lower:
        raise _fail(ControlStatus.UNSUPPORTED, f"S.465: lóbulo principal (φ < φmin = {lower}°) no definido")
    if phi < 48:
        return ctx.subtract(32, ctx.multiply(25, ctx.log10(phi)))
    return _D(-10)




def adjacent_satellite_ci_db(*, wanted_eirp_dbw: object, interference_eirp_dbw: object,
                             wanted_path_loss_db: object, interference_path_loss_db: object,
                             rx_gain_on_axis_dbi: object, off_axis_deg: object,
                             d_over_lambda: object) -> Decimal:
    """C/I frente a un satélite adyacente: C = PIRE_d − L_d + G_rx(0); I = PIRE_i − L_i +
    G_rx(φ) con G_rx(φ) del diagrama de referencia S.465-6 (arriba). Sin C/I total con el
    ruido: para eso se combinan los cocientes con combine_ratios_db."""
    pd = _dec(wanted_eirp_dbw, "PIRE deseada")
    pi = _dec(interference_eirp_dbw, "PIRE interferente")
    ld = _nonneg(wanted_path_loss_db, "pérdida deseada")
    li = _nonneg(interference_path_loss_db, "pérdida interferente")
    g0 = _dec(rx_gain_on_axis_dbi, "ganancia RX en eje")
    g_off = earth_station_reference_pattern_dbi(off_axis_deg=off_axis_deg, d_over_lambda=d_over_lambda)
    ctx = make_context()
    c = ctx.add(ctx.subtract(pd, ld), g0)
    i = ctx.add(ctx.subtract(pi, li), g_off)
    return ctx.subtract(c, i)

@dataclass(frozen=True)
class Appendix8Pattern:
    gain_dbi: Decimal
    d_over_lambda: Decimal
    g1_dbi: Decimal
    phi_m_deg: Decimal
    phi_r_deg: Decimal
    phi_b_deg: Decimal
    region: str  # "lóbulo principal", "G1", "lóbulos laterales" o "trasero"


@dataclass(frozen=True)
class CarrierInterferenceResult:
    received_wanted_dbw: Decimal
    received_wanted_clear_dbw: Decimal
    interferer_received_dbw: tuple
    total_interference_dbw: Decimal
    ci_db: Decimal
    cn0_clear_dbhz: Decimal
    cn0_rain_dbhz: Decimal
    degradation_db: Decimal
    effective_cn0_dbhz: Decimal
    meets_required: bool | None


def carrier_interference_budget(*, wanted_eirp_dbw: object,
                                wanted_path_loss_db: object,
                                rx_gain_on_axis_dbi: object,
                                d_over_lambda: object,
                                clear_cn0_dbhz: object,
                                bandwidth_hz: object,
                                interferers: tuple,
                                rain_attenuation_db: object = 0,
                                required_cn0_dbhz: object = None
                                ) -> CarrierInterferenceResult:
    """Presupuesto C/I agregado con satélites adyacentes (AE-TEL-004,
    capa 79): C = PIRE_d − L_d + G_rx(0) − A_lluvia (dato; la lluvia no
    atenúa la trayectoria interferente, declarado); cada interferente
    I_i = PIRE_i − L_i + G_rx(φ_i) con el diagrama S.465-6 de
    `earth_station_reference_pattern_dbi` (UNSUPPORTED en lóbulo
    principal, se propaga); I total por suma lineal. C/I = C − I_total
    y C/(N+I) combinando C/N (desde el C/N0 en cielo claro menos lluvia
    y el ancho de banda como dato) con C/I vía `combine_ratios_db`.
    Devuelve también la degradación frente a C/N con lluvia y, si se
    pasa `required_cn0_dbhz`, si el C/N0 efectivo la cumple."""
    pd = _dec(wanted_eirp_dbw, "PIRE deseada")
    ld = _nonneg(wanted_path_loss_db, "pérdida deseada")
    g0 = _dec(rx_gain_on_axis_dbi, "ganancia RX en eje")
    dl = _pos(d_over_lambda, "D/λ")
    cn0 = _dec(clear_cn0_dbhz, "C/N0 en cielo claro")
    bw = _pos(bandwidth_hz, "ancho de banda")
    rain = _nonneg(rain_attenuation_db, "atenuación por lluvia")
    req = None if required_cn0_dbhz is None else _dec(
        required_cn0_dbhz, "C/N0 requerida")
    if not interferers:
        raise _fail(ControlStatus.INVALID, "hace falta al menos un interferente")
    ctx = make_context()
    c_clear = ctx.add(ctx.subtract(pd, ld), g0)
    c = ctx.subtract(c_clear, rain)
    i_list = []
    for raw in interferers:
        try:
            pi_raw, li_raw, phi_raw = raw
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "interferente: tupla (PIRE, pérdida, φ)")
        pi = _dec(pi_raw, "PIRE interferente")
        li = _nonneg(li_raw, "pérdida interferente")
        g_off = earth_station_reference_pattern_dbi(
            off_axis_deg=phi_raw, d_over_lambda=dl)
        i_list.append(ctx.add(ctx.subtract(pi, li), g_off))
    i_tot = to_db10(sum((from_db10(v) for v in i_list), _D(0)))
    ci = ctx.subtract(c, i_tot)
    tenlogb = ctx.multiply(10, ctx.log10(bw))
    cn0_rain = ctx.subtract(cn0, rain)
    cn_rain = ctx.subtract(cn0_rain, tenlogb)
    cn_eff = combine_ratios_db(cn_rain, ci)
    cn0_eff = ctx.add(cn_eff, tenlogb)
    degradation = ctx.subtract(cn_rain, cn_eff)
    meets = None if req is None else bool(cn0_eff >= req)
    return CarrierInterferenceResult(c, c_clear, tuple(i_list), i_tot, ci,
                                     cn0, cn0_rain, degradation, cn0_eff,
                                     meets)

def appendix8_earth_station_pattern(*, off_axis_deg: object, gmax_dbi: object) -> Appendix8Pattern:
    """Diagrama de estación terrena del Apéndice 8 del RR (redes OSG), tal como lo publica la ITU en su biblioteca
    de diagramas (APL), patrón APERR_001V01 (2022-04-28). Solo para Gmax > 9,3 dB.

    - D/λ = 10^((Gmax − 7,7)/20); G1 = 2 + 15·log(D/λ); φm = 20·(λ/D)·√(Gmax − G1); φb = 48°.
    - φr = 15,85·(D/λ)^−0,6 si D/λ ≥ 100; φr = 100·λ/D si D/λ < 100.
    - 0 ≤ φ < φm: G = Gmax − 2,5·10⁻³·(D/λ·φ)²; φm ≤ φ < φr: G = G1.
    - D/λ ≥ 100: 32 − 25·log φ para φr ≤ φ < φb y −10 para φb ≤ φ ≤ 180°.
    - D/λ < 100: 52 − 10·log(D/λ) − 25·log φ para φr ≤ φ < φb y 10 − 10·log(D/λ) para φb ≤ φ ≤ 180°.

    Si φb < φr (la APL lo avisa), los tramos se solapan entre φb y φr: ahí el diagrama es ambiguo y se
    devuelve UNSUPPORTED (fallo cerrado)."""
    phi = _dec(off_axis_deg, "φ")
    gmax = _dec(gmax_dbi, "Gmax")
    if phi < 0 or phi > 180:
        raise _fail(ControlStatus.INVALID, "φ debe estar en [0°, 180°]")
    if gmax <= _D("9.3"):
        raise _fail(ControlStatus.UNSUPPORTED, "Apéndice 8: solo Gmax > 9,3 dB")
    ctx = make_context()
    dl = from_db10(ctx.divide(ctx.subtract(gmax, _D("7.7")), 2))  # 10^((Gmax−7,7)/20)
    log_dl = ctx.log10(dl)
    g1 = ctx.add(2, ctx.multiply(15, log_dl))
    phi_m = ctx.multiply(ctx.divide(20, dl), ctx.sqrt(ctx.subtract(gmax, g1)))
    phi_b = _D(48)
    big = dl >= 100
    phi_r = ctx.multiply(_D("15.85"), ctx.power(dl, _D("-0.6"))) if big else ctx.divide(100, dl)
    if phi < phi_m:
        g, region = ctx.subtract(gmax, ctx.multiply(_D("2.5E-3"), ctx.power(ctx.multiply(dl, phi), 2))), "lóbulo principal"
    elif phi < phi_r:
        if phi >= phi_b:
            raise _fail(ControlStatus.UNSUPPORTED,
                        f"Apéndice 8: φb = 48° < φr = {phi_r}°; entre ambos el diagrama es ambiguo")
        g, region = g1, "G1"
    elif phi < phi_b:
        side = ctx.subtract(32, ctx.multiply(25, ctx.log10(phi))) if big else ctx.subtract(
            ctx.subtract(52, ctx.multiply(10, log_dl)), ctx.multiply(25, ctx.log10(phi)))
        g, region = side, "lóbulos laterales"
    else:
        g, region = (_D(-10) if big else ctx.subtract(10, ctx.multiply(10, log_dl))), "trasero"
    return Appendix8Pattern(g, dl, g1, phi_m, phi_r, phi_b, region)

def saleh_am_am(*, input_amplitude: object, alpha_a: object, beta_a: object) -> Decimal:
    """AM/AM de Saleh (TWTA): Ao = αa·Ai/(1 + βa·Ai²), mismas unidades de amplitud a la entrada
    y a la salida. Los coeficientes son del dispositivo y los da el enunciado; βa = 0 es el
    amplificador lineal de ganancia αa."""
    ai = _nonneg(input_amplitude, "amplitud de entrada")
    aa = _pos(alpha_a, "αa")
    ba = _nonneg(beta_a, "βa")
    ctx = make_context()
    return ctx.divide(ctx.multiply(aa, ai), ctx.add(1, ctx.multiply(ba, ctx.multiply(ai, ai))))



def saleh_output_power_dbw(*, input_power_dbw: object, small_signal_gain_db: object,
                           saturated_output_dbw: object) -> Decimal:
    """Salida del TWTA en forma de potencias (Saleh): Wout/Wsat = 4x/(1+x)² con x = Pin/Psat.
    La densidad/potencia de entrada que satura, Psat, no se da: en pequeña señal
    Wout ≈ (4·Wsat/Psat)·Pin, así que con la ganancia en pequeña señal y Wsat impresas el
    motor la deriva dentro (Psat = 4·Wsat/G_lineal). Todas las potencias en la misma unidad
    (dBW o densidad equivalente): solo entran ratios."""
    pin = _dec(input_power_dbw, "potencia de entrada")
    gain = _dec(small_signal_gain_db, "ganancia en pequeña señal")
    wsat = _dec(saturated_output_dbw, "potencia de salida saturada")
    ctx = make_context()
    psat = ctx.divide(ctx.multiply(4, from_db10(wsat)), from_db10(gain))
    x = ctx.divide(from_db10(pin), psat)
    ratio = ctx.divide(ctx.multiply(4, x), ctx.multiply(ctx.add(1, x), ctx.add(1, x)))
    return ctx.add(wsat, to_db10(ratio))

def saleh_am_pm_phase_rad(*, input_amplitude: object, alpha_phi: object, beta_phi: object) -> Decimal:
    """AM/PM de Saleh (TWTA): Φ = αφ·Ai²/(1 + βφ·Ai²) en radianes. αφ puede ser de
    cualquier signo según la convención del dispositivo; los coeficientes los da el enunciado."""
    ai = _nonneg(input_amplitude, "amplitud de entrada")
    ap = _dec(alpha_phi, "αφ")
    bp = _nonneg(beta_phi, "βφ")
    ctx = make_context()
    ai2 = ctx.multiply(ai, ai)
    return ctx.divide(ctx.multiply(ap, ai2), ctx.add(1, ctx.multiply(bp, ai2)))


def saleh_1db_compression_input_amplitude(*, beta_a: object) -> Decimal:
    """Amplitud de entrada del punto de compresión de 1 dB del AM/AM de Saleh: la ganancia de
    amplitud αa/(1 + βa·Ai²) cae a 10^(−1/20) de su valor en pequeño señal, de donde
    Ai = √((10^(1/20) − 1)/βa). Exige βa > 0 (sin βa no hay compresión)."""
    ba = _pos(beta_a, "βa")
    ctx = make_context()
    return ctx.sqrt(ctx.divide(ctx.subtract(ctx.power(_D(10), _D("0.05")), 1), ba))



def ber_from_ebno_db(*, scheme: object, ebno_db: object) -> Decimal:
    """BER exacta en dB de entrada/salida: Eb/N0 (dB) -> BER por la curva exacta del esquema
    (bpsk/qpsk/bfsk/ook de comms.metrics). Esquema sin curva exacta -> UNSUPPORTED."""
    if not isinstance(scheme, str) or scheme.strip().lower() not in ("bpsk", "qpsk", "bfsk", "ook"):
        raise _fail(ControlStatus.UNSUPPORTED, "BER necesita una curva EXACTA (bpsk/qpsk/bfsk/ook)")
    lin = from_db10(_dec(ebno_db, "Eb/N0"))
    s = scheme.strip().lower()
    if s == "bpsk":
        return ber_bpsk(lin).value
    if s == "qpsk":
        return ber_qpsk(lin).value
    if s == "bfsk":
        return ber_bfsk(lin).value
    return ber_ook(lin).value


def required_ebno_db_for_ber(*, scheme: object, target_ber: object) -> Decimal:
    """Eb/N0 requerida (dB) para una BER objetivo: inversión por bisección de la curva exacta
    (synthesis.required_ebno_from_ber) expresada en dB."""
    if not isinstance(scheme, str):
        raise _fail(ControlStatus.INVALID, "esquema: str (bpsk/qpsk/bfsk/ook)")
    return to_db10(required_ebno_from_ber(scheme, _dec(target_ber, "BER objetivo")))




def shannon_capacity_bps_from_dbm(*, signal_power_dbm: object,
                                  noise_density_dbm_per_hz: object,
                                  bandwidth_hz: object) -> Decimal:
    """Capacidad de Shannon C = B·log2(1+SNR) con S y kT dados en dBm y dBm/Hz.

    El motor resta los niveles y pasa SNR a lineal; entrada directa de
    enunciado (sin derivaciones en el caller)."""
    bw = _pos(bandwidth_hz, "ancho de banda")
    s_db = _dec(signal_power_dbm, "potencia de señal")
    n0_db = _dec(noise_density_dbm_per_hz, "densidad de ruido")
    ctx = make_context()
    noise_dbm = ctx.add(n0_db, to_db10(bw))
    snr_lin = from_db10(ctx.subtract(s_db, noise_dbm))
    return shannon_max_rate_bps(bandwidth_hz=bw, snr_linear=snr_lin)


def block_decoder_failure_probability(*, block_length: int, correction_capability: int,
                                      crossover_probability: object) -> Decimal:
    """Probabilidad de fallo de palabra de un decodificador por distancia acotada.

    Con capacidad de corrección t y probabilidad de cruce p por bit (canal
    binario simétrico, errores independientes): P(fallo) = Σ_{i=t+1}^{n} C(n,i)
    p^i (1−p)^(n−i). No es la BER de salida (eso exige contar bits tras
    miscorrección); es la probabilidad de palabra no decodificable."""
    if isinstance(block_length, bool) or not isinstance(block_length, int) or block_length < 1:
        raise _fail(ControlStatus.INVALID, "block_length: entero >= 1")
    if isinstance(correction_capability, bool) or not isinstance(correction_capability, int) \
            or not (0 <= correction_capability < block_length):
        raise _fail(ControlStatus.INVALID, "correction_capability: entero en [0, block_length)")
    p = _dec(crossover_probability, "probabilidad de cruce")
    if p < 0 or p > 1:
        raise _fail(ControlStatus.INVALID, "la probabilidad de cruce debe estar en [0, 1]")
    ctx = make_context()
    q = ctx.subtract(1, p)
    total = _D(0)
    for i in range(correction_capability + 1, block_length + 1):
        term = ctx.multiply(_D(_binomial(block_length, i)),
                            ctx.multiply(ctx.power(p, _D(i)), ctx.power(q, _D(block_length - i))))
        total = ctx.add(total, term)
    return total


def minimum_distance_from_generator_matrix(generator_rows: tuple) -> int:
    """Distancia mínima de Hamming de un código lineal desde su matriz generadora.

    ``generator_rows`` son las filas de G como cadenas de bits ('0101…');
    se enumeran las 2^k combinaciones (k ≤ 20) y se devuelve el mínimo peso
    de las palabras no nulas. Solo códigos lineales binarios."""
    if not generator_rows:
        raise _fail(ControlStatus.INVALID, "sin filas generadoras")
    rows = []
    width = None
    for row in generator_rows:
        if not isinstance(row, str) or not row or any(c not in "01" for c in row):
            raise _fail(ControlStatus.INVALID, "cada fila debe ser una cadena de bits 0/1")
        if width is None:
            width = len(row)
        elif len(row) != width:
            raise _fail(ControlStatus.INVALID, "filas con longitudes distintas")
        rows.append(int(row, 2))
    if len(rows) > 20:
        raise _fail(ControlStatus.UNSUPPORTED, "k > 20 no enumerado")
    best = None
    for mask in range(1, 1 << len(rows)):
        codeword = 0
        for i, r in enumerate(rows):
            if mask >> i & 1:
                codeword ^= r
        weight = bin(codeword).count("1")
        if weight and (best is None or weight < best):
            best = weight
    if best is None:
        raise _fail(ControlStatus.INVALID, "matriz generadora nula: sin palabras no nulas")
    return best


def block_decoder_success_probability(*, block_length: int, correction_capability: int,
                                      crossover_probability: object) -> Decimal:
    """Probabilidad de decodificación correcta: a lo sumo t errores en el bloque.

    Complemento de :func:`block_decoder_failure_probability` (misma validación
    de dominio); es la cantidad que preguntan los enunciados de tipo
    «probabilidad de que la palabra se decodifique correctamente»."""
    ctx = make_context()
    return ctx.subtract(_D(1), block_decoder_failure_probability(
        block_length=block_length, correction_capability=correction_capability,
        crossover_probability=crossover_probability))


def linear_codeword_from_examples(message: str, examples: tuple) -> str:
    """Palabra de código de un mensaje dada por pares mensaje→código de un código lineal.

    Resuelve sobre GF(2): expresa el mensaje como combinación XOR de los
    mensajes de ejemplo (base lineal por bit pivote) y aplica la misma
    combinación a las palabras. Si el mensaje no está en el span de los
    ejemplos, UNSUPPORTED (el código no queda determinado)."""
    if not isinstance(message, str) or not message or any(c not in "01" for c in message):
        raise _fail(ControlStatus.INVALID, "el mensaje debe ser una cadena de bits 0/1")
    if not examples:
        raise _fail(ControlStatus.INVALID, "sin ejemplos")
    parsed = []
    msg_width = code_width = None
    for item in examples:
        msg_s, code_s = item
        for s in (msg_s, code_s):
            if not isinstance(s, str) or not s or any(c not in "01" for c in s):
                raise _fail(ControlStatus.INVALID, "ejemplos: cadenas de bits 0/1")
        if msg_width is None:
            msg_width, code_width = len(msg_s), len(code_s)
        elif len(msg_s) != msg_width or len(code_s) != code_width:
            raise _fail(ControlStatus.INVALID, "ejemplos con anchos distintos")
        parsed.append((int(msg_s, 2), int(code_s, 2)))
    # Base lineal sobre GF(2) con pivote = bit más significativo.
    basis = {}
    for msg_v, code_v in parsed:
        m_acc, c_acc = msg_v, code_v
        while m_acc:
            pivot = m_acc.bit_length() - 1
            if pivot not in basis:
                basis[pivot] = (m_acc, c_acc)
                break
            b_msg, b_code = basis[pivot]
            m_acc ^= b_msg
            c_acc ^= b_code
        else:
            continue
        if m_acc == 0 and c_acc != 0:
            raise _fail(ControlStatus.INVALID,
                        "ejemplos inconsistentes (mensaje nulo con código no nulo)")
    target = int(message, 2) if len(message) == msg_width else None
    if target is None:
        raise _fail(ControlStatus.INVALID, "el mensaje debe tener el ancho de los ejemplos")
    acc = 0
    m_acc = target
    while m_acc:
        pivot = m_acc.bit_length() - 1
        if pivot not in basis:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "mensaje fuera del span de los ejemplos: código no determinado")
        b_msg, b_code = basis[pivot]
        m_acc ^= b_msg
        acc ^= b_code
    return format(acc, f"0{code_width}b")

def _rice_ber_craig(gbar: Decimal, k_rice: Decimal, panels: int, ctx) -> Decimal:
    """Integral de Craig de la BER Rice media (Simpson Decimal con ``panels`` subintervalos)."""
    one_k = ctx.add(1, k_rice)
    h = ctx.divide(ctx.divide(decimal_pi(), 2), panels)
    total = _D(0)
    for i in range(panels + 1):
        if i == 0:
            continue  # límite en φ=0: sen→0, M→0 para γbar>0
        phi = ctx.multiply(h, i)
        s = decimal_sin(phi)
        u = ctx.divide(gbar, ctx.multiply(s, s))
        denom = ctx.add(one_k, u)
        mgf = ctx.multiply(ctx.divide(one_k, denom),
                           ctx.exp(ctx.minus(ctx.divide(ctx.multiply(k_rice, u), denom))))
        w = 1 if i in (0, panels) else (4 if i % 2 else 2)
        total = ctx.add(total, ctx.multiply(w, mgf))
    return ctx.divide(ctx.multiply(ctx.divide(total, 3), h), decimal_pi())

def rice_average_ber_bpsk(*, average_ebno_db: object, rice_k: object) -> Decimal:
    """BER media de BPSK sobre canal Rice (K en lineal como dato, Eb/N0 media en dB).

    Representación de Craig con la MGF de Laplace de la SNR Rice:
    Pb = (1/π)·∫0^{π/2} M(1/sen²φ) dφ,
    M(u) = (1+K)/(1+K+u·γbar) · exp(−K·u·γbar/(1+K+u·γbar)).
    Integración de Simpson en Decimal (1440 subintervalos; en φ = 0 el integrando vale 0
    para γbar > 0). K = 0 recupera Rayleigh: ½(1−√(γbar/(1+γbar)))."""
    ebno_db = _dec(average_ebno_db, "Eb/N0 media")
    k_rice = _nonneg(rice_k, "factor K de Rice")
    ctx = make_context()
    return _rice_ber_craig(from_db10(ebno_db), k_rice, 1440, ctx)



def loo_average_ber_bpsk(*, average_ebno_db: object, direct_mean_power_db: object,
                         shadowing_std_db: object) -> Decimal:
    """BER media BPSK sobre canal de Loo (modelo declarado, sin caso oficial todavía).

    Componente directa con potencia lognormalmente sombreada y componente difusa Rayleigh
    de potencia media normalizada a 1: con v = ln(P_directa/P_difusa) ~ N(m, s²),
    m = direct_mean_power_db·ln(10)/10 y s = shadowing_std_db·ln(10)/10 (dB -> neperios de
    potencia). Condicionado a v, el canal es Rice con K = e^v y Eb/N0 media
    γbar·(e^v+1)/(E[e^v]+1), E[e^v] = exp(m+s²/2); Pb = E_v[Pb_Rice] por Simpson sobre
    [m−6s, m+6s] (interior Craig con 180 paneles). s = 0 se reduce a Rice con K = e^m."""
    ebno_db = _dec(average_ebno_db, "Eb/N0 media")
    mean_db = _dec(direct_mean_power_db, "media directa (dB)")
    std_db = _nonneg(shadowing_std_db, "desviación de shadowing (dB)")
    ctx = make_context()
    gbar = from_db10(ebno_db)
    conv = ctx.divide(ctx.ln(10), 10)
    m = ctx.multiply(mean_db, conv)
    s = ctx.multiply(std_db, conv)
    mean_direct = ctx.exp(ctx.add(m, ctx.divide(ctx.multiply(s, s), 2)))
    if s == 0:
        return _rice_ber_craig(gbar, ctx.exp(m), 1440, ctx)
    panels = 160
    lo = ctx.subtract(m, ctx.multiply(6, s))
    h = ctx.divide(ctx.multiply(12, s), panels)
    norm = ctx.multiply(s, ctx.sqrt(ctx.multiply(2, decimal_pi())))
    total = _D(0)
    for i in range(panels + 1):
        v = ctx.add(lo, ctx.multiply(h, i))
        z = ctx.divide(ctx.subtract(v, m), s)
        pdf = ctx.divide(ctx.exp(ctx.minus(ctx.divide(ctx.multiply(z, z), 2))), norm)
        if pdf == 0:
            continue
        k_rice = ctx.exp(v)
        g_cond = ctx.multiply(gbar, ctx.divide(ctx.add(k_rice, 1), ctx.add(mean_direct, 1)))
        ber = _rice_ber_craig(g_cond, k_rice, 180, ctx)
        w = 1 if i in (0, panels) else (4 if i % 2 else 2)
        total = ctx.add(total, ctx.multiply(w, ctx.multiply(pdf, ber)))
    return ctx.multiply(ctx.divide(total, 3), h)


def solar_flux_density_w_m2_hz(*, brightness_temperature_k: object, frequency_ghz: object) -> Decimal:
    """Densidad de flujo espectral del Sol como disco uniforme Rayleigh-Jeans:
    S = (2k·Tb/λ²)·Ω_sol, Ω_sol = π(R_sol/AU)² con R_sol nominal IAU 6.957E8 m y UA exacta.
    Tb es dato del enunciado (p. ej. orden 1E4 K a 10 GHz en la Rec. UIT-R P.372, sin
    eyecciones ni ciclo solar): modelo declarado, no efeméride ni flujo medido."""
    tb = _pos(brightness_temperature_k, "temperatura de brillo")
    f = _pos(frequency_ghz, "frecuencia")
    ctx = make_context()
    lam = wavelength_m(ctx.multiply(f, _GHZ))
    omega = ctx.multiply(decimal_pi(), ctx.power(ctx.divide(_D("6.957E8"), _D("149597870700")), 2))
    return ctx.multiply(ctx.divide(ctx.multiply(ctx.multiply(2, boltzmann_k()), tb),
                                   ctx.multiply(lam, lam)), omega)


def coherent_combining_ber_argument_multiplier(*, n_channels: object) -> Decimal:
    """Multiplicador del argumento de la Q en BER BPSK al sumar coherentemente n canales
    AWGN idénticos e independientes: la señal suma ×n en amplitud y la potencia de ruido ×n,
    luego Eb/N0 efectiva ×n y el argumento ×√n (p. ej. n = 2 -> √2)."""
    if isinstance(n_channels, bool) or not isinstance(n_channels, int) or n_channels < 1:
        raise _fail(ControlStatus.INVALID, "n canales: entero ≥ 1")
    return make_context().sqrt(n_channels)


def repetition_code_ber(*, crossover_probability: object, repetitions: object) -> Decimal:
    """BER con código de repetición (n impar) y decodificación por mayoría sobre un canal
    binario simétrico de probabilidad de cruce p: Pb = Σ_{k>n/2} C(n,k)·p^k·(1−p)^(n−k)."""
    p = _dec(crossover_probability, "probabilidad de cruce")
    if not (0 <= p <= 1):
        raise _fail(ControlStatus.INVALID, "probabilidad de cruce fuera de [0, 1]")
    if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 1 or repetitions % 2 == 0:
        raise _fail(ControlStatus.INVALID, "repeticiones: entero impar ≥ 1")
    ctx = make_context()
    q = ctx.subtract(1, p)
    total = _D(0)
    def _pow_int(base, exp: int) -> Decimal:
        return _D(1) if exp == 0 else ctx.power(base, exp)

    for k in range(repetitions // 2 + 1, repetitions + 1):
        term = ctx.multiply(Decimal(_binomial(repetitions, k)),
                            ctx.multiply(_pow_int(p, k), _pow_int(q, repetitions - k)))
        total = ctx.add(total, term)
    return total

# --- No linealidad, sincronización y adquisición (semana 7) ----------------------------------

def intermodulation_products_mhz(*, f1_mhz: object, f2_mhz: object, max_order: int) -> tuple:
    """Productos de intermodulación de dos tonos m·f1 + n·f2 de orden impar |m| + |n| ≤ max_order
    que caen en la banda de los tonos (|m| − |n| = ±1, es decir, 2f1−f2, 3f1−2f2…). Devuelve los
    valores ordenados, sin los propios tonos. max_order impar, 3 ≤ max_order ≤ 15."""
    f1 = _pos(f1_mhz, "f1")
    f2 = _pos(f2_mhz, "f2")
    if isinstance(max_order, bool) or not isinstance(max_order, int) or max_order % 2 == 0 or not (3 <= max_order <= 15):
        raise _fail(ControlStatus.INVALID, "orden máximo: entero impar entre 3 y 15")
    if f1 == f2:
        raise _fail(ControlStatus.INVALID, "los dos tonos deben ser distintos")
    ctx = make_context()
    out = set()
    for k in range(1, (max_order - 1) // 2 + 1):   # orden 2k + 1
        out.add(ctx.subtract(ctx.multiply(k + 1, f1), ctx.multiply(k, f2)))
        out.add(ctx.subtract(ctx.multiply(k + 1, f2), ctx.multiply(k, f1)))
    return tuple(sorted(v for v in out if v > 0))


@dataclass(frozen=True)
class CascadeIntercept:
    input_coherent_dbm: Decimal
    input_noncoherent_dbm: Decimal
    output_coherent_dbm: Decimal
    output_noncoherent_dbm: Decimal


def cascade_third_order_intercept(*, first_gain_db: object, first_oip3_dbm: object, second_gain_db: object,
                                  second_iip3_dbm: object) -> CascadeIntercept:
    """IP3 de dos etapas. Coherente (suma de tensiones): 1/IIP3 = 1/IIP3₁ + G₁/IIP3₂.
    No coherente (fase aleatoria, suma de potencias): 1/IIP3² = 1/IIP3₁² + (G₁/IIP3₂)².
    IIP3₁ = OIP3₁ − G₁; salida = entrada + G₁ + G₂ (G₂ < 0 para una pérdida de conversión)."""
    g1 = _dec(first_gain_db, "G1")
    o1 = _dec(first_oip3_dbm, "OIP3_1")
    g2 = _dec(second_gain_db, "G2")
    i2 = _dec(second_iip3_dbm, "IIP3_2")
    ctx = make_context()
    a = ctx.divide(1, from_db10(ctx.subtract(o1, g1)))
    b = ctx.divide(from_db10(g1), from_db10(i2))
    coh = ctx.minus(to_db10(ctx.add(a, b)))
    nco = ctx.minus(to_db10(ctx.sqrt(ctx.add(ctx.multiply(a, a), ctx.multiply(b, b)))))
    gt = ctx.add(g1, g2)
    return CascadeIntercept(coh, nco, ctx.add(coh, gt), ctx.add(nco, gt))


def tdma_burst_transmit_offset_ms(*, assigned_offset_ms: object, frame_ms: object, one_hop_delay_ms: object) -> Decimal:
    """Sincronización de ráfaga TDMA en bucle abierto: la estación transmite
    (t_asignado − 2·τ_salto) mod T_trama después de recibir la ráfaga de referencia, para que su
    ráfaga llegue al satélite en t_asignado. Supuesto: el «retardo de un salto» τ es el de
    estación→satélite, y la referencia recibida llega con τ de retraso que la propia ráfaga
    añade otra vez: corrección total 2τ."""
    t = _nonneg(assigned_offset_ms, "t asignado")
    tf = _pos(frame_ms, "T trama")
    d = _nonneg(one_hop_delay_ms, "retardo de un salto")
    if t >= tf:
        raise _fail(ControlStatus.INVALID, "el instante asignado debe estar dentro de la trama")
    ctx = make_context()
    r = ctx.remainder(ctx.subtract(t, ctx.multiply(2, d)), tf)
    return ctx.add(r, tf) if r < 0 else r


def doppler_search_bandwidth_hz(*, frequency_ghz: object, velocity_uncertainty_m_s: object,
                                tx_drift_per_day: object, rx_drift_per_day: object, days: object) -> Decimal:
    """Ancho de búsqueda en frecuencia tras un silencio: 2·(f·Δv/c + f·(d_tx + d_rx)·días), con
    Δv la incertidumbre de velocidad radial y d las derivas fraccionales de reloj (Hz/Hz/día)
    acumuladas linealmente. La velocidad nominal no entra (su Doppler se precompensa)."""
    f = _pos(frequency_ghz, "f")
    dv = _nonneg(velocity_uncertainty_m_s, "Δv")
    dt = _nonneg(tx_drift_per_day, "deriva Tx")
    dr = _nonneg(rx_drift_per_day, "deriva Rx")
    n = _nonneg(days, "días")
    ctx = make_context()
    fhz = ctx.multiply(f, _GHZ)
    dop = ctx.divide(ctx.multiply(fhz, dv), speed_of_light())
    clk = ctx.multiply(fhz, ctx.multiply(ctx.add(dt, dr), n))
    return ctx.multiply(2, ctx.add(dop, clk))


@dataclass(frozen=True)
class SpuriousFreeBackoff:
    output_noise_dbm: Decimal
    sfdr_db: Decimal
    max_output_dbm: Decimal
    backoff_db: Decimal


def spurious_free_output_backoff_db(*, noise_figure_db: object, p1db_output_dbm: object, oip3_dbm: object,
                                    gain_db: object, antenna_temperature_k: object, bandwidth_mhz: object,
                                    snr_db: object = 0, reference_temperature_k: object = 290) -> SpuriousFreeBackoff:
    """Back-off de salida mínimo para operación libre de espurios:
    N_out = k(Ta + T0(F − 1))·B·G, SFDR = ⅔(OIP3 − N_out) − SNR, P_max = N_out + SFDR,
    back-off = P1dB − P_max (dB; potencias referidas a la salida, en dBm)."""
    nf = _nonneg(noise_figure_db, "NF")
    p1 = _dec(p1db_output_dbm, "P1dB")
    o3 = _dec(oip3_dbm, "OIP3")
    g = _dec(gain_db, "G")
    ta = _nonneg(antenna_temperature_k, "Ta")
    b = _pos(bandwidth_mhz, "B")
    snr = _dec(snr_db, "SNR")
    t0 = _pos(reference_temperature_k, "T0")
    ctx = make_context()
    te = ctx.multiply(t0, ctx.subtract(from_db10(nf), 1))
    n_w = ctx.multiply(noise_psd_w_hz(ctx.add(ta, te)), ctx.multiply(b, _MHZ))
    n_out = ctx.add(ctx.add(to_db10(n_w), 30), g)
    if o3 <= n_out:
        raise _fail(ControlStatus.INCONSISTENT, "OIP3 por debajo del ruido de salida")
    sfdr = ctx.subtract(ctx.divide(ctx.multiply(2, ctx.subtract(o3, n_out)), 3), snr)
    pmax = ctx.add(n_out, sfdr)
    return SpuriousFreeBackoff(n_out, sfdr, pmax, ctx.subtract(p1, pmax))


# --- Capa superior sobre satélite: TCP y reloj GNSS (semana 8) -------------------------------
# Convención de unidades: 1 KB = 1000 bytes (la que reproduce los enunciados; con 1024 cambia
# el número de rondas en los umbrales).

def _rounds_to_double(start: Decimal, target: Decimal) -> int:
    n = 0
    w = start
    while w < target:
        w = w * 2
        n += 1
        if n > 200:
            raise _fail(ControlStatus.MAX_ITERATIONS, "demasiadas rondas de arranque lento")
    return n


def tcp_slow_start_rtts(*, ssthresh_kb: object, segment_kb: object, initial_segments: int = 1) -> int:
    """Rondas (RTT) de arranque lento hasta que cwnd = ``initial_segments``·2ⁿ segmentos alcanza
    ssthresh/segmento, sin pérdidas: n = ⌈log2(ssthresh/(segmento·cwnd0))⌉."""
    ss = _pos(ssthresh_kb, "ssthresh")
    seg = _pos(segment_kb, "segmento")
    if isinstance(initial_segments, bool) or not isinstance(initial_segments, int) or initial_segments < 1:
        raise _fail(ControlStatus.INVALID, "ventana inicial: entero ≥ 1 segmentos")
    return _rounds_to_double(_D(initial_segments), make_context().divide(ss, seg))


def tcp_slow_start_duration_s(*, ssthresh_kb: object, segment_kb: object, rtt_s: object) -> Decimal:
    """Duración del arranque lento sin pérdidas = rondas · RTT (cwnd inicial de 1 segmento)."""
    rtt = _pos(rtt_s, "RTT")
    return make_context().multiply(tcp_slow_start_rtts(ssthresh_kb=ssthresh_kb, segment_kb=segment_kb), rtt)


def tcp_time_to_throughput_after_timeout_s(*, cwnd_at_timeout_kb: object, target_throughput_kb_s: object,
                                           rtt_s: object, segment_kb: object) -> Decimal:
    """Tras un RTO (Reno/Tahoe): ssthresh = cwnd/2, cwnd = 1 segmento; arranque lento hasta
    ssthresh y luego evitación de congestión (+1 segmento por RTT) hasta la ventana
    W = caudal·RTT. Tiempo = (rondas de arranque + rondas lineales)·RTT."""
    cw = _pos(cwnd_at_timeout_kb, "cwnd")
    thr = _pos(target_throughput_kb_s, "caudal objetivo")
    rtt = _pos(rtt_s, "RTT")
    seg = _pos(segment_kb, "segmento")
    ctx = make_context()
    ss_seg = ctx.divide(ctx.divide(cw, 2), seg)
    w_seg = ctx.divide(ctx.multiply(thr, rtt), seg)
    if w_seg <= ss_seg:
        return ctx.multiply(_rounds_to_double(_D(1), w_seg), rtt)
    n1 = _rounds_to_double(_D(1), ss_seg)
    n2 = int(ctx.subtract(w_seg, ss_seg).to_integral_value(rounding="ROUND_CEILING"))
    return ctx.multiply(n1 + n2, rtt)


def tcp_window_limited_throughput_bps(*, window_kb: object, one_hop_delay_ms: object) -> Decimal:
    """Caudal máximo limitado por ventana: W/RTT con RTT = 2·retardo de un salto (sin tiempo de
    transmisión ni procesado); W en KB de 1000 bytes."""
    w = _pos(window_kb, "ventana")
    d = _pos(one_hop_delay_ms, "retardo")
    ctx = make_context()
    return ctx.divide(ctx.multiply(ctx.multiply(w, 1000), 8), ctx.divide(ctx.multiply(2, d), 1000))


def gnss_receiver_clock_offset_s(*, receiver_km: tuple, satellites_km: tuple, measured_delays_s: tuple,
                                 speed_of_light_km_s: object = None) -> Decimal:
    """Sesgo de reloj del receptor con posición conocida: media por mínimos cuadrados de
    τ_medido − |r_sat − r_rx|/c (una incógnita). c por defecto = 299 792,458 km/s."""
    if not satellites_km or len(satellites_km) != len(measured_delays_s):
        raise _fail(ControlStatus.INVALID, "un retardo por satélite y al menos un satélite")
    c = _D("299792.458") if speed_of_light_km_s is None else _pos(speed_of_light_km_s, "c")
    rx = tuple(_dec(v, "receptor") for v in receiver_km)
    if len(rx) != 3:
        raise _fail(ControlStatus.INVALID, "posición del receptor: 3 coordenadas")
    ctx = make_context()
    acc = _D(0)
    for sat, tau in zip(satellites_km, measured_delays_s):
        s = tuple(_dec(v, "satélite") for v in sat)
        if len(s) != 3:
            raise _fail(ControlStatus.INVALID, "posición de satélite: 3 coordenadas")
        rng = ctx.sqrt(sum((ctx.multiply(ctx.subtract(a, b), ctx.subtract(a, b)) for a, b in zip(s, rx)), _D(0)))
        acc = ctx.add(acc, ctx.subtract(_dec(tau, "retardo"), ctx.divide(rng, c)))
    return ctx.divide(acc, len(satellites_km))


@dataclass(frozen=True)
class GnssFix:
    position_km: tuple
    clock_bias_s: Decimal
    iterations: int
    max_abs_residual_km: Decimal


def _solve_linear_decimal(matrix: list, rhs: list, ctx) -> list:
    """Eliminación gaussiana con pivoteo parcial en Decimal; singular -> UNSUPPORTED."""
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "sistema singular: geometría degenerada (satélites coplanarios)")
        aug[col], aug[piv] = aug[piv], aug[col]
        for r in range(col + 1, n):
            factor = ctx.divide(aug[r][col], aug[col][col])
            for cc in range(col, n + 1):
                aug[r][cc] = ctx.subtract(aug[r][cc], ctx.multiply(factor, aug[col][cc]))
    out = [_D(0)] * n
    for i in range(n - 1, -1, -1):
        acc = aug[i][n]
        for j in range(i + 1, n):
            acc = ctx.subtract(acc, ctx.multiply(aug[i][j], out[j]))
        out[i] = ctx.divide(acc, aug[i][i])
    return out


def gnss_receiver_position(*, satellites_km: tuple, measured_delays_s: tuple,
                           initial_receiver_km: tuple, speed_of_light_km_s: object = None,
                           max_iterations: int = 50) -> GnssFix:
    """Posición del receptor y sesgo de reloj desde seudorrangos (Gauss-Newton en Decimal
    sobre [x, y, z, c·sesgo]): hacen falta ≥ 4 satélites y una posición inicial aproximada
    (la aporta el enunciado: el problema es local, con ambigüedad especular si los satélites
    son coplanarios). Sin convergencia en ``max_iterations`` o con sistema singular ->
    UNSUPPORTED, nunca un número recortado. c por defecto = 299 792,458 km/s."""
    if not satellites_km or len(satellites_km) != len(measured_delays_s):
        raise _fail(ControlStatus.INVALID, "un retardo por satélite")
    if len(satellites_km) < 4:
        raise _fail(ControlStatus.INVALID, "resolver posición y sesgo exige ≥ 4 satélites")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    c = _D("299792.458") if speed_of_light_km_s is None else _pos(speed_of_light_km_s, "c")
    sats = []
    for sat in satellites_km:
        s = tuple(_dec(v, "satélite") for v in sat)
        if len(s) != 3:
            raise _fail(ControlStatus.INVALID, "posición de satélite: 3 coordenadas")
        sats.append(s)
    taus = [_nonneg(t, "retardo") for t in measured_delays_s]
    state = [_dec(v, "receptor inicial") for v in initial_receiver_km]
    if len(state) != 3:
        raise _fail(ControlStatus.INVALID, "posición inicial del receptor: 3 coordenadas")
    state.append(_D(0))  # c·sesgo en km
    ctx = make_context()
    tol = _D("1E-10")  # km: paso de Gauss-Newton despreciable

    def residuals(st):
        rows = []
        for s, tau in zip(sats, taus):
            d = [ctx.subtract(s[i], st[i]) for i in range(3)]
            rng = ctx.sqrt(sum((ctx.multiply(v, v) for v in d), _D(0)))
            if rng == 0:
                raise _fail(ControlStatus.INCONSISTENT, "receptor sobre un satélite: rango nulo")
            res = ctx.subtract(ctx.add(rng, st[3]), ctx.multiply(c, tau))
            rows.append((d, rng, res))
        return rows

    iterations = 0
    for it in range(1, max_iterations + 1):
        iterations = it
        ata = [[_D(0)] * 4 for _ in range(4)]
        atg = [_D(0)] * 4
        for d, rng, res in residuals(state):
            jac = [ctx.minus(ctx.divide(d[0], rng)), ctx.minus(ctx.divide(d[1], rng)),
                   ctx.minus(ctx.divide(d[2], rng)), _D(1)]
            for i in range(4):
                atg[i] = ctx.add(atg[i], ctx.multiply(jac[i], res))
                for j in range(4):
                    ata[i][j] = ctx.add(ata[i][j], ctx.multiply(jac[i], jac[j]))
        step = _solve_linear_decimal(ata, [ctx.minus(v) for v in atg], ctx)
        state = [ctx.add(state[i], step[i]) for i in range(4)]
        if all(ctx.abs(v) < tol for v in step):
            break
    else:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "Gauss-Newton sin convergencia en el número de iteraciones dado")
    max_res = max(ctx.abs(res) for _, _, res in residuals(state))
    return GnssFix((state[0], state[1], state[2]), ctx.divide(state[3], c), iterations, max_res)

# --- Efeméride solar desde datos medidos (NOAA SWPC DSD diario) --------------------------------
# Fuente primaria: producto "Daily Solar Data" (DSD.txt) del Space Weather
# Prediction Center de NOAA (https://services.swpc.noaa.gov/text/daily-solar-indices.txt),
# cuyas cabeceras documentan las columnas. El motor parsea el formato y convierte el
# flujo F10.7 medido (sfu, a 2800 MHz); no embebe ninguna serie temporal.

@dataclass(frozen=True)
class SwpcDailyRecord:
    """Un día del DSD de NOAA SWPC: fecha, flujo F10.7 (sfu), número de manchas (SESC),
    área (10⁻⁶ hemisferios) y regiones nuevas. None = ausente en el fichero (-999/*)."""
    year: int
    month: int
    day: int
    f107_sfu: Decimal | None
    sunspot_number: Decimal | None
    sunspot_area_1e_minus6: Decimal | None
    new_regions: Decimal | None


def _swpc_field(token: str) -> Decimal | None:
    if token in ("-999", "*", "-9999"):
        return None
    try:
        return _D(token)
    except Exception:
        return None


def parse_swpc_daily_indices(text: str) -> tuple:
    """Parsea el producto DSD diario de NOAA SWPC (cabeceras ':'/'#' se saltan).

    Columnas (según la cabecera del propio fichero): Date (año mes día), Radio Flux
    10.7cm, SESC Sunspot Number, Sunspot Area, New Regions, ... -999 y '*' = ausente."""
    records = []
    for line in str(text).splitlines():
        stripped = line.strip()
        if not stripped or stripped[0] in (":", "#"):
            continue
        parts = stripped.split()
        if len(parts) < 7:
            continue
        try:
            year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        except ValueError:
            continue
        records.append(SwpcDailyRecord(
            year=year, month=month, day=day,
            f107_sfu=_swpc_field(parts[3]),
            sunspot_number=_swpc_field(parts[4]),
            sunspot_area_1e_minus6=_swpc_field(parts[5]),
            new_regions=_swpc_field(parts[6]),
        ))
    if not records:
        raise _fail(ControlStatus.INVALID, "sin registros en el texto DSD de NOAA SWPC")
    return tuple(records)


def f107_flux_density_w_m2_hz(*, f107_sfu: object) -> Decimal:
    """Densidad de flujo del índice F10.7: S = F10.7 × 10⁻²² W·m⁻²·Hz⁻¹ (1 sfu = 10⁻²²)."""
    f107 = _nonneg(f107_sfu, "F10.7 (sfu)")
    ctx = make_context()
    return ctx.multiply(f107, _D("1E-22"))


def solar_brightness_temperature_from_flux(*, flux_density_w_m2_hz: object,
                                           frequency_ghz: object) -> Decimal:
    """Tb del disco solar desde S (RJ, disco uniforme): Tb = S·λ²/(2k·Ω_sol),
    Ω_sol = π(R_sol/UA)² — inversa exacta de ``solar_flux_density_w_m2_hz``."""
    s_flux = _nonneg(flux_density_w_m2_hz, "densidad de flujo")
    f = _pos(frequency_ghz, "frecuencia")
    ctx = make_context()
    lam = wavelength_m(ctx.multiply(f, _GHZ))
    omega = ctx.multiply(decimal_pi(), ctx.power(ctx.divide(_D("6.957E8"), _D("149597870700")), 2))
    denom = ctx.multiply(ctx.multiply(2, boltzmann_k()), omega)
    return ctx.divide(ctx.multiply(s_flux, ctx.multiply(lam, lam)), denom)


def sun_noise_temperature_from_f107(*, f107_sfu: object, frequency_ghz: object,
                                    effective_area_m2: object) -> Decimal:
    """Temperatura de antena por el Sol desde el F10.7 medido: S(F10.7) → ΔT = S·Ae/(2k).
    Ojo: el F10.7 clásico es a 2800 MHz; usarlo a otra frecuencia es el modelo
    declarado de espectro plano del producto (el usuario decide la frecuencia)."""
    s_flux = f107_flux_density_w_m2_hz(f107_sfu=f107_sfu)
    _pos(frequency_ghz, "frecuencia")
    return sun_noise_temperature_k(solar_flux_density_w_m2_hz=s_flux,
                                   effective_area_m2=effective_area_m2)

# --- Ampliación avanzada de enlace (motor nuevo, sin caso oficial todavía) ------------------
# Marcum-Q / outage Rice, DOP GNSS, ACM DVB-S2X (tabla ETSI), TWTA con memoria, FSOC y
# canal selectivo/OFDM. Todo ello es motor nuevo: se valida con oráculos numéricos
# independientes, pero ningún ítem pasa a OFICIAL sin un caso con solución impresa.

def marcum_q1(*, first_argument: object, second_argument: object) -> Decimal:
    """Q1(a, b) de Marcum (a, b ≥ 0): cola de la chi-cuadrado no central de 2 g.d.l.

    Serie de mezcla de Poisson (términos positivos, estable en Decimal):
    Q1(a,b) = Σ_j e^{-λ}λ^j/j! · e^{-μ}Σ_{k≤j} μ^k/k!, con λ = a²/2, μ = b²/2
    (supervivencia chi-cuadrado central de 2+2j g.d.l.). Se suma hasta que el término
    de Poisson es < 1E-47 y j > λ; si no converge en 200 000 términos -> UNSUPPORTED."""
    a = _nonneg(first_argument, "argumento a de Marcum")
    b = _nonneg(second_argument, "argumento b de Marcum")
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(a, a), 2)
    mu = ctx.divide(ctx.multiply(b, b), 2)
    pmf = _D(1) if lam == 0 else ctx.exp(ctx.minus(lam))
    term_k = ctx.exp(ctx.minus(mu))  # e^{-μ}·μ^0/0!
    surv = term_k
    total = _D(0)
    j = 0
    while True:
        total = ctx.add(total, ctx.multiply(pmf, surv))
        if j > lam and pmf < _D("1E-47"):
            break
        j += 1
        if j > 200000:
            raise _fail(ControlStatus.UNSUPPORTED, "serie de Marcum-Q sin converger")
        if lam == 0:
            pmf = _D(0)
        else:
            pmf = ctx.multiply(pmf, ctx.divide(lam, j))
        term_k = ctx.multiply(term_k, ctx.divide(mu, j)) if mu != 0 else _D(0)
        surv = ctx.add(surv, term_k)
    return total


def rice_outage_probability(*, fade_margin_db: object, rice_k: object) -> Decimal:
    """P(outage) Rice para un margen de desvanecimiento dado: 1 − Q1(√(2K), √(2(1+K)·x)),
    x = 10^{−M/10}. K = 0 recupera Rayleigh: 1 − e^{−x} (``rayleigh_outage_probability``)."""
    margin = _dec(fade_margin_db, "margen de desvanecimiento")
    k_rice = _nonneg(rice_k, "factor K de Rice")
    ctx = make_context()
    x = from_db10(ctx.minus(margin))
    a = decimal_sqrt(ctx.multiply(2, k_rice))
    b = decimal_sqrt(ctx.multiply(ctx.multiply(2, ctx.add(1, k_rice)), x))
    return ctx.subtract(1, marcum_q1(first_argument=a, second_argument=b))


def _invert_matrix_decimal(matrix: list, ctx) -> list:
    """Inversa Gauss-Jordan con pivoteo parcial en Decimal; singular -> UNSUPPORTED."""
    n = len(matrix)
    aug = [list(matrix[i]) + [_D(1) if i == j else _D(0) for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "matriz singular (geometría degenerada)")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [ctx.divide(v, pv) for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [ctx.subtract(v, ctx.multiply(factor, u)) for v, u in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


@dataclass(frozen=True)
class GnssDop:
    """Diluciones (σ=1) y covarianzas de la solución [x,y,z,c·δt] (km², s² según bloque).

    covariance: (HᵀH)⁻¹ 4×4 con H de seudorango; position_covariance_enu_km2: rotada a
    Este/Norte/Arriba con la vertical esférica del receptor (lat/lon esféricos de su ECEF)."""
    gdop: Decimal
    pdop: Decimal
    hdop: Decimal
    vdop: Decimal
    tdop: Decimal
    covariance: tuple
    position_covariance_enu_km2: tuple


def gnss_dop(*, receiver_km: tuple, satellites_km: tuple) -> GnssDop:
    """DOPs y covarianza GNSS en la geometría dada (H = [−û_i, 1] por satélite, û_i unitario
    receptor→satélite). Hacen falta ≥ 4 satélites y geometría no degenerada; si no, error."""
    if not satellites_km or len(satellites_km) < 4:
        raise _fail(ControlStatus.INVALID, "DOP exige ≥ 4 satélites")
    rec = tuple(_dec(v, "receptor") for v in receiver_km)
    if len(rec) != 3:
        raise _fail(ControlStatus.INVALID, "receptor: 3 coordenadas")
    ctx = make_context()
    hth = [[_D(0)] * 4 for _ in range(4)]
    for sat in satellites_km:
        s = tuple(_dec(v, "satélite") for v in sat)
        if len(s) != 3:
            raise _fail(ControlStatus.INVALID, "satélite: 3 coordenadas")
        d = [ctx.subtract(s[i], rec[i]) for i in range(3)]
        rng = decimal_sqrt(sum((ctx.multiply(v, v) for v in d), _D(0)))
        if rng == 0:
            raise _fail(ControlStatus.INCONSISTENT, "receptor sobre un satélite: rango nulo")
        row = [ctx.minus(ctx.divide(d[0], rng)), ctx.minus(ctx.divide(d[1], rng)),
               ctx.minus(ctx.divide(d[2], rng)), _D(1)]
        for i in range(4):
            for j in range(4):
                hth[i][j] = ctx.add(hth[i][j], ctx.multiply(row[i], row[j]))
    cov = _invert_matrix_decimal(hth, ctx)
    trace4 = sum((cov[i][i] for i in range(4)), _D(0))
    # Marco ENU esférico: lon = atan2(y, x), lat = asin(z/r) del receptor ECEF.
    r_norm = decimal_sqrt(sum((ctx.multiply(v, v) for v in rec), _D(0)))
    if r_norm == 0:
        raise _fail(ControlStatus.INCONSISTENT, "receptor en el origen: vertical indefinida")
    lon = decimal_atan2(rec[1], rec[0])
    lat = decimal_asin(ctx.divide(rec[2], r_norm))
    slon, clon, slat, clat = decimal_sin(lon), decimal_cos(lon), decimal_sin(lat), decimal_cos(lat)
    east = (ctx.minus(slon), clon, _D(0))
    north = (ctx.multiply(ctx.minus(slat), clon), ctx.multiply(ctx.minus(slat), slon), clat)
    up = (ctx.multiply(clat, clon), ctx.multiply(clat, slon), slat)
    enu_rows = (east, north, up)
    cov_xyz = [row[:3] for row in cov[:3]]
    cov_enu = [[_D(0)] * 3 for _ in range(3)]
    for a in range(3):
        for b in range(3):
            acc = _D(0)
            for i in range(3):
                for j in range(3):
                    acc = ctx.add(acc, ctx.multiply(ctx.multiply(enu_rows[a][i], enu_rows[b][j]),
                                                    cov_xyz[i][j]))
            cov_enu[a][b] = acc
    return GnssDop(
        gdop=decimal_sqrt(trace4),
        pdop=decimal_sqrt(ctx.add(ctx.add(cov[0][0], cov[1][1]), cov[2][2])),
        hdop=decimal_sqrt(ctx.add(cov_enu[0][0], cov_enu[1][1])),
        vdop=decimal_sqrt(cov_enu[2][2]),
        tdop=decimal_sqrt(cov[3][3]),
        covariance=tuple(tuple(row) for row in cov),
        position_covariance_enu_km2=tuple(tuple(row) for row in cov_enu),
    )


@dataclass(frozen=True)
class Modcod:
    """MODCOD (DVB-S2X o DVB-S2 según tabla): nombre canónico, eficiencia espectral (bit/símbolo) y
    Es/N0 ideal requerido (dB, AWGN lineal, FER=10^-5)."""
    name: str
    spectral_efficiency_bps_per_symbol: Decimal
    required_esno_db: Decimal


DVBS2X_MODCOD_PROVENANCE = (
    "ETSI TR 102 376-2 V1.2.1 (2021-01), Table 1: normal FECFRAMEs, 50 iterations, "
    "quasi-error-free FER=10^-5, AWGN linear channel (normative Es/N0) and spectral "
    "efficiency without pilots. Transcription from the ETSI PDF."
)

DVBS2X_MODCODS: tuple = tuple(Modcod(name, Decimal(eff), Decimal(esno)) for name, eff, esno in (
    ("QPSK 2/9", "0.434841", "-2.85"),
    ("QPSK 13/45", "0.567805", "-2.03"),
    ("QPSK 9/20", "0.889135", "0.22"),
    ("QPSK 11/20", "1.088581", "1.45"),
    ("8APSK 5/9-L", "1.647211", "4.73"),
    ("8APSK 26/45-L", "1.713601", "5.13"),
    ("8PSK 23/36", "1.896173", "6.12"),
    ("8PSK 25/36", "2.062148", "7.02"),
    ("8PSK 13/18", "2.145136", "7.49"),
    ("16APSK 1/2-L", "1.972253", "5.97"),
    ("16APSK 8/15-L", "2.104850", "6.55"),
    ("16APSK 5/9-L", "2.193247", "6.84"),
    ("16APSK 26/45", "2.281645", "7.51"),
    ("16APSK 3/5", "2.370043", "7.80"),
    ("16APSK 3/5-L", "2.370043", "7.41"),
    ("16APSK 28/45", "2.458441", "8.10"),
    ("16APSK 23/36", "2.524739", "8.38"),
    ("16APSK 2/3-L", "2.635236", "8.43"),
    ("16APSK 25/36", "2.745734", "9.27"),
    ("16APSK 13/18", "2.856231", "9.71"),
    ("16APSK 7/9", "3.077225", "10.65"),
    ("16APSK 77/90", "3.386618", "11.99"),
    ("32APSK 2/3-L", "3.291954", "11.10"),
    ("32APSK 32/45", "3.510192", "11.75"),
    ("32APSK 11/15", "3.620536", "12.17"),
    ("32APSK 7/9", "3.841226", "13.05"),
    ("64APSK 32/45-L", "4.206428", "13.98"),
    ("64APSK 11/15", "4.338659", "14.81"),
    ("64APSK 7/9", "4.603122", "15.47"),
    ("64APSK 4/5", "4.735354", "15.87"),
    ("64APSK 5/6", "4.936639", "16.55"),
    ("128APSK 3/4", "5.163248", "17.73"),
    ("128APSK 7/9", "5.355556", "18.53"),
    ("256APSK 29/45-L", "5.065690", "16.98"),
    ("256APSK 2/3-L", "5.241514", "17.24"),
    ("256APSK 31/45-L", "5.417338", "18.10"),
    ("256APSK 32/45", "5.593162", "18.59"),
    ("256APSK 11/15-L", "5.768987", "18.84"),
    ("256APSK 3/4", "5.900855", "19.57"),
))

DVBS2_MODCOD_PROVENANCE = (
    "ETSI TR 102 376-1 V1.2.1 (2015-11), Table D.2: short FECFRAME, dynamic "
    "pre-distortion, implementation margin and channel degradations from [i.11]; "
    "spectral efficiency including all overhead (pilots included). Transcription "
    "from the ETSI PDF (URL and sha256 in docs/labs/AEROSPACE_VALIDACION_OFICIAL.md)."
)

DVBS2_MODCODS: tuple = tuple(Modcod(name, Decimal(eff), Decimal(esno)) for name, eff, esno in (
    ("QPSK 1/4", "0.357", "-1.5"),
    ("QPSK 1/3", "0.616", "-0.3"),
    ("QPSK 2/5", "0.745", "0.6"),
    ("QPSK 1/2", "0.831", "1.9"),
    ("QPSK 3/5", "1.132", "3.1"),
    ("QPSK 2/3", "1.261", "4.0"),
    ("QPSK 3/4", "1.390", "4.9"),
    ("QPSK 4/5", "1.476", "5.6"),
    ("QPSK 5/6", "1.562", "6.1"),
    ("QPSK 8/9", "1.691", "7.1"),
    ("8PSK 2/3", "1.885", "7.8"),
    ("8PSK 3/4", "2.078", "9.1"),
    ("8PSK 5/6", "2.335", "10.5"),
    ("16APSK 3/4", "2.762", "11.5"),
    ("16APSK 4/5", "2.933", "12.3"),
    ("16APSK 5/6", "3.104", "12.9"),
))



@dataclass(frozen=True)
class AcmSelection:
    """Resultado ACM: MODCOD elegido (None si ninguno es viable), su eficiencia y el margen
    efectivo restante (disponible − requerido − margen de enlace aplicado)."""
    modcod: Modcod | None
    available_esno_db: Decimal
    link_margin_db: Decimal
    effective_margin_db: Decimal | None


def _best_modcod(threshold_db: Decimal, modcods: tuple = DVBS2X_MODCODS) -> Modcod | None:
    best = None
    for m in modcods:
        if m.required_esno_db <= threshold_db and (
                best is None or m.spectral_efficiency_bps_per_symbol
                > best.spectral_efficiency_bps_per_symbol):
            best = m
    return best


def acm_select_modcod(*, available_esno_db: object,
                      link_margin_db: object = 0,
                      modcods: tuple = DVBS2X_MODCODS) -> AcmSelection:
    """ACM sin memoria: MODCOD DVB-S2X de máxima eficiencia con Es/N0_req ≤ disponible −
    margen. Si ninguno llega, ``modcod`` es None (enlace no viable, nunca recortado)."""
    avail = _dec(available_esno_db, "Es/N0 disponible")
    margin = _nonneg(link_margin_db, "margen de enlace")
    ctx = make_context()
    best = _best_modcod(ctx.subtract(avail, margin), modcods)
    eff = None if best is None else ctx.subtract(ctx.subtract(avail, margin),
                                                  best.required_esno_db)
    return AcmSelection(best, avail, margin, eff)


def acm_select_with_hysteresis(*, available_esno_db: object, previous_modcod_name: str,
                               link_margin_db: object = 0,
                               hysteresis_db: object = 0,
                               modcods: tuple = DVBS2X_MODCODS) -> AcmSelection:
    """ACM con histéresis: se baja de inmediato si el MODCOD previo deja de ser viable; para
    subir se exige además la histéresis (el candidato debe caber con ``hysteresis_db`` extra
    de guarda). Sin nombre previo conocido -> selección directa."""
    avail = _dec(available_esno_db, "Es/N0 disponible")
    margin = _nonneg(link_margin_db, "margen de enlace")
    hyst = _nonneg(hysteresis_db, "histéresis")
    ctx = make_context()
    threshold = ctx.subtract(avail, margin)
    best = _best_modcod(threshold, modcods)
    prev = next((m for m in modcods if m.name == previous_modcod_name), None)
    chosen = best
    if prev is not None and best is not None and prev.required_esno_db <= threshold:
        if best.spectral_efficiency_bps_per_symbol > prev.spectral_efficiency_bps_per_symbol:
            # Subida: solo con guarda de histéresis.
            if ctx.add(best.required_esno_db, hyst) > threshold:
                chosen = prev
        elif best.spectral_efficiency_bps_per_symbol < prev.spectral_efficiency_bps_per_symbol:
            chosen = prev  # sin subida necesaria: quedarse (prev es viable)
    elif prev is not None and best is None and prev.required_esno_db <= threshold:
        chosen = prev
    eff = None if chosen is None else ctx.subtract(threshold, chosen.required_esno_db)
    return AcmSelection(chosen, avail, margin, eff)


def acm_throughput_bps(*, symbol_rate_msps: object, available_esno_db: object,
                       rolloff: object, link_margin_db: object = 0,
                       modcods: tuple = DVBS2X_MODCODS) -> Decimal:
    """Caudal ACM (bit/s) = Rs·η/(1+rolloff) con la selección sin memoria; 0 si ningún
    MODCOD es viable. η de la tabla ETSI sin pilotos (nota 4 de la Tabla 1)."""
    rs = _pos(symbol_rate_msps, "tasa de símbolos")
    roll = _nonneg(rolloff, "rolloff")
    sel = acm_select_modcod(available_esno_db=available_esno_db,
                            link_margin_db=link_margin_db, modcods=modcods)
    if sel.modcod is None:
        return _D(0)
    ctx = make_context()
    return ctx.multiply(ctx.multiply(rs, _MHZ),
                        ctx.divide(sel.modcod.spectral_efficiency_bps_per_symbol,
                                   ctx.add(1, roll)))


@dataclass(frozen=True)
class TwtaMemoryOutput:
    """Salida TWTA con memoria de primer orden (modelo declarado): amplitudes efectivas de
    entrada tras el retardo, salida AM/AM y fase AM/PM por muestra."""
    effective_input_amplitude: tuple
    output_amplitude: tuple
    output_phase_rad: tuple


def twta_memory_saleh_output(*, input_amplitudes: tuple, sample_interval_s: object,
                             memory_time_constant_s: object, alpha_a: object,
                             beta_a: object, alpha_phi: object, beta_phi: object) -> TwtaMemoryOutput:
    """TWTA de Saleh con memoria de envolvente de primer orden (modelo declarado, no el
    modelo estándar con memoria de ningún organismo): la amplitud de entrada efectiva
    sigue u_eff[n] = u_eff[n−1] + (1−e^{−dt/τ})(u[n]−u_eff[n−1]), con u_eff[0] = u[0]
    (régimen previo estacionario); la salida es Saleh(u_eff) muestra a muestra. τ = 0
    reproduce Saleh sin memoria. Amplitudes adimensionales, como en ``saleh_am_am``."""
    if not input_amplitudes:
        raise _fail(ControlStatus.INVALID, "secuencia de entrada vacía")
    dt = _pos(sample_interval_s, "intervalo de muestra")
    tau = _nonneg(memory_time_constant_s, "constante de tiempo de memoria")
    ctx = make_context()
    amps = [_nonneg(v, "amplitud de entrada") for v in input_amplitudes]
    # Validar los coeficientes de Saleh por las primitivas (fallan si no son > 0, salvo alpha_phi=0 válido allí).
    if tau == 0:
        eff = list(amps)
    else:
        gain = ctx.subtract(1, ctx.exp(ctx.minus(ctx.divide(dt, tau))))
        eff = [amps[0]]
        for u in amps[1:]:
            eff.append(ctx.add(eff[-1], ctx.multiply(gain, ctx.subtract(u, eff[-1]))))
    out_a = tuple(saleh_am_am(input_amplitude=v, alpha_a=alpha_a, beta_a=beta_a) for v in eff)
    out_p = tuple(saleh_am_pm_phase_rad(input_amplitude=v, alpha_phi=alpha_phi,
                                        beta_phi=beta_phi) for v in eff)
    return TwtaMemoryOutput(tuple(eff), out_a, out_p)


def optical_antenna_gain_db(*, diameter_m: object, wavelength_um: object,
                            efficiency: object) -> Decimal:
    """Ganancia óptica de una apertura circular: G = (πD/λ)²·η (dBi), como en RF."""
    diam = _pos(diameter_m, "diámetro")
    eff = _dec(efficiency, "eficiencia")
    if not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "eficiencia en (0, 1]")
    lam = ctx_mul_um(_pos(wavelength_um, "longitud de onda"))
    area = circular_area_m2(diam)
    return to_db10(gain_linear_from_aperture(area, lam, eff))


def ctx_mul_um(value_um: Decimal) -> Decimal:
    return value_um * _D("1E-6")


def optical_pointing_loss_db(*, offset_rad: object, beam_divergence_rad: object) -> Decimal:
    """Pérdida de apuntamiento gaussiana: intensidad ∝ exp(−2(θ/θ_div)²), con θ_div =
    semiángulo 1/e² del haz. Devuelve la pérdida positiva en dB."""
    off = _nonneg(offset_rad, "desviación de apuntamiento")
    div = _pos(beam_divergence_rad, "divergencia del haz")
    ctx = make_context()
    ratio = ctx.divide(off, div)
    # 10·log10(e^{2x²}) = (20/ln 10)·x²
    return ctx.multiply(ctx.divide(_D(20), ctx.ln(_D(10))), ctx.multiply(ratio, ratio))


def photon_energy_j(*, wavelength_um: object) -> Decimal:
    """Energía de fotón h·c/λ (J), λ en µm (h exacta del SI, c exacta)."""
    lam = ctx_mul_um(_pos(wavelength_um, "longitud de onda"))
    ctx = make_context()
    h = _D("6.62607015E-34")
    return ctx.divide(ctx.multiply(h, speed_of_light()), lam)


def fsoc_received_power_dbw(*, tx_power_dbw: object, tx_diameter_m: object,
                            tx_efficiency: object, wavelength_um: object,
                            distance_km: object, rx_diameter_m: object,
                            rx_efficiency: object, tx_pointing_loss_db: object = 0,
                            rx_pointing_loss_db: object = 0,
                            atmospheric_loss_db: object = 0,
                            tx_optics_loss_db: object = 0,
                            rx_optics_loss_db: object = 0) -> Decimal:
    """Friis óptico (FSOC, espacio libre): Pr = Pt·Gt·Gr·(λ/4πd)² con ganancias de apertura
    y todas las pérdidas (apuntamiento gaussiano, atmósfera, ópticas) entrando en dB."""
    ctx = make_context()
    gt = optical_antenna_gain_db(diameter_m=tx_diameter_m, efficiency=tx_efficiency,
                                  wavelength_um=wavelength_um)
    gr = optical_antenna_gain_db(diameter_m=rx_diameter_m, efficiency=rx_efficiency,
                                  wavelength_um=wavelength_um)
    lam = ctx_mul_um(_pos(wavelength_um, "longitud de onda"))
    d = ctx.multiply(_pos(distance_km, "distancia"), _KM)
    from academic_core.domain.circuits.satcom.link import free_space_path_loss_db

    fspl = free_space_path_loss_db(d, lam)  # 20log10(4πd/λ) > 0 (canonical kernel, AE-12)
    losses = _sum_losses((tx_pointing_loss_db, rx_pointing_loss_db, atmospheric_loss_db,
                          tx_optics_loss_db, rx_optics_loss_db), "pérdida FSOC")
    return ctx.subtract(ctx.add(ctx.add(_dec(tx_power_dbw, "potencia TX"), gt), gr),
                        ctx.add(fspl, losses))


def photons_per_bit(*, received_power_dbw: object, bit_rate_bps: object,
                    wavelength_um: object) -> Decimal:
    """Fotones por bit = Pr/(hν·Rb) (Pr desde dBW)."""
    p_dbw = _dec(received_power_dbw, "potencia recibida")
    rb = _pos(bit_rate_bps, "tasa de bits")
    ctx = make_context()
    p = from_db10(p_dbw)
    e_ph = photon_energy_j(wavelength_um=wavelength_um)
    return ctx.divide(p, ctx.multiply(e_ph, rb))


def scintillation_index_plane_wave(*, cn2_m_to_minus_2_3: object,
                                   wavelength_um: object, path_length_m: object) -> Decimal:
    """Índice de scintilación de Rytov (onda plana): σ_I² = 1.23·C_n²·k^{7/6}·L^{11/6}.
    Modelo declarado de turbulencia débil; sin promediado de apertura ni saturación."""
    cn2 = _nonneg(cn2_m_to_minus_2_3, "C_n²")
    lam = ctx_mul_um(_pos(wavelength_um, "longitud de onda"))
    length = _pos(path_length_m, "longitud de trayectoria")
    if cn2 == 0:
        return _D(0)
    ctx = make_context()
    k_wave = ctx.divide(ctx.multiply(2, decimal_pi()), lam)
    return ctx.multiply(ctx.multiply(_D("1.23"), cn2),
                        ctx.multiply(ctx.power(k_wave, ctx.divide(_D("7"), 6)),
                                     ctx.power(length, ctx.divide(_D("11"), 6))))


def coherence_bandwidth_hz(*, rms_delay_spread_s: object,
                           rule_factor: object = 5) -> Decimal:
    """Ancho de banda de coherencia (regla práctica declarada): Bc = 1/(factor·σ_τ), con
    factor = 5 por defecto (correlación ≈ 0.5); el factor entra como dato."""
    spread = _pos(rms_delay_spread_s, "dispersión temporal RMS")
    factor = _pos(rule_factor, "factor de regla")
    ctx = make_context()
    return ctx.divide(1, ctx.multiply(factor, spread))


@dataclass(frozen=True)
class OfdmCyclicPrefix:
    """Prefijo cíclico OFDM: duración útil, mínima requerida y eficiencia (modelo declarado:
    el prefijo debe cubrir el exceso máximo de retardo; la guarda es un factor como dato)."""
    useful_symbol_duration_s: Decimal
    required_prefix_duration_s: Decimal
    efficiency: Decimal
    valid: bool


def ofdm_cyclic_prefix(*, max_excess_delay_s: object, subcarrier_spacing_hz: object,
                       guard_factor: object = 1) -> OfdmCyclicPrefix:
    """Tu = 1/Δf; prefijo requerido = factor·τ_max (válido si factor ≥ 1: el prefijo cubre el
    máximo exceso); eficiencia = Tu/(Tu+Tcp)."""
    tau = _nonneg(max_excess_delay_s, "exceso máximo de retardo")
    df = _pos(subcarrier_spacing_hz, "espaciado de subportadoras")
    guard = _pos(guard_factor, "factor de guarda")
    ctx = make_context()
    tu = ctx.divide(1, df)
    tcp = ctx.multiply(guard, tau)
    return OfdmCyclicPrefix(tu, tcp, ctx.divide(tu, ctx.add(tu, tcp)), guard >= 1)
