"""Numerical backend adapter for Signals and Systems (Decision D2).

Uses NumPy if available for vectorized speed and high performance,
with a transparent, fully functional pure-Python fallback.
"""

from __future__ import annotations

import cmath
import math
from typing import Any, List, Sequence as TypingSequence, Union
from .errors import engine_entry

try:
    import numpy as np  # type: ignore

    _HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore
    _HAS_NUMPY = False


class BackendAdapter:
    """Numerical backend providing unified array, math and FFT operations."""

    def __init__(self) -> None:
        self.has_numpy: bool = _HAS_NUMPY

    @engine_entry
    def as_array(self, data: TypingSequence[Any], dtype: Any = None) -> Any:
        if self.has_numpy:
            return np.array(data, dtype=dtype)
        return list(data)

    @engine_entry
    def zeros(self, count: int, dtype: Any = float) -> Any:
        if self.has_numpy:
            return np.zeros(count, dtype=dtype)
        if dtype == complex:
            return [0.0 + 0.0j] * count
        return [0.0] * count

    @engine_entry
    def ones(self, count: int, dtype: Any = float) -> Any:
        if self.has_numpy:
            return np.ones(count, dtype=dtype)
        if dtype == complex:
            return [1.0 + 0.0j] * count
        return [1.0] * count

    @engine_entry
    def arange(self, start: float, stop: float, step: float = 1.0) -> List[float]:
        if step == 0.0:
            raise ValueError("arange: step must not be zero")
        if self.has_numpy:
            return np.arange(start, stop, step).tolist()
        result = []
        k = 0
        if step > 0:
            while True:
                val = start + k * step
                if val >= stop - 1e-12:
                    break
                result.append(val)
                k += 1
        else:
            while True:
                val = start + k * step
                if val <= stop + 1e-12:
                    break
                result.append(val)
                k += 1
        return result

    @engine_entry
    def linspace(self, start: float, stop: float, num: int) -> List[float]:
        if num <= 0:
            return []
        if num == 1:
            return [float(start)]
        if self.has_numpy:
            return np.linspace(start, stop, num).tolist()
        step = (stop - start) / (num - 1)
        return [start + i * step for i in range(num)]

    @engine_entry
    def convolve(
        self, a: TypingSequence[Union[float, complex]], b: TypingSequence[Union[float, complex]]
    ) -> List[Union[float, complex]]:
        """1-D discrete linear convolution."""
        if len(a) == 0 or len(b) == 0:
            return []
        if self.has_numpy:
            res = np.convolve(a, b, mode="full")
            return res.tolist()
        na = len(a)
        nb = len(b)
        out_len = na + nb - 1
        is_complex = any(isinstance(v, complex) for v in a) or any(
            isinstance(v, complex) for v in b
        )
        if is_complex:
            res_list = [0.0 + 0.0j] * out_len
        else:
            res_list = [0.0] * out_len
        for i in range(na):
            ai = a[i]
            if ai == 0:
                continue
            for j in range(nb):
                res_list[i + j] += ai * b[j]
        return res_list

    @engine_entry
    def fft(
        self, x: TypingSequence[Union[float, complex]], n: int | None = None
    ) -> List[complex]:
        """Fast Fourier Transform (with optional zero-padding to length n)."""
        if n is None:
            n = len(x)
        if n <= 0:
            return []
        if self.has_numpy:
            res = np.fft.fft(x, n=n)
            return res.tolist()
        # Pure Python fallback: Cooley-Tukey if power of 2, direct DFT otherwise
        seq = list(x[:n])
        if len(seq) < n:
            seq.extend([0.0] * (n - len(seq)))
        if n & (n - 1) == 0 and n > 0:
            return _cooley_tukey_fft(seq)
        return _direct_dft(seq)

    @engine_entry
    def ifft(
        self, X: TypingSequence[Union[float, complex]], n: int | None = None
    ) -> List[complex]:
        """Inverse Fast Fourier Transform."""
        if n is None:
            n = len(X)
        if n <= 0:
            return []
        if self.has_numpy:
            res = np.fft.ifft(X, n=n)
            return res.tolist()
        seq = list(X[:n])
        if len(seq) < n:
            seq.extend([0.0] * (n - len(seq)))
        # Conj -> FFT -> Conj / N
        conj_in = [c.conjugate() if isinstance(c, complex) else complex(c) for c in seq]
        fft_res = self.fft(conj_in, n=n)
        scale = 1.0 / n
        return [v.conjugate() * scale for v in fft_res]

    @engine_entry
    def abs(self, data: TypingSequence[Union[float, complex]]) -> List[float]:
        if self.has_numpy:
            return np.abs(data).tolist()
        return [abs(v) for v in data]

    @engine_entry
    def angle(self, data: TypingSequence[Union[float, complex]]) -> List[float]:
        """Phase angle in radians in (-pi, pi]."""
        if self.has_numpy:
            return np.angle(data).tolist()
        out = []
        for v in data:
            if isinstance(v, complex):
                out.append(math.atan2(v.imag, v.real))
            else:
                out.append(0.0 if v >= 0 else math.pi)
        return out

    @engine_entry
    def unwrap(self, p: TypingSequence[float], discont: float = math.pi) -> List[float]:
        """Unwrap phase angle by changing deltas greater than discont."""
        if len(p) == 0:
            return []
        if self.has_numpy:
            return np.unwrap(p, discont=discont).tolist()
        out = [float(p[0])]
        shift = 0.0
        two_pi = 2.0 * math.pi
        for i in range(1, len(p)):
            diff = (p[i] + shift) - out[-1]
            while diff > discont:
                shift -= two_pi
                diff = (p[i] + shift) - out[-1]
            while diff < -discont:
                shift += two_pi
                diff = (p[i] + shift) - out[-1]
            out.append(p[i] + shift)
        return out

    @engine_entry
    def fftshift(self, x: TypingSequence[Any]) -> List[Any]:
        """Shift the zero-frequency component to the center of the spectrum."""
        if len(x) == 0:
            return []
        if self.has_numpy:
            return np.fft.fftshift(x).tolist()
        split = (len(x) + 1) // 2
        return list(x[split:]) + list(x[:split])

    @engine_entry
    def ifftshift(self, x: TypingSequence[Any]) -> List[Any]:
        """Inverse shift zero-frequency component back to beginning."""
        if len(x) == 0:
            return []
        if self.has_numpy:
            return np.fft.ifftshift(x).tolist()
        split = len(x) // 2
        return list(x[split:]) + list(x[:split])


def _direct_dft(x: List[Any]) -> List[complex]:
    N = len(x)
    out = []
    two_pi_over_N = 2.0 * math.pi / N
    for k in range(N):
        acc = 0.0 + 0.0j
        for n, val in enumerate(x):
            angle = -two_pi_over_N * k * n
            acc += val * cmath.exp(complex(0, angle))
        out.append(acc)
    return out


def _cooley_tukey_fft(x: List[Any]) -> List[complex]:
    N = len(x)
    if N <= 1:
        return [complex(v) for v in x]
    even = _cooley_tukey_fft(x[0::2])
    odd = _cooley_tukey_fft(x[1::2])
    two_pi_over_N = 2.0 * math.pi / N
    twiddles = [cmath.exp(complex(0, -two_pi_over_N * k)) for k in range(N // 2)]
    res = [0.0 + 0.0j] * N
    for k in range(N // 2):
        t = twiddles[k] * odd[k]
        res[k] = even[k] + t
        res[k + N // 2] = even[k] - t
    return res


backend = BackendAdapter()
