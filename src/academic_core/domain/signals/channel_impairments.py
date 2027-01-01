"""Cadena de deterioros de canal y metricas EVM/MER."""
from __future__ import annotations
import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
from academic_core.domain.signals.backend import backend
from .errors import engine_entry

# ---------------------------------------------------------------------------
# 2. Simulador de Canal con Deterioros Físicos de Hardware
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChannelImpairments:
    """Configuración exhaustiva de no-idealidades de canal y front-end RF."""
    eb_n0_db: float = 14.0
    cfo_hz: float = 0.0                      # Carrier Frequency Offset (Hz)
    symbol_rate_hz: float = 1000.0           # Tasa de símbolo Rs = 1 / Tsym
    iq_gain_imbalance_db: float = 0.0        # Desbalance de ganancia I/Q (dB)
    iq_phase_error_deg: float = 0.0          # Error de cuadratura ortogonal (grados)
    phase_jitter_deg: float = 0.0            # Ruido/Jitter de fase RMS (grados)
    dc_offset_i: float = 0.0                 # Fuga de portadora continua en I
    dc_offset_q: float = 0.0                 # Fuga de portadora continua en Q
    amplifier_compression_p1db: Optional[float] = None  # Compresión no lineal Rapp


@engine_entry
def apply_channel_impairments(
    tx_iq: Sequence[Tuple[float, float]],
    impairments: ChannelImpairments,
    bits_per_symbol: int = 2,
    seed: Optional[int] = 42,
) -> List[Tuple[float, float]]:
    """Aplica el modelo físico completo de deterioros a la secuencia transmitida."""
    if not tx_iq:
        return []

    rng = random.Random(seed)

    # 1. Ruido Gaussiano AWGN según Eb/N0
    eb_n0_lin = 10.0 ** (impairments.eb_n0_db / 10.0)
    es_n0_lin = bits_per_symbol * eb_n0_lin
    sigma_noise = 1.0 / math.sqrt(max(1e-12, 2.0 * es_n0_lin))

    # Ganancia de desbalance I/Q: g = 10^(imb/20)
    g_imb = 10.0 ** (impairments.iq_gain_imbalance_db / 20.0)
    # Error de cuadratura: phi
    phi_rad = math.radians(impairments.iq_phase_error_deg)
    sin_phi = math.sin(phi_rad)
    cos_phi = math.cos(phi_rad)

    # Jitter de fase estocástico
    jitter_rad = math.radians(impairments.phase_jitter_deg)

    # CFO acumulado fase = 2 * pi * (CFO / Rs) * n
    cfo_norm = impairments.cfo_hz / max(1.0, impairments.symbol_rate_hz)
    two_pi_cfo = 2.0 * math.pi * cfo_norm

    rx_iq: List[Tuple[float, float]] = []
    append, gauss, cos, sin = rx_iq.append, rng.gauss, math.cos, math.sin
    dc_i, dc_q = impairments.dc_offset_i, impairments.dc_offset_q
    p1db = impairments.amplifier_compression_p1db
    v_sat = None if p1db is None else 10.0 ** (p1db / 20.0)
    jittered = jitter_rad > 1e-6

    if backend.has_numpy and len(tx_iq) >= 64:
        import numpy as np

        n_sym = len(tx_iq)
        arr = np.asarray(tx_iq, dtype=float)
        i_tx_a = arr[:, 0]
        q_tx_a = arr[:, 1]
        i_dc = g_imb * i_tx_a + dc_i
        q_dc = sin_phi * i_tx_a + cos_phi * q_tx_a + dc_q
        if v_sat is not None:
            mag = np.hypot(i_dc, q_dc)
            mask = mag > 1e-9
            if np.any(mask):
                comp = np.power(1.0 + np.power(mag[mask] / v_sat, 4.0), 0.25)
                scale = 1.0 / comp
                i_dc[mask] *= scale
                q_dc[mask] *= scale
        # Misma secuencia exacta de llamadas a rng.gauss que el bucle escalar
        if jittered:
            draws = [gauss(0.0, jitter_rad) if (k % 3 == 0) else gauss(0.0, sigma_noise)
                     for k in range(3 * n_sym)]
            d_arr = np.asarray(draws, dtype=float).reshape(n_sym, 3)
            phase_rot = two_pi_cfo * np.arange(n_sym, dtype=float) + d_arr[:, 0]
            n_i_a = d_arr[:, 1]
            n_q_a = d_arr[:, 2]
        else:
            draws = [gauss(0.0, sigma_noise) for _ in range(2 * n_sym)]
            d_arr = np.asarray(draws, dtype=float).reshape(n_sym, 2)
            phase_rot = two_pi_cfo * np.arange(n_sym, dtype=float)
            n_i_a = d_arr[:, 0]
            n_q_a = d_arr[:, 1]
        cos_rot = np.cos(phase_rot)
        sin_rot = np.sin(phase_rot)
        out_i = i_dc * cos_rot - q_dc * sin_rot + n_i_a
        out_q = i_dc * sin_rot + q_dc * cos_rot + n_q_a
        return list(zip(out_i.tolist(), out_q.tolist()))

    for n, (i_tx, q_tx) in enumerate(tx_iq):
        # Desbalance I/Q en transmisor/receptor
        # I' = g * I, Q' = sin(phi)*I + cos(phi)*Q
        i_imb = g_imb * i_tx
        q_imb = sin_phi * i_tx + cos_phi * q_tx

        # Offset continuo (DC leak)
        i_dc = i_imb + dc_i
        q_dc = q_imb + dc_q

        # No linealidad de potencia (Modelo Rapp con smooth factor p=2.0)
        if v_sat is not None:
            mag = math.hypot(i_dc, q_dc)
            if mag > 1e-9:
                p_rapp = 2.0
                comp = (1.0 + (mag / v_sat) ** (2.0 * p_rapp)) ** (1.0 / (2.0 * p_rapp))
                scale = 1.0 / comp
                i_dc *= scale
                q_dc *= scale

        # Rotación por Carrier Frequency Offset (CFO) + Jitter de fase
        phase_rot = (two_pi_cfo * n) + (gauss(0.0, jitter_rad) if jittered else 0.0)
        cos_rot = cos(phase_rot)
        sin_rot = sin(phase_rot)

        i_rot = i_dc * cos_rot - q_dc * sin_rot
        q_rot = i_dc * sin_rot + q_dc * cos_rot

        # Suma de ruido térmico AWGN
        n_i = gauss(0.0, sigma_noise)
        n_q = gauss(0.0, sigma_noise)

        append((i_rot + n_i, q_rot + n_q))

    return rx_iq


# ---------------------------------------------------------------------------
# 3. Métricas de Instrumentación Vectorial: EVM y MER
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EVMReport:
    """Reporte cuantitativo de calidad de modulación vectorial."""
    evm_rms_pct: float          # Error Vector Magnitude RMS en %
    evm_db: float               # EVM en dB (20 * log10(evm_lin))
    mer_db: float               # Modulation Error Ratio en dB (-evm_db)
    snr_est_db: float           # SNR estimada a partir de la constelación
    mag_error_pct: float        # Error escalar medio de magnitud (%)
    phase_error_deg: float      # Error medio de fase (grados)
    num_symbols_analyzed: int


@engine_entry
def calculate_evm_mer(
    ideal_symbols: Sequence[Tuple[float, float]],
    impaired_symbols: Sequence[Tuple[float, float]],
) -> EVMReport:
    """Calcula las métricas de instrumentación EVM y MER según estándares IEEE/ETSI."""
    if not ideal_symbols or len(ideal_symbols) != len(impaired_symbols):
        return EVMReport(
            evm_rms_pct=0.0,
            evm_db=-100.0,
            mer_db=100.0,
            snr_est_db=100.0,
            mag_error_pct=0.0,
            phase_error_deg=0.0,
            num_symbols_analyzed=0,
        )

    n = len(ideal_symbols)
    sum_err_sq = 0.0
    sum_p_ref = 0.0
    sum_mag_err = 0.0
    sum_phase_err = 0.0

    for (i_ref, q_ref), (i_rx, q_rx) in zip(ideal_symbols, impaired_symbols):
        di = i_rx - i_ref
        dq = q_rx - q_ref
        err_sq = di * di + dq * dq
        ref_sq = i_ref * i_ref + q_ref * q_ref

        sum_err_sq += err_sq
        sum_p_ref += ref_sq

        mag_ref = math.sqrt(ref_sq)
        mag_rx = math.hypot(i_rx, q_rx)
        if mag_ref > 1e-6:
            sum_mag_err += abs(mag_rx - mag_ref) / mag_ref

        # Error angular de fase
        phi_ref = math.atan2(q_ref, i_ref)
        phi_rx = math.atan2(q_rx, i_rx)
        diff_phi = (phi_rx - phi_ref + math.pi) % (2.0 * math.pi) - math.pi
        sum_phase_err += abs(math.degrees(diff_phi))

    p_avg_ref = max(1e-9, sum_p_ref / float(n))
    mse_err = sum_err_sq / float(n)

    evm_lin = math.sqrt(mse_err / p_avg_ref)
    evm_pct = evm_lin * 100.0
    evm_db = 20.0 * math.log10(max(1e-6, evm_lin))
    mer_db = -evm_db

    return EVMReport(
        evm_rms_pct=evm_pct,
        evm_db=evm_db,
        mer_db=mer_db,
        snr_est_db=mer_db,
        mag_error_pct=(sum_mag_err / float(n)) * 100.0,
        phase_error_deg=sum_phase_err / float(n),
        num_symbols_analyzed=n,
    )


