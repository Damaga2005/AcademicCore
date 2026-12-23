# SPDX-License-Identifier: MIT
"""Transformadas discretas: DCT-II, KLT/PCA, wavelets y bancos QMF.

Tema: DCT-II ortonormal (y su inversa), transformada de Karhunen-Loeve
(KLT/PCA) desde la covarianza de los datos, transformada wavelet
ortogonal multinivel (Haar y Daubechies-2, convolucion periodica) y
banco de filtros en cuadratura (QMF) de analisis/sintesis con
reconstruccion perfecta y cancelacion de aliasing.

Sin dependencias externas: la diagonalizacion simetrica es propia
(``stochastic_processes.symmetric_eigen_decomposition``).
"""

from __future__ import annotations

import math
from functools import lru_cache, reduce
from operator import add, mul
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.stochastic_processes import symmetric_eigen_decomposition
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed


# ---------------------------------------------------------------------------
# DCT-II ortonormal
# ---------------------------------------------------------------------------

#: longest transform whose cosine table is kept (n² floats each)
_DCT_TABLE_MAX = 512


def _dct_table(n: int) -> Tuple[Tuple[float, ...], ...]:
    """table[k][j] = cos(πk(2j+1)/(2n)), the basis shared by the DCT-II and its inverse."""
    if n <= _DCT_TABLE_MAX:
        return _dct_table_cached(n)
    return _dct_table_build(n)


def _dct_table_build(n: int) -> Tuple[Tuple[float, ...], ...]:
    return tuple(tuple(math.cos(math.pi * k * (2 * j + 1) / (2.0 * n)) for j in range(n)) for k in range(n))


_dct_table_cached = lru_cache(maxsize=16)(_dct_table_build)


def dct_ii(x: Sequence[float]) -> List[float]:
    """DCT-II ortonormal: X[k] = sqrt(2/N) c_k sum_n x[n] cos(pi k (2n+1)/(2N))."""
    require_finite("dct_ii", locals())
    n = len(x)
    if n == 0:
        raise SignalsError(SignalsStatus.EMPTY, "La secuencia no puede estar vacia")
    values = [float(v) for v in x]
    out: List[float] = []
    for k, row in enumerate(_dct_table(n)):
        s = sum(map(mul, values, row))
        ck = 1.0 / math.sqrt(2.0) if k == 0 else 1.0
        out.append(math.sqrt(2.0 / n) * ck * s)
    return out


def idct_ii(X: Sequence[float]) -> List[float]:
    """Inversa de la DCT-II ortonormal (su traspuesta)."""
    require_finite("idct_ii", locals())
    n = len(X)
    if n == 0:
        raise SignalsError(SignalsStatus.EMPTY, "La secuencia no puede estar vacia")
    weighted = [float(X[k]) for k in range(n)]
    weighted[0] = 1.0 / math.sqrt(2.0) * weighted[0]
    scale = math.sqrt(2.0 / n)
    # plain left-to-right summation: sum() would compensate and change bits
    return [scale * reduce(add, map(mul, weighted, column), 0.0) for column in zip(*_dct_table(n))]


def dct_ii_2d(block: Sequence[Sequence[float]]) -> List[List[float]]:
    """DCT-II 2D separable (filas y columnas) sobre un bloque cuadrado."""
    n = len(block)
    if n == 0 or any(len(row) != n for row in block):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "El bloque debe ser cuadrado no vacio")
    rows = [dct_ii(list(row)) for row in block]
    cols = [[rows[r][c] for r in range(n)] for c in range(n)]
    cols_t = [dct_ii(col) for col in cols]
    return [[cols_t[c][r] for c in range(n)] for r in range(n)]


def idct_ii_2d(coeffs: Sequence[Sequence[float]]) -> List[List[float]]:
    """Inversa de ``dct_ii_2d`` (separable, traspuesta en cada dimension)."""
    n = len(coeffs)
    if n == 0 or any(len(row) != n for row in coeffs):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "El bloque debe ser cuadrado no vacio")
    cols = [[coeffs[r][c] for r in range(n)] for c in range(n)]
    cols_t = [idct_ii(col) for col in cols]
    rows = [[cols_t[c][i] for c in range(n)] for i in range(n)]
    return [idct_ii(row) for row in rows]


def _dct_blocks(blocks: Sequence[Sequence[Sequence[float]]]) -> List[List[List[float]]]:
    """``dct_ii_2d`` of a stack of 8x8 blocks on arrays: rows, then columns, with exact
    left-to-right summation order matching :func:`dct_ii`. Callers pass finite samples."""
    if not backend.has_numpy:
        return [dct_ii_2d(block) for block in blocks]
    import numpy as np

    table = np.array(_dct_table(8))  # shape (8, 8): table[k, n]
    scale = math.sqrt(2.0 / 8)
    weights = np.ones(8)
    weights[0] = 1.0 / math.sqrt(2.0)

    def transform(values):  # forward DCT along the last axis
        total = np.zeros(values.shape)
        for n in range(8):
            total += values[..., n:n + 1] * table[:, n]
        return scale * weights * total

    rows = transform(np.array(blocks, dtype=float))
    return transform(rows.swapaxes(1, 2)).swapaxes(1, 2).tolist()


def _idct_blocks(blocks: Sequence[Sequence[Sequence[float]]]) -> List[List[List[float]]]:
    """``idct_ii_2d`` of a stack of 8x8 blocks on arrays: columns, then rows, each with the weights,
    scale and left-to-right summation of :func:`idct_ii`. Callers pass finite coefficients."""
    if not backend.has_numpy:
        return [idct_ii_2d(block) for block in blocks]
    import numpy as np

    table = np.array(_dct_table(8))
    scale = math.sqrt(2.0 / 8)
    weights = np.ones(8)
    weights[0] = 1.0 / math.sqrt(2.0)

    def transform(values):  # inverse DCT along the last axis
        weighted = values * weights
        total = np.zeros(values.shape)
        for k in range(8):
            total += weighted[..., k:k + 1] * table[k]
        return scale * total

    columns = transform(np.array(blocks, dtype=float).swapaxes(1, 2)).swapaxes(1, 2)
    return transform(columns).tolist()


# ---------------------------------------------------------------------------
# KLT / PCA
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class KltResult:
    """Transformada KLT de un conjunto de vectores (filas = muestras)."""

    eigenvalues: List[float]
    eigenvectors: List[List[float]]  # filas: autovectores unitarios ordenados
    coeffs: List[List[float]]  # coeficientes por muestra (base completa)
    mean: List[float]
    energy_fraction: List[float]  # fraccion de energia acumulada por componente


def klt_transform(data: Sequence[Sequence[float]]) -> KltResult:
    """KLT empirica: covarianza (1/n) Xc^T Xc y su diagonalizacion."""
    if not data or not data[0]:
        raise SignalsError(SignalsStatus.EMPTY, "Datos vacios")
    p = len(data[0])
    if any(len(row) != p for row in data):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todas las muestras deben tener igual dimension")
    n = len(data)
    mean = [sum(float(data[i][j]) for i in range(n)) / n for j in range(p)]
    Xc = [[float(data[i][j]) - mean[j] for j in range(p)] for i in range(n)]
    cov = [[sum(Xc[i][a] * Xc[i][b] for i in range(n)) / n for b in range(p)] for a in range(p)]
    values, vectors = symmetric_eigen_decomposition(cov)
    coeffs = [[sum(Xc[i][j] * vectors[k][j] for j in range(p)) for k in range(p)] for i in range(n)]
    total = sum(values)
    energy_fraction = []
    acc = 0.0
    for v in values:
        acc += v
        energy_fraction.append(acc / total if total > 0 else 0.0)
    return KltResult(eigenvalues=values, eigenvectors=vectors, coeffs=coeffs, mean=mean, energy_fraction=energy_fraction)


def klt_reconstruct(result: KltResult, n_components: int) -> List[List[float]]:
    """Reconstruccion con las primeras ``n_components`` componentes KLT."""
    p = len(result.mean)
    if not (1 <= n_components <= p):
        raise SignalsError(SignalsStatus.INVALID, "n_components fuera de rango")
    out: List[List[float]] = []
    for row in result.coeffs:
        rec = list(result.mean)
        for k in range(n_components):
            for j in range(p):
                rec[j] += row[k] * result.eigenvectors[k][j]
        out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Banco QMF periodico y wavelet ortogonal
# ---------------------------------------------------------------------------

def _check_even_length(values: Sequence[float]) -> int:
    n = len(values)
    if n == 0 or n % 2 != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud debe ser par y no nula para el banco QMF")
    return n


def qmf_analysis(values: Sequence[float], lowpass: Sequence[float]) -> Tuple[List[float], List[float]]:
    """Analisis QMF periodico: aproximacion y detalle diezmados x2.

    a[k] = sum_j h[j] x[(2k-j) mod N]; d[k] = sum_j g[j] x[(2k-j) mod N]
    con g[j] = (-1)^j h[L-1-j] (espejo en cuadratura).
    """
    require_finite("qmf_analysis", locals())
    n = _check_even_length(values)
    L = len(lowpass)
    if L == 0 or L > n:
        raise SignalsError(SignalsStatus.INVALID, "lowpass invalido para esta longitud")
    g = [((-1.0) ** j) * float(lowpass[L - 1 - j]) for j in range(L)]
    x = [float(v) for v in values]
    approx: List[float] = []
    detail: List[float] = []
    for k in range(n // 2):
        sa = 0.0
        sd = 0.0
        for j in range(L):
            xv = x[(2 * k - j) % n]
            sa += float(lowpass[j]) * xv
            sd += g[j] * xv
        approx.append(sa)
        detail.append(sd)
    return approx, detail


def qmf_synthesis(approx: Sequence[float], detail: Sequence[float], lowpass: Sequence[float]) -> List[float]:
    """Sintesis QMF periodica (traspuesta del analisis): reconstruccion perfecta."""
    require_finite("qmf_synthesis", locals())
    if len(approx) != len(detail) or not approx:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Aproximacion y detalle deben tener igual longitud no nula")
    n = 2 * len(approx)
    L = len(lowpass)
    g = [((-1.0) ** j) * float(lowpass[L - 1 - j]) for j in range(L)]
    out = [0.0] * n
    for idx in range(n):
        acc = 0.0
        for k in range(len(approx)):
            j = (2 * k - idx) % n
            if j < L:
                acc += float(lowpass[j]) * float(approx[k]) + g[j] * float(detail[k])
        out[idx] = acc
    return out


WAVELET_FILTERS = {
    "haar": [1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0)],
    "db2": [
        (1.0 + math.sqrt(3.0)) / (4.0 * math.sqrt(2.0)),
        (3.0 + math.sqrt(3.0)) / (4.0 * math.sqrt(2.0)),
        (3.0 - math.sqrt(3.0)) / (4.0 * math.sqrt(2.0)),
        (1.0 - math.sqrt(3.0)) / (4.0 * math.sqrt(2.0)),
    ],
}


def reconstruction_max_abs_error(original: Sequence[float], reconstructed: Sequence[float]) -> float:
    """max_n |x[n] - x_rec[n]| (error de reconstruccion perfecta).

    Added 2026-12-19 (SIG-GAP-03: la pestaña Transformadas lo calculaba a mano).
    """
    require_finite("reconstruction_max_abs_error", locals())
    a = [float(v) for v in original]
    b = [float(v) for v in reconstructed]
    if not a or len(a) != len(b):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "original y reconstruida deben tener la misma longitud > 0")
    return max(abs(x - y) for x, y in zip(a, b))


def wavelet_dwt(values: Sequence[float], wavelet: str = "haar", levels: int = 1) -> List[float]:
    """DWT multinivel periodica: [aprox_L, detalle_L, ..., detalle_1]."""
    require_finite("wavelet_dwt", locals())
    if wavelet not in WAVELET_FILTERS:
        raise SignalsError(SignalsStatus.INVALID, f"Wavelet desconocida: {wavelet!r} (usa {sorted(WAVELET_FILTERS)})")
    if levels < 1:
        raise SignalsError(SignalsStatus.INVALID, "levels debe ser >= 1")
    h = WAVELET_FILTERS[wavelet]
    current = [float(v) for v in values]
    details: List[List[float]] = []
    for _level in range(levels):
        if len(current) % 2 != 0 or not current:
            raise SignalsError(SignalsStatus.INVALID, "La longitud debe ser divisible por 2^levels")
        approx, detail = qmf_analysis(current, h)
        details.append(detail)
        current = approx
    out = list(current)
    for detail in reversed(details):
        out.extend(detail)
    return out


@fail_closed
def wavelet_idwt(coeffs: Sequence[float], wavelet: str = "haar", levels: int = 1, original_length: Optional[int] = None) -> List[float]:
    """Inversa de ``wavelet_dwt`` (reconstruccion perfecta periodica)."""
    require_finite("wavelet_idwt", locals())
    if wavelet not in WAVELET_FILTERS:
        raise SignalsError(SignalsStatus.INVALID, f"Wavelet desconocida: {wavelet!r}")
    if levels < 1:
        raise SignalsError(SignalsStatus.INVALID, "levels debe ser >= 1")
    n = len(coeffs)
    if n % (2 ** levels) != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud debe ser divisible por 2^levels")
    h = WAVELET_FILTERS[wavelet]
    block = n // (2 ** levels)
    approx = [float(v) for v in coeffs[:block]]
    details: List[List[float]] = []
    pos = block
    for _level in range(levels):
        details.append([float(v) for v in coeffs[pos: pos + block]])
        pos += block
        block *= 2
    current = approx
    # Los detalles extraidos ya estan en orden de reconstruccion
    # (primero el de nivel mas profundo, junto a la aproximacion final).
    for detail in details:
        current = qmf_synthesis(current, detail, h)
    if original_length is not None:
        current = current[:original_length]
    return current