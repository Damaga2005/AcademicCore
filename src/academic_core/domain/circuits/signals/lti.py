"""LTI systems, property verifiers and canonical transfer functions (SS-1 to SS-4, SS-11).

Provides verification of Linearity, Time-Invariance, Causality, BIBO Stability,
and models for Echo, Reverberation, Inverse Canceler, Integrator and Moving Average.
"""

from __future__ import annotations

import cmath
import math
import random
from dataclasses import dataclass
from typing import Callable, List, Sequence as TypingSequence, Tuple

from academic_core.domain.circuits.mathlab.senales import ceros_eco, modulo_eco
from academic_core.domain.circuits.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind


# ---------------------------------------------------------------------------
# Property Verification
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SystemPropertiesReport:
    """Report on empirical system properties verification."""

    is_linear: bool
    is_time_invariant: bool
    is_causal: bool
    is_stable: bool
    linearity_error: float
    invariance_error: float
    counterexample_note: str = ""


def verify_discrete_system_properties(
    system_fn: Callable[[List[float]], List[float]],
    test_len: int = 40,
    seed: int = 20261016,
) -> SystemPropertiesReport:
    """Empirically test Linearity, Invariance, Causality and BIBO Stability."""
    rng = random.Random(seed)

    # 1. Linearity: T{a*x1 + b*x2} == a*T{x1} + b*T{x2}
    x1 = [rng.uniform(-2.0, 2.0) for _ in range(test_len)]
    x2 = [rng.uniform(-2.0, 2.0) for _ in range(test_len)]
    a = 1.75
    b = -0.85
    x_comb = [a * u + b * v for u, v in zip(x1, x2)]

    y1 = system_fn(x1)
    y2 = system_fn(x2)
    y_comb = system_fn(x_comb)

    lin_diff = 0.0
    for i in range(min(len(y_comb), len(y1), len(y2))):
        expected = a * y1[i] + b * y2[i]
        lin_diff = max(lin_diff, abs(y_comb[i] - expected))
    is_linear = lin_diff < 1e-5

    # 2. Time-Invariance: T{x[n - d]} == y[n - d]
    delay = 3
    x_delayed = [0.0] * delay + x1[:-delay]
    y_delayed = system_fn(x_delayed)
    expected_delayed = [0.0] * delay + y1[:-delay]

    inv_diff = 0.0
    for i in range(delay, min(len(y_delayed), len(expected_delayed))):
        inv_diff = max(inv_diff, abs(y_delayed[i] - expected_delayed[i]))
    is_invariant = inv_diff < 1e-5

    # 3. Causality: output at n <= n0 cannot change if x changes only for n > n0
    n0 = test_len // 2
    x_future = list(x1)
    for j in range(n0 + 1, test_len):
        x_future[j] += rng.uniform(5.0, 10.0)
    y_future = system_fn(x_future)

    causal_diff = 0.0
    for i in range(n0 + 1):
        causal_diff = max(causal_diff, abs(y1[i] - y_future[i]))
    is_causal = causal_diff < 1e-6

    # 4. Stability (BIBO): impulse response module summability
    delta_in = [1.0 if i == 0 else 0.0 for i in range(test_len)]
    h = system_fn(delta_in)
    sum_abs_h = sum(abs(v) for v in h)
    # Check if tail grows
    tail = h[test_len // 2 :]
    tail_max = max(abs(v) for v in tail) if tail else 0.0
    is_stable = (sum_abs_h < 1e6) and (tail_max < 1e4)

    note = ""
    if not is_linear:
        note += "Failed linearity. "
    if not is_invariant:
        note += "Failed time-invariance. "
    if not is_causal:
        note += "Failed causality. "
    if not is_stable:
        note += "Unbounded / BIBO unstable. "

    return SystemPropertiesReport(
        is_linear=is_linear,
        is_time_invariant=is_invariant,
        is_causal=is_causal,
        is_stable=is_stable,
        linearity_error=lin_diff,
        invariance_error=inv_diff,
        counterexample_note=note.strip(),
    )


# ---------------------------------------------------------------------------
# Canonical LTI Systems: Echo, Reverberator, and Inversion
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EchoFIR:
    """Discrete Echo FIR System: y[n] = x[n] + a * x[n - L].

    H(z) = 1 + a * z^{-L}.
    L zeros at |z| = |a|^(1/L), L poles at z = 0.
    """

    a: float
    L: int

    def __post_init__(self) -> None:
        if self.L <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Echo delay L must be positive")

    @property
    def is_stable(self) -> bool:
        return True  # FIR is always BIBO stable

    @property
    def zero_magnitude(self) -> float:
        if abs(self.a) < 1e-12:
            return 0.0
        return abs(self.a) ** (1.0 / self.L)

    def zeros(self) -> List[complex]:
        """Return the L zeros of H(z) = 1 + a*z^{-L} = 0."""
        if abs(self.a) < 1e-12:
            return []
        return ceros_eco(self.a, self.L)

    def freq_response(self, F: float) -> complex:
        """H(F) = 1 + a * e^{-j*2*pi*L*F}."""
        angle = -2.0 * math.pi * self.L * F
        return 1.0 + self.a * cmath.exp(complex(0.0, angle))

    def mag_squared(self, F: float) -> float:
        """|H(F)|^2 = 1 + a^2 + 2*a*cos(2*pi*L*F)."""
        return modulo_eco(self.a, self.L, F)

    def impulse_response(self, count: int = 150) -> Signal:
        """h[n] = delta[n] + a * delta[n - L]."""
        vals = [0.0] * count
        if count > 0:
            vals[0] = 1.0
        if self.L < count:
            vals[self.L] = float(self.a)
        axis = Axis(origin=0.0, step=1.0, count=count, unit="samples")
        return Signal(kind=SignalKind.DIGITAL, axis=axis, values=tuple(vals), name="h_echo")

    def process(self, x: TypingSequence[float]) -> List[float]:
        out = list(x)
        for n in range(self.L, len(x)):
            out[n] += self.a * x[n - self.L]
        return out


@dataclass(frozen=True)
class ReverberatorIIR:
    """Discrete Reverberator IIR System: y[n] = x[n] + a * y[n - L].

    H(z) = 1 / (1 - a * z^{-L}).
    Poles at |p| = |a|^(1/L). Stable if |a| < 1.
    """

    a: float
    L: int

    def __post_init__(self) -> None:
        if self.L <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Reverberation delay L must be positive")

    @property
    def is_stable(self) -> bool:
        return abs(self.a) < 1.0

    @property
    def pole_magnitude(self) -> float:
        return abs(self.a) ** (1.0 / self.L)

    def poles(self) -> List[complex]:
        """Return the L poles of H(z) = 1 / (1 - a*z^{-L})."""
        r = self.pole_magnitude
        base_angle = cmath.phase(complex(self.a, 0.0)) / self.L
        step = 2.0 * math.pi / self.L
        return [cmath.rect(r, base_angle + k * step) for k in range(self.L)]

    def zeros(self) -> List[complex]:
        """Ceros de H(z)=1/(1-a*z^-L): numerador constante => L ceros en z=0
        (misma convencion que TransferFunctionZ cuando N > M)."""
        return [complex(0.0, 0.0)] * self.L

    def freq_response(self, F: float) -> complex:
        """H(F) = 1 / (1 - a * e^{-j*2*pi*L*F})."""
        angle = -2.0 * math.pi * self.L * F
        denom = 1.0 - self.a * cmath.exp(complex(0.0, angle))
        if abs(denom) < 1e-12:
            raise SignalsError(SignalsStatus.DIVERGENT, "Poles lie on the unit circle at this frequency")
        return 1.0 / denom

    def mag_squared(self, F: float) -> float:
        """|H(F)|^2 = 1 / (1 + a^2 - 2*a*cos(2*pi*L*F))."""
        denom = 1.0 + self.a ** 2 - 2.0 * self.a * math.cos(2.0 * math.pi * self.L * F)
        if denom <= 0:
            raise SignalsError(SignalsStatus.DIVERGENT, "Pole on unit circle")
        return 1.0 / denom

    def impulse_response(self, count: int = 150) -> Signal:
        """h[n] = sum_{k=0}^infty a^k * delta[n - k*L]."""
        vals = [0.0] * count
        k = 0
        while k * self.L < count:
            vals[k * self.L] = float(self.a ** k)
            k += 1
        axis = Axis(origin=0.0, step=1.0, count=count, unit="samples")
        return Signal(kind=SignalKind.DIGITAL, axis=axis, values=tuple(vals), name="h_reverb")

    def process(self, x: TypingSequence[float]) -> List[float]:
        out = [0.0] * len(x)
        for n in range(len(x)):
            prev = out[n - self.L] if n >= self.L else 0.0
            out[n] = x[n] + self.a * prev
        return out


def make_inverse_canceler(
    a: float, L: int
) -> Tuple[EchoFIR, bool]:
    """Design inverse system to cancel reverberation/echo.

    Given reverberator with factor a and delay L, the exact causal inverse
    canceler is an EchoFIR with factor b = -a and delay M = L:
    H_tot(z) = (1 / (1 - a*z^{-L})) * (1 - a*z^{-L}) = 1.
    If |a| >= 1, the reverberator was unstable, so returns (canceler, False).
    """
    is_stable = abs(a) < 1.0
    canceler = EchoFIR(a=-a, L=L)
    return canceler, is_stable


def analyze_system_properties_from_tf(tf) -> SystemPropertiesReport:
    """Propiedades razonadas desde la función de transferencia (SS-3).

    A diferencia del verificador por muestreo (que no ejercita
    realimentaciones con retardo mayor que la ventana de prueba), aquí
    las propiedades se deducen de la estructura: linealidad e
    invarianza temporal por construcción LTI; causalidad de la
    propiedad (orden del numerador <= orden del denominador);
    estabilidad BIBO de los polos. `tf` es un TransferFunctionZ.
    """
    proper = tf.order_M <= tf.order_N
    stable = bool(tf.is_stable)
    notes = []
    if not proper:
        notes.append("No causal/propio: el numerador tiene mayor orden que el denominador (necesita adelantos).")
    if not stable:
        notes.append("Inestable: hay polos en o fuera del círculo unidad.")
    if proper and stable:
        notes.append("Lineal e invariante por construcción LTI; causal y estable por polos dentro del círculo unidad.")
    return SystemPropertiesReport(
        is_linear=True,
        is_time_invariant=True,
        is_causal=proper,
        is_stable=stable,
        linearity_error=0.0,
        invariance_error=0.0,
        counterexample_note=" ".join(notes),
    )