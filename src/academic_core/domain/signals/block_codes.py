from __future__ import annotations
from dataclasses import dataclass
from typing import List, Sequence, Tuple
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.convolutional_codes import _check_bits
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

# ---------------------------------------------------------------------------
# Hamming de bloque
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HammingCode:
    m: int  # redundancia: n = 2^m - 1, k = n - m

    @property
    def n(self) -> int:
        return (1 << self.m) - 1

    @property
    def k(self) -> int:
        return self.n - self.m


def hamming_encode(code: HammingCode, data_bits: Sequence[int]) -> List[int]:
    """Hamming sistematico: posiciones potencia de dos son parity bits."""
    require_finite("hamming_encode", locals())
    data = _check_bits(data_bits)
    if len(data) != code.k:
        raise SignalsError(SignalsStatus.INVALID, f"Se necesitan {code.k} bits de datos")
    word = [0] * code.n
    di = 0
    for pos in range(1, code.n + 1):
        if pos & (pos - 1) == 0:
            continue
        word[pos - 1] = data[di]
        di += 1
    for i in range(code.m):
        p_bit = 1 << i
        par = 0
        for pos in range(1, code.n + 1):
            if pos & p_bit and pos != p_bit:
                par ^= word[pos - 1]
        word[p_bit - 1] = par
    return word


def hamming_decode(code: HammingCode, word: Sequence[int]) -> Tuple[List[int], int]:
    """Decodifica corrigiendo un error simple. Devuelve (datos, posicion_error_1index o 0)."""
    require_finite("hamming_decode", locals())
    w = _check_bits(word)
    if len(w) != code.n:
        raise SignalsError(SignalsStatus.INVALID, f"La palabra debe tener {code.n} bits")
    syndrome = 0
    for i in range(code.m):
        p_bit = 1 << i
        par = 0
        for pos in range(1, code.n + 1):
            if pos & p_bit:
                par ^= w[pos - 1]
        if par:
            syndrome |= p_bit
    corrected = list(w)
    err_pos = 0
    if syndrome != 0:
        if syndrome > code.n:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Sindorme fuera de rango (error multiple?)")
        corrected[syndrome - 1] ^= 1
        err_pos = syndrome
    data = []
    for pos in range(1, code.n + 1):
        if pos & (pos - 1) != 0:
            data.append(corrected[pos - 1])
    return data, err_pos


# ---------------------------------------------------------------------------
# Intercalador de bloque
# ---------------------------------------------------------------------------

@fail_closed
def block_interleave(bits: Sequence[int], rows: int, cols: int) -> List[int]:
    """Escribe por filas y lee por columnas (rellena con ceros al final)."""
    require_finite("block_interleave", locals())
    data = _check_bits(bits)
    if rows < 1 or cols < 1:
        raise SignalsError(SignalsStatus.INVALID, "rows/cols >= 1 requeridos")
    padded = data + [0] * (rows * cols - len(data)) if len(data) < rows * cols else data[: rows * cols]
    matrix = [padded[r * cols:(r + 1) * cols] for r in range(rows)]
    return [matrix[r][c] for c in range(cols) for r in range(rows)]


def block_deinterleave(bits: Sequence[int], rows: int, cols: int) -> List[int]:
    """Inversa del intercalado por bloque."""
    require_finite("block_deinterleave", locals())
    data = _check_bits(bits)
    if len(data) != rows * cols:
        raise SignalsError(SignalsStatus.INVALID, "La longitud debe ser rows*cols")
    matrix = [[0] * cols for _ in range(rows)]
    idx = 0
    for c in range(cols):
        for r in range(rows):
            matrix[r][c] = data[idx]
            idx += 1
    return [matrix[r][c] for r in range(rows) for c in range(cols)]


