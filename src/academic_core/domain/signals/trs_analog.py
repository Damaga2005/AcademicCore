# SPDX-License-Identifier: MIT
"""Comunicaciones analogicas (nombre heredado trs_analog.py).

El prefijo heredado "trs_" no corresponde a Tractament del Senyal (230918).
Cubre modulacion analogica: AM/DSB/SSB/FM.

Cobreix el temari complet de modulació analògica de TRS (ETSETB / UPC):
- Modulació Lineal AM:
  * DSB-SC (Doble Banda Lateral amb Portadora Suprimida)
  * DSB-LC (AM convencional / gran portadora) amb rendiment de potència
  * Càlcul de distorsió per descàrrega diagonal al detector d'envolupant RC
  * SSB (Banda Lateral Única, USB i LSB) via Transformada de Hilbert
  * VSB (Banda Lateral Vestigial) i condició de Nyquist a portadora
- Modulació Angular (FM i PM):
  * Model instantani de fase i freqüència
  * Desviació de freqüència Delta_f i índex de modulació beta
  * Regla de Carson per a l'amplada de banda BT = 2(Delta_f + fm)
  * Distribució de potència per harmònics de Bessel J_n^2(beta)
  * Xarxes de Pre-èmfasi i De-èmfasi (millora de SNR davant soroll parabòlic)
  * Relacions SNR post-detecció (DSB, AM envolupant, FM sobre llindar)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Sequence
from academic_core.domain.signals.errors import require_finite
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from .errors import fail_closed


# ---------------------------------------------------------------------------
# Bessel Functions of the First Kind (Series Approximations for Orders 0..6)
# ---------------------------------------------------------------------------

def bessel_j(n: int, x: float, max_terms: int = 25) -> float:
    """Bessel J_n(x): serie de Taylor si |x| <= 8; si no, su integral.

    Con |x| grande los terminos de la serie llegan a e^|x| y se cancelan (a
    partir de 20 salian disparates). J_n(x) = (1/pi) * int_0^pi cos(n*t - x*sin t) dt,
    y la regla del trapecio converge exponencialmente en cuanto hay mas de
    |x| + n puntos.
    """
    require_finite("bessel_j", locals())
    limit = 100 if abs(x) <= 8.0 else 10_000    # la serie desborda con n grande; la integral no, y con beta grande hacen falta
    if abs(n) > limit:
        raise SignalsError(SignalsStatus.INVALID, f"bessel_j: |n| <= {limit} (received {n})")
    if n < 0:
        return (-1.0) ** n * bessel_j(-n, x, max_terms)
    if abs(x) > 8.0:
        points = 2 * (int(abs(x)) + n + 40)
        return sum(math.cos(n * t - x * math.sin(t)) for t in (2.0 * math.pi * k / points for k in range(points))) / points
    total = 0.0
    x_half = x / 2.0
    for k in range(max_terms):
        num = ((-1.0) ** k) * (x_half ** (2 * k + n))
        den = math.factorial(k) * math.factorial(k + n)
        term = num / den
        total += term
        if abs(term) < 1e-12:
            break
    return total


# ---------------------------------------------------------------------------
# Modulació Lineal AM (DSB-SC, DSB-LC, SSB, VSB)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AMReport:
    """Informe analític de modulació d'amplitud."""

    ac: float
    carrier_freq: float
    mod_index: float
    mod_freq: float
    power_efficiency: float
    max_rc_diagonal_clipping: float
    bandwidth_hz: float
    sideband_power_ratio: float
    coherent_snr_gain_db: float
    snr_envelope_penalty_db: float


@fail_closed
def analyze_am_modulation(
    ac: float,
    m: float,
    fm: float,
    fc: float,
    pm: float = 0.5,
) -> AMReport:
    """Calcula tots els paràmetres teòrics d'un senyal AM (DSB-LC / DSB-SC).

    Args:
        ac: Amplitud de la portadora.
        m: Índex de modulació (0 <= m <= 1 per a detecció d'envolupant no saturada).
        fm: Freqüència màxima del senyal modulador (Hz).
        fc: Freqüència de portadora (Hz).
        pm: Potència normalitzada del senyal modulador (Pm = 0.5 per a to pur).
    """
    require_finite("analyze_am_modulation", locals())
    if ac <= 0:
        raise ValueError("L'amplitud Ac ha de ser positiva.")
    if fm <= 0 or fc <= 0:
        raise ValueError("Les freqüències han de ser positives.")
    if fc <= fm:
        raise ValueError("La freqüència de portadora fc ha de ser superior a fm.")

    # Rendiment de potència eta = (m^2 * Pm) / (1 + m^2 * Pm)
    eta = (m**2 * pm) / (1.0 + m**2 * pm) if m > 0 else 0.0

    # Distorsió diagonal al detector d'envolupant:
    # Condició sense clippig de descàrrega: RC <= sqrt(1 - m^2) / (m * omega_m)
    omega_m = 2.0 * math.pi * fm
    if 0.0 < m < 1.0:
        rc_max = math.sqrt(max(0.0, 1.0 - m**2)) / (m * omega_m)
    elif m >= 1.0:
        rc_max = 0.0
    else:
        rc_max = float("inf")

    # Amplada de banda DSB = 2 * fm
    bw = 2.0 * fm

    # SNR: En DSB-SC coherent, SNR_out = 2 * SNR_b (o = SNR_b segons normalització).
    coherent_gain_db = 10.0 * math.log10(2.0)

    # Penalització en detecció d'envolupant respecte a coherent: 10 * log10(eta)
    env_penalty_db = 10.0 * math.log10(eta) if eta > 1e-9 else -100.0

    return AMReport(
        ac=ac,
        carrier_freq=fc,
        mod_index=m,
        mod_freq=fm,
        power_efficiency=eta,
        max_rc_diagonal_clipping=rc_max,
        bandwidth_hz=bw,
        sideband_power_ratio=eta,
        coherent_snr_gain_db=coherent_gain_db,
        snr_envelope_penalty_db=env_penalty_db,
    )


@fail_closed
def generate_am_dsb_lc(
    ac: float,
    m: float,
    fm: float,
    fc: float,
    t_vals: Sequence[float],
) -> List[float]:
    """Genera senyal AM convencional (DSB-LC) s(t) = Ac * [1 + m * cos(2*pi*fm*t)] * cos(2*pi*fc*t)."""
    require_finite("generate_am_dsb_lc", locals())
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    return [ac * (1.0 + m * math.cos(omega_m * t)) * math.cos(omega_c * t) for t in t_vals]


@fail_closed
def generate_am_dsb_sc(
    ac: float,
    fm: float,
    fc: float,
    t_vals: Sequence[float],
) -> List[float]:
    """Genera senyal AM amb portadora suprimida s(t) = Ac * cos(2*pi*fm*t) * cos(2*pi*fc*t)."""
    require_finite("generate_am_dsb_sc", locals())
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    return [ac * math.cos(omega_m * t) * math.cos(omega_c * t) for t in t_vals]


@fail_closed
def generate_ssb(
    ac: float,
    fm: float,
    fc: float,
    t_vals: Sequence[float],
    sideband: str = "usb",
) -> List[float]:
    """Genera senyal SSB (Banda Lateral Única) via Transformada de Hilbert.

    USB: s(t) = Ac * [m(t)*cos(wc*t) - m_hat(t)*sin(wc*t)] = Ac * cos(2*pi*(fc + fm)*t)
    LSB: s(t) = Ac * [m(t)*cos(wc*t) + m_hat(t)*sin(wc*t)] = Ac * cos(2*pi*(fc - fm)*t)
    """
    require_finite("generate_ssb", locals())
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    sb = sideband.lower().strip()
    if sb not in ("usb", "lsb"):
        raise ValueError(f"sideband debe ser 'usb' o 'lsb', recibido: {sideband!r}")
    if fm <= 0 or fc <= 0:
        raise ValueError("fm y fc deben ser estrictamente positivas.")
    sign = -1.0 if sb == "usb" else 1.0

    # Per a to pur m(t) = cos(wm*t), m_hat(t) = sin(wm*t)
    res = []
    for t in t_vals:
        mt = math.cos(omega_m * t)
        m_hat = math.sin(omega_m * t)
        s = ac * (mt * math.cos(omega_c * t) + sign * m_hat * math.sin(omega_c * t))
        res.append(s)
    return res


# ---------------------------------------------------------------------------
# Modulació Angular (FM i PM)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FMReport:
    """Informe analític de modulació de freqüència (FM)."""

    carrier_freq: float
    freq_deviation: float
    mod_freq: float
    beta: float
    carson_bandwidth: float
    bessel_powers: Dict[int, float]
    carrier_power_ratio: float
    first_sideband_power_ratio: float
    deemphasis_snr_improvement_db: float
    is_narrowband: bool


@fail_closed
def analyze_fm_modulation(
    fc: float,
    delta_f: float,
    fm: float,
    deemphasis_tau: float = 50e-6,
) -> FMReport:
    """Analitza un senyal FM amb to pur segons el temari de TRS.

    Args:
        fc: Freqüència de portadora (Hz).
        delta_f: Desviació de freqüència de cresta Delta_f = kf * max|m(t)| (Hz).
        fm: Freqüència del senyal modulador (Hz).
        deemphasis_tau: Constant de temps de la xarxa de de-èmfasi (50 us a Europa, 75 us als EUA).
    """
    require_finite("analyze_fm_modulation", locals(), positive=("deemphasis_tau",))
    if fc <= 0 or delta_f < 0 or fm <= 0:
        raise ValueError("fc i fm han de ser estrictament positius, i delta_f >= 0.")

    # Índex de modulació beta = Delta_f / fm
    beta = delta_f / fm

    # Regla de Carson: BT = 2 * (Delta_f + fm) = 2 * fm * (beta + 1)
    carson_bw = 2.0 * (delta_f + fm)

    # Distribució de potència de Bessel J_n^2(beta) per n = 0, 1, 2, 3, 4, 5
    bessel_powers = {}
    for n in range(6):
        jn = bessel_j(n, beta)
        bessel_powers[n] = float(jn**2)

    carrier_p = bessel_powers.get(0, 0.0)
    sideband1_p = bessel_powers.get(1, 0.0)

    # Millora de SNR per De-èmfasi davant soroll parabòlic de la FM:
    # f1 = 1 / (2 * pi * tau)
    # Factor de millora: (W/f1)^3 / [3 * (W/f1 - arctan(W/f1))] on W = fm
    f1 = 1.0 / (2.0 * math.pi * deemphasis_tau)
    ratio = fm / f1
    if ratio > 1e-4:
        impr_linear = (ratio**3) / (3.0 * (ratio - math.atan(ratio)))
        deemphasis_db = 10.0 * math.log10(max(1.0, impr_linear))
    else:
        deemphasis_db = 0.0

    is_nbfm = beta < 0.3

    return FMReport(
        carrier_freq=fc,
        freq_deviation=delta_f,
        mod_freq=fm,
        beta=beta,
        carson_bandwidth=carson_bw,
        bessel_powers=bessel_powers,
        carrier_power_ratio=carrier_p,
        first_sideband_power_ratio=sideband1_p,
        deemphasis_snr_improvement_db=deemphasis_db,
        is_narrowband=is_nbfm,
    )


def generate_fm_signal(
    ac: float,
    fc: float,
    delta_f: float,
    fm: float,
    t_vals: Sequence[float],
) -> List[float]:
    """Genera senyal FM per a to pur: s(t) = Ac * cos(2*pi*fc*t + beta * sin(2*pi*fm*t))."""
    require_finite("generate_fm_signal", locals(), positive=("fm",))
    beta = delta_f / fm
    omega_c = 2.0 * math.pi * fc
    omega_m = 2.0 * math.pi * fm
    return [ac * math.cos(omega_c * t + beta * math.sin(omega_m * t)) for t in t_vals]


# ---------------------------------------------------------------------------
# Rendiment SNR Post-Detecció en Sistemes Analògics
# ---------------------------------------------------------------------------

@fail_closed
def snr_post_detection_am(snr_base: float, m: float, pm: float = 0.5) -> float:
    """Calcula la SNR de sortida per a AM amb detector d'envolupant sobre el llindar.

    SNR_out = eta * SNR_b = [ (m^2 * Pm) / (1 + m^2 * Pm) ] * SNR_b
    """
    require_finite("snr_post_detection_am", locals())
    eta = (m**2 * pm) / (1.0 + m**2 * pm) if m > 0 else 0.0
    return eta * snr_base


@fail_closed
def snr_post_detection_fm(snr_base: float, beta: float) -> float:
    """Calcula la SNR de sortida per a FM sobre el llindar davant soroll AWGN.

    SNR_out = 3 * beta^2 * (beta + 1) * SNR_b = 3 * beta^2 * (BT / 2W) * SNR_b
    ``snr_base`` aqui es C/N en la banda de Carson, no S/(N0*W) com a l'AM.
    """
    require_finite("snr_post_detection_fm", locals())
    return 3.0 * (beta**2) * (beta + 1.0) * snr_base


def _analytic_signal_fft(x: Sequence[float]) -> List[complex]:
    """Senal analitica via FFT (Hilbert): doble frecuencias positivas, anula negativas."""
    from academic_core.domain.signals.backend import backend as _be

    n = len(x)
    if n == 0:
        return []
    spectrum = _be.fft([complex(v) for v in x], n=n)
    h = [0.0] * n
    if n % 2 == 0:
        h[0] = 1.0
        h[n // 2] = 1.0
        for k in range(1, n // 2):
            h[k] = 2.0
    else:
        h[0] = 1.0
        for k in range(1, (n + 1) // 2):
            h[k] = 2.0
    filtered = [spectrum[k] * h[k] for k in range(n)]
    return _be.ifft(filtered, n=n)


@fail_closed
def demodulate_fm_signal(samples: Sequence[float], sample_rate_hz: float, carrier_hz: float, freq_deviation_hz: float) -> List[float]:
    """Demodula FM de tono puro por frecuencia instantanea (cuadratura Hilbert).

    Para s(t) = Ac cos(2pi fc t + beta sin(2pi fm t)) con beta = delta_f/fm,
    la frecuencia instantanea es fc + delta_f*cos(2pi fm t), luego
    m_hat = (f_inst - fc)/delta_f recupera el tono modulador normalizado.
    """
    require_finite("demodulate_fm_signal", locals())
    if sample_rate_hz <= 0 or carrier_hz < 0 or freq_deviation_hz <= 0:
        raise ValueError("sample_rate > 0, carrier >= 0 y desviacion > 0 requeridos.")
    x = [float(v) for v in samples]
    if len(x) < 4:
        raise ValueError("Se necesitan al menos 4 muestras para demodular FM.")
    analytic = _analytic_signal_fft(x)
    phases = [math.atan2(z.imag, z.real) for z in analytic]
    # Desenvoltura de fase
    unwrapped = [phases[0]]
    offset = 0.0
    for k in range(1, len(phases)):
        d = phases[k] - phases[k - 1]
        if d > math.pi:
            offset -= 2.0 * math.pi
        elif d < -math.pi:
            offset += 2.0 * math.pi
        unwrapped.append(phases[k] + offset)
    out: List[float] = []
    dt = 1.0 / sample_rate_hz
    for k in range(len(x)):
        if k == 0:
            dphi = unwrapped[1] - unwrapped[0]
        else:
            dphi = unwrapped[k] - unwrapped[k - 1]
        f_inst = dphi / (2.0 * math.pi * dt)
        out.append((f_inst - carrier_hz) / freq_deviation_hz)
    return out