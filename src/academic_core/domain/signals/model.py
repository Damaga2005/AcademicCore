"""Core data models for Signals and Systems.

Includes Signal with arbitrary origin (n0/t0), Axis, and mathematical properties:
energy, power, mean, RMS, symmetries, transformations (shift, reflect, scale).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple, Union

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


class SignalKind(str, Enum):
    """Classification of signal representation."""

    DIGITAL = "DIGITAL"
    ANALOG_MODEL = "ANALOG_MODEL"
    ANALOG_EXACT = "ANALOG_EXACT"


@dataclass(frozen=True)
class Axis:
    """Represents the independent axis (time or discrete sample index).

    Supports arbitrary origins (negative or positive), step size and count.
    """

    origin: float
    step: float
    count: int
    unit: str = "samples"

    def __post_init__(self) -> None:
        if self.count < 0:
            raise SignalsError(SignalsStatus.INVALID, "Axis count must be non-negative")
        if self.step <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Axis step must be positive")

    @property
    def start(self) -> float:
        return self.origin

    @property
    def end(self) -> float:
        if self.count == 0:
            return self.origin
        return self.origin + (self.count - 1) * self.step

    def points(self) -> List[float]:
        return [self.origin + i * self.step for i in range(self.count)]

    def index_of(self, val: float, tol: float = 1e-6) -> Optional[int]:
        """Return the integer index corresponding to val, or None if outside/unaligned."""
        require_finite("index_of", locals())
        if self.count == 0:
            return None
        diff = (val - self.origin) / self.step
        idx = round(diff)
        if 0 <= idx < self.count and abs(diff - idx) < tol:
            return idx
        return None


@dataclass(frozen=True)
class Signal:
    """Immutable discrete or sampled continuous signal with explicit axis and origin."""

    kind: SignalKind
    axis: Axis
    values: Tuple[Union[float, complex], ...]
    fm: Optional[float] = None
    unit: str = "V"
    name: str = "signal"

    def __post_init__(self) -> None:
        if len(self.values) != self.axis.count:
            raise SignalsError(
                SignalsStatus.DIMENSION_MISMATCH,
                f"Values length ({len(self.values)}) does not match axis count ({self.axis.count})",
            )
        if self.fm is not None and self.fm <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Sampling frequency fm must be > 0")

    def __len__(self) -> int:
        return self.axis.count

    @property
    def is_real(self) -> bool:
        return not any(isinstance(v, complex) and abs(v.imag) > 1e-12 for v in self.values)

    def mean(self) -> float | complex:
        """Arithmetic mean mx."""
        if len(self.values) == 0:
            return 0.0
        s = sum(self.values)
        res = s / len(self.values)
        if self.is_real:
            return float(res.real if isinstance(res, complex) else res)
        return complex(res)

    def energy(self) -> float:
        """Energy Ex = sum(|x|^2) for digital, or sum(|x|^2)*dt for analog."""
        if len(self.values) == 0:
            return 0.0
        val_energy = sum(abs(v) ** 2 for v in self.values)
        if self.kind == SignalKind.ANALOG_MODEL:
            return float(val_energy * self.axis.step)
        return float(val_energy)

    def integral(self) -> float | complex:
        """Area: sum(x)*dt for analog-model signals, sum(x) for digital ones."""
        if len(self.values) == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal has no integral")
        total = sum(self.values)
        if self.kind == SignalKind.ANALOG_MODEL:
            total = total * self.axis.step
        if isinstance(total, complex) and total.imag == 0.0:
            return float(total.real)
        return total

    def support(self, tol: float = 1e-9) -> Tuple[float, float]:
        """(first, last) axis coordinates where |x| > tol: the support read on the record."""
        if not tol >= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "tol must be >= 0")
        idx = [i for i, v in enumerate(self.values) if abs(v) > tol]
        if not idx:
            raise SignalsError(SignalsStatus.NOT_FOUND, "signal is below tol everywhere")
        return (self.axis.origin + idx[0] * self.axis.step, self.axis.origin + idx[-1] * self.axis.step)

    def inner_product(self, other: "Signal") -> float | complex:
        """<x, y> = sum x conj(y) (times dt for analog-model signals), on a common axis."""
        if not isinstance(other, Signal):
            raise SignalsError(SignalsStatus.INVALID, "inner_product needs another Signal")
        a, b = self.axis, other.axis
        if a.count != b.count or abs(a.origin - b.origin) > 1e-9 * max(1.0, abs(a.step)) \
                or abs(a.step - b.step) > 1e-12 * max(1.0, abs(a.step)) or self.kind != other.kind:
            raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "signals must share kind and axis")
        total = sum(complex(x) * complex(y).conjugate() for x, y in zip(self.values, other.values))
        if self.kind == SignalKind.ANALOG_MODEL:
            total *= a.step
        return float(total.real) if total.imag == 0.0 else total

    def fourier_transform_at_hz(self, f_hz: float) -> complex:
        """X(f) = integral x(t) exp(-j 2 pi f t) dt of an analog-model signal, by the trapezoid rule.

        The record is taken as the whole support (x = 0 outside it). The answer is
        a quadrature of the sampled signal: exact for a pulse whose edges sit on
        samples at frequencies k/(record span); otherwise accurate to O(dt^2).
        """
        if self.kind != SignalKind.ANALOG_MODEL:
            raise SignalsError(SignalsStatus.INVALID, "fourier_transform_at_hz needs an analog-model signal")
        try:
            f = float(f_hz)
        except (TypeError, ValueError) as exc:
            raise SignalsError(SignalsStatus.INVALID, "f_hz must be a real number") from exc
        if not math.isfinite(f):
            raise SignalsError(SignalsStatus.INVALID, "f_hz must be finite")
        n = len(self.values)
        if n == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal has no Fourier transform")
        dt = self.axis.step
        terms = [complex(v) * cmath.exp(-2j * math.pi * f * (self.axis.origin + i * dt))
                 for i, v in enumerate(self.values)]
        if n == 1:
            return terms[0] * dt
        return dt * (sum(terms) - 0.5 * (terms[0] + terms[-1]))

    def laplace_transform_at(self, s: complex) -> complex:
        """X(s) = integral x(t) e^{-s t} dt over the record (trapezoid), analog-model signals.

        The record stands for the whole signal: use it where the omitted tail is
        negligible for the given s (e.g. Re s > 0 and a long enough record).
        """
        if self.kind != SignalKind.ANALOG_MODEL:
            raise SignalsError(SignalsStatus.INVALID, "laplace_transform_at needs an analog-model signal")
        sc = complex(s)
        if not (math.isfinite(sc.real) and math.isfinite(sc.imag)):
            raise SignalsError(SignalsStatus.INVALID, "s must be finite")
        n = len(self.values)
        if n < 2:
            raise SignalsError(SignalsStatus.INVALID, "need at least two samples")
        dt = self.axis.step
        terms = [complex(v) * cmath.exp(-sc * (self.axis.origin + i * dt)) for i, v in enumerate(self.values)]
        return dt * (sum(terms) - 0.5 * (terms[0] + terms[-1]))

    @fail_closed
    def affine_time(self, a: float, b: float = 0.0, gain: float = 1.0) -> "Signal":
        """y(t) = gain * x(a t + b) on a grid of the same step covering the new support.

        Values are read from x by linear interpolation (x = 0 outside its record).
        """
        require_finite("affine_time", locals())
        try:
            a_, b_, g_ = float(a), float(b), complex(gain)
        except (TypeError, ValueError) as exc:
            raise SignalsError(SignalsStatus.INVALID, "a, b and gain must be numbers") from exc
        if a_ == 0.0 or not (math.isfinite(a_) and math.isfinite(b_)):
            raise SignalsError(SignalsStatus.INVALID, "a must be finite and non-zero; b finite")
        n = len(self.values)
        if n == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal")
        dt = self.axis.step
        t0, t1 = self.axis.origin, self.axis.origin + (n - 1) * dt
        u0, u1 = sorted(((t0 - b_) / a_, (t1 - b_) / a_))
        k0 = math.floor(u0 / dt) - 1
        k1 = math.ceil(u1 / dt) + 1

        def x_at(t: float) -> complex:
            pos = (t - t0) / dt
            i = math.floor(pos)
            if i < 0 or i > n - 1 or (i == n - 1 and pos > i):
                return 0j if not (i == n - 1 and abs(pos - i) < 1e-12) else complex(self.values[-1])
            fr = pos - i
            if i == n - 1:
                return complex(self.values[i])
            return complex(self.values[i]) * (1.0 - fr) + complex(self.values[i + 1]) * fr

        vals = [g_ * x_at(a_ * (k * dt) + b_) for k in range(k0, k1 + 1)]
        if all(v.imag == 0.0 for v in vals):
            vals = [v.real for v in vals]
        return Signal(kind=self.kind, axis=Axis(origin=k0 * dt, step=dt, count=len(vals), unit=self.axis.unit),
                      values=tuple(vals), fm=self.fm, name=f"{g_}*x({a_}t+{b_})")

    def absolute_sum(self) -> float:
        """sum |x| (times dt for analog-model signals): finite for a BIBO-stable impulse response."""
        if len(self.values) == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal")
        total = sum(abs(v) for v in self.values)
        return float(total * self.axis.step) if self.kind == SignalKind.ANALOG_MODEL else float(total)

    def fundamental_period(self, max_period_samples: int, tol: float = 1e-9) -> float:
        """Fundamental period in axis units (samples x step), checked on the whole record.

        Uses :func:`periodicity.fundamental_period_samples`; raises NOT_FOUND when
        the record shows no period up to ``max_period_samples``.
        """
        require_finite("fundamental_period", locals())
        from academic_core.domain.signals.periodicity import fundamental_period_samples
        p = fundamental_period_samples(self.values, max_period_samples, tol)
        if p is None:
            raise SignalsError(SignalsStatus.NOT_FOUND, "no period found on the record")
        return p * self.axis.step

    @engine_entry
    def periodize(self, N: int) -> "Signal":
        """N-periodic extension sum_r x[n - rN], one period on n = 0..N-1 (DFT input).

        Samples are wrapped by their axis coordinate modulo N (integer, unit-step axis).
        """
        if int(N) != N or N <= 0:
            raise SignalsError(SignalsStatus.INVALID, "N must be a positive integer")
        if abs(self.axis.step - 1.0) > 1e-12 or abs(self.axis.origin - round(self.axis.origin)) > 1e-12:
            raise SignalsError(SignalsStatus.INVALID, "periodize needs a sequence on an integer axis")
        out = [0j] * int(N)
        n0 = int(round(self.axis.origin))
        for i, v in enumerate(self.values):
            out[(n0 + i) % int(N)] += complex(v)
        vals = tuple(v.real for v in out) if all(v.imag == 0.0 for v in out) else tuple(out)
        return Signal(kind=self.kind, axis=Axis(origin=0.0, step=1.0, count=int(N), unit=self.axis.unit),
                      values=vals, fm=self.fm, name=f"periodized({N})")

    def asymptotic_average_power(self, tol: float = 1e-12) -> float:
        """lim (1/2T) integral_{-T}^{T} |x|^2 for a signal of finite support: 0.

        The record must stand for the whole signal (|x| <= tol at both ends and
        zero outside, as the engine models it); raises otherwise, since a record
        cut from a periodic or persistent signal says nothing about its power.
        """
        require_finite("asymptotic_average_power", locals())
        if len(self.values) == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal")
        if abs(self.values[0]) > tol or abs(self.values[-1]) > tol:
            raise SignalsError(SignalsStatus.INVALID, "the record does not end at zero: support not finite")
        return 0.0

    def peak_power(self) -> float:
        """max |x|^2 over the record (instantaneous peak power on a 1-ohm load)."""
        if len(self.values) == 0:
            raise SignalsError(SignalsStatus.EMPTY, "empty signal")
        return float(max(abs(v) for v in self.values) ** 2)

    def periodic_extension_jump(self) -> float | complex:
        """x(t_start + T0^-) - x(t_start^+) for a record that spans exactly one period
        [t_start, t_start + T0] with both ends sampled: the jump the periodic extension
        has at t_start (0 for a continuous extension, the Gibbs case when non-zero).
        The end samples must be the one-sided limits (sample the formula of the period)."""
        if len(self.values) < 2:
            raise SignalsError(SignalsStatus.INVALID, "need at least two samples")
        d = self.values[-1] - self.values[0]
        if isinstance(d, complex) and d.imag == 0.0:
            return float(d.real)
        return d

    def energy_ratio(self, other: "Signal") -> float:
        """E[self] / E[other] (each by :meth:`energy`). Raises if E[other] is zero."""
        if not isinstance(other, Signal):
            raise SignalsError(SignalsStatus.INVALID, "energy_ratio needs another Signal")
        e2 = other.energy()
        if e2 == 0.0:
            raise SignalsError(SignalsStatus.DIVERGENT, "the reference signal has zero energy")
        return self.energy() / e2

    def time_to_energy_fraction(self, fraction: float) -> float:
        """Axis coordinate where the energy accumulated from the record start reaches ``fraction``.

        Reads an "effective duration" (e.g. the instant holding 99 % of the energy,
        ``fraction=0.99``). The running energy uses the trapezoid rule on |x|^2 and
        the crossing is interpolated linearly inside the step.
        """
        try:
            fr = float(fraction)
        except (TypeError, ValueError) as exc:
            raise SignalsError(SignalsStatus.INVALID, "fraction must be a real number") from exc
        if not (0.0 < fr < 1.0):
            raise SignalsError(SignalsStatus.INVALID, "fraction must lie in (0, 1)")
        p = [abs(v) ** 2 for v in self.values]
        if len(p) < 2:
            raise SignalsError(SignalsStatus.INVALID, "need at least two samples")
        cum = [0.0]
        for i in range(1, len(p)):
            cum.append(cum[-1] + 0.5 * (p[i - 1] + p[i]))
        total = cum[-1]
        if total <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "signal has zero energy")
        target = fr * total
        for i in range(1, len(cum)):
            if cum[i] >= target:
                seg = cum[i] - cum[i - 1]
                frac = 0.0 if seg == 0.0 else (target - cum[i - 1]) / seg
                return self.axis.origin + (i - 1 + frac) * self.axis.step
        raise SignalsError(SignalsStatus.NOT_FOUND, "energy fraction not reached")  # pragma: no cover

    def power(self, period_samples: Optional[int] = None) -> float:
        """Average power Px.

        If period_samples is provided, calculates power over one period.
        Otherwise calculates over the entire length.
        """
        N = period_samples if period_samples is not None else len(self.values)
        if N <= 0:
            return 0.0
        subset = self.values[:N]
        return float(sum(abs(v) ** 2 for v in subset) / N)

    def rms(self, period_samples: Optional[int] = None) -> float:
        """Effective / RMS value x_eff = sqrt(Px)."""
        return math.sqrt(self.power(period_samples=period_samples))

    @property
    def average_power(self) -> float:
        """Alias property for total average power."""
        return self.power()

    def __getitem__(self, idx: int) -> float | complex:
        return self.values[idx]

    def __neg__(self) -> Signal:
        return Signal(
            kind=self.kind,
            axis=self.axis,
            values=tuple(-v for v in self.values),
            fm=self.fm,
            unit=self.unit,
            name=f"-({self.name})",
        )

    def __add__(self, other: Union[Signal, float, int, complex]) -> Signal:
        if isinstance(other, (int, float, complex)):
            return Signal(
                kind=self.kind,
                axis=self.axis,
                values=tuple(v + other for v in self.values),
                fm=self.fm,
                unit=self.unit,
                name=f"({self.name} + {other})",
            )
        if isinstance(other, Signal):
            if (
                abs(self.axis.origin - other.axis.origin) > 1e-9
                or abs(self.axis.step - other.axis.step) > 1e-9
                or self.axis.count != other.axis.count
            ):
                raise SignalsError(
                    SignalsStatus.DIMENSION_MISMATCH,
                    f"Cannot add signals with different axes: {self.axis} vs {other.axis}",
                )
            return Signal(
                kind=self.kind,
                axis=self.axis,
                values=tuple(v1 + v2 for v1, v2 in zip(self.values, other.values)),
                fm=self.fm or other.fm,
                unit=self.unit,
                name=f"({self.name} + {other.name})",
            )
        return NotImplemented

    def __radd__(self, other: Union[float, int, complex]) -> Signal:
        return self.__add__(other)

    def __sub__(self, other: Union[Signal, float, int, complex]) -> Signal:
        if isinstance(other, (int, float, complex)):
            return self.__add__(-other)
        if isinstance(other, Signal):
            return self.__add__(-other)
        return NotImplemented

    def __rsub__(self, other: Union[float, int, complex]) -> Signal:
        return (-self).__add__(other)

    def __mul__(self, other: Union[Signal, float, int, complex]) -> Signal:
        if isinstance(other, (int, float, complex)):
            return Signal(
                kind=self.kind,
                axis=self.axis,
                values=tuple(v * other for v in self.values),
                fm=self.fm,
                unit=self.unit,
                name=f"({other}*{self.name})",
            )
        if isinstance(other, Signal):
            if (
                abs(self.axis.origin - other.axis.origin) > 1e-9
                or abs(self.axis.step - other.axis.step) > 1e-9
                or self.axis.count != other.axis.count
            ):
                raise SignalsError(
                    SignalsStatus.DIMENSION_MISMATCH,
                    f"Cannot multiply signals with different axes: {self.axis} vs {other.axis}",
                )
            return Signal(
                kind=self.kind,
                axis=self.axis,
                values=tuple(v1 * v2 for v1, v2 in zip(self.values, other.values)),
                fm=self.fm or other.fm,
                unit=self.unit,
                name=f"({self.name}*{other.name})",
            )
        return NotImplemented

    def __rmul__(self, other: Union[float, int, complex]) -> Signal:
        return self.__mul__(other)

    @engine_entry
    def value_at(self, coord: float, default: float | complex = 0.0) -> float | complex:
        """Return the value at coordinate (n or t), returning default if outside support."""
        idx = self.axis.index_of(coord)
        if idx is not None:
            return self.values[idx]
        return default

    def first_time_below(self, fraction: float) -> float:
        """First axis coordinate after the peak where |x| <= fraction * max|x|.

        Reads a decay instant (e.g. "h(t) 100 times below its maximum" is
        ``fraction=0.01``) on the sampled signal: the answer is quantized to the
        axis step. Raises if the signal never falls that low inside its support.
        """
        try:
            fr = float(fraction)
        except (TypeError, ValueError) as exc:
            raise SignalsError(SignalsStatus.INVALID, "fraction must be a real number") from exc
        if not (0.0 < fr < 1.0):
            raise SignalsError(SignalsStatus.INVALID, "fraction must lie in (0, 1)")
        mags = [abs(v) for v in self.values]
        if not mags or max(mags) == 0.0:
            raise SignalsError(SignalsStatus.INVALID, "signal is empty or identically zero")
        i_max = mags.index(max(mags))
        level = fr * mags[i_max]
        for i in range(i_max + 1, len(mags)):
            if mags[i] <= level:
                return self.axis.origin + i * self.axis.step
        raise SignalsError(SignalsStatus.NOT_FOUND,
                           "the signal does not fall below the requested fraction inside its support")

    def is_even(self, tol: float = 1e-6) -> bool:
        """Check if x(-coord) == x(coord)."""
        require_finite("is_even", locals())
        pts = self.axis.points()
        for t in pts:
            v1 = self.value_at(t)
            v2 = self.value_at(-t)
            if abs(v1 - v2) > tol:
                return False
        return True

    def is_odd(self, tol: float = 1e-6) -> bool:
        """Check if x(-coord) == -x(coord)."""
        require_finite("is_odd", locals())
        pts = self.axis.points()
        for t in pts:
            v1 = self.value_at(t)
            v2 = self.value_at(-t)
            if abs(v1 + v2) > tol:
                return False
        return True

    def shift(self, offset: float) -> Signal:
        """Time shift: y(coord) = x(coord - offset).

        Origin shifts from origin to origin + offset.
        """
        require_finite("shift", locals())
        new_axis = Axis(
            origin=self.axis.origin + offset,
            step=self.axis.step,
            count=self.axis.count,
            unit=self.axis.unit,
        )
        return Signal(
            kind=self.kind,
            axis=new_axis,
            values=self.values,
            fm=self.fm,
            unit=self.unit,
            name=f"{self.name}_shifted",
        )

    def reflect(self) -> Signal:
        """Time inversion / gir: y(coord) = x(-coord).

        If x is defined on [t_start, t_end], y is on [-t_end, -t_start].
        """
        new_origin = -self.axis.end
        new_values = tuple(reversed(self.values))
        new_axis = Axis(
            origin=new_origin,
            step=self.axis.step,
            count=self.axis.count,
            unit=self.axis.unit,
        )
        return Signal(
            kind=self.kind,
            axis=new_axis,
            values=new_values,
            fm=self.fm,
            unit=self.unit,
            name=f"{self.name}_reflected",
        )

    def scale_amplitude(self, factor: float | complex) -> Signal:
        """Amplify/attenuate amplitude by scalar factor."""
        require_finite("scale_amplitude", locals())
        new_values = tuple(v * factor for v in self.values)
        return Signal(
            kind=self.kind,
            axis=self.axis,
            values=new_values,
            fm=self.fm,
            unit=self.unit,
            name=f"{self.name}_scaled",
        )

    def convolve(self, other: Signal) -> Signal:
        """Convolve two signals linearly respecting origins and steps."""
        if abs(self.axis.step - other.axis.step) > 1e-9:
            raise SignalsError(
                SignalsStatus.DIMENSION_MISMATCH,
                "Signals must have identical axis steps to convolve",
            )
        new_origin = self.axis.origin + other.axis.origin
        conv_vals = backend.convolve(self.values, other.values)
        new_axis = Axis(
            origin=new_origin,
            step=self.axis.step,
            count=len(conv_vals),
            unit=self.axis.unit,
        )
        # If analog model, multiply by dt for integral approximation
        if self.kind == SignalKind.ANALOG_MODEL or other.kind == SignalKind.ANALOG_MODEL:
            conv_vals = [v * self.axis.step for v in conv_vals]
            res_kind = SignalKind.ANALOG_MODEL
        else:
            res_kind = SignalKind.DIGITAL

        return Signal(
            kind=res_kind,
            axis=new_axis,
            values=tuple(conv_vals),
            fm=self.fm or other.fm,
            unit=self.unit,
            name=f"({self.name}*{other.name})",
        )

    def correlate(self, other: Signal) -> Signal:
        """Cross-correlation r_xy = x(t) * y*(-t) or r_xy[n] = x[n] * y*[-n]."""
        conj_reflected_other = other.reflect()
        conj_values = tuple(
            v.conjugate() if isinstance(v, complex) else v
            for v in conj_reflected_other.values
        )
        y_ref = Signal(
            kind=other.kind,
            axis=conj_reflected_other.axis,
            values=conj_values,
            fm=other.fm,
            unit=other.unit,
            name=f"{other.name}_star_neg",
        )
        corr_sig = self.convolve(y_ref)
        return Signal(
            kind=corr_sig.kind,
            axis=corr_sig.axis,
            values=corr_sig.values,
            fm=corr_sig.fm,
            unit=corr_sig.unit,
            name=f"r_{self.name}_{other.name}",
        )
