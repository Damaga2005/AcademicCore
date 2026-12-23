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

from decimal import Decimal
from functools import lru_cache
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.circuits.math import make_context

from academic_core.domain.circuits.comms.constellation import (
    bpsk_constellation,
    mqam_constellation,
    mpsk_constellation,
    qpsk_constellation,
)
from academic_core.domain.circuits.certified import comms_metrics as _cr_comms
from academic_core.domain.circuits.comms.metrics import (
    ber_bfsk,
    ber_bpsk,
    ber_qpsk,
    q_function as _comms_q_function,
    shannon_limit_eb_n0 as _comms_shannon_limit,
    spectral_efficiency as _comms_spectral_efficiency,
)
from academic_core.domain.circuits.comms.pulse import raised_cosine as _comms_raised_cosine
from academic_core.domain.circuits.comms.pulse import root_raised_cosine as _comms_root_raised_cosine
from academic_core.domain.signals.conv import sinc
from academic_core.domain.signals.gray_ber import psk_ber, qam_ber


# ---------------------------------------------------------------------------
# Q-Function & Statistical Utilities
# ---------------------------------------------------------------------------

# q_func moved to gaussian_q.py (SIG-GAP-07); re-exported here for compatibility.
from academic_core.domain.signals.gaussian_q import q_func  # noqa: E402,F401
from academic_core.domain.signals.errors import require_member
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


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
    require_finite("generate_line_code_waveform", locals())
    require_member(code, LineCodeType, "code")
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
    require_finite("compute_line_code_psd", locals())
    require_member(code, LineCodeType, "code")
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


@fail_closed
def compute_line_code_psd_result(
    code: LineCodeType,
    f_vals: Sequence[float],
    rb: float = 1000.0,
    amplitude: float = 1.0,
) -> LineCodePSDResult:
    """PSD continua de ``compute_line_code_psd`` mas las lineas espectrales.

    Con bits equiprobables e independientes:
    - NRZ unipolar (0/A): media A/2 -> linea en f=0 de peso A^2/4.
    - RZ unipolar (pulso A de Tb/2): la parte periodica deja lineas de peso
      (A^2/16)*sinc^2(n/2) en n*Rb: f=0 y los multiplos impares de Rb, de
      donde se saca el reloj. Se dan las que caben en ``f_vals``, con f >= 0
      y el peso de cada lado por separado.
    - Codigos bipolares (media cero): sin lineas espectrales.
    """
    require_finite("compute_line_code_psd_result", locals())
    continuous = compute_line_code_psd(code, f_vals, rb=rb, amplitude=amplitude)
    lines: List[Tuple[float, float]] = []
    if code == LineCodeType.NRZ_UNIPOLAR:
        lines.append((0.0, amplitude ** 2 / 4.0))
    elif code == LineCodeType.RZ_UNIPOLAR:
        lines.append((0.0, amplitude ** 2 / 16.0))
        n = 1
        while n * rb <= max(f_vals, default=0.0) * (1 + 1e-12):
            lines.append((n * rb, amplitude ** 2 / 16.0 * sinc(n / 2.0) ** 2))
            n += 2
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

def _pulse_args(t, t_sym, alpha):
    t, t_sym, a = float(t), float(t_sym), float(alpha)
    if not (math.isfinite(t) and math.isfinite(t_sym)):
        raise ValueError("t y T han de ser finits.")
    if t_sym <= 0:
        raise ValueError("El temps de símbol T ha de ser estrictament positiu.")
    if not (0.0 <= a <= 1.0):
        raise ValueError("El roll-off alpha ha d'estar en [0, 1].")
    return t, t_sym, a


@lru_cache(maxsize=16384)
def _rc_cached(t: float, t_sym: float, alpha_c: float) -> float:
    # canonical engine on the exact binary value of each float (domain, delegation) ...
    _comms_raised_cosine(Decimal(t), Decimal(t_sym), Decimal(alpha_c))
    # ... and the correctly rounded value of the same formula (certified.comms_metrics, 2026-12-21)
    return _cr_comms.raised_cosine(t, t_sym, alpha_c)


@lru_cache(maxsize=16384)
def _rrc_cached(t: float, t_sym: float, alpha_c: float) -> float:
    _comms_root_raised_cosine(Decimal(t), Decimal(t_sym), Decimal(alpha_c))
    return _cr_comms.root_raised_cosine(t, t_sym, alpha_c)


@dataclass(frozen=True)
class RaisedCosineBandwidth:
    """Baseband bandwidth of a raised-cosine spectrum at symbol rate Rs."""

    symbol_rate_hz: float
    alpha: float
    bandwidth_hz: float  # (1 + alpha) Rs / 2
    nyquist_min_bandwidth_hz: float  # Rs / 2 (alpha = 0)
    symbol_period_s: float  # 1 / Rs


def raised_cosine_bandwidth(symbol_rate_hz: float, alpha: float) -> RaisedCosineBandwidth:
    """B = (1 + alpha) Rs / 2, B_min = Rs / 2, Ts = 1 / Rs (0 <= alpha <= 1).

    Added 2026-12-19 (SIG-GAP-03: the eye-diagram tab computed it by hand).
    """
    rs = float(symbol_rate_hz)
    a = float(alpha)
    if not math.isfinite(rs) or rs <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "symbol_rate_hz must be finite and > 0")
    if not math.isfinite(a) or not 0.0 <= a <= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "alpha must be in [0, 1]")
    return RaisedCosineBandwidth(rs, a, (1.0 + a) * rs / 2.0, rs / 2.0, 1.0 / rs)


def raised_cosine_pulse(t: float, t_sym: float, alpha: float) -> float:
    """Polso en Coseno Alzado p_RC(t), delegado al motor canónico comms.

    p(t) = sinc(t/T) * cos(pi*alpha*t/T) / (1 - (2*alpha*t/T)^2), con los
    limites cerrados en t=0 y en la singularidad |2*alpha*t/T|=1
    evaluados por `comms.pulse.raised_cosine` en Decimal, con la entrada
    convertida de forma exacta.  alpha fuera de [0, 1] o valores no finitos
    se rechazan (hasta el 2026-12-20 alpha se recortaba en silencio).
    """
    return _rc_cached(*_pulse_args(t, t_sym, alpha))


def root_raised_cosine_pulse(t: float, t_sym: float, alpha: float) -> float:
    """Polso en Arrel de Coseno Alzado p_RRC(t), delegado a comms (Decimal); mismo dominio que RC."""
    return _rrc_cached(*_pulse_args(t, t_sym, alpha))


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


@fail_closed
def generate_eye_diagram_traces(
    bits: Optional[Sequence[int]] = None,
    t_sym: float = 1.0,
    alpha: float = 0.35,
    samples_per_symbol: int = 32,
    num_traces: int = 36,
    pulse_type: str = "rc",
) -> EyeDiagramData:
    """Genera les traces superposades del Diagrama d'Ull en una finestra de 2*T_sym."""
    require_finite("generate_eye_diagram_traces", locals(), positive=("samples_per_symbol",))
    if bits is None or len(bits) < num_traces + 10:
        rng = random.Random(42)
        sim_bits = [rng.choice([-1.0, 1.0]) for _ in range(num_traces + 30)]
    else:
        sim_bits = [1.0 if b else -1.0 for b in bits]

    if pulse_type.lower() not in ("rc", "rrc"):
        raise SignalsError(SignalsStatus.INVALID, f"pulse_type desconocido: {pulse_type!r}")
    pulse_fn = raised_cosine_pulse if pulse_type.lower() == "rc" else root_raised_cosine_pulse

    # Finestra d'observació: de -T_sym a +T_sym (durada 2*T_sym)
    n_pts = 2 * samples_per_symbol + 1
    t_trace = [-t_sym + float(k) * (2.0 * t_sym) / (n_pts - 1) for k in range(n_pts)]

    # Sintetitzem el senyal transmès x(t) = sum_k a_k * p(t - k*T)
    # i tallem intervals de durada 2*T centrats a cada símbol k
    traces: List[List[float]] = []
    span_symbols = 4  # truncament del pols a +-4 símbols

    # Tabla de taps por offset (j = k-m): los mismos valores de pulso se
    # reutilizan en todas las trazas (antes: 9x65 evaluaciones Decimal por
    # traza). Matematicamente identico: p(j*T + dt) con j = k-m.
    taps_by_offset = [
        [pulse_fn(j * t_sym + dt, t_sym, alpha) for dt in t_trace]
        for j in range(-span_symbols, span_symbols + 1)
    ]
    for k in range(span_symbols, min(span_symbols + num_traces, len(sim_bits) - span_symbols)):
        trace = []
        for idx_dt, dt in enumerate(t_trace):
            y_val = 0.0
            for m in range(k - span_symbols, k + span_symbols + 1):
                y_val += sim_bits[m] * taps_by_offset[(k - m) + span_symbols][idx_dt]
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

    # Amplada de l'ull: del creuament per zero mes tarda abans del centre al
    # mes primerenc despres, mesurats a les traces (en unitats de t_sym).
    before, after = -t_sym, t_sym
    for tr in traces:
        for idx in range(n_pts - 1):
            if tr[idx] * tr[idx + 1] < 0:
                t0 = t_trace[idx] + (t_trace[idx + 1] - t_trace[idx]) * tr[idx] / (tr[idx] - tr[idx + 1])
                if t0 < 0:
                    before = max(before, t0)
                else:
                    after = min(after, t0)
    eye_w = (after - before) / t_sym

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


def _comms_constellation_for(kind: ModulationKind):
    """Geometria canonica comms (Decimal) para cada ModulationKind de signals."""
    if kind == ModulationKind.BPSK:
        return bpsk_constellation()
    if kind == ModulationKind.QPSK:
        return qpsk_constellation()
    if kind == ModulationKind.PSK8:
        return mpsk_constellation(8)
    if kind == ModulationKind.QAM16:
        return mqam_constellation(16)
    if kind == ModulationKind.QAM64:
        return mqam_constellation(64)
    raise ValueError(f"Modulacion no soportada: {kind!r}")


def get_constellation_ideal_points(kind: ModulationKind) -> List[ConstellationPoint]:
    """Puntos ideales I/Q delegados a la geometria canonica comms.

    El adaptador conserva la convencion de etiquetado Gray y el orden
    de indices historicos de SignalsLab (que difieren en signo BPSK y
    en la asignacion de bits QAM respecto a los sid de comms); las
    coordenadas proceden del motor Decimal de comms.
    """
    if kind == ModulationKind.BFSK:
        # BFSK no es una constelacion IQ en comms (son tonos FSK): se
        # conserva la representacion ortogonal historica de SignalsLab.
        return [
            ConstellationPoint(bits="0", symbol_index=0, i=1.0, q=0.0),
            ConstellationPoint(bits="1", symbol_index=1, i=0.0, q=1.0),
        ]
    con = _comms_constellation_for(kind)
    pts = list(con.points)
    if kind == ModulationKind.BPSK:
        # SignalsLab: bit 0 -> -1, bit 1 -> +1 (comms usa el signo opuesto por sid).
        neg = min(pts, key=lambda pt: float(pt.coordinate.re))
        pos = max(pts, key=lambda pt: float(pt.coordinate.re))
        return [
            ConstellationPoint(bits="0", symbol_index=0, i=float(neg.coordinate.re), q=float(neg.coordinate.im)),
            ConstellationPoint(bits="1", symbol_index=1, i=float(pos.coordinate.re), q=float(pos.coordinate.im)),
        ]
    if kind in (ModulationKind.QPSK, ModulationKind.PSK8):
        # comms ya usa Gray con el mismo orden sid que SignalsLab en QPSK/8-PSK.
        return [
            ConstellationPoint(
                bits="".join(str(b) for b in pt.label),
                symbol_index=pt.sid,
                i=float(pt.coordinate.re),
                q=float(pt.coordinate.im),
            )
            for pt in pts
        ]
    # QAM cuadrado: bits Gray por eje [I_gray, Q_gray], indice = fila*orden+columna.
    order = 16 if kind == ModulationKind.QAM16 else 64
    side = int(order ** 0.5)
    norm = math.sqrt(2.0 * (order - 1) / 3.0)  # sqrt(10) 16-QAM, sqrt(42) 64-QAM
    if order == 16:
        gray_axis = ["00", "01", "11", "10"]
    else:
        gray_axis = ["000", "001", "011", "010", "110", "111", "101", "100"]
    out: List[ConstellationPoint] = []
    for pt in pts:
        re = float(pt.coordinate.re)
        im = float(pt.coordinate.im)
        col = int(round((round(re * norm) + (side - 1)) / 2))
        row = int(round((round(im * norm) + (side - 1)) / 2))
        bits = gray_axis[col] + gray_axis[row]
        out.append(ConstellationPoint(bits=bits, symbol_index=row * side + col, i=re, q=im))
    out.sort(key=lambda p: p.symbol_index)
    return out


@fail_closed
def simulate_noisy_constellation(
    kind: ModulationKind,
    eb_n0_db: float,
    num_symbols: int = 500,
    phase_jitter_deg: float = 0.0,
    seed: Optional[int] = 42,
) -> List[Tuple[float, float]]:
    """Simula un núvol de símbols I/Q transmesos a través d'un canal AWGN."""
    require_finite("simulate_noisy_constellation", locals())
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

def ber_square_qam(M: int, eb_n0_db: float) -> float:
    """BER (Gray) of square M-QAM in AWGN with the same exact composition that
    ``compute_ber`` uses for 16/64-QAM: per-axis error
    p = 2 (1 - 1/sqrt(M)) Q(sqrt(3 k Eb/N0 / (M - 1))), P_S = 2p - p^2, BER = P_S / k.
    Added 2026-12-19 (SIG-GAP-03: was hand-written in the UI for 256-QAM)."""
    if isinstance(M, bool) or not isinstance(M, (int, float)) or not M >= 4:
        raise SignalsError(SignalsStatus.INVALID, "M must be a square power of two >= 4")
    root = int(round(math.sqrt(M)))
    if root * root != M or root & (root - 1):
        raise SignalsError(SignalsStatus.INVALID, "M must be a square power of two >= 4")
    if not math.isfinite(float(eb_n0_db)):
        raise SignalsError(SignalsStatus.INVALID, "eb_n0_db must be finite")
    k = int(round(math.log2(M)))
    lin = 10.0 ** (float(eb_n0_db) / 10.0)
    _comms_q_function(Decimal(math.sqrt(3.0 * k * lin / (M - 1))))  # canonical Q (domain, delegation)
    # correctly rounded value of the exact composition with x = 10^(dB/10) exact (2026-12-21)
    return _cr_comms.ber_square_qam(int(M), float(eb_n0_db))


_BITS_BY_NAME = {"BPSK": 1, "QPSK": 2, "8-PSK": 3, "16-QAM": 4, "64-QAM": 6, "256-QAM": 8,
                 "16-APSK": 4, "BFSK": 1}


def bits_per_symbol_by_name(name: str) -> int:
    """Bits per symbol of the modulations offered by the TRS tab."""
    try:
        return _BITS_BY_NAME[name]
    except KeyError as exc:
        raise SignalsError(SignalsStatus.INVALID, f"unknown modulation {name!r}") from exc


@engine_entry
def theoretical_ber_by_name(name: str, eb_n0_db: float) -> Optional[float]:
    """Analytic AWGN BER by display name; ``None`` when the engine has no
    closed form (16-APSK: use the Monte Carlo estimate instead of a factor)."""
    bits_per_symbol_by_name(name)
    if name == "256-QAM":
        return ber_square_qam(256, eb_n0_db)
    if name == "16-APSK":
        return None
    return compute_ber(ModulationKind(name), eb_n0_db)


def es_n0_db_from_eb_n0(eb_n0_db: float, bits_per_symbol: int) -> float:
    """Es/N0 [dB] = Eb/N0 [dB] + 10 log10(k)."""
    if int(bits_per_symbol) != bits_per_symbol or bits_per_symbol < 1:
        raise SignalsError(SignalsStatus.INVALID, "bits_per_symbol must be an integer >= 1")
    if not math.isfinite(float(eb_n0_db)):
        raise SignalsError(SignalsStatus.INVALID, "eb_n0_db must be finite")
    return _cr_comms.db_plus_log10(float(eb_n0_db), int(bits_per_symbol))  # correctly rounded


@engine_entry
def compute_ber(kind: ModulationKind, eb_n0_db: float) -> float:
    """BER exacta con etiquetas Gray y decision por el punto mas cercano.

    BPSK/QPSK/BFSK: formulas de `comms.metrics` (Decimal). 8-PSK y
    16/64-QAM: `gray_ber`, que suma los bits que cambian en cada region.
    Antes se usaba SER/log2(M), que con poca senal se queda corta (un
    20 % en 64-QAM a 4 dB).
    """
    require_member(kind, ModulationKind, "kind")
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)
    lin_d = Decimal(eb_n0_lin)  # exact binary value of the float
    # The canonical engine is called for the domain and the delegation contract; the value returned
    # is the correctly rounded BER of the exact definition, with x = 10^(dB/10) exact
    # (certified.comms_metrics.ber, 2026-12-21; the QAM constants are the exact 4/5 and 2/7).
    if kind == ModulationKind.BPSK:
        return float(ber_bpsk(lin_d).value)
    if kind == ModulationKind.QPSK:
        return float(ber_qpsk(lin_d).value)
    if kind == ModulationKind.BFSK:
        return float(ber_bfsk(lin_d).value)
    if kind == ModulationKind.PSK8:
        return psk_ber(8, eb_n0_lin)
    if kind == ModulationKind.QAM16:
        return qam_ber(16, eb_n0_lin)
    if kind == ModulationKind.QAM64:
        return qam_ber(64, eb_n0_lin)
    return 0.5


@engine_entry
def compute_ber_curve(
    kind: ModulationKind,
    eb_n0_range_db: Sequence[float],
) -> List[float]:
    """Curva BER completa sobre un rango Eb/N0 (delega en `compute_ber`)."""
    return [compute_ber(kind, val) for val in eb_n0_range_db]


@fail_closed
def shannon_spectral_efficiency(eb_n0_db: float, eta_guess: float = 1.0, max_iter: int = 15) -> float:
    """Eficiencia espectral de Shannon: raíz no trivial de eta = log2(1 + eta·Eb/N0).

    log2(1 + ·) y el límite ln 2 (−1.59 dB) son los de `comms.metrics` (`spectral_efficiency`,
    `shannon_limit_eb_n0`), en Decimal.  Si Eb/N0 <= ln 2 la única raíz es eta = 0.  Si no,
    g(eta) = eta − log2(1 + eta·x) es convexa, con g(0) = 0 y g' (0) < 0: Newton, desde un punto con
    g > 0 y g' > 0, baja de forma monótona hasta la raíz positiva, y se para cuando deja de bajar.
    Falla cerrado (SignalsError) si no converge.

    2026-12-21: antes era un punto fijo amortiguado con |Δeta| < 1e-5 por paso y 15 iteraciones; se paraba
    lejos de la raíz (error relativo del 0.1 % a 10 dB, del 34 % a −1 dB y del 451 % a −1.5 dB).
    ``eta_guess`` y ``max_iter`` se conservan sólo por compatibilidad de la API y no se usan.
    """
    require_finite("shannon_spectral_efficiency", locals())
    del eta_guess, max_iter
    if isinstance(eb_n0_db, bool) or not math.isfinite(float(eb_n0_db)):
        raise SignalsError(SignalsStatus.INVALID, "eb_n0_db must be finite")
    eb_n0_lin = 10.0 ** (float(eb_n0_db) / 10.0)
    ctx = make_context()
    x = Decimal(eb_n0_lin)  # exact binary value of the float
    ln2 = _comms_shannon_limit().value
    if x <= ln2:
        # x rounded to a double; the exact 10^(dB/10) decides (it may lie just above ln 2)
        return _cr_comms.shannon_efficiency(float(eb_n0_db))
    one = Decimal(1)

    def g(eta):
        return ctx.subtract(eta, _comms_spectral_efficiency(ctx.multiply(eta, x)).value)

    def dg(eta):
        return ctx.subtract(one, ctx.divide(x, ctx.multiply(ctx.add(one, ctx.multiply(eta, x)), ln2)))

    eta = one
    for _ in range(4096):  # g → +∞: doubling reaches g > 0, g' > 0 in a few steps
        if g(eta) > 0 and dg(eta) > 0:
            break
        eta = ctx.multiply(eta, Decimal(2))
    else:  # pragma: no cover - unreachable for finite x
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Shannon efficiency: no starting point")
    for _ in range(2000):
        step = ctx.divide(g(eta), dg(eta))
        nxt = ctx.subtract(eta, step)
        if nxt >= eta or step <= ctx.multiply(eta, Decimal("1e-48")):
            candidate = float(min(eta, nxt) if nxt > 0 else eta)
            # certified: the returned double is RN(η*) for the exact x = 10^(dB/10), proven by the
            # signs of g at the two rounding midpoints (certified.comms_metrics, 2026-12-21)
            return _cr_comms.shannon_efficiency(float(eb_n0_db), candidate)
        eta = nxt
    raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Shannon efficiency: Newton did not converge")


