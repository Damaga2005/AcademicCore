"""Barridos S y E/S Touchstone delegados en el motor canonico de Circuitos."""
from __future__ import annotations
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import List, Tuple
from academic_core.domain.circuits.circuits.touchstone import (
    RedTouchstone,
    a_parametros_s,
    escribe_touchstone,
    lee_touchstone,
)
from academic_core.domain.circuits.signals.s_parameters import (
    SMatrix,
    _cx,
    _dc,
)
from academic_core.domain.circuits.signals.transmission_lines import (
    StubSolution,
    calculate_propagation_constant,
    input_impedance_line,
)

# ---------------------------------------------------------------------------
# 4. Multi-Frequency S-Parameter Sweep
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SParameterSweep:
    """Frequency sweep of 2-port S-parameters across multiple frequency points."""

    frequencies_hz: List[float]
    s_matrices: List[SMatrix]

    @property
    def s11_db(self) -> List[float]:
        """S11 return loss magnitude in dB (-20*log10(|S11|))."""
        return [m.return_loss_port1_db for m in self.s_matrices]

    @property
    def s11_forward_db(self) -> List[float]:
        """S11 magnitude in standard dB (20*log10(|S11|), usually negative)."""
        return [20.0 * math.log10(max(1e-6, abs(m.s11))) for m in self.s_matrices]

    @property
    def s21_db(self) -> List[float]:
        """S21 transmission in dB (20*log10(|S21|))."""
        return [m.forward_gain_db for m in self.s_matrices]

    @property
    def s12_db(self) -> List[float]:
        """S12 reverse transmission in dB."""
        return [20.0 * math.log10(max(1e-6, abs(m.s12))) for m in self.s_matrices]

    @property
    def s22_db(self) -> List[float]:
        """S22 magnitude in standard dB."""
        return [20.0 * math.log10(max(1e-6, abs(m.s22))) for m in self.s_matrices]

    @property
    def s11_complex(self) -> List[complex]:
        return [m.s11 for m in self.s_matrices]

    @property
    def s21_complex(self) -> List[complex]:
        return [m.s21 for m in self.s_matrices]

    def min_s11(self) -> Tuple[float, float]:
        """Find minimum S11 in dB (best match resonance dip) and its frequency in Hz."""
        if not self.s_matrices:
            return 0.0, 0.0
        best_f = self.frequencies_hz[0]
        best_s11 = 0.0
        min_val = 1e9
        for f, m in zip(self.frequencies_hz, self.s_matrices):
            val = 20.0 * math.log10(max(1e-6, abs(m.s11)))
            if val < min_val:
                min_val = val
                best_f = f
                best_s11 = val
        return best_f, best_s11

    def bandwidth_below_threshold(self, threshold_db: float = -10.0) -> Tuple[float, float, float]:
        """Find frequency band (f_low, f_high, bandwidth) where S11 <= threshold_db.

        Default -10 dB corresponds to VSWR <= 1.92 (industry standard match).
        """
        f_in: List[float] = []
        for f, m in zip(self.frequencies_hz, self.s_matrices):
            val = 20.0 * math.log10(max(1e-6, abs(m.s11)))
            if val <= threshold_db:
                f_in.append(f)
        if not f_in:
            return 0.0, 0.0, 0.0
        flow = min(f_in)
        fhigh = max(f_in)
        return flow, fhigh, fhigh - flow


def simulate_stub_matched_network(
    f_start_hz: float,
    f_stop_hz: float,
    n_points: int,
    z_load: complex,
    z0: float,
    vp: float,
    solution: StubSolution,
    topology: str = "shunt",
    stub_type: str = "short",
) -> SParameterSweep:
    """Simulate complete broadband frequency response of single-stub matched network."""
    if n_points < 2:
        n_points = 2
    step = (f_stop_hz - f_start_hz) / (n_points - 1)
    freqs: List[float] = [f_start_hz + i * step for i in range(n_points)]
    matrices: List[SMatrix] = []

    d_m = solution.distance_m
    l_m = solution.stub_length_m

    for f in freqs:
        gamma_prop = calculate_propagation_constant(f_hz=f, vp=vp)
        z_line = input_impedance_line(z_load=z_load, z0=z0, gamma_prop=gamma_prop, distance_m=d_m)

        lam_f = vp / f
        beta_f = 2.0 * math.pi / lam_f
        bl_f = beta_f * l_m
        tan_bl = math.tan(bl_f)

        if topology == "shunt":
            y_line = 1.0 / z_line if abs(z_line) > 1e-12 else complex(1e9, 0.0)
            if stub_type == "short":
                y_stub = complex(0.0, -1.0 / (z0 * tan_bl)) if abs(tan_bl) > 1e-12 else complex(0.0, -1e9)
            else:  # open
                y_stub = complex(0.0, tan_bl / z0)
            y_in = y_line + y_stub
            z_in = 1.0 / y_in if abs(y_in) > 1e-12 else complex(1e9, 0.0)
        else:  # series
            if stub_type == "short":
                z_stub = complex(0.0, z0 * tan_bl)
            else:  # open
                z_stub = complex(0.0, -z0 / tan_bl) if abs(tan_bl) > 1e-12 else complex(0.0, -1e9)
            z_in = z_line + z_stub

        # Overall reflection coefficient looking into the matched network
        den_g = z_in + z0
        gamma_in = (z_in - z0) / den_g if abs(den_g) > 1e-12 else complex(1.0, 0.0)

        # Forward transmission into matched load: S21_total
        p_trans = max(0.0, 1.0 - abs(gamma_in)**2)
        s21_eff = complex(math.sqrt(p_trans), 0.0)

        mat = SMatrix(
            s11=gamma_in,
            s21=s21_eff,
            s12=s21_eff,
            s22=gamma_in,
            z0=z0,
        )
        matrices.append(mat)

    return SParameterSweep(frequencies_hz=freqs, s_matrices=matrices)


# ---------------------------------------------------------------------------
# 5. Touchstone v1.1 (.s2p) Parser and Exporter
# ---------------------------------------------------------------------------

def parse_touchstone_s2p(content: str) -> SParameterSweep:
    """Parsea Touchstone 2 puertos delegando en el motor canonico de Circuitos.

    `circuits.touchstone.lee_touchstone` (Decimal, v1/v2) con conversion
    a parametros S si el fichero trae Y/Z/H/G. Las frecuencias deben ser
    estrictamente crecientes (contrato canonico); los errores se
    traducen a ValueError conservando el contrato historico de esta API.
    """
    try:
        red = lee_touchstone(content, puertos=2)
        if red.parametro != "S":
            red = a_parametros_s(red)
    except Exception as exc:
        raise ValueError(str(exc)) from exc
    freqs = [float(f) for f in red.frecuencias]
    mats: List[SMatrix] = []
    z0 = float(red.z0[0]) if red.z0 else 50.0
    for m in red.matrices:
        mats.append(SMatrix(s11=_cx(m[0][0]), s21=_cx(m[1][0]), s12=_cx(m[0][1]), s22=_cx(m[1][1]), z0=z0))
    return SParameterSweep(frequencies_hz=freqs, s_matrices=mats)


def export_touchstone_s2p(
    sweep: SParameterSweep,
    freq_unit: str = "GHZ",
    format_type: str = "DB",
    r_ref: float = 50.0,
    comment_header: str = "",
) -> str:
    """Exporta Touchstone v1 delegando el cuerpo en el motor canonico.

    `circuits.touchstone.escribe_touchstone` genera las lineas de datos;
    la linea de opciones se reemite en el formato historico en mayusculas
    de esta API (`# GHZ S DB R 50.0`). Unidades/formatos invalidos caen
    a GHZ/DB como en el contrato historico.
    """
    freq_unit_u = str(freq_unit).upper().strip()
    if freq_unit_u not in ("HZ", "KHZ", "MHZ", "GHZ"):
        freq_unit_u = "GHZ"
    format_u = str(format_type).upper().strip()
    if format_u not in ("DB", "MA", "RI"):
        format_u = "DB"
    if not sweep.frequencies_hz or len(sweep.frequencies_hz) != len(sweep.s_matrices):
        raise ValueError("El barrido necesita frecuencias y matrices alineados no vacios.")
    r_d = Decimal(str(r_ref))
    matrices = tuple(
        ((_dc(m.s11), _dc(m.s12)), (_dc(m.s21), _dc(m.s22)))
        for m in sweep.s_matrices
    )
    red = RedTouchstone(
        puertos=2,
        frecuencias=tuple(Decimal(str(f)) for f in sweep.frequencies_hz),
        matrices=matrices,
        z0=(r_d, r_d),
    )
    comentarios = tuple(c for c in str(comment_header).splitlines() if c.strip()) if comment_header else ()
    text = escribe_touchstone(red, unidad=freq_unit_u, formato=format_u, version=1, comentarios=comentarios)
    out_lines: List[str] = []
    for line in text.splitlines():
        if line.startswith("#"):
            out_lines.append(f"# {freq_unit_u} S {format_u} R {r_ref:.1f}")
        else:
            out_lines.append(line)
    return chr(10).join(out_lines) + chr(10)


