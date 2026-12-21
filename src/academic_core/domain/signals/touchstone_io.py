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
from academic_core.domain.circuits.math import DecimalComplex as _DC
from academic_core.domain.circuits.rf import lines as _rf_lines
from academic_core.domain.signals.s_parameters import (
    SMatrix,
    _cx,
    _dc,
)
from academic_core.domain.signals.transmission_lines import (
    StubSolution,
    calculate_propagation_constant,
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
    """Broadband S-parameters of the single-stub matching network, as a true two-port.

    SIG-GAP-07: the network (stub at the node, then the line section d to the
    load) is built from Circuits' canonical engine:
    * the stub is ``rf.lines.input_impedance`` with a tagged short/open load;
    * the line section is ``rf.networks.line_abcd``;
    * the cascade is ``rf.networks.cascade_abcd``;
    * ``rf.sparams.abcd_to_s_generalized`` converts it with Kurokawa
      references Z0 at port 1 (generator) and Z_L at port 2 (load).

    Hence S11 is exactly the input reflection of the network terminated in
    Z_L, |S21|² is the transducer gain, and S12 and S22 are the network's own
    values.  The old presentation model (S21 = sqrt(1 − |Γ|²) with real phase,
    S22 = S11, 1e9 sentinels) is gone.  Each matrix carries
    ``z0_port2 = Z_L``.  ``export_touchstone_s2p`` renormalises to a single
    reference, giving the matching network's file.

    Exact limits, without sentinels:
    * a stub that presents an exact short in shunt (or an exact open in
      series) cuts the path, so S21 = S12 = 0 and S11 = −1 (or +1);
    * S22 is then the line section terminated in that short or open, seen
      from Z_L.
    """
    from academic_core.domain.circuits.rf import networks as _rf_net
    from academic_core.domain.circuits.rf import sparams as _rf_sp

    if isinstance(n_points, bool) or not isinstance(n_points, int) or n_points < 2:
        raise ValueError("n_points must be an integer >= 2")
    if topology not in ("shunt", "series"):
        raise ValueError("topology must be 'shunt' or 'series'")
    if stub_type not in ("short", "open"):
        raise ValueError("stub_type must be 'short' or 'open'")
    for name, v in (("f_start_hz", f_start_hz), ("f_stop_hz", f_stop_hz), ("vp", vp), ("z0", z0)):
        if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
            raise ValueError(f"{name} must be finite and > 0")
    zl = complex(z_load)
    if not (math.isfinite(zl.real) and math.isfinite(zl.imag)) or zl.real <= 0:
        raise ValueError("z_load must be finite with Re{Z_L} > 0 (power-wave reference at port 2)")
    step = (f_stop_hz - f_start_hz) / (n_points - 1)
    freqs: List[float] = [f_start_hz + i * step for i in range(n_points)]
    matrices: List[SMatrix] = []

    z0_dc, zl_dc = _dc(z0), _dc(zl)
    one, zero = _DC.one(), _DC.zero()
    stub_load = _rf_lines.load_short() if stub_type == "short" else _rf_lines.load_open()

    def _line(length_m: float, f: float):
        beta = calculate_propagation_constant(f_hz=f, vp=vp).imag
        return _rf_lines.LineZGamma(z0_dc, _rf_lines.PropagationConstant(Decimal(0), Decimal(float(beta))),
                                    Decimal(float(length_m)))

    def _kurokawa_reflection(load, zref):
        # Γ = b/a of a one-port seen from a Kurokawa reference zref, with the canonical power waves
        # (`rf.sparams.power_waves`, V = Z·I, I = 1); an open end (Z infinite) reflects Γ = 1.
        res = _rf_lines.input_impedance(load[0], load[1]) if isinstance(load, tuple) else load
        if res.status == "INFINITE":
            return 1 + 0j
        if res.status == "SINGULAR":
            raise ZeroDivisionError("canonical rf.lines: singular impedance")
        a_wave, b_wave = _rf_sp.power_waves(res.value, one, zref)
        return _cx(b_wave / a_wave)

    for f in freqs:
        stub = _rf_lines.input_impedance(_line(solution.stub_length_m, f), stub_load)
        if stub.status == "SINGULAR":
            raise ZeroDivisionError("canonical rf.lines: singular stub impedance")
        line = _line(solution.distance_m, f)
        cut_short = topology == "shunt" and stub.status == "FINITE" and stub.value.is_zero_exact()
        cut_open = topology == "series" and stub.status == "INFINITE"
        if cut_short or cut_open:
            end = _rf_lines.load_short() if cut_short else _rf_lines.load_open()
            s22 = _kurokawa_reflection((line, end), zl_dc)
            g1 = -1 + 0j if cut_short else 1 + 0j
            matrices.append(SMatrix(s11=g1, s21=0j, s12=0j, s22=s22, z0=z0, z0_port2=zl))
            continue
        if topology == "shunt":
            y = zero if stub.status == "INFINITE" else one / stub.value
            element = _rf_net.make_abcd(one, zero, y, one)
        else:
            element = _rf_net.make_abcd(one, stub.value, zero, one)
        network = _rf_net.cascade_abcd((element, _rf_net.line_abcd(line)))
        gs = _rf_sp.abcd_to_s_generalized(network, z0_dc, zl_dc)
        matrices.append(SMatrix(s11=_cx(gs.s11), s21=_cx(gs.s21), s12=_cx(gs.s12), s22=_cx(gs.s22),
                                z0=z0, z0_port2=zl))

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
    # SIG-GAP-07: Touchstone v1 has one real reference for every port.
    # Matrices at another Z0, or with a per-port reference such as the stub
    # sweep (port 2 = Z_L), are renormalised to r_ref by the canonical engine.
    # Before, the file was labelled R r_ref whatever the matrices' reference was.
    norm = [m if (not m.mixed_reference and float(m.z0) == float(r_ref)) else m.renormalized(float(r_ref))
            for m in sweep.s_matrices]
    def _txt(z: complex) -> _DC:  # serialisation: shortest round-trip text, not a computation
        return _DC(Decimal(repr(z.real)), Decimal(repr(z.imag)))

    matrices = tuple(
        ((_txt(m.s11), _txt(m.s12)), (_txt(m.s21), _txt(m.s22)))
        for m in norm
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


