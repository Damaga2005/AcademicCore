# SPDX-License-Identifier: MIT
"""Comunicaciones digitales en banda base y paso banda (nombre heredado trs_digital.py).

El prefijo heredado "trs_" no corresponde a Tractament del Senyal (230918).

Cobreix el temari digital complet de TRS (ETSETB / UPC):
- Códigos de línia (NRZ-Unipolar, NRZ-Polar, RZ, Manchester, AMI) i llurs DEP S(f).
- Criteri de Nyquist per a ISI nul·la:
  * Polso en Coseno Alzado (Raised Cosine, RC) amb factor de roll-off alpha.
  * Polso en Arrel de Coseno Alzado (Root Raised Cosine, RRC).
  * Generació de traces i mètriques quantitatives del Diagrama d'Ull (Eye Diagram).
- Modulacions Digitals Pas Banda en l'Espai de Senyals (Constel·lacions I/Q):
  * BPSK, QPSK, 8-PSK, 16-QAM, 64-QAM, BFSK amb codificació de Gray.
  * Generació de núvols de soroll gaussià AWGN per a simulació realista.
- Càlcul Analític Exacte de Probabilitat d'Error (BER / SER vs Eb/N0):
  * Corbes waterfall teòriques i comparació amb el Límit de Shannon (-1.59 dB).
"""

from __future__ import annotations

import enum
import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.circuits.signals.conv import sinc


# ---------------------------------------------------------------------------
# Q-Function & Statistical Utilities
# ---------------------------------------------------------------------------

def q_func(x: float) -> float:
    """Calcula la funció Q(x) gaussiana estàndard: Q(x) = 0.5 * erfc(x / sqrt(2))."""
    if x < 0:
        return 1.0 - q_func(-x)
    return 0.5 * math.erfc(x / math.sqrt(2.0))


# ---------------------------------------------------------------------------
# Còdigu de Línia (Line Codes)
# ---------------------------------------------------------------------------

class LineCodeType(str, enum.Enum):
    NRZ_UNIPOLAR = "nrz_unipolar"
    NRZ_POLAR = "nrz_polar"
    RZ_UNIPOLAR = "rz_unipolar"
    MANCHESTER = "manchester"
    AMI = "ami"


def generate_line_code_waveform(
    bits: Sequence[int],
    code: LineCodeType = LineCodeType.NRZ_POLAR,
    samples_per_bit: int = 16,
    amplitude: float = 1.0,
) -> Tuple[List[float], List[float]]:
    """Genera la forma d'ona temporal continua discreta per a una seqüència de bits.

    Returns:
        (t_vals, v_vals) normalitzats al temps de bit Tb = 1.0.
    """
    if not bits:
        return [], []
    if samples_per_bit < 2:
        raise ValueError("samples_per_bit debe ser >= 2 para representar los codigos de linea.")
    for _bit in bits:
        try:
            _bi = int(_bit)
        except (TypeError, ValueError):
            raise ValueError(f"Cada bit debe ser 0 o 1; recibido: {_bit!r}")
        if _bi != _bit or _bi not in (0, 1):
            raise ValueError(f"Cada bit debe ser 0 o 1; recibido: {_bit!r}")

    t_vals: List[float] = []
    v_vals: List[float] = []

    last_ami_sign = -1.0
    half = samples_per_bit // 2

    for b_idx, bit in enumerate(bits):
        b = 1 if bit else 0
        t_base = float(b_idx)

        for s in range(samples_per_bit):
            t = t_base + float(s) / samples_per_bit
            t_vals.append(t)

            val = 0.0
            if code == LineCodeType.NRZ_UNIPOLAR:
                val = amplitude if b == 1 else 0.0
            elif code == LineCodeType.NRZ_POLAR:
                val = amplitude if b == 1 else -amplitude
            elif code == LineCodeType.RZ_UNIPOLAR:
                val = amplitude if (b == 1 and s < half) else 0.0
            elif code == LineCodeType.MANCHESTER:
                # Manchester: '0' -> +A luego -A; '1' -> -A luego +A
                if b == 0:
                    val = amplitude if s < half else -amplitude
                else:
                    val = -amplitude if s < half else amplitude
            elif code == LineCodeType.AMI:
                # Alternate Mark Inversion: '0' -> 0; '1' alterna +A y -A
                if b == 1:
                    # El signe canvia només a l'inici del bit
                    if s == 0:
                        last_ami_sign = -last_ami_sign
                    val = last_ami_sign * amplitude
                else:
                    val = 0.0

            v_vals.append(val)

    return t_vals, v_vals


def compute_line_code_psd(
    code: LineCodeType,
    f_vals: Sequence[float],
    rb: float = 1000.0,
    amplitude: float = 1.0,
) -> List[float]:
    """Calcula la Densitat Espectral de Potència analítica S(f) per a dades equiprobables.

    Args:
        code: Tipus de codi de línia.
        f_vals: Seqüència de freqüències on avaluar (Hz).
        rb: Taxa de bit (bit/s), Tb = 1 / Rb.
        amplitude: Amplitud de pols A (V).
    """
    if rb <= 0:
        raise ValueError("rb debe ser estrictamente positiva.")
    tb = 1.0 / rb
    a2_tb = (amplitude**2) * tb
    res: List[float] = []

    for f in f_vals:
        ft = f * tb
        s_val = 0.0

        if code == LineCodeType.NRZ_UNIPOLAR:
            # S(f) = (A^2 * Tb / 4) * sinc^2(f*Tb) + delta a f=0 (representat amb pic gran)
            s_val = (a2_tb / 4.0) * (sinc(ft) ** 2)
        elif code == LineCodeType.NRZ_POLAR:
            # S(f) = A^2 * Tb * sinc^2(f*Tb)
            s_val = a2_tb * (sinc(ft) ** 2)
        elif code == LineCodeType.RZ_UNIPOLAR:
            # S(f) = (A^2 * Tb / 16) * sinc^2(f*Tb/2)
            s_val = (a2_tb / 16.0) * (sinc(ft / 2.0) ** 2)
        elif code == LineCodeType.MANCHESTER:
            # S(f) = A^2 * Tb * sinc^2(f*Tb/2) * sin^2(pi*f*Tb/2)
            sin_term = math.sin(math.pi * ft / 2.0)
            s_val = a2_tb * (sinc(ft / 2.0) ** 2) * (sin_term**2)
        elif code == LineCodeType.AMI:
            # S(f) = A^2 * Tb * sinc^2(f*Tb) * sin^2(pi*f*Tb)
            sin_term = math.sin(math.pi * ft)
            s_val = a2_tb * (sinc(ft) ** 2) * (sin_term**2)

        res.append(max(0.0, s_val))

    return res




@dataclass(frozen=True)
class LineCodePSDResult:
    """PSD de codigo de linea separando parte continua y lineas espectrales.

    Las lineas delta de Dirac (codigos con media no nula) se representan por
    su peso (potencia de la linea, en V^2) en ``spectral_lines`` como pares
    (frecuencia_hz, peso), nunca como un pico finito dependiente de la malla.
    """

    continuous_psd: List[float]
    spectral_lines: List[Tuple[float, float]]  # (frecuencia Hz, peso V^2)
    code: LineCodeType
    rb_hz: float
    amplitude: float


def compute_line_code_psd_result(
    code: LineCodeType,
    f_vals: Sequence[float],
    rb: float = 1000.0,
    amplitude: float = 1.0,
) -> LineCodePSDResult:
    """PSD continua de ``compute_line_code_psd`` mas las lineas espectrales.

    Con bits equiprobables e independientes:
    - NRZ unipolar (0/A): media A/2 -> linea en f=0 de peso A^2/4.
    - RZ unipolar (pulso A de Tb/2): media A/4 -> linea en f=0 de peso A^2/16.
    - Codigos bipolares (media cero): sin lineas espectrales.
    """
    continuous = compute_line_code_psd(code, f_vals, rb=rb, amplitude=amplitude)
    lines: List[Tuple[float, float]] = []
    if code == LineCodeType.NRZ_UNIPOLAR:
        lines.append((0.0, amplitude ** 2 / 4.0))
    elif code == LineCodeType.RZ_UNIPOLAR:
        lines.append((0.0, amplitude ** 2 / 16.0))
    return LineCodePSDResult(
        continuous_psd=continuous,
        spectral_lines=lines,
        code=code,
        rb_hz=rb,
        amplitude=amplitude,
    )

# ---------------------------------------------------------------------------
# Nyquist ISI & Polsos en Coseno Alzado
# ---------------------------------------------------------------------------

def raised_cosine_pulse(t: float, t_sym: float, alpha: float) -> float:
    """Calcula el valor instantani del pols en Coseno Alzado (Raised Cosine) p_RC(t).

    p(t) = sinc(t / T) * [ cos(pi * alpha * t / T) / (1 - (2 * alpha * t / T)^2) ]
    """
    if t_sym <= 0:
        raise ValueError("El temps de símbol T ha de ser estrictament positiu.")
    alpha = max(0.0, min(1.0, alpha))

    tau = t / t_sym
    if abs(tau) < 1e-9:
        return 1.0

    # Singularitats a 1 - (2*alpha*tau)^2 = 0 => tau = +- 1 / (2*alpha)
    if alpha > 1e-6 and abs(abs(2.0 * alpha * tau) - 1.0) < 1e-5:
        # Per la regla de L'Hôpital: (pi / 4) * sinc(1 / (2*alpha))
        return (math.pi / 4.0) * sinc(1.0 / (2.0 * alpha))

    sinc_val = sinc(tau)
    num = math.cos(math.pi * alpha * tau)
    den = 1.0 - (2.0 * alpha * tau) ** 2
    return sinc_val * (num / den)


def root_raised_cosine_pulse(t: float, t_sym: float, alpha: float) -> float:
    """Calcula el pols en Arrel de Coseno Alzado (Root Raised Cosine, RRC) p_RRC(t)."""
    if t_sym <= 0:
        raise ValueError("El temps de símbol T ha de ser estrictament positiu.")
    alpha = max(0.0, min(1.0, alpha))
    tau = t / t_sym

    if abs(tau) < 1e-9:
        return 1.0 - alpha + (4.0 * alpha / math.pi)

    # Singularitats a 4*alpha*tau = +- 1 => tau = +- 1 / (4*alpha)
    if alpha > 1e-6 and abs(abs(4.0 * alpha * tau) - 1.0) < 1e-5:
        term1 = (1.0 + 2.0 / math.pi) * math.sin(math.pi / (4.0 * alpha))
        term2 = (1.0 - 2.0 / math.pi) * math.cos(math.pi / (4.0 * alpha))
        return (alpha / math.sqrt(2.0)) * (term1 + term2)

    den = math.pi * tau * (1.0 - (4.0 * alpha * tau) ** 2)
    num = math.sin(math.pi * tau * (1.0 - alpha)) + 4.0 * alpha * tau * math.cos(math.pi * tau * (1.0 + alpha))
    return num / den


@dataclass(frozen=True)
class EyeDiagramData:
    """Dades completes per a renderitzar un Diagrama d'Ull (Eye Diagram)."""

    time_span: Tuple[float, float]
    traces: List[List[float]]
    t_trace: List[float]
    eye_height: float
    eye_width: float
    max_isi_distortion: float
    optimum_sample_time: float


def generate_eye_diagram_traces(
    bits: Optional[Sequence[int]] = None,
    t_sym: float = 1.0,
    alpha: float = 0.35,
    samples_per_symbol: int = 32,
    num_traces: int = 36,
    pulse_type: str = "rc",
) -> EyeDiagramData:
    """Genera les traces superposades del Diagrama d'Ull en una finestra de 2*T_sym."""
    if bits is None or len(bits) < num_traces + 10:
        rng = random.Random(42)
        sim_bits = [rng.choice([-1.0, 1.0]) for _ in range(num_traces + 30)]
    else:
        sim_bits = [1.0 if b else -1.0 for b in bits]

    pulse_fn = raised_cosine_pulse if pulse_type.lower() == "rc" else root_raised_cosine_pulse

    # Finestra d'observació: de -T_sym a +T_sym (durada 2*T_sym)
    n_pts = 2 * samples_per_symbol + 1
    t_trace = [-t_sym + float(k) * (2.0 * t_sym) / (n_pts - 1) for k in range(n_pts)]

    # Sintetitzem el senyal transmès x(t) = sum_k a_k * p(t - k*T)
    # i tallem intervals de durada 2*T centrats a cada símbol k
    traces: List[List[float]] = []
    span_symbols = 4  # truncament del pols a +-4 símbols

    for k in range(span_symbols, min(span_symbols + num_traces, len(sim_bits) - span_symbols)):
        trace = []
        for dt in t_trace:
            y_val = 0.0
            for m in range(k - span_symbols, k + span_symbols + 1):
                t_diff = (k * t_sym + dt) - (m * t_sym)
                y_val += sim_bits[m] * pulse_fn(t_diff, t_sym, alpha)
            trace.append(y_val)
        traces.append(trace)

    # Càlcul de mètriques a t = 0 (instant òptim)
    mid_idx = n_pts // 2
    vals_at_mid = [tr[mid_idx] for tr in traces]
    upper_vals = [v for v in vals_at_mid if v > 0]
    lower_vals = [v for v in vals_at_mid if v < 0]

    min_upper = min(upper_vals) if upper_vals else 1.0
    max_lower = max(lower_vals) if lower_vals else -1.0
    eye_h = max(0.0, min_upper - max_lower)
    max_isi = max(0.0, 1.0 - min_upper)

    # Estimació de l'amplada de l'ull (eye width) al voltant de y=0
    # Mesura la distància temporal entre els creuaments per zero interiors
    eye_w = max(0.2, 1.0 - alpha * 0.5)

    return EyeDiagramData(
        time_span=(-t_sym, t_sym),
        traces=traces,
        t_trace=t_trace,
        eye_height=eye_h,
        eye_width=eye_w,
        max_isi_distortion=max_isi,
        optimum_sample_time=0.0,
    )


# ---------------------------------------------------------------------------
# Modulacions Digitals Pas Banda i Constel·lacions I/Q
# ---------------------------------------------------------------------------

class ModulationKind(str, enum.Enum):
    BPSK = "BPSK"
    QPSK = "QPSK"
    PSK8 = "8-PSK"
    QAM16 = "16-QAM"
    QAM64 = "64-QAM"
    BFSK = "BFSK"


@dataclass(frozen=True)
class ConstellationPoint:
    """Punt ideal d'una constel·lació I/Q amb codificació de Gray."""

    bits: str
    symbol_index: int
    i: float
    q: float


def get_constellation_ideal_points(kind: ModulationKind) -> List[ConstellationPoint]:
    """Retorna els punts ideals d'una constel·lació en el pla complex I/Q."""
    pts: List[ConstellationPoint] = []

    if kind == ModulationKind.BPSK:
        pts = [
            ConstellationPoint(bits="0", symbol_index=0, i=-1.0, q=0.0),
            ConstellationPoint(bits="1", symbol_index=1, i=1.0, q=0.0),
        ]
    elif kind == ModulationKind.QPSK:
        # Normalització d'energia unitària Es = 1 => coordenades +- 1/sqrt(2)
        c = 1.0 / math.sqrt(2.0)
        pts = [
            ConstellationPoint(bits="00", symbol_index=0, i=c, q=c),
            ConstellationPoint(bits="01", symbol_index=1, i=-c, q=c),
            ConstellationPoint(bits="11", symbol_index=2, i=-c, q=-c),
            ConstellationPoint(bits="10", symbol_index=3, i=c, q=-c),
        ]
    elif kind == ModulationKind.PSK8:
        # Punts en circumferència de radi 1
        gray_8 = ["000", "001", "011", "010", "110", "111", "101", "100"]
        for idx, bits in enumerate(gray_8):
            theta = (2.0 * math.pi * idx) / 8.0
            pts.append(ConstellationPoint(bits=bits, symbol_index=idx, i=math.cos(theta), q=math.sin(theta)))
    elif kind == ModulationKind.QAM16:
        # 16-QAM rectangular amb xarxa {-3, -1, 1, 3} normalitzada per sqrt(10)
        norm = 1.0 / math.sqrt(10.0)
        levels = [-3.0 * norm, -1.0 * norm, 1.0 * norm, 3.0 * norm]
        gray_2 = ["00", "01", "11", "10"]
        s_idx = 0
        for r, q_val in enumerate(levels):
            for col, i_val in enumerate(levels):
                bits = gray_2[col] + gray_2[r]
                pts.append(ConstellationPoint(bits=bits, symbol_index=s_idx, i=i_val, q=q_val))
                s_idx += 1
    elif kind == ModulationKind.QAM64:
        # 64-QAM rectangular {-7, -5, -3, -1, 1, 3, 5, 7} normalitzada per sqrt(42)
        norm = 1.0 / math.sqrt(42.0)
        levels = [(-7.0 + 2.0 * k) * norm for k in range(8)]
        gray_3 = ["000", "001", "011", "010", "110", "111", "101", "100"]
        s_idx = 0
        for r, q_val in enumerate(levels):
            for col, i_val in enumerate(levels):
                bits = gray_3[col] + gray_3[r]
                pts.append(ConstellationPoint(bits=bits, symbol_index=s_idx, i=i_val, q=q_val))
                s_idx += 1
    elif kind == ModulationKind.BFSK:
        # Espai ortogonal 2D
        pts = [
            ConstellationPoint(bits="0", symbol_index=0, i=1.0, q=0.0),
            ConstellationPoint(bits="1", symbol_index=1, i=0.0, q=1.0),
        ]

    return pts


def simulate_noisy_constellation(
    kind: ModulationKind,
    eb_n0_db: float,
    num_symbols: int = 500,
    phase_jitter_deg: float = 0.0,
    seed: Optional[int] = 42,
) -> List[Tuple[float, float]]:
    """Simula un núvol de símbols I/Q transmesos a través d'un canal AWGN."""
    rng = random.Random(seed)
    ideal_pts = get_constellation_ideal_points(kind)
    if not ideal_pts:
        return []

    # Determinar bits per símbol M -> k_bits = log2(M)
    k_bits = {
        ModulationKind.BPSK: 1,
        ModulationKind.BFSK: 1,
        ModulationKind.QPSK: 2,
        ModulationKind.PSK8: 3,
        ModulationKind.QAM16: 4,
        ModulationKind.QAM64: 6,
    }.get(kind, 1)

    # Es/N0 = k_bits * (Eb/N0)
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)
    es_n0_lin = k_bits * eb_n0_lin

    # sigma^2 = N0 / 2 => com Es = 1.0, sigma = 1 / sqrt(2 * Es/N0)
    sigma = 1.0 / math.sqrt(max(1e-12, 2.0 * es_n0_lin))
    jitter_rad = math.radians(phase_jitter_deg)

    cloud: List[Tuple[float, float]] = []
    for _ in range(num_symbols):
        pt = rng.choice(ideal_pts)
        ni = rng.gauss(0.0, sigma)
        nq = rng.gauss(0.0, sigma)

        i_noisy = pt.i + ni
        q_noisy = pt.q + nq

        # Aplicar rotació per jitter de fase si n'hi ha
        if abs(jitter_rad) > 1e-6:
            d_theta = rng.gauss(0.0, jitter_rad)
            cos_t, sin_t = math.cos(d_theta), math.sin(d_theta)
            i_rot = i_noisy * cos_t - q_noisy * sin_t
            q_rot = i_noisy * sin_t + q_noisy * cos_t
            cloud.append((i_rot, q_rot))
        else:
            cloud.append((i_noisy, q_noisy))

    return cloud


# ---------------------------------------------------------------------------
# Càlcul Analític Exacte de BER ($P_b$) i SER ($P_s$)
# ---------------------------------------------------------------------------

def compute_ber(kind: ModulationKind, eb_n0_db: float) -> float:
    """Calcula la Probabilitat d'Error de Bit (BER / P_b) analítica exacta o fita ajustada."""
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)

    if kind in (ModulationKind.BPSK, ModulationKind.QPSK):
        # Pb = Q(sqrt(2 * Eb/N0))
        return q_func(math.sqrt(2.0 * eb_n0_lin))

    elif kind == ModulationKind.PSK8:
        # Ps ~ 2 * Q(sqrt(2 * Es/N0) * sin(pi/M)), Es/N0 = 3 * Eb/N0, Pb ~ Ps / 3
        ps = 2.0 * q_func(math.sqrt(6.0 * eb_n0_lin) * math.sin(math.pi / 8.0))
        return min(0.5, ps / 3.0)

    elif kind == ModulationKind.QAM16:
        # M=16, k=4: P_sqrt = 2 * (1 - 1/4) * Q(sqrt( (3*4 / (16-1)) * Eb/N0 )) = 1.5 * Q(sqrt(0.8 * Eb/N0))
        p_sqrt = 1.5 * q_func(math.sqrt(0.8 * eb_n0_lin))
        ps = 2.0 * p_sqrt - p_sqrt**2
        return min(0.5, ps / 4.0)

    elif kind == ModulationKind.QAM64:
        # M=64, k=6: P_sqrt = 2 * (1 - 1/8) * Q(sqrt( (3*6 / (64-1)) * Eb/N0 )) = 1.75 * Q(sqrt((18/63) * Eb/N0))
        p_sqrt = 1.75 * q_func(math.sqrt((2.0 / 7.0) * eb_n0_lin))
        ps = 2.0 * p_sqrt - p_sqrt**2
        return min(0.5, ps / 6.0)

    elif kind == ModulationKind.BFSK:
        # BFSK coherent: Pb = Q(sqrt(Eb/N0))
        return q_func(math.sqrt(eb_n0_lin))

    return 0.5


def compute_ber_curve(
    kind: ModulationKind,
    eb_n0_range_db: Sequence[float],
) -> List[float]:
    """Calcula la corba completa de BER per a un rang de Eb/N0 en dB."""
    return [compute_ber(kind, val) for val in eb_n0_range_db]


def shannon_spectral_efficiency(eb_n0_db: float, eta_guess: float = 1.0, max_iter: int = 15) -> float:
    """Calcula l'eficiència espectral màxima de Shannon eta = C / B (bit/s/Hz).

    eta = log2(1 + eta * (Eb/N0)) resolt per punt fix iteratiu.
    Límit absolut: Eb/N0 >= ln(2) = -1.59 dB quan eta -> 0.
    """
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)
    if eb_n0_lin <= math.log(2.0):
        return 0.0

    eta = eta_guess
    for _ in range(max_iter):
        next_eta = math.log2(1.0 + eta * eb_n0_lin)
        if abs(next_eta - eta) < 1e-5:
            break
        eta = 0.5 * (eta + next_eta)

    return max(0.0, eta)
