# SPDX-License-Identifier: MIT
"""Filtrado de Wiener (TRS-4): Hopf causal/no causal, prediccion y cancelacion.

Tema: diseno del filtro FIR de error cuadratico medio minimo resolviendo
las ecuaciones de Wiener-Hopf R w = p, desde datos (covarianzas
empiricas) o desde correlaciones teoricas, prediccion lineal optima,
cancelacion de ruido con referencia y filtrado espectral de Wiener
H = S_s / (S_s + S_n) en el dominio DFT. El MSE minimo teorico es
Jmin = r_dd - p^T R^-1 p.
"""

from __future__ import annotations

from operator import mul
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.parameter_estimation import solve_linear_system
from academic_core.domain.signals.errors import require_finite


@dataclass(frozen=True)
class WienerFilterResult:
    """Filtro de Wiener causal (orden de regresores: x[n], x[n-1], ...)."""

    coeffs: List[float]
    filter_len: int
    mmse_empirical: float
    output: List[float]
    error: List[float]


@dataclass(frozen=True)
class WienerTheoryResult:
    """Solucion teorica desde correlaciones: R w = p, Jmin = r_dd - p^T R^-1 p."""

    coeffs: List[float]
    mmse_theory: float
    filter_len: int


def _lag_prefix(xc: Sequence[float], lag: int) -> List[float]:
    """Prefijo pref[s+1] = sum_{u<=s} xc[u]*xc[u+lag] (exacto, reordenado)."""
    n = len(xc)
    pref = [0.0] * (n + 1)
    acc = 0.0
    for u in range(n):
        if u + lag < n:
            acc += xc[u] * xc[u + lag]
        pref[u + 1] = acc
    return pref


def _gram_causal(xc: Sequence[float], L: int) -> List[List[float]]:
    """R[i][j] causal exacta por retardo (misma suma que el triple bucle)."""
    n = len(xc)
    m = n - (L - 1)
    R = [[0.0] * L for _ in range(L)]
    for lag in range(L):
        pref = _lag_prefix(xc, lag)
        for i in range(L - lag):
            j = i + lag
            mx = j  # max(i, j) con j >= i
            lo = L - 1 - mx
            hi = n - 1 - mx
            val = (pref[hi + 1] - pref[lo]) / m
            R[i][j] = val
            R[j][i] = val
    return R


def _gram_centered(xc: Sequence[float], half_len: int) -> List[List[float]]:
    """Gram de ventana centrada (offsets -H..H) exacta por retardo."""
    n = len(xc)
    L = 2 * half_len + 1
    m = n - 2 * half_len
    R = [[0.0] * L for _ in range(L)]
    for lag in range(L):
        pref = _lag_prefix(xc, lag)
        for i in range(L - lag):
            j = i + lag
            o_min = min(i, j) - half_len
            lo = half_len + o_min
            hi = n - half_len - 1 + o_min
            val = (pref[hi + 1] - pref[lo]) / m
            R[i][j] = val
            R[j][i] = val
    return R


def design_wiener_filter(x: Sequence[float], d: Sequence[float], filter_len: int) -> WienerFilterResult:
    """Wiener causal empirico: estima d[n] desde x[n..n-L+1].

    Las series se centran (media eliminada) para las covarianzas; la
    salida/error devueltos son sobre las muestras alineadas
    (n = L-1 .. N-1) con la media de d reanadida en la salida.
    """
    require_finite("design_wiener_filter", locals())
    if filter_len < 1 or len(x) != len(d) or len(x) <= filter_len:
        raise SignalsError(SignalsStatus.INVALID, "filter_len >= 1 y series alineadas con N > L requeridas")
    n = len(x)
    mx = sum(float(v) for v in x) / n
    md = sum(float(v) for v in d) / n
    xc = [float(v) - mx for v in x]
    dc = [float(v) - md for v in d]
    idx = list(range(filter_len - 1, n))
    R = _gram_causal(xc, filter_len)
    aligned = dc[filter_len - 1:]
    p = [sum(map(mul, xc[filter_len - 1 - k:n - k], aligned)) / len(idx) for k in range(filter_len)]
    w = solve_linear_system(R, p)
    output: List[float] = []
    error: List[float] = []
    reversed_xc = xc[::-1]
    for t in idx:
        y = md + sum(map(mul, w, reversed_xc[n - 1 - t:n - 1 - t + filter_len]))
        output.append(y)
        error.append(float(d[t]) - y)
    mmse = sum(e * e for e in error) / len(error)
    return WienerFilterResult(coeffs=w, filter_len=filter_len, mmse_empirical=mmse, output=output, error=error)


def design_wiener_from_correlations(r_xx: Sequence[float], p_xd: Sequence[float], r_dd: float) -> WienerTheoryResult:
    """Solucion exacta desde r_xx[0..L-1] (autocorrelacion) y p_xd[k]=E[x[n-k]d[n]]."""
    require_finite("design_wiener_from_correlations", locals())
    L = len(p_xd)
    if L < 1 or len(r_xx) < L:
        raise SignalsError(SignalsStatus.INVALID, "r_xx debe tener al menos L terminos")
    R = [[float(r_xx[abs(i - j)]) for j in range(L)] for i in range(L)]
    w = solve_linear_system(R, [float(v) for v in p_xd])
    # Jmin = r_dd - p^T w
    jmin = float(r_dd) - sum(float(p_xd[k]) * w[k] for k in range(L))
    return WienerTheoryResult(coeffs=w, mmse_theory=jmin, filter_len=L)


def design_wiener_noncausal(x: Sequence[float], d: Sequence[float], half_len: int) -> WienerFilterResult:
    """Wiener con ventana centrada x[n-H..n+H] (suavizado no causal)."""
    if half_len < 0 or len(x) != len(d) or len(x) <= 2 * half_len:
        raise SignalsError(SignalsStatus.INVALID, "half_len >= 0 y N > 2*half_len requeridos")
    L = 2 * half_len + 1
    n = len(x)
    mx = sum(float(v) for v in x) / n
    md = sum(float(v) for v in d) / n
    xc = [float(v) - mx for v in x]
    dc = [float(v) - md for v in d]
    idx = list(range(half_len, n - half_len))
    if not idx:
        raise SignalsError(SignalsStatus.INVALID, "Sin muestras alineadas para la ventana centrada")

    R = _gram_centered(xc, half_len)
    dc_seg = dc[half_len: n - half_len]
    p = []
    for off_i in range(-half_len, half_len + 1):
        seg = xc[half_len + off_i: n - half_len + off_i]
        p.append(sum(a * b for a, b in zip(seg, dc_seg)) / len(dc_seg))
    w = solve_linear_system(R, p)
    # Salida por acumulacion de desplazamientos (misma suma, sin
    # reconstruir el vector regresor en cada muestra).
    centered = [0.0] * len(idx)
    for k, wk in enumerate(w):
        seg = xc[k: k + len(idx)]
        centered = [a + wk * b for a, b in zip(centered, seg)]
    output: List[float] = []
    error: List[float] = []
    for pos, t in enumerate(idx):
        y = md + centered[pos]
        output.append(y)
        error.append(float(d[t]) - y)
    mmse = sum(e * e for e in error) / len(error)
    return WienerFilterResult(coeffs=w, filter_len=L, mmse_empirical=mmse, output=output, error=error)


def design_wiener_predictor(x: Sequence[float], filter_len: int, prediction_horizon: int = 1) -> WienerFilterResult:
    """Predictor lineal optimo: estima x[n+h] desde x[n..n-L+1]."""
    if prediction_horizon < 1:
        raise SignalsError(SignalsStatus.INVALID, "prediction_horizon debe ser >= 1")
    n = len(x)
    if n <= filter_len + prediction_horizon:
        raise SignalsError(SignalsStatus.INVALID, "Serie demasiado corta para predecir")
    # d alineado: para la muestra central t (recesora en t), el objetivo es
    # x[t+h]; se construye llamando al diseno causal con d desplazado.
    d = [0.0] * n
    for t in range(n):
        d[t] = float(x[t + prediction_horizon]) if t + prediction_horizon < n else float(x[-1])
    return design_wiener_filter(x, d, filter_len)


def wiener_noise_cancellation(primary: Sequence[float], reference: Sequence[float], filter_len: int) -> Tuple[List[float], WienerFilterResult]:
    """Cancela la parte del primario correlada con la referencia.

    El filtro de Wiener estima el ruido del primario desde la referencia;
    la salida limpia es primario - estimacion del ruido (alineada).
    """
    res = design_wiener_filter(reference, primary, filter_len)
    # res.output estima el primario (senyal+ruido) desde la referencia;
    # la senyal limpia empirica es el error del ajuste (senyal deseada).
    cleaned = list(res.error)
    # Alinear a la longitud del primario con ceros al inicio (L-1 muestras).
    offset = filter_len - 1
    full = [0.0] * offset + cleaned
    full = full[: len(primary)]
    return full, res


def wiener_spectral_gain(signal_psd: Sequence[float], noise_psd: Sequence[float]) -> List[float]:
    """H(F) = S_s(F) / (S_s(F) + S_n(F)) bin a bin (ganancia real en [0,1])."""
    require_finite("wiener_spectral_gain", locals())
    if len(signal_psd) != len(noise_psd) or not signal_psd:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "PSD de senal y ruido con igual longitud no nula")
    out = []
    for ss, sn in zip(signal_psd, noise_psd):
        if ss < 0 or sn < 0:
            raise SignalsError(SignalsStatus.INVALID, "Las PSD deben ser >= 0")
        out.append(ss / (ss + sn) if (ss + sn) > 0 else 0.0)
    return out


def wiener_denoise_spectral(x: Sequence[float], signal_psd_bins: Sequence[float], noise_psd_bins: Sequence[float]) -> List[float]:
    """Filtrado espectral de Wiener por DFT circular (orden DFT completo)."""
    require_finite("wiener_denoise_spectral", locals())
    n = len(x)
    if n == 0 or len(signal_psd_bins) != n or len(noise_psd_bins) != n:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Las PSD deben tener la longitud de x (orden DFT)")
    gains = wiener_spectral_gain(signal_psd_bins, noise_psd_bins)
    X = backend.fft([complex(v) for v in x], n=n)
    Y = [X[k] * gains[k] for k in range(n)]
    y = backend.ifft(Y, n=n)
    return [float(v.real) for v in y]


def wiener_mmse_theory_from_correlations(r_xx: Sequence[float], p_xd: Sequence[float], r_dd: float) -> float:
    """Jmin = r_dd - p^T R^-1 p (via la solucion de Wiener-Hopf)."""
    require_finite("wiener_mmse_theory_from_correlations", locals())
    return design_wiener_from_correlations(r_xx, p_xd, r_dd).mmse_theory