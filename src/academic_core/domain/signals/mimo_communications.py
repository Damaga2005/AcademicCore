# SPDX-License-Identifier: MIT
"""Comunicaciones MIMO: capacidad, precodificacion, Alamouti y diversidad.

Tema: capacidad ergodica/instantanea log2 det(I + rho H H^H) con
autovalores de H H^H (via bloque real simetrico equivalente),
precodificacion MRT/ZF/MMSE con potencia normalizada, codificacion
espacio-temporal de Alamouti (2x1 y 2x2 con MRC), combinacion de
maxima razon (MRC) y simulacion de BER sembrada sobre fading Rayleigh
para esquemas SISO/MRC/Alamouti. Matrices complejas pequenas propias,
sin dependencias externas.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.ofdm_modulation import constellation_points
from academic_core.domain.signals.stochastic_processes import symmetric_eigen_decomposition
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

Matrix = List[List[complex]]
Vector = List[complex]


def _check_matrix(H: Sequence[Sequence[complex]]) -> Matrix:
    if not H or any(len(row) != len(H[0]) for row in H):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La matriz del canal debe ser rectangular no vacia")
    return [[complex(v) for v in row] for row in H]


def matmul(A: Sequence[Sequence[complex]], B: Sequence[Sequence[complex]]) -> Matrix:
    """Producto de matrices complejas (dimensiones compatibles)."""
    if not A or not B or len(B) != len(A[0]):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Dimensiones incompatibles en matmul")
    inner = len(B)
    cols = len(B[0])
    return [[sum(complex(A[i][k]) * complex(B[k][j]) for k in range(inner)) for j in range(cols)] for i in range(len(A))]


def hermitian(H: Sequence[Sequence[complex]]) -> Matrix:
    if not H:
        return []
    return [[complex(H[j][i]).conjugate() for j in range(len(H))] for i in range(len(H[0]))]


@engine_entry
def complex_matrix_inverse(matrix: Sequence[Sequence[complex]]) -> Matrix:
    """Inversa compleja por Gauss-Jordan con pivote parcial."""
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La matriz debe ser cuadrada no vacia")
    aug = [[complex(matrix[i][j]) for j in range(n)] + [1.0 + 0j if j == i else 0.0j for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Matriz singular")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                f = aug[r][col]
                aug[r] = [a - f * b for a, b in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


def gram_matrix(H: Sequence[Sequence[complex]]) -> Matrix:
    """G = H H^H (nr x nr, hermitiana definida positiva)."""
    Hm = _check_matrix(H)
    return matmul(Hm, hermitian(Hm))


def singular_values_squared(H: Sequence[Sequence[complex]]) -> List[float]:
    """Autovalores de H H^H (|singular values|^2), de mayor a menor.

    Via el bloque real equivalente [[Re, -Im],[Im, Re]] (2nr x 2nr) del
    que cada autovalor complejo aparece duplicado; se toman los de
    posiciones pares de la lista ordenada.
    """
    G = gram_matrix(H)
    nr = len(G)
    size = 2 * nr
    block = [[0.0] * size for _ in range(size)]
    for i in range(nr):
        for j in range(nr):
            block[i][j] = G[i][j].real
            block[i][j + nr] = -G[i][j].imag
            block[i + nr][j] = G[i][j].imag
            block[i + nr][j + nr] = G[i][j].real
    values, _vecs = symmetric_eigen_decomposition(block)
    return sorted([max(0.0, values[2 * i]) for i in range(nr)], reverse=True)


@fail_closed
def mimo_capacity(H: Sequence[Sequence[complex]], snr_db: float, total_power: float = 1.0) -> float:
    """Capacidad instantanea C = sum_i log2(1 + (P/(nt*sigma2)) lambda_i), sigma2=1.

    Con ``snr_db`` = P_total/sigma2 en dB y reparto igual de potencia
    entre transmisores (sin CSIT).
    """
    require_finite("mimo_capacity", locals())
    Hm = _check_matrix(H)
    nt = len(Hm[0])
    rho = total_power * (10.0 ** (snr_db / 10.0)) / nt
    lambdas = singular_values_squared(Hm)
    return sum(math.log2(1.0 + rho * lam) for lam in lambdas)


@fail_closed
def mimo_capacity_waterfilling(H: Sequence[Sequence[complex]], snr_db: float, total_power: float = 1.0) -> float:
    """Capacidad con waterfilling sobre los autovalores (CSIT perfecto)."""
    require_finite("mimo_capacity_waterfilling", locals())
    Hm = _check_matrix(H)
    lambdas = [lam for lam in singular_values_squared(Hm) if lam > 1e-15]
    if not lambdas:
        return 0.0
    snr_lin = total_power * (10.0 ** (snr_db / 10.0))
    # Waterfilling: P_i = max(0, mu - 1/lambda_i), sum P_i = snr_lin (sigma2=1).
    inv = sorted(1.0 / lam for lam in lambdas)
    # Busqueda del nivel mu por biseccion.
    lo, hi = 0.0, snr_lin + max(inv) + 1.0
    for _ in range(200):
        mu = 0.5 * (lo + hi)
        tot = sum(max(0.0, mu - c) for c in inv)
        if tot < snr_lin:
            lo = mu
        else:
            hi = mu
    mu = 0.5 * (lo + hi)
    return sum(math.log2(1.0 + max(0.0, mu - 1.0 / lam) * lam) for lam in lambdas)


@engine_entry
def generate_rayleigh_channel(n_rx: int, n_tx: int, seed: int) -> Matrix:
    """Canal Rayleigh i.i.d.: entradas CN(0,1) sembradas."""
    if n_rx < 1 or n_tx < 1:
        raise SignalsError(SignalsStatus.INVALID, "Dimensiones >= 1 requeridas")
    rng = random.Random(seed)
    return [[complex(rng.gauss(0, 1 / math.sqrt(2)), rng.gauss(0, 1 / math.sqrt(2))) for _ in range(n_tx)] for _ in range(n_rx)]


def _normalize_power(W: Matrix, total_power: float) -> Matrix:
    norm2 = sum(abs(v) ** 2 for row in W for v in row)
    if norm2 <= 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Precoder nulo")
    scale = math.sqrt(total_power / norm2)
    return [[v * scale for v in row] for row in W]


@engine_entry
def precoder_mrt(H: Sequence[Sequence[complex]], total_power: float = 1.0) -> Matrix:
    """Precoder MRT (canal conjugado) para un flujo: W = H^H / ||H||_F."""
    Hm = _check_matrix(H)
    if len(Hm[0]) != 1 and len(Hm) != 1:
        # MRT multistream: simplemente H^H normalizado (sin descorrelacion).
        pass
    W = hermitian(Hm)
    return _normalize_power(W, total_power)


def precoder_zf(H: Sequence[Sequence[complex]], total_power: float = 1.0) -> Matrix:
    """Precoder ZF: W = H^H (H H^H)^-1 (debe ser H de filas completas)."""
    Hm = _check_matrix(H)
    G = gram_matrix(Hm)
    Ginv = complex_matrix_inverse(G)
    W = matmul(hermitian(Hm), Ginv)
    return _normalize_power(W, total_power)


@fail_closed
def precoder_mmse(H: Sequence[Sequence[complex]], snr_db: float, total_power: float = 1.0) -> Matrix:
    """Precoder MMSE: W = H^H (H H^H + (nt/SNR) I)^-1."""
    require_finite("precoder_mmse", locals())
    Hm = _check_matrix(H)
    nr = len(Hm)
    nt = len(Hm[0])
    G = gram_matrix(Hm)
    reg = nt / (10.0 ** (snr_db / 10.0))
    Greg = [[G[i][j] + (reg if i == j else 0.0) for j in range(nr)] for i in range(nr)]
    W = matmul(hermitian(Hm), complex_matrix_inverse(Greg))
    return _normalize_power(W, total_power)


@engine_entry
def alamouti_encode(s1: complex, s2: complex) -> Tuple[List[complex], List[complex]]:
    """Bloque de Alamouti: (slot1 [ant1,ant2], slot2 [ant1,ant2]).

    slot1 = [s1, s2]; slot2 = [-conj(s2), conj(s1)].
    """
    return [complex(s1), complex(s2)], [-complex(s2).conjugate(), complex(s1).conjugate()]


@engine_entry
def alamouti_decode(r1: complex, r2: complex, h: Sequence[complex]) -> Tuple[complex, complex]:
    """Decodifica Alamouti 2x1 desde los escalares recibidos por slot.

    r1 = h1 s1 + h2 s2;  r2 = -h1 conj(s2) + h2 conj(s1). Combinacion:
      s1_hat = (conj(h1) r1 + h2 conj(r2)) / (|h1|^2+|h2|^2)
      s2_hat = (conj(h2) r1 - h1 conj(r2)) / (|h1|^2+|h2|^2)
    """
    if len(h) != 2:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Alamouti 2x1 requiere h de longitud 2")
    h1, h2 = complex(h[0]), complex(h[1])
    denom = abs(h1) ** 2 + abs(h2) ** 2
    if denom <= 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Canal nulo")
    s1h = (h1.conjugate() * complex(r1) + h2 * complex(r2).conjugate()) / denom
    s2h = (h2.conjugate() * complex(r1) - h1 * complex(r2).conjugate()) / denom
    return s1h, s2h


def alamouti_decode_2x2(received: Sequence[Sequence[complex]], H: Sequence[Sequence[complex]]) -> Tuple[complex, complex]:
    """Alamouti 2x2: ``received[slot][rx]`` y canal H[rx][tx]; combina por MRC."""
    if len(H) != 2 or len(H[0]) != 2 or len(received) != 2 or len(received[0]) != 2:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Se requiere H 2x2 y received[slot][rx] 2x2")
    estimates: List[Tuple[complex, complex, float]] = []
    for rx in range(2):
        h1, h2 = complex(H[rx][0]), complex(H[rx][1])
        r1 = complex(received[0][rx])
        r2 = complex(received[1][rx])
        denom = abs(h1) ** 2 + abs(h2) ** 2
        if denom <= 0:
            continue
        s1h = (h1.conjugate() * r1 + h2 * r2.conjugate()) / denom
        s2h = (h2.conjugate() * r1 - h1 * r2.conjugate()) / denom
        estimates.append((s1h, s2h, denom))
    if not estimates:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Canal nulo en ambas ramas")
    tot_w = sum(w for _, _, w in estimates)
    s1 = sum(v * w for v, _, w in estimates) / tot_w
    s2 = sum(v * w for _, v, w in estimates) / tot_w
    return s1, s2


@engine_entry
def mrc_combine(received: Sequence[complex], gains: Sequence[complex]) -> complex:
    """MRC: sum conj(h_i) r_i / sum |h_i|^2 (SIMO, un simbolo)."""
    if len(received) != len(gains) or not received:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "received/gains misma longitud no nula")
    denom = sum(abs(complex(g)) ** 2 for g in gains)
    if denom <= 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Ganancias nulas")
    return sum(complex(g).conjugate() * complex(r) for r, g in zip(received, gains)) / denom


@dataclass(frozen=True)
class DiversityBerResult:
    ber: float
    bit_errors: int
    total_bits: int
    scheme: str
    snr_db: float


_ALAMOUTI_GAIN = 1.0 / math.sqrt(2.0)


@fail_closed
def simulate_diversity_ber(scheme: str, snr_db: float, kind: str = "qpsk", n_symbols: int = 4000, seed: int = 99) -> DiversityBerResult:
    """BER sembrada sobre Rayleigh (bloque por simbolo/par) para esquemas comparados.

    Convenio: misma energía radiada por símbolo (Es = 1) en todos los esquemas; SNR = Es/N0
    por antena receptora con ganancia media del canal 1. Alamouti reparte Es entre las dos
    antenas transmisoras (1/sqrt(2) cada una).
    """
    require_finite("simulate_diversity_ber", locals())
    constellation = constellation_points(kind)
    bits_per = len(constellation[0][1])
    rng = random.Random(seed)
    snr = 10.0 ** (snr_db / 10.0)
    # Ruido por dimension compleja: E|n|^2 = 1/SNR (Es=1, ganancia media del canal = 1).
    noise_var = 1.0 / snr
    noise_sd = math.sqrt(noise_var / 2.0)

    def noise() -> complex:
        return complex(rng.gauss(0, noise_sd), rng.gauss(0, noise_sd))

    def rayleigh() -> complex:
        return complex(rng.gauss(0, 1 / math.sqrt(2)), rng.gauss(0, 1 / math.sqrt(2)))

    def decide(v: complex) -> int:
        return min(range(len(constellation)), key=lambda i: abs(v - constellation[i][0]))

    bit_errors = 0
    total_bits = 0
    sch = scheme.lower()
    if sch == "siso":
        for _ in range(n_symbols):
            idx = rng.randrange(len(constellation))
            s = constellation[idx][0]
            h = rayleigh()
            y = h * s + noise()
            dec = y / h if h != 0 else y
            bit_errors += sum(a != b for a, b in zip(constellation[decide(dec)][1], constellation[idx][1]))
            total_bits += bits_per
    elif sch.startswith("mrc"):
        L = int(sch[3:])
        if L < 2:
            raise SignalsError(SignalsStatus.INVALID, "MRC requiere >= 2 ramas")
        for _ in range(n_symbols):
            idx = rng.randrange(len(constellation))
            s = constellation[idx][0]
            gains = [rayleigh() for _ in range(L)]
            received = [g * s + noise() for g in gains]
            dec = mrc_combine(received, gains)
            bit_errors += sum(a != b for a, b in zip(constellation[decide(dec)][1], constellation[idx][1]))
            total_bits += bits_per
    elif sch in ("alamouti2x1", "alamouti2x2"):
        n_rx = 1 if sch == "alamouti2x1" else 2
        pairs = (n_symbols + 1) // 2
        for _ in range(pairs):
            i1 = rng.randrange(len(constellation))
            i2 = rng.randrange(len(constellation))
            s1, s2 = constellation[i1][0], constellation[i2][0]
            slot1, slot2 = alamouti_encode(s1, s2)
            H = [[rayleigh(), rayleigh()] for _ in range(n_rx)]
            # Misma potencia radiada total que SISO/MRC (Es = 1 por slot): cada antena
            # transmite con 1/sqrt(2) (Alamouti 1998; de ahí los 3 dB frente a MRC 1x2).
            # El receptor conoce el canal efectivo H/sqrt(2). Corregido el 2026-12-20
            # (SIG-GAP-04): antes se radiaba 2·Es y Alamouti 2x1 igualaba a MRC2.
            Heff = [[h * _ALAMOUTI_GAIN for h in row] for row in H]
            received: List[List[complex]] = []
            for slot in (slot1, slot2):
                row = []
                for rx in range(n_rx):
                    row.append(Heff[rx][0] * slot[0] + Heff[rx][1] * slot[1] + noise())
                received.append(row)
            if n_rx == 1:
                d1, d2 = alamouti_decode(received[0][0], received[1][0], Heff[0])
            else:
                d1, d2 = alamouti_decode_2x2(received, Heff)
            bit_errors += sum(a != b for a, b in zip(constellation[decide(d1)][1], constellation[i1][1]))
            bit_errors += sum(a != b for a, b in zip(constellation[decide(d2)][1], constellation[i2][1]))
            total_bits += 2 * bits_per
    else:
        raise SignalsError(SignalsStatus.INVALID, "scheme debe ser siso, mrc{L} o alamouti2x1/2x2")
    return DiversityBerResult(ber=bit_errors / total_bits if total_bits else 0.0, bit_errors=bit_errors, total_bits=total_bits, scheme=sch, snr_db=snr_db)