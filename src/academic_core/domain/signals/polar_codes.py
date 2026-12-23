from __future__ import annotations
import math
from typing import List, Sequence, Tuple
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.convolutional_codes import _check_bits
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

# ---------------------------------------------------------------------------
# Codigo polar + decodificacion SC
# ---------------------------------------------------------------------------

def _polar_z_parameters(n: int, bsc_crossover: float) -> List[float]:
    """Parametros de Bhattacharyya por posicion (arbol minus/plus)."""
    if n == 1:
        z0 = 2.0 * math.sqrt(max(0.0, bsc_crossover * (1.0 - bsc_crossover)))
        return [min(1.0, z0)]
    # Recorrido del arbol: mitad izquierda = canal 'minus', derecha = 'plus'.
    zs = [0.0] * n

    def fill(offset: int, size: int, z: float):
        if size == 1:
            zs[offset] = min(1.0, z)
            return
        z_minus = 2.0 * z - z * z
        z_plus = z * z
        fill(offset, size // 2, z_minus)
        fill(offset + size // 2, size // 2, z_plus)

    z0 = 2.0 * math.sqrt(max(0.0, bsc_crossover * (1.0 - bsc_crossover)))
    fill(0, n, min(1.0, z0))
    return zs


def polar_frozen_set(n: int, k: int, bsc_crossover: float = 0.05) -> List[int]:
    """Posiciones congeladas (n-k) con mayor Z de Bhattacharyya."""
    if n < 2 or (n & (n - 1)) != 0:
        raise SignalsError(SignalsStatus.INVALID, "n debe ser potencia de dos >= 2")
    if not (1 <= k < n):
        raise SignalsError(SignalsStatus.INVALID, "k debe cumplir 1 <= k < n")
    if not (0.0 <= bsc_crossover < 0.5):
        raise SignalsError(SignalsStatus.INVALID, "crossover BSC en [0, 0.5)")
    zs = _polar_z_parameters(n, bsc_crossover)
    order = sorted(range(n), key=lambda i: zs[i])  # mas fiable primero
    info_set = set(order[:k])
    return sorted(i for i in range(n) if i not in info_set)


def _polar_encode_recursive(u: List[int]) -> List[int]:
    n = len(u)
    if n == 1:
        return list(u)
    # Orden natural: x = [enc(uL) XOR enc(uR), enc(uR)] (G = F kron n).
    # El XOR va DESPUES de codificar cada mitad: es la convencion que
    # empareja con la recursion SC (f/g por mitades elementwise).
    left = _polar_encode_recursive(u[: n // 2])
    right = _polar_encode_recursive(u[n // 2:])
    return [left[i] ^ right[i] for i in range(n // 2)] + right


@fail_closed
def polar_encode(info_bits: Sequence[int], n: int, frozen: Sequence[int]) -> List[int]:
    """Codificacion polar: coloca la informacion en posiciones no congeladas."""
    require_finite("polar_encode", locals())
    data = _check_bits(info_bits)
    frozen_set = set(frozen)
    if len(data) != n - len(frozen_set):
        raise SignalsError(SignalsStatus.INVALID, "info_bits debe tener n - |frozen| bits")
    u = [0] * n
    di = 0
    for i in range(n):
        if i not in frozen_set:
            u[i] = data[di]
            di += 1
    return _polar_encode_recursive(u)


def _f_llr(a: float, b: float) -> float:
    """Funcion f (check-node) exacta: boxplus con signo."""
    return 2.0 * math.atanh(max(-1.0 + 1e-12, min(1.0 - 1e-12, math.tanh(a / 2.0) * math.tanh(b / 2.0))))


def _g_llr(a: float, b: float, u: int) -> float:
    """Funcion g: b + (1-2u)*a (exacta para el canal sumado)."""
    return b + (1.0 - 2.0 * u) * a


def _sc_decode(llrs: List[float], frozen_set: set, offset: int) -> Tuple[List[int], List[int]]:
    """Devuelve (u_hat_segmento, x_hat_segmento) por recursion SC."""
    n = len(llrs)
    if n == 1:
        idx = offset
        if idx in frozen_set:
            bit = 0
        else:
            bit = 0 if llrs[0] >= 0 else 1
        return [bit], [bit]
    half = n // 2
    alpha_left = [_f_llr(llrs[i], llrs[half + i]) for i in range(half)]
    u_left, x_left = _sc_decode(alpha_left, frozen_set, offset)
    # g usa los bits CODIFICADOS parciales x_left (sumas parciales),
    # no los bits de informacion u_left.
    alpha_right = [_g_llr(llrs[i], llrs[half + i], x_left[i]) for i in range(half)]
    u_right, _x_right = _sc_decode(alpha_right, frozen_set, offset + half)
    # u del segmento = [u_izquierda, u_derecha] (el XOR vive dentro del
    # codificador recursivo, no en la concatenacion de u).
    u = list(u_left) + list(u_right)
    x = _polar_encode_recursive(u)
    return u, x


def polar_sc_decode(llrs: Sequence[float], frozen: Sequence[int]) -> Tuple[List[int], List[int]]:
    """Decodificacion SC polar. LLR: log(P(bit0)/P(bit1)) por simbolo recibido.

    Devuelve (bits_de_informacion, palabra_reconstruida).
    """
    require_finite("polar_sc_decode", locals())
    n = len(llrs)
    if n < 2 or (n & (n - 1)) != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud LLR debe ser potencia de dos >= 2")
    frozen_set = set(frozen)
    u_hat, x_hat = _sc_decode([float(v) for v in llrs], frozen_set, 0)
    info = [u_hat[i] for i in range(n) if i not in frozen_set]
    return info, x_hat


