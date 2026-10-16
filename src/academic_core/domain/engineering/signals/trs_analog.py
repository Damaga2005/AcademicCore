# SPDX-License-Identifier: MIT
"""TRS: Transmissió de Senyals - Modulacions Analògiques Avançades.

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
from typing import Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Bessel Functions of the First Kind (Series Approximations for Orders 0..6)
# ---------------------------------------------------------------------------

def bessel_j(n: int, x: float, max_terms: int = 25) -> float:
    """Compute Bessel function of the first kind J_n(x) using Taylor series."""
    n = abs(n)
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


def generate_am_dsb_lc(
    ac: float,
    m: float,
    fm: float,
    fc: float,
    t_vals: Sequence[float],
) -> List[float]:
    """Genera senyal AM convencional (DSB-LC) s(t) = Ac * [1 + m * cos(2*pi*fm*t)] * cos(2*pi*fc*t)."""
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    return [ac * (1.0 + m * math.cos(omega_m * t)) * math.cos(omega_c * t) for t in t_vals]


def generate_am_dsb_sc(
    ac: float,
    fm: float,
    fc: float,
    t_vals: Sequence[float],
) -> List[float]:
    """Genera senyal AM amb portadora suprimida s(t) = Ac * cos(2*pi*fm*t) * cos(2*pi*fc*t)."""
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    return [ac * math.cos(omega_m * t) * math.cos(omega_c * t) for t in t_vals]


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
    omega_m = 2.0 * math.pi * fm
    omega_c = 2.0 * math.pi * fc
    sb = sideband.lower().strip()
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
    if fc <= 0 or delta_f <= 0 or fm <= 0:
        raise ValueError("Tots els paràmetres de freqüència han de ser positius.")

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
    beta = delta_f / fm
    omega_c = 2.0 * math.pi * fc
    omega_m = 2.0 * math.pi * fm
    return [ac * math.cos(omega_c * t + beta * math.sin(omega_m * t)) for t in t_vals]


# ---------------------------------------------------------------------------
# Rendiment SNR Post-Detecció en Sistemes Analògics
# ---------------------------------------------------------------------------

def snr_post_detection_am(snr_base: float, m: float, pm: float = 0.5) -> float:
    """Calcula la SNR de sortida per a AM amb detector d'envolupant sobre el llindar.

    SNR_out = eta * SNR_b = [ (m^2 * Pm) / (1 + m^2 * Pm) ] * SNR_b
    """
    eta = (m**2 * pm) / (1.0 + m**2 * pm) if m > 0 else 0.0
    return eta * snr_base


def snr_post_detection_fm(snr_base: float, beta: float) -> float:
    """Calcula la SNR de sortida per a FM sobre el llindar davant soroll AWGN.

    SNR_out = 3 * beta^2 * (beta + 1) * SNR_b = 3 * beta^2 * (BT / 2W) * SNR_b
    """
    return 3.0 * (beta**2) * (beta + 1.0) * snr_base
