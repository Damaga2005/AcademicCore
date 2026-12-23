# SPDX-License-Identifier: MIT
"""Second-Order Sections (SOS / Biquad) Cascade, Group Delay, and Fixed-Point Analysis.

Provides professional-grade DSP tooling for digital filter implementation:
- BiquadSection & BiquadCascade: Pairing, ordering, and second-order section synthesis.
- Topologies: Direct Form I (DF1), Direct Form II (DF2), and Transposed Direct Form II (TDF2).
- Group Delay tau_g(w) and Phase Delay tau_p(w) with unwrapped phase.
- Fixed-Point coefficient quantization (Q15, Q31) and limit-cycle emulation.
- Production code generators: ARM Cortex-M CMSIS-DSP (arm_biquad_cascade_df1_f32),
  standalone pure C, Python (scipy.signal.sosfilt), and MATLAB.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple, Union

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.transfer_function import (
    find_polynomial_roots,
)
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class BiquadSection:
    """Second-Order Section (SOS) H_k(z) = (b0 + b1*z^-1 + b2*z^-2) / (1 + a1*z^-1 + a2*z^-2)."""

    b0: float
    b1: float
    b2: float
    a1: float
    a2: float

    @property
    def poles(self) -> Tuple[complex, complex]:
        """Compute the two poles of this section."""
        disc = self.a1 * self.a1 - 4.0 * self.a2
        sq = cmath.sqrt(disc)
        p1 = (-self.a1 + sq) / 2.0
        p2 = (-self.a1 - sq) / 2.0
        return (p1, p2)

    @property
    def zeros(self) -> Tuple[complex, complex]:
        """Compute the two zeros of this section."""
        if abs(self.b0) < 1e-15:
            # Degenerate first-order numerator
            if abs(self.b1) > 1e-15:
                return (-self.b2 / self.b1, complex(0.0, 0.0))
            return (complex(0.0, 0.0), complex(0.0, 0.0))
        disc = self.b1 * self.b1 - 4.0 * self.b0 * self.b2
        sq = cmath.sqrt(disc)
        z1 = (-self.b1 + sq) / (2.0 * self.b0)
        z2 = (-self.b1 - sq) / (2.0 * self.b0)
        return (z1, z2)

    @property
    def is_stable(self) -> bool:
        """Section is BIBO stable if both poles lie strictly inside |z| < 1."""
        p1, p2 = self.poles
        return abs(p1) < (1.0 - 1e-7) and abs(p2) < (1.0 - 1e-7)

    @property
    def q_factor(self) -> float:
        """Quality factor Q of the dominant pole pair."""
        p1, _ = self.poles
        mag = abs(p1)
        if mag >= 0.99999 or mag < 1e-4:
            return 0.5
        # Continuous equivalent mapping or discrete approximation
        # Q ~ 1 / (2 * (1 - r))
        return 1.0 / max(1e-4, 2.0 * (1.0 - mag))

    @property
    def natural_freq(self) -> float:
        """Normalized resonant frequency F0 in [0, 0.5]."""
        p1, _ = self.poles
        return abs(cmath.phase(p1)) / (2.0 * math.pi)

    @engine_entry
    def evaluate_z(self, z: complex) -> complex:
        """Evaluate H_k(z) at complex z."""
        return self._evaluate_z(z)

    def _evaluate_z(self, z: complex) -> complex:
        """:meth:`evaluate_z` without the entry checks, for the engine's own loops."""
        z_inv = 1.0 / z if abs(z) > 1e-15 else complex(1e15, 0.0)
        z_inv2 = z_inv * z_inv
        num = self.b0 + self.b1 * z_inv + self.b2 * z_inv2
        den = 1.0 + self.a1 * z_inv + self.a2 * z_inv2
        if abs(den) < 1e-15:
            return complex(float("inf"), 0.0)
        return num / den


@dataclass
class QuantizationReport:
    """Report detailing coefficient quantization effects and pole migration."""

    bits: int
    fractional_bits: int
    max_pole_drift: float
    is_stable_ideal: bool
    is_stable_quantized: bool
    limit_cycle_detected: bool
    limit_cycle_amplitude: float
    ideal_poles: List[complex]
    quantized_poles: List[complex]


@fail_closed
def polynomial_group_delay(coeffs: Sequence[float], w: float) -> float:
    """Exact group delay [samples] of C(z) = sum_k c_k z^-k at w [rad/sample].

    tau_C(w) = Re{ sum_k k c_k e^{-jwk} / C(e^{jw}) }. NaN where
    |C(e^{jw})| < 1e-12 * sum|c_k| (the phase is undefined at a zero).
    """
    require_finite("polynomial_group_delay", locals(), nonempty=("coeffs",))
    return _group_delay_at(coeffs, w)


def _group_delay_at(coeffs: Sequence[float], w: float) -> float:
    """:func:`polynomial_group_delay` for already validated arguments."""
    e = [cmath.exp(-1j * w * k) for k in range(len(coeffs))]
    c = sum(ck * ek for ck, ek in zip(coeffs, e))
    if abs(c) < 1e-12 * max(1.0, sum(abs(ck) for ck in coeffs)):
        return float("nan")
    return (sum(k * ck * ek for k, (ck, ek) in enumerate(zip(coeffs, e))) / c).real


class BiquadCascade:
    """Cascade of Second-Order Sections: H(z) = g * prod(H_k(z))."""

    def __init__(
        self,
        gain: float,
        sections: Sequence[BiquadSection],
        fm_hz: Optional[float] = None,
    ) -> None:
        self.gain = float(gain)
        self.sections = list(sections)
        self.fm_hz = fm_hz

    @property
    def num_sections(self) -> int:
        return len(self.sections)

    @property
    def total_order(self) -> int:
        return 2 * len(self.sections)

    @property
    def is_stable(self) -> bool:
        return all(s.is_stable for s in self.sections)

    @classmethod
    def from_poles_zeros(
        cls,
        poles: Sequence[complex],
        zeros: Sequence[complex],
        gain: float = 1.0,
        fm_hz: Optional[float] = None,
    ) -> BiquadCascade:
        """Synthesize an optimal cascaded Biquad representation from poles and zeros.

        Pairs complex-conjugate poles with closest zeros to minimize peak gain
        and orders sections by increasing Q-factor for optimal dynamic range.
        """
        require_finite("from_poles_zeros", locals())
        p_list = [complex(p) for p in poles]
        z_list = [complex(z) for z in zeros]

        # Group poles into conjugate pairs and real pairs
        p_pairs: List[Tuple[complex, complex]] = []
        p_used = [False] * len(p_list)

        for i in range(len(p_list)):
            if p_used[i]:
                continue
            p = p_list[i]
            # If imaginary part is notable, find conjugate
            if abs(p.imag) > 1e-5:
                conj_idx = None
                for j in range(i + 1, len(p_list)):
                    if not p_used[j] and abs(p_list[j] - p.conjugate()) < 1e-4:
                        conj_idx = j
                        break
                if conj_idx is not None:
                    p_pairs.append((p, p_list[conj_idx]))
                    p_used[i] = True
                    p_used[conj_idx] = True
                    continue

            # Real pole or unmatched
            pair_idx = None
            for j in range(i + 1, len(p_list)):
                if not p_used[j] and abs(p_list[j].imag) <= 1e-5:
                    pair_idx = j
                    break
            if pair_idx is not None:
                p_pairs.append((p, p_list[pair_idx]))
                p_used[i] = True
                p_used[pair_idx] = True
            else:
                # Lone real pole paired with 0.0
                p_pairs.append((p, complex(0.0, 0.0)))
                p_used[i] = True

        # Group zeros similarly
        z_pairs: List[Tuple[complex, complex]] = []
        z_used = [False] * len(z_list)

        for i in range(len(z_list)):
            if z_used[i]:
                continue
            z = z_list[i]
            if abs(z.imag) > 1e-5:
                conj_idx = None
                for j in range(i + 1, len(z_list)):
                    if not z_used[j] and abs(z_list[j] - z.conjugate()) < 1e-4:
                        conj_idx = j
                        break
                if conj_idx is not None:
                    z_pairs.append((z, z_list[conj_idx]))
                    z_used[i] = True
                    z_used[conj_idx] = True
                    continue

            pair_idx = None
            for j in range(i + 1, len(z_list)):
                if not z_used[j] and abs(z_list[j].imag) <= 1e-5:
                    pair_idx = j
                    break
            if pair_idx is not None:
                z_pairs.append((z, z_list[pair_idx]))
                z_used[i] = True
                z_used[pair_idx] = True
            else:
                z_pairs.append((z, complex(0.0, 0.0)))
                z_used[i] = True

        # Ensure equal number of zero pairs (pad with (0,0))
        while len(z_pairs) < len(p_pairs):
            z_pairs.append((complex(0.0, 0.0), complex(0.0, 0.0)))

        # Pair each pole pair with the zero pair closest in angle/radius
        sections: List[BiquadSection] = []
        z_paired = [False] * len(z_pairs)

        for p1, p2 in p_pairs:
            # Target center
            p_mean = (p1 + p2) / 2.0
            best_idx = -1
            best_dist = float("inf")
            for k in range(len(z_pairs)):
                if not z_paired[k]:
                    z1, z2 = z_pairs[k]
                    z_mean = (z1 + z2) / 2.0
                    d = abs(p_mean - z_mean)
                    if d < best_dist:
                        best_dist = d
                        best_idx = k

            if best_idx != -1:
                z_paired[best_idx] = True
                z1, z2 = z_pairs[best_idx]
            else:
                z1, z2 = complex(0.0, 0.0), complex(0.0, 0.0)

            # Denominator: (1 - p1*z^-1)(1 - p2*z^-1) = 1 - (p1+p2)*z^-1 + (p1*p2)*z^-2
            a1 = -(p1 + p2).real
            a2 = (p1 * p2).real

            # Numerator: (1 - z1*z^-1)(1 - z2*z^-1) = 1 - (z1+z2)*z^-1 + (z1*z2)*z^-2
            b0 = 1.0
            b1 = -(z1 + z2).real
            b2 = (z1 * z2).real

            sections.append(BiquadSection(b0=b0, b1=b1, b2=b2, a1=a1, a2=a2))

        # Zero pairs left without a pole pair (FIR, or more zeros than
        # poles) become all-zero sections (poles at the origin). Before
        # 2026-12-18 they were silently dropped: from_tf(b, [1]) returned an
        # empty cascade H(z) = gain (SIG-GAP-01, found by the group-delay plot).
        for k in range(len(z_pairs)):
            if not z_paired[k]:
                z1, z2 = z_pairs[k]
                sections.append(BiquadSection(b0=1.0, b1=-(z1 + z2).real, b2=(z1 * z2).real, a1=0.0, a2=0.0))

        # Order sections by increasing Q-factor for optimal SNR
        sections.sort(key=lambda s: s.q_factor)

        return cls(gain=gain, sections=sections, fm_hz=fm_hz)

    @classmethod
    def from_tf(
        cls,
        b: Sequence[Union[float, complex]],
        a: Sequence[Union[float, complex]],
        fm_hz: Optional[float] = None,
    ) -> BiquadCascade:
        """Synthesize BiquadCascade from canonical polynomial coefficients b and a."""
        require_finite("from_tf", locals())
        if len(a) == 0 or abs(a[0]) < 1e-15:
            raise SignalsError(SignalsStatus.INVALID, "Denominator a cannot be empty and a[0] != 0")
        a0 = float(a[0].real if isinstance(a[0], complex) else a[0])
        b_norm = [float(x.real if isinstance(x, complex) else x) / a0 for x in b]
        a_norm = [float(x.real if isinstance(x, complex) else x) / a0 for x in a]

        # Roots
        zeros = find_polynomial_roots(b_norm)
        poles = find_polynomial_roots(a_norm)
        gain = 1.0
        for x in b_norm:
            if abs(x) > 1e-15:
                gain = x
                break

        return cls.from_poles_zeros(poles, zeros, gain=gain, fm_hz=fm_hz)

    @engine_entry
    def evaluate_z(self, z: complex) -> complex:
        """Evaluate cascaded H(z) = g * prod(H_k(z))."""
        return self._evaluate_z(z)

    def _evaluate_z(self, z: complex) -> complex:
        """:meth:`evaluate_z` without the entry checks, for the engine's own loops."""
        res = complex(self.gain, 0.0)
        for s in self.sections:
            res *= s._evaluate_z(z)
        return res

    @engine_entry
    def frequency_response(
        self, num_points: int = 512, whole_circle: bool = False
    ) -> Tuple[List[float], List[float], List[float]]:
        """Calculate frequency response.

        Returns:
            (freqs_norm, mag_db, phase_deg)
        """
        if whole_circle:
            f_norm = [-0.5 + i / float(num_points - 1) for i in range(num_points)]
        else:
            f_norm = [i * 0.5 / float(num_points - 1) for i in range(num_points)]

        mag_db = []
        phase_deg = []
        for F in f_norm:
            w = 2.0 * math.pi * F
            z = cmath.rect(1.0, w)
            val = self._evaluate_z(z)
            m = abs(val)
            ph = cmath.phase(val)
            mag_db.append(20.0 * math.log10(max(1e-12, m)))
            phase_deg.append(math.degrees(ph))

        return f_norm, mag_db, phase_deg

    @fail_closed
    def group_delay(
        self, num_points: int = 512
    ) -> Tuple[List[float], List[float], List[float]]:
        """Compute unwrapped phase, Group Delay tau_g(F), and Phase Delay tau_p(F).

        Group delay is defined as tau_g(w) = -d(phi)/dw.
        In normalized frequency F = w / (2*pi), tau_g(F) = -(1 / 2*pi) * d(phi)/dF.

        Returns:
            (freqs_norm, group_delay_samples, phase_delay_samples)
        """
        require_finite("group_delay", locals(), positive=("num_points",))
        f_norm, unwrapped = self._unwrapped_phase(num_points)

        # Exact group delay (SIG-GAP-01, 2026-12-18): for a polynomial
        # C(z) = sum c_k z^-k, tau_C(w) = Re{ sum k c_k e^{-jwk} / C(e^{jw}) };
        # numerators add, denominators subtract. The former numerical
        # derivative of the unwrapped phase produced spikes at zeros on the
        # unit circle (a unit-circle zero contributes exactly 1/2 sample
        # everywhere except at its own frequency, where tau is undefined and
        # NaN is returned instead of a spurious finite value).
        group_delays = []
        phase_delays = []
        for i, F in enumerate(f_norm):
            w = 2.0 * math.pi * F
            tg = self._group_delay_sum(w)
            group_delays.append(tg)

            # Phase delay tau_p = -phi / w
            if abs(w) > 1e-6:
                tp = -unwrapped[i] / w
            else:
                tp = tg
            phase_delays.append(tp)

        return f_norm, group_delays, phase_delays

    def _group_delay_sum(self, w: float) -> float:
        tg = 0.0
        for sec in self.sections:
            tg += polynomial_group_delay((sec.b0, sec.b1, sec.b2), w) - polynomial_group_delay((1.0, sec.a1, sec.a2), w)
        return tg

    def _phase_delays(self, num_points: int) -> Tuple[List[float], List[float]]:
        """(F, tau_p): the group delay is only needed where w ~ 0."""
        f_norm, unwrapped = self._unwrapped_phase(num_points)
        out = []
        for i, F in enumerate(f_norm):
            w = 2.0 * math.pi * F
            out.append(-unwrapped[i] / w if abs(w) > 1e-6 else self._group_delay_sum(w))
        return f_norm, out

    def _unwrapped_phase(self, num_points: int) -> Tuple[List[float], List[float]]:
        f_norm = [i * 0.5 / float(num_points - 1) for i in range(num_points)]
        raw_phases = []
        for F in f_norm:
            w = 2.0 * math.pi * F
            z = cmath.rect(1.0, w)
            raw_phases.append(cmath.phase(self._evaluate_z(z)))

        # Unwrapping phase
        unwrapped = [raw_phases[0]]
        for i in range(1, len(raw_phases)):
            diff = raw_phases[i] - raw_phases[i - 1]
            # Wrap adjustments
            diff = (diff + math.pi) % (2.0 * math.pi) - math.pi
            unwrapped.append(unwrapped[-1] + diff)

        return f_norm, unwrapped

    @fail_closed
    def filter(
        self, x: Sequence[float], topology: str = "TDF2"
    ) -> List[float]:
        """Apply cascaded biquad filtering to input sequence x.

        Supported topologies:
        - 'TDF2': Transposed Direct Form II (Standard in DSP, numerically optimal)
        - 'DF1': Direct Form I (Four delay registers per biquad)
        - 'DF2': Direct Form II (Canonical two delay registers)
        """
        require_finite("filter", locals())
        top_up = topology.upper()
        if top_up not in ("TDF2", "DF1", "DF2"):
            raise SignalsError(SignalsStatus.INVALID, f"topology desconocida: {topology!r}")
        y = [v * self.gain for v in x]

        for s in self.sections:
            y_next = []
            if top_up == "DF1":
                # State: [x[n-1], x[n-2], y[n-1], y[n-2]]
                x1, x2, y1, y2 = 0.0, 0.0, 0.0, 0.0
                for x_n in y:
                    yn = s.b0 * x_n + s.b1 * x1 + s.b2 * x2 - s.a1 * y1 - s.a2 * y2
                    x2 = x1
                    x1 = x_n
                    y2 = y1
                    y1 = yn
                    y_next.append(yn)
            elif top_up == "DF2":
                # State: [w[n-1], w[n-2]]
                w1, w2 = 0.0, 0.0
                for x_n in y:
                    wn = x_n - s.a1 * w1 - s.a2 * w2
                    yn = s.b0 * wn + s.b1 * w1 + s.b2 * w2
                    w2 = w1
                    w1 = wn
                    y_next.append(yn)
            else:
                # Transposed Direct Form II (TDF2)
                # State: [d1, d2]
                d1, d2 = 0.0, 0.0
                for x_n in y:
                    yn = s.b0 * x_n + d1
                    d1 = s.b1 * x_n - s.a1 * yn + d2
                    d2 = s.b2 * x_n - s.a2 * yn
                    y_next.append(yn)
            y = y_next

        return y

    filter_signal = filter


@fail_closed
def group_delay(
    b: Sequence[float], a: Sequence[float], num_points: int = 128, fm_hz: Optional[float] = None
) -> Tuple[List[float], List[float], List[float]]:
    """Compute normalized frequencies, group delay in samples, and phase delay for rational transfer function B(z)/A(z)."""
    require_finite("group_delay", locals(), positive=("num_points",), nonempty=("b", "a"))
    cascade = BiquadCascade.from_tf(b=b, a=a, fm_hz=fm_hz)
    f_norm, phase_delays = cascade._phase_delays(num_points)
    # tau_g straight from B and A (no root finding): a multiple zero on the unit
    # circle factored numerically lands ~eps^(1/m) off the circle and would
    # give a huge finite spike at its frequency instead of NaN (SIG-GAP-01).
    b_r = [float(x.real if isinstance(x, complex) else x) for x in b]
    a_r = [float(x.real if isinstance(x, complex) else x) for x in a]
    # the public call validates the coefficients once; the rest reuse them
    group_delays = [(polynomial_group_delay if i == 0 else _group_delay_at)(b_r, 2.0 * math.pi * F)
                    - (polynomial_group_delay if i == 0 else _group_delay_at)(a_r, 2.0 * math.pi * F)
                    for i, F in enumerate(f_norm)]
    return f_norm, group_delays, phase_delays


# ---------------------------------------------------------------------------
# Fixed-Point Quantization & Limit-Cycle Engine
# ---------------------------------------------------------------------------

class FixedPointQuantizer:
    """Simulates B-bit integer / fixed-point coefficient and state quantization."""

    def __init__(self, bits: int = 16, fractional_bits: Optional[int] = None):
        """Format Q(bits, fractional_bits) in two's complement.

        SIG-GAP-07: the arithmetic is ``fixed_point_dsp.quantize_fixed_point``
        (one convention for SignalsLab and the future DigitalLab realisation).
        ``bits`` outside [4, 32] and unknown overflow modes are rejected; they
        were silently clamped / treated as wrap before.
        """
        from academic_core.domain.signals.fixed_point_dsp import FixedPointFormat

        if isinstance(bits, bool) or not isinstance(bits, int) or not 4 <= bits <= 32:
            raise ValueError("bits must be an integer in [4, 32]")
        self.bits = bits
        # For standard IIR biquad sections, denominator coefficients satisfy |a1| < 2.
        # Default fractional bits = bits - 2 ensures dynamic range [-2.0, 2.0) without clipping stable poles.
        self.fractional_bits = (
            fractional_bits if fractional_bits is not None else max(1, self.bits - 2)
        )
        self.format = FixedPointFormat(total_bits=self.bits, frac_bits=self.fractional_bits)
        self.scale = 2.0 ** self.fractional_bits
        self.max_int = self.format.max_code
        self.min_int = self.format.min_code

    def quantize_val(self, val: float, overflow_mode: str = "saturate") -> float:
        """Quantize to the B-bit format: round to nearest (ties to even), then
        saturate or wrap (``fixed_point_dsp.quantize_fixed_point``)."""
        from academic_core.domain.signals.fixed_point_dsp import quantize_fixed_point

        return quantize_fixed_point(val, self.format, rounding="nearest_even", overflow=overflow_mode).value

    def quantize_cascade(
        self, cascade: BiquadCascade, overflow_mode: str = "saturate"
    ) -> Tuple[BiquadCascade, QuantizationReport]:
        """Quantize all section coefficients and measure pole drift and stability."""
        q_sections: List[BiquadSection] = []
        ideal_poles: List[complex] = []
        quantized_poles: List[complex] = []
        max_drift = 0.0

        for s in cascade.sections:
            p1_id, p2_id = s.poles
            ideal_poles.extend([p1_id, p2_id])

            qb0 = self.quantize_val(s.b0, overflow_mode)
            qb1 = self.quantize_val(s.b1, overflow_mode)
            qb2 = self.quantize_val(s.b2, overflow_mode)
            qa1 = self.quantize_val(s.a1, overflow_mode)
            qa2 = self.quantize_val(s.a2, overflow_mode)

            qs = BiquadSection(b0=qb0, b1=qb1, b2=qb2, a1=qa1, a2=qa2)
            q_sections.append(qs)

            p1_q, p2_q = qs.poles
            quantized_poles.extend([p1_q, p2_q])

            # Measure drift
            d1 = abs(p1_id - p1_q)
            d2 = abs(p2_id - p2_q)
            max_drift = max(max_drift, d1, d2)

        q_gain = self.quantize_val(cascade.gain, overflow_mode)
        q_cascade = BiquadCascade(gain=q_gain, sections=q_sections, fm_hz=cascade.fm_hz)

        # Check limit cycles via zero-input impulse test
        lc_detected, lc_amp = self.simulate_zero_input_limit_cycle(q_cascade)

        report = QuantizationReport(
            bits=self.bits,
            fractional_bits=self.fractional_bits,
            max_pole_drift=max_drift,
            is_stable_ideal=cascade.is_stable,
            is_stable_quantized=q_cascade.is_stable,
            limit_cycle_detected=lc_detected,
            limit_cycle_amplitude=lc_amp,
            ideal_poles=ideal_poles,
            quantized_poles=quantized_poles,
        )

        return q_cascade, report

    @engine_entry
    def simulate_zero_input_limit_cycle(
        self, cascade: BiquadCascade, num_steps: int = 150
    ) -> Tuple[bool, float]:
        """Simulate autonomous oscillations (limit cycles) under quantized feedback."""
        # Initial excitation impulse x[0] = 0.8, then x[n] = 0
        x = [0.8] + [0.0] * (num_steps - 1)
        y = [self.quantize_val(v * cascade.gain) for v in x]

        for s in cascade.sections:
            d1, d2 = 0.0, 0.0
            y_next = []
            for x_n in y:
                yn = self.quantize_val(s.b0 * x_n + d1)
                d1 = self.quantize_val(s.b1 * x_n - s.a1 * yn + d2)
                d2 = self.quantize_val(s.b2 * x_n - s.a2 * yn)
                y_next.append(yn)
            y = y_next

        # Check last 30 samples for sustained non-zero oscillation
        tail = y[-30:]
        max_tail = max(abs(v) for v in tail)
        # Limit cycle is detected if energy does not decay to zero
        is_oscillating = max_tail > 1e-4 and any(abs(v) > 1e-4 for v in tail)
        return is_oscillating, max_tail


# ---------------------------------------------------------------------------
# Code Generators (CMSIS-DSP, Standalone C, Python, MATLAB)
# ---------------------------------------------------------------------------

class CodeGenerator:
    """Generates production-grade C, Python, and MATLAB code for Biquad filter cascades."""

    @staticmethod
    def generate_c_cmsis_dsp(cascade: BiquadCascade, filter_name: str = "biquad_filter") -> str:
        """Generate ARM Cortex-M CMSIS-DSP C header and implementation."""
        num_sec = cascade.num_sections
        num_decl = max(1, num_sec)
        coeff_lines = []
        for i, s in enumerate(cascade.sections):
            # CMSIS-DSP order: {b0, b1, b2, a1, a2} with a1, a2 negated in some versions,
            # or standard: {b0, b1, b2, -a1, -a2}
            coeff_lines.append(
                f"    /* Stage {i + 1} */ {s.b0:+.8f}f, {s.b1:+.8f}f, {s.b2:+.8f}f, {-s.a1:+.8f}f, {-s.a2:+.8f}f,"
            )
        coeffs_str = "\n".join(coeff_lines) if coeff_lines else "    0.0f, 0.0f, 0.0f, 0.0f, 0.0f"

        return f"""/* Auto-generated by AcademicCore SignalsLab (CMSIS-DSP Biquad Cascade) */
#ifndef {filter_name.upper()}_H_
#define {filter_name.upper()}_H_

#include "arm_math.h"

#define {filter_name.upper()}_NUM_STAGES {num_sec}
#define {filter_name.upper()}_GAIN {cascade.gain:.8f}f

static const float32_t {filter_name}_coeffs[{num_decl * 5}] = {{
{coeffs_str}
}};

static float32_t {filter_name}_state[{num_decl * 4}];
static arm_biquad_casd_df1_inst_f32 {filter_name}_inst;

static inline void {filter_name}_init(void) {{
    arm_biquad_cascade_df1_init_f32(&{filter_name}_inst, {filter_name.upper()}_NUM_STAGES, (float32_t *){filter_name}_coeffs, {filter_name}_state);
}}

static inline void {filter_name}_process(const float32_t *src, float32_t *dst, uint32_t blockSize) {{
    /* Apply overall gain then biquad cascade */
    arm_scale_f32(src, {filter_name.upper()}_GAIN, dst, blockSize);
    arm_biquad_cascade_df1_f32(&{filter_name}_inst, dst, dst, blockSize);
}}

#endif /* {filter_name.upper()}_H_ */
"""

    @staticmethod
    def generate_c_standalone(cascade: BiquadCascade, filter_name: str = "biquad_filter") -> str:
        """Generate zero-dependency standalone pure C code for Transposed Direct Form II."""
        num_sec = cascade.num_sections
        num_decl = max(1, num_sec)
        sec_inits = []
        for i, s in enumerate(cascade.sections):
            sec_inits.append(
                f"    {{{s.b0:+.8f}f, {s.b1:+.8f}f, {s.b2:+.8f}f, {s.a1:+.8f}f, {s.a2:+.8f}f, 0.0f, 0.0f}}"
            )
        inits_str = ",\n".join(sec_inits) if sec_inits else "    {0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f}"

        return f"""/* Auto-generated by AcademicCore SignalsLab (Standalone C Biquad TDF2) */
#ifndef {filter_name.upper()}_H_
#define {filter_name.upper()}_H_

#include <stddef.h>

typedef struct {{
    float b0, b1, b2;
    float a1, a2;
    float d1, d2; /* Delay state registers */
}} BiquadSection_t;

typedef struct {{
    float gain;
    size_t num_stages;
    BiquadSection_t stages[{num_decl}];
}} {filter_name}_t;

static inline void {filter_name}_reset({filter_name}_t *filter) {{
    filter->gain = {cascade.gain:.8f}f;
    filter->num_stages = {num_sec};
    BiquadSection_t defaults[{num_decl}] = {{
{inits_str}
    }};
    for (size_t i = 0; i < {num_sec}; i++) {{
        filter->stages[i] = defaults[i];
    }}
}}

static inline float {filter_name}_step({filter_name}_t *filter, float in_val) {{
    float x = in_val * filter->gain;
    for (size_t i = 0; i < filter->num_stages; i++) {{
        BiquadSection_t *s = &filter->stages[i];
        float y = s->b0 * x + s->d1;
        s->d1 = s->b1 * x - s->a1 * y + s->d2;
        s->d2 = s->b2 * x - s->a2 * y;
        x = y;
    }}
    return x;
}}

static inline void {filter_name}_process({filter_name}_t *filter, const float *in, float *out, size_t length) {{
    for (size_t k = 0; k < length; k++) {{
        out[k] = {filter_name}_step(filter, in[k]);
    }}
}}

#endif /* {filter_name.upper()}_H_ */
"""

    @staticmethod
    def generate_python_scipy(cascade: BiquadCascade) -> str:
        """Generate Python code using scipy.signal.sosfilt."""
        sos_rows = []
        for s in cascade.sections:
            sos_rows.append(f"    [{s.b0:.8e}, {s.b1:.8e}, {s.b2:.8e}, 1.0, {s.a1:.8e}, {s.a2:.8e}],")
        sos_str = "\n".join(sos_rows)

        return f"""# Auto-generated by AcademicCore SignalsLab
import numpy as np
from scipy import signal

# Second-Order Sections (SOS) matrix: [b0, b1, b2, a0, a1, a2]
sos = np.array([
{sos_str}
])
gain = {cascade.gain:.8e}

def apply_filter(x):
    \"\"\"Filter 1D array x using cascaded biquads.\"\"\"
    return signal.sosfilt(sos, x * gain)
"""

    @staticmethod
    def generate_matlab(cascade: BiquadCascade) -> str:
        """Generate MATLAB script with SOS matrix and freqz."""
        sos_rows = []
        for s in cascade.sections:
            sos_rows.append(f"    {s.b0:.8e} {s.b1:.8e} {s.b2:.8e} 1.0 {s.a1:.8e} {s.a2:.8e};")
        sos_str = "\n".join(sos_rows)

        return f"""% Auto-generated by AcademicCore SignalsLab
% Second-Order Sections (SOS) matrix [b0 b1 b2 a0 a1 a2]
SOS = [
{sos_str}
];
G = {cascade.gain:.8e};

% Visualize frequency response and pole-zero map
figure;
subplot(2,1,1);
[H, w] = freqz(SOS, 512);
plot(w/pi, 20*log10(abs(H)*G), 'LineWidth', 1.5);
grid on;
title('Biquad Cascade Magnitude Response');
xlabel('Normalized Frequency (\\times \\pi rad/sample)');
ylabel('Magnitude (dB)');

subplot(2,1,2);
grpdelay(SOS, 512);
grid on;
title('Group Delay');
"""
