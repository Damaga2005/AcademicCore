# SPDX-License-Identifier: MIT
"""Comunicaciones digitales avanzadas (nombre heredado trs_advanced.py).

El prefijo heredado "trs_" no corresponde a Tractament del Senyal (230918):
este modulo es de comunicaciones digitales con deterioros de canal.

Contenido:
- Modelado de Constelaciones M-arias de Alta Densidad (64-QAM, 256-QAM, 16-APSK, 32-APSK).
- Codificación y Detección con Mapeo de Gray vs Mapeo Natural (Binary).
- Simulador de Canal con Deterioros Físicos de Hardware:
  * Ruido Térmico AWGN (Eb/N0).
  * Error de Offset de Frecuencia de Portadora (CFO: Carrier Frequency Offset).
  * Desbalance de Amplitud I/Q (Gain Imbalance).
  * Error de Cuadratura I/Q (Phase Imbalance / Orthogonality Error).
  * Jitter de Fase y Ruido de Fase Gaussiano (Phase Noise).
  * Desplazamiento de Continua / Fuga de Portadora (Carrier Leakage / DC Offset).
  * Compresión no lineal de amplificador de potencia (Modelo Rapp AM-AM).
- Métricas de Instrumentación Vectorial:
  * Error Vector Magnitude: EVM (% RMS) y EVM (dB).
  * Modulation Error Ratio: MER (dB).
- Diagrama de Ojo con Persistencia Térmica tipo Osciloscopio Digital (Tektronix / Keysight):
  * Matriz de Densidad 2D / Heatmap (Inferno / Phosphor).
  * Medición de Jitter RMS y Jitter Peak-to-Peak (p-p).
  * Factor Q de Calidad y Probabilidad de Error Equivalente P_b = Q(Q).
  * Prueba de Máscara Normalizada (ITU-T / IEEE) con Detección de Violaciones.
- Simulación Empírica de Monte Carlo de BER:
  * Conteo de Errores de Bit (BER) y de Símbolo (SER).
  * Intervalo de Confianza Asintótico de Wilson al 95%.
"""

from __future__ import annotations

import enum
import math
from statistics import NormalDist
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# 1. Modulaciones y Mapeos Avanzados
# ---------------------------------------------------------------------------

class MappingScheme(str, enum.Enum):
    """Esquema de asignación de bits a símbolos."""
    GRAY = "gray"
    NATURAL = "natural"


@dataclass(frozen=True)
class AdvancedConstellationPoint:
    """Punto de constelación con información de bits Gray y Natural."""
    symbol_index: int
    gray_bits: str
    natural_bits: str
    i: float
    q: float


def get_gray_code_table(num_bits: int) -> List[str]:
    """Genera la secuencia reflejada estándar de Gray de longitud 2^num_bits."""
    if num_bits <= 0:
        return [""]
    if num_bits == 1:
        return ["0", "1"]
    sub = get_gray_code_table(num_bits - 1)
    return ["0" + s for s in sub] + ["1" + s for s in reversed(sub)]


def generate_qam256_points() -> List[AdvancedConstellationPoint]:
    """Genera la constelación 256-QAM rectangular (16x16) normalizada a Es=1."""
    # Niveles 1D: -15, -13, -11, ..., +15
    # Potencia media 1D: E[x^2] = (16^2 - 1) / 3 = 255 / 3 = 85.
    # Potencia media 2D: Es = 85 + 85 = 170.
    norm = 1.0 / math.sqrt(170.0)
    levels = [(-15.0 + 2.0 * k) * norm for k in range(16)]

    gray_4 = get_gray_code_table(4)
    nat_4 = [f"{k:04b}" for k in range(16)]

    pts: List[AdvancedConstellationPoint] = []
    s_idx = 0
    for r_idx, q_val in enumerate(levels):
        for c_idx, i_val in enumerate(levels):
            g_bits = gray_4[c_idx] + gray_4[r_idx]
            n_bits = nat_4[c_idx] + nat_4[r_idx]
            pts.append(
                AdvancedConstellationPoint(
                    symbol_index=s_idx,
                    gray_bits=g_bits,
                    natural_bits=n_bits,
                    i=i_val,
                    q=q_val,
                )
            )
            s_idx += 1
    return pts


def generate_apsk16_points(radius_ratio_gamma: float = 2.6) -> List[AdvancedConstellationPoint]:
    """Genera la constelación 16-APSK estándar de satélite (DVB-S2).
    
    Consta de 2 anillos concéntricos:
    - Anillo interno: 4 puntos a R1 con ángulos pi/4, 3pi/4, 5pi/4, 7pi/4.
    - Anillo externo: 12 puntos a R2 = gamma * R1 con espaciado uniforme pi/6.
    """
    gamma = max(1.5, min(4.0, radius_ratio_gamma))
    # Potencia media Es = (4*R1^2 + 12*R2^2)/16 = R1^2 * (4 + 12*gamma^2)/16 = 1
    r1 = math.sqrt(16.0 / (4.0 + 12.0 * (gamma ** 2)))
    r2 = gamma * r1

    pts: List[AdvancedConstellationPoint] = []
    gray_table = get_gray_code_table(4)

    # 4 puntos internos
    for k in range(4):
        theta = (2.0 * math.pi * k / 4.0) + (math.pi / 4.0)
        pts.append(
            AdvancedConstellationPoint(
                symbol_index=k,
                gray_bits=gray_table[k],
                natural_bits=f"{k:04b}",
                i=r1 * math.cos(theta),
                q=r1 * math.sin(theta),
            )
        )

    # 12 puntos externos
    for k in range(12):
        theta = (2.0 * math.pi * k / 12.0) + (math.pi / 12.0)
        s_idx = 4 + k
        pts.append(
            AdvancedConstellationPoint(
                symbol_index=s_idx,
                gray_bits=gray_table[s_idx],
                natural_bits=f"{s_idx:04b}",
                i=r2 * math.cos(theta),
                q=r2 * math.sin(theta),
            )
        )

    return pts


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
    n_syms = len(tx_iq)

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

    for n, (i_tx, q_tx) in enumerate(tx_iq):
        # Desbalance I/Q en transmisor/receptor
        # I' = g * I, Q' = sin(phi)*I + cos(phi)*Q
        i_imb = g_imb * i_tx
        q_imb = sin_phi * i_tx + cos_phi * q_tx

        # Offset continuo (DC leak)
        i_dc = i_imb + impairments.dc_offset_i
        q_dc = q_imb + impairments.dc_offset_q

        # No linealidad de potencia (Modelo Rapp con smooth factor p=2.0)
        if impairments.amplifier_compression_p1db is not None:
            v_sat = 10.0 ** (impairments.amplifier_compression_p1db / 20.0)
            mag = math.hypot(i_dc, q_dc)
            if mag > 1e-9:
                p_rapp = 2.0
                comp = (1.0 + (mag / v_sat) ** (2.0 * p_rapp)) ** (1.0 / (2.0 * p_rapp))
                scale = 1.0 / comp
                i_dc *= scale
                q_dc *= scale

        # Rotación por Carrier Frequency Offset (CFO) + Jitter de fase
        phase_rot = (two_pi_cfo * n) + (rng.gauss(0.0, jitter_rad) if jitter_rad > 1e-6 else 0.0)
        cos_rot = math.cos(phase_rot)
        sin_rot = math.sin(phase_rot)

        i_rot = i_dc * cos_rot - q_dc * sin_rot
        q_rot = i_dc * sin_rot + q_dc * cos_rot

        # Suma de ruido térmico AWGN
        n_i = rng.gauss(0.0, sigma_noise)
        n_q = rng.gauss(0.0, sigma_noise)

        rx_iq.append((i_rot + n_i, q_rot + n_q))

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


# ---------------------------------------------------------------------------
# 4. Diagrama de Ojo con Persistencia Térmica tipo DSO (Phosphor / Inferno)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EyeMaskRegion:
    """Máscara poligonal de violación del diagrama de ojo (ITU-T G.957 / IEEE 802.3)."""
    name: str
    inner_polygon_normalized: List[Tuple[float, float]]  # Puntos (t / T, v / V_peak)
    upper_limit_v: float
    lower_limit_v: float


def get_standard_eye_mask(mask_name: str = "ITU-T STM-1 / OC-3") -> EyeMaskRegion:
    """Máscara normalizada estándar para pruebas de conformidad de transceptores."""
    # Polígono central hexagonal / diamante típico centrado en t=0, v=0
    # x en [-0.25, 0.25], y en [-0.35, 0.35]
    inner = [
        (-0.25, 0.0),
        (-0.15, 0.30),
        (0.15, 0.30),
        (0.25, 0.0),
        (0.15, -0.30),
        (-0.15, -0.30),
    ]
    return EyeMaskRegion(
        name=mask_name,
        inner_polygon_normalized=inner,
        upper_limit_v=1.85,
        lower_limit_v=-1.85,
    )


@dataclass(frozen=True)
class EyePersistenceData:
    """Matriz 2D de persistencia y métricas avanzadas de jitter y factor Q."""
    grid_width: int
    grid_height: int
    density_matrix: List[List[float]]  # Matriz normalizada [0.0, 1.0]
    time_axis: List[float]
    voltage_axis: List[float]
    eye_height: float
    eye_width: float
    jitter_rms_sec: float
    jitter_pp_sec: float
    q_factor: float
    equivalent_ber: float
    mask_violations_count: int
    mask_pass: bool


def generate_eye_persistence(
    traces: Sequence[Sequence[float]],
    t_trace: Sequence[float],
    t_sym: float = 1.0,
    mask: Optional[EyeMaskRegion] = None,
    grid_w: int = 120,
    grid_h: int = 90,
) -> EyePersistenceData:
    """Acumula las trazas temporales en un histograma 2D de persistencia y calcula métricas DSO."""
    if not traces or not t_trace:
        return EyePersistenceData(
            grid_width=grid_w,
            grid_height=grid_h,
            density_matrix=[[0.0] * grid_w for _ in range(grid_h)],
            time_axis=[],
            voltage_axis=[],
            eye_height=0.0,
            eye_width=0.0,
            jitter_rms_sec=0.0,
            jitter_pp_sec=0.0,
            q_factor=0.0,
            equivalent_ber=0.5,
            mask_violations_count=0,
            mask_pass=False,
        )

    min_t, max_t = min(t_trace), max(t_trace)
    all_vals = [v for tr in traces for v in tr]
    max_abs_v = max(1.2, max(abs(v) for v in all_vals) * 1.15) if all_vals else 1.5
    min_v, max_v = -max_abs_v, max_abs_v

    # Crear acumulador 2D
    counts = [[0 for _ in range(grid_w)] for _ in range(grid_h)]
    span_t = max(1e-9, max_t - min_t)
    span_v = max(1e-9, max_v - min_v)

    # 1. Rasterizar segmentos lineales de cada traza en el acumulador
    for tr in traces:
        for idx in range(len(t_trace) - 1):
            t1, t2 = t_trace[idx], t_trace[idx + 1]
            v1, v2 = tr[idx], tr[idx + 1]

            # Sub-muestreo interpolado
            sub_steps = 4
            for s in range(sub_steps):
                frac = float(s) / sub_steps
                t_sub = t1 + frac * (t2 - t1)
                v_sub = v1 + frac * (v2 - v1)

                col = int((t_sub - min_t) / span_t * (grid_w - 1))
                row = int((max_v - v_sub) / span_v * (grid_h - 1))
                col = max(0, min(grid_w - 1, col))
                row = max(0, min(grid_h - 1, row))
                counts[row][col] += 1

    # Normalizar densidad no linealmente (logarítmica / raíz para brillo realista)
    max_c = max(max(r) for r in counts) if counts else 1
    density = [[0.0] * grid_w for _ in range(grid_h)]
    if max_c > 0:
        for r in range(grid_h):
            for c in range(grid_w):
                # Escalado perceptual sqrt
                density[r][c] = math.sqrt(float(counts[r][c]) / float(max_c))

    time_axis = [min_t + c * span_t / float(grid_w - 1) for c in range(grid_w)]
    voltage_axis = [max_v - r * span_v / float(grid_h - 1) for r in range(grid_h)]

    # 2. Medición estadística del Factor Q en t = 0
    mid_idx = len(t_trace) // 2
    samples_at_zero = [tr[mid_idx] for tr in traces]
    upper_samples = [s for s in samples_at_zero if s > 0]
    lower_samples = [s for s in samples_at_zero if s <= 0]

    mu1 = sum(upper_samples) / max(1, len(upper_samples)) if upper_samples else 1.0
    mu0 = sum(lower_samples) / max(1, len(lower_samples)) if lower_samples else -1.0

    std1 = math.sqrt(sum((s - mu1) ** 2 for s in upper_samples) / max(1, len(upper_samples))) if len(upper_samples) > 1 else 0.05
    std0 = math.sqrt(sum((s - mu0) ** 2 for s in lower_samples) / max(1, len(lower_samples))) if len(lower_samples) > 1 else 0.05

    std1 = max(1e-4, std1)
    std0 = max(1e-4, std0)

    q_factor = max(0.0, (mu1 - mu0) / (std1 + std0))
    # BER equivalente = 0.5 * erfc(Q / sqrt(2))
    eq_ber = 0.5 * math.erfc(q_factor / math.sqrt(2.0))

    # Apertura vertical (Eye Height) = (mu1 - 3*sigma1) - (mu0 + 3*sigma0)
    eye_h = max(0.0, (mu1 - 2.5 * std1) - (mu0 + 2.5 * std0))

    # 3. Medición de Jitter en cruces por cero (Zero-Crossings) alrededor de t = -T/2 o +T/2
    zero_crossings_t: List[float] = []
    for tr in traces:
        for idx in range(len(t_trace) - 1):
            v1, v2 = tr[idx], tr[idx + 1]
            if (v1 <= 0.0 <= v2) or (v2 <= 0.0 <= v1):
                t1, t2 = t_trace[idx], t_trace[idx + 1]
                dv = v2 - v1
                if abs(dv) > 1e-9:
                    t_cross = t1 - v1 * (t2 - t1) / dv
                    # Nos centramos en los flancos cercanos a +- t_sym / 2
                    if abs(abs(t_cross) - 0.5 * t_sym) < 0.25 * t_sym:
                        zero_crossings_t.append(t_cross)

    # Medir jitter en torno al flanco izquierdo o derecho de forma separada
    left_cross = [t for t in zero_crossings_t if t < 0.0]
    right_cross = [t for t in zero_crossings_t if t > 0.0]

    edge = left_cross if len(left_cross) >= 4 else (right_cross if len(right_cross) >= 4 else [])
    if len(edge) >= 4:
        mean_cross = sum(edge) / len(edge)
        jitter_rms = math.sqrt(sum((t - mean_cross) ** 2 for t in edge) / len(edge))
        jitter_pp = max(edge) - min(edge)
    else:
        jitter_rms = 0.02 * t_sym
        jitter_pp = 0.06 * t_sym

    eye_w = max(0.1, t_sym - jitter_pp)

    # 4. Test de violación de máscara
    violations = 0
    if mask is not None:
        poly = mask.inner_polygon_normalized
        # Comprobar si algún punto de las trazas penetra el hexágono interior
        for tr in traces:
            for t_val, v_val in zip(t_trace, tr):
                # Normalizar a t / t_sym y v / max(mu1, 1.0)
                t_norm = t_val / t_sym
                v_norm = v_val / max(1e-6, mu1)

                # Point-in-polygon test (ray casting algorithm)
                inside = False
                n_pts = len(poly)
                j = n_pts - 1
                for i in range(n_pts):
                    xi, yi = poly[i]
                    xj, yj = poly[j]
                    if ((yi > v_norm) != (yj > v_norm)):
                        x_int = (xj - xi) * (v_norm - yi) / (yj - yi) + xi
                        if t_norm < x_int:
                            inside = not inside
                    j = i

                if inside:
                    violations += 1
                elif v_norm > mask.upper_limit_v or v_norm < mask.lower_limit_v:
                    violations += 1

    mask_pass = (violations == 0)

    return EyePersistenceData(
        grid_width=grid_w,
        grid_height=grid_h,
        density_matrix=density,
        time_axis=time_axis,
        voltage_axis=voltage_axis,
        eye_height=eye_h,
        eye_width=eye_w,
        jitter_rms_sec=jitter_rms,
        jitter_pp_sec=jitter_pp,
        q_factor=q_factor,
        equivalent_ber=eq_ber,
        mask_violations_count=violations,
        mask_pass=mask_pass,
    )


# ---------------------------------------------------------------------------
# 5. Simulación de Monte Carlo de BER e Intervalo de Confianza de Wilson
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MonteCarloResult:
    """Resultado empírico de Monte Carlo con fita de confianza de Wilson al 95%."""
    num_symbols: int
    num_bits: int
    symbol_errors: int
    bit_errors: int
    ser_emp: float
    ber_emp: float
    ber_ci_lower_95: float
    ber_ci_upper_95: float
    mapping: MappingScheme


def wilson_score_interval(errors: int, total_trials: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calcula el intervalo asintótico de confianza binomial de Wilson (Edwin B. Wilson, 1927)."""
    if total_trials <= 0:
        return 0.0, 1.0
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence debe estar en (0, 1)")
    z = NormalDist().inv_cdf(0.5 + confidence / 2.0)  # bilateral: 1.95996… para 95 %
    p = float(errors) / float(total_trials)
    n = float(total_trials)

    denominator = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denominator
    margin = (z * math.sqrt((p * (1.0 - p) / n) + (z * z) / (4.0 * n * n))) / denominator

    # en los extremos la cota es exacta (0 errores → 0, todos → 1), sin residuo de redondeo
    low = 0.0 if errors <= 0 else max(0.0, center - margin)
    high = 1.0 if errors >= total_trials else min(1.0, center + margin)
    return low, high


def simulate_monte_carlo_ber(
    kind_str: str,
    impairments: ChannelImpairments,
    mapping: MappingScheme = MappingScheme.GRAY,
    num_symbols: int = 5000,
    seed: Optional[int] = 42,
) -> MonteCarloResult:
    """Ejecuta una simulación de Monte Carlo completa de transmisión y demodulación."""
    rng = random.Random(seed)

    # Identificar constelación
    if kind_str == "256-QAM":
        const_pts = generate_qam256_points()
        bits_per_sym = 8
        is_qam = True
        grid_m = 16
        norm = 1.0 / math.sqrt(170.0)
    elif kind_str == "16-APSK":
        const_pts = generate_apsk16_points()
        bits_per_sym = 4
        is_qam = False
        grid_m = 0
        norm = 1.0
    elif kind_str == "64-QAM":
        # Generar 64-QAM rápido
        norm = 1.0 / math.sqrt(42.0)
        levels = [(-7.0 + 2.0 * k) * norm for k in range(8)]
        gray_3 = get_gray_code_table(3)
        nat_3 = [f"{k:03b}" for k in range(8)]
        const_pts = []
        s_idx = 0
        for r_idx, q_val in enumerate(levels):
            for c_idx, i_val in enumerate(levels):
                const_pts.append(
                    AdvancedConstellationPoint(
                        symbol_index=s_idx,
                        gray_bits=gray_3[c_idx] + gray_3[r_idx],
                        natural_bits=nat_3[c_idx] + nat_3[r_idx],
                        i=i_val,
                        q=q_val,
                    )
                )
                s_idx += 1
        bits_per_sym = 6
        is_qam = True
        grid_m = 8
    elif kind_str == "16-QAM":
        norm = 1.0 / math.sqrt(10.0)
        levels = [(-3.0 + 2.0 * k) * norm for k in range(4)]
        gray_2 = get_gray_code_table(2)
        nat_2 = [f"{k:02b}" for k in range(4)]
        const_pts = []
        s_idx = 0
        for r_idx, q_val in enumerate(levels):
            for c_idx, i_val in enumerate(levels):
                const_pts.append(
                    AdvancedConstellationPoint(
                        symbol_index=s_idx,
                        gray_bits=gray_2[c_idx] + gray_2[r_idx],
                        natural_bits=nat_2[c_idx] + nat_2[r_idx],
                        i=i_val,
                        q=q_val,
                    )
                )
                s_idx += 1
        bits_per_sym = 4
        is_qam = True
        grid_m = 4
    else:
        # Default QPSK
        c = 1.0 / math.sqrt(2.0)
        gray_2 = ["00", "01", "11", "10"]
        nat_2 = ["00", "01", "10", "11"]
        coords = [(c, c), (-c, c), (-c, -c), (c, -c)]
        const_pts = [
            AdvancedConstellationPoint(symbol_index=idx, gray_bits=gray_2[idx], natural_bits=nat_2[idx], i=coords[idx][0], q=coords[idx][1])
            for idx in range(4)
        ]
        bits_per_sym = 2
        is_qam = False
        grid_m = 2
        norm = c

    # Generar secuencia aleatoria de símbolos
    num_symbols = max(500, min(100000, num_symbols))
    tx_indices = [rng.randrange(len(const_pts)) for _ in range(num_symbols)]
    tx_coords = [(const_pts[idx].i, const_pts[idx].q) for idx in tx_indices]

    # Transmitir a través del canal deteriorado
    rx_coords = apply_channel_impairments(
        tx_coords,
        impairments,
        bits_per_symbol=bits_per_sym,
        seed=seed,
    )

    # Demodulación por Máxima Verosimilitud (Minimum Euclidean Distance Detector)
    sym_errors = 0
    bit_errors = 0

    use_gray = (mapping == MappingScheme.GRAY)

    for true_idx, (rx_i, rx_q) in zip(tx_indices, rx_coords):
        # Encontrar punto de constelación más cercano
        best_idx = 0
        min_dist_sq = 1e12

        # Búsqueda euclídea exacta
        for cand_idx, cand_pt in enumerate(const_pts):
            di = rx_i - cand_pt.i
            dq = rx_q - cand_pt.q
            dist_sq = di * di + dq * dq
            if dist_sq < min_dist_sq:
                min_dist_sq = dist_sq
                best_idx = cand_idx

        if best_idx != true_idx:
            sym_errors += 1
            # Contar diferencias de bits
            tx_bits_str = const_pts[true_idx].gray_bits if use_gray else const_pts[true_idx].natural_bits
            rx_bits_str = const_pts[best_idx].gray_bits if use_gray else const_pts[best_idx].natural_bits
            for b1, b2 in zip(tx_bits_str, rx_bits_str):
                if b1 != b2:
                    bit_errors += 1

    total_bits = num_symbols * bits_per_sym
    ser_emp = float(sym_errors) / float(num_symbols)
    ber_emp = float(bit_errors) / float(total_bits)

    ci_low, ci_high = wilson_score_interval(bit_errors, total_bits, confidence=0.95)

    return MonteCarloResult(
        num_symbols=num_symbols,
        num_bits=total_bits,
        symbol_errors=sym_errors,
        bit_errors=bit_errors,
        ser_emp=ser_emp,
        ber_emp=ber_emp,
        ber_ci_lower_95=ci_low,
        ber_ci_upper_95=ci_high,
        mapping=mapping,
    )
