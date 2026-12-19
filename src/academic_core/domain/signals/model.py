"""Core data models for Signals and Systems.

Includes Signal with arbitrary origin (n0/t0), Axis, and mathematical properties:
energy, power, mean, RMS, symmetries, transformations (shift, reflect, scale).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple, Union

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus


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
        pts = self.axis.points()
        for t in pts:
            v1 = self.value_at(t)
            v2 = self.value_at(-t)
            if abs(v1 - v2) > tol:
                return False
        return True

    def is_odd(self, tol: float = 1e-6) -> bool:
        """Check if x(-coord) == -x(coord)."""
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
