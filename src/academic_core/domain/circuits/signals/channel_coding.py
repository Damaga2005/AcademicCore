# SPDX-License-Identifier: MIT
"""Codificacion de canal (FEC): convolucional/Viterbi, Hamming, LDPC y polar.

Tema: codigos correctores de errores para la cadena de comunicaciones:
convolucionales con decodificacion de Viterbi dura y blanda, Hamming
de bloque con correccion de un error, LDPC regular con construccion
aleatoria sembrada y decodificacion por belief propagation (suma de
productos log-domain), codigo polar con conjunto congelado por
parametros de Bhattacharyya y decodificacion SC recursiva, e
intercaladores de bloque. Todo sin dependencias externas y verificable
contra fuerza bruta (ML exhaustivo) en los tests.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.circuits.signals.errors import SignalsError, SignalsStatus


def _check_bits(bits: Sequence[int], name: str = "bits") -> List[int]:
    out: List[int] = []
    for b in bits:
        bi = int(b) if not isinstance(b, bool) else int(b)
        if bi != b or bi not in (0, 1):
            raise SignalsError(SignalsStatus.INVALID, f"{name} deben ser 0/1; recibido {b!r}")
        out.append(bi)
    return out


# ---------------------------------------------------------------------------
# Codigo convolucional + Viterbi
# ---------------------------------------------------------------------------

def _parity(reg: Sequence[int], taps: Sequence[int]) -> int:
    return sum(int(r) & int(t) for r, t in zip(reg, taps)) % 2


def convolutional_encode(bits: Sequence[int], generators: Sequence[Sequence[int]], terminate: bool = True) -> List[int]:
    """Codificador convolucional (sin realimentacion) de tasa 1/len(generators).

    ``generators``: lista de tuplas de taps (0/1) de longitud K en orden
    [actual, anterior, ...], p. ej. (7,5) octal -> [(1,1,1),(1,0,1)].
    Con ``terminate`` anade K-1 ceros finales para volver al estado cero.
    Salida entrelazada bit a bit por generador.
    """
    if not generators:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un generador")
    K = len(generators[0])
    if K < 2 or any(len(g) != K for g in generators):
        raise SignalsError(SignalsStatus.INVALID, "Todos los generadores deben tener igual longitud K >= 2")
    data = _check_bits(bits)
    if terminate:
        data = data + [0] * (K - 1)
    state = [0] * (K - 1)  # bits anteriores, el mas reciente primero
    out: List[int] = []
    for u in data:
        reg = [u] + state
        for taps in generators:
            out.append(_parity(reg, taps))
        state = reg[: K - 1]
    return out


@dataclass(frozen=True)
class ViterbiResult:
    decoded_bits: List[int]
    path_metric: float
    terminated: bool


def viterbi_decode(received: Sequence[float], generators: Sequence[Sequence[int]], soft: bool = False, terminated: bool = True) -> ViterbiResult:
    """Decodificacion de Viterbi ML del codigo convolucional.

    Duro (``soft=False``): ``received`` son bits 0/1 y la metrica es
    Hamming. Blando: muestras BPSK con bit 1 -> +1 y bit 0 -> -1; la
    metrica de rama es el error cuadratico (equivalente ML en AWGN).
    Con ``terminated`` el decodificador asume estado final cero y
    descarta los K-1 bits de cola.
    """
    if not generators:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un generador")
    K = len(generators[0])
    r = len(generators)
    if K < 2 or any(len(g) != K for g in generators):
        raise SignalsError(SignalsStatus.INVALID, "Generadores invalidos")
    if len(received) % r != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud recibida debe ser multiplo de la tasa (generadores)")
    steps = len(received) // r
    if steps == 0:
        return ViterbiResult(decoded_bits=[], path_metric=0.0, terminated=terminated)
    if not soft:
        rec = _check_bits(list(received), "received")

        def branch_cost(expected: Sequence[int], segment: Sequence[float]) -> float:
            return float(sum(1 for e, s in zip(expected, segment) if int(e) != int(s)))
    else:
        rec_f = [float(v) for v in received]

        def branch_cost_soft(expected: Sequence[int], segment: Sequence[float]) -> float:
            return float(sum((float(s) - (1.0 if e else -1.0)) ** 2 for e, s in zip(expected, segment)))

    # Estados: tuplas de los ultimos K-1 bits (reciente primero).
    def all_states():
        for v in range(1 << (K - 1)):
            yield tuple((v >> (K - 2 - i)) & 1 if K > 2 else v & 1 for i in range(K - 1))

    states = list(all_states())
    INF = float("inf")
    metric = {s: (0.0 if s == tuple([0] * (K - 1)) else INF) for s in states}
    history: List[dict] = []
    for step in range(steps):
        segment = received[step * r:(step + 1) * r]
        new_metric: dict = {}
        back: dict = {}
        for state in states:
            for u in (0, 1):
                reg = [u] + list(state)
                expected = [_parity(reg, taps) for taps in generators]
                nxt = tuple(reg[: K - 1])
                if soft:
                    cost = branch_cost_soft(expected, segment)  # type: ignore[operator]
                else:
                    cost = branch_cost(expected, segment)
                val = metric[state] + cost
                if nxt not in new_metric or val < new_metric[nxt]:
                    new_metric[nxt] = val
                    back[nxt] = (state, u)
        history.append(back)
        metric = new_metric
    if terminated:
        final_state = tuple([0] * (K - 1))
        if metric.get(final_state, INF) == INF:
            final_state = min(metric, key=lambda s: metric[s])
    else:
        final_state = min(metric, key=lambda s: metric[s])
    path_metric = float(metric[final_state])
    decoded_rev: List[int] = []
    cur = final_state
    for step in range(steps - 1, -1, -1):
        prev, u = history[step][cur]
        decoded_rev.append(u)
        cur = prev
    decoded = list(reversed(decoded_rev))
    if terminated:
        decoded = decoded[: max(0, len(decoded) - (K - 1))]
    return ViterbiResult(decoded_bits=decoded, path_metric=path_metric, terminated=terminated)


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

def block_interleave(bits: Sequence[int], rows: int, cols: int) -> List[int]:
    """Escribe por filas y lee por columnas (rellena con ceros al final)."""
    data = _check_bits(bits)
    if rows < 1 or cols < 1:
        raise SignalsError(SignalsStatus.INVALID, "rows/cols >= 1 requeridos")
    padded = data + [0] * (rows * cols - len(data)) if len(data) < rows * cols else data[: rows * cols]
    matrix = [padded[r * cols:(r + 1) * cols] for r in range(rows)]
    return [matrix[r][c] for c in range(cols) for r in range(rows)]


def block_deinterleave(bits: Sequence[int], rows: int, cols: int) -> List[int]:
    """Inversa del intercalado por bloque."""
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


# ---------------------------------------------------------------------------
# LDPC regular + belief propagation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LdpcCode:
    n: int
    k: int
    dv: int
    dc: int
    H: List[List[int]]  # m x n
    seed: int
    info_positions: Tuple[int, ...] = ()  # columnas libres (no pivote)
    parity_positions: Tuple[int, ...] = ()  # columnas pivote


def _gf2_solve_system(H: List[List[int]], word: List[int]) -> Optional[List[int]]:
    """Resuelve H x = word sobre GF(2) por eliminacion (eleccion greedy de pivotes)."""
    m = len(H)
    n = len(H[0]) if m else 0
    # Sistema aumentado con tracking de columnas pivote.
    rows = [row[:] + [word[i]] for i, row in enumerate(H)]
    pivot_cols: List[int] = []
    r = 0
    for c in range(n):
        piv = None
        for i in range(r, m):
            if rows[i][c]:
                piv = i
                break
        if piv is None:
            continue
        rows[r], rows[piv] = rows[piv], rows[r]
        for i in range(m):
            if i != r and rows[i][c]:
                rows[i] = [(a ^ b) for a, b in zip(rows[i], rows[r])]
        pivot_cols.append(c)
        r += 1
        if r == m:
            break
    for i in range(m):
        if all(v == 0 for v in rows[i][:n]) and rows[i][n]:
            return None
    x = [0] * n
    for idx, c in enumerate(pivot_cols):
        x[c] = rows[idx][n]
    return x




def _gf2_rref(H):
    """Forma escalonada reducida GF(2) de H. Devuelve (filas_no_nulas, columnas_pivote)."""
    m = len(H)
    n = len(H[0]) if m else 0
    rows = [list(row) for row in H]
    pivots = []
    r = 0
    for c in range(n):
        piv = None
        for i in range(r, m):
            if rows[i][c]:
                piv = i
                break
        if piv is None:
            continue
        rows[r], rows[piv] = rows[piv], rows[r]
        for i in range(m):
            if i != r and rows[i][c]:
                rows[i] = [a ^ b for a, b in zip(rows[i], rows[r])]
        pivots.append(c)
        r += 1
        if r == m:
            break
    return rows[:r], pivots


def construct_ldpc_code(n: int, dv: int, seed: int = 12345) -> LdpcCode:
    """LDPC regular por crecimiento progresivo de aristas (PEG).

    Cada arista se coloca eligiendo, entre los nodos de chequeo no
    alcanzados al expandir el arbol desde la variable (o los mas
    alejados si todos son alcanzables), el de menor grado: asi se
    maximiza localmente la cintura del grafo de Tanner y el BP
    converge mejor que con una construccion aleatoria simple.
    Tasa nominal 1/2 (m = n//2 chequeos); k efectivo = n - rango(H).
    """
    if n < 4 or dv < 2:
        raise SignalsError(SignalsStatus.INVALID, "n >= 4 y dv >= 2 requeridos")
    m = n // 2
    if dv >= m:
        raise SignalsError(SignalsStatus.INVALID, "dv debe ser menor que el numero de chequeos")
    rng = random.Random(seed)
    H = [[0] * n for _ in range(m)]
    var_neighbors: List[List[int]] = [[] for _ in range(n)]
    check_neighbors: List[List[int]] = [[] for _ in range(m)]
    row_deg = [0] * m

    def choose_check(candidates: List[int]) -> int:
        min_deg = min(row_deg[c] for c in candidates)
        best = [c for c in candidates if row_deg[c] == min_deg]
        return rng.choice(best)

    for j in range(n):
        for _edge in range(dv):
            if _edge == 0:
                chosen = choose_check(list(range(m)))
            else:
                # BFS desde la variable j en el grafo actual.
                visited_checks = set(var_neighbors[j])
                visited_vars = {j}
                frontier_vars = [j]
                # Expansion por niveles hasta agotar o estabilizar.
                while True:
                    new_checks = set()
                    for v in frontier_vars:
                        for c in var_neighbors[v]:
                            if c not in visited_checks:
                                new_checks.add(c)
                    if not new_checks:
                        break
                    visited_checks |= new_checks
                    if len(visited_checks) >= m:
                        break
                    new_vars = set()
                    for c in new_checks:
                        for v in check_neighbors[c]:
                            if v not in visited_vars:
                                new_vars.add(v)
                    if not new_vars:
                        break
                    visited_vars |= new_vars
                    frontier_vars = list(new_vars)
                not_reached = [c for c in range(m) if c not in visited_checks]
                candidates = not_reached if not_reached else list(visited_checks)
                chosen = choose_check(candidates)
            H[chosen][j] = 1
            var_neighbors[j].append(chosen)
            check_neighbors[chosen].append(j)
            row_deg[chosen] += 1
    dc = int(round(n * dv / m)) if m else 0
    _rows_rref, pivot_cols = _gf2_rref(H)
    pivot_set = set(pivot_cols)
    info_positions = tuple(j for j in range(n) if j not in pivot_set)
    k = len(info_positions)
    return LdpcCode(n=n, k=k, dv=dv, dc=dc, H=H, seed=seed, info_positions=info_positions, parity_positions=tuple(pivot_cols))


def ldpc_encode(code: LdpcCode, info_bits: Sequence[int]) -> List[int]:
    """Codifica colocando la informacion en las posiciones libres de H.

    Las posiciones libres/pivote son las del RREF de H calculadas en la
    construccion (``code.info_positions``); H puede tener filas
    dependientes (construccion de Gallager), por lo que k = n - rango(H).
    La palabra cumple H c = 0 y c[info_positions] == info_bits.
    """
    info = _check_bits(info_bits)
    if len(info) != code.k:
        raise SignalsError(SignalsStatus.INVALID, f"Se necesitan {code.k} bits de informacion")
    rref, pivot_cols = _gf2_rref(code.H)
    c = [0] * code.n
    for pos, bit in zip(code.info_positions, info):
        c[pos] = bit
    for row_idx, pc in enumerate(pivot_cols):
        val = 0
        row = rref[row_idx]
        for fp in code.info_positions:
            val ^= row[fp] & c[fp]
        c[pc] = val
    return c


def ldpc_syndrome(code: LdpcCode, word: Sequence[int]) -> List[int]:
    """Sindorme H*w (todo ceros si es palabra de codigo)."""
    w = _check_bits(word)
    if len(w) != code.n:
        raise SignalsError(SignalsStatus.INVALID, "Longitud de palabra invalida")
    return [sum(code.H[i][j] & w[j] for j in range(code.n)) % 2 for i in range(len(code.H))]


def _boxplus(a: float, b: float) -> float:
    # log(exp(-a)+exp(-b)) con estabilidad numerica.
    m = min(a, b)
    if abs(a - b) > 60:
        return m
    return m + math.log1p(math.exp(-abs(a - b)))


def ldpc_decode_bp(code: LdpcCode, llrs: Sequence[float], max_iterations: int = 50) -> Tuple[List[int], int, bool]:
    """Decodificacion BP (suma de productos) flooding.

    ``llrs[j] = log(P(c_j=0)/P(c_j=1))`` canal. Devuelve (palabra,
    iteraciones usadas, sindrome cero).
    """
    if len(llrs) != code.n or max_iterations < 1:
        raise SignalsError(SignalsStatus.INVALID, "LLRs de longitud n e iteraciones >= 1 requeridas")
    m = len(code.H)
    n = code.n
    Lch = [float(v) for v in llrs]
    # Vecinos
    v_neighbors = [[j for j in range(n) if code.H[i][j]] for i in range(m)]
    c_neighbors = [[i for i in range(m) if code.H[i][j]] for j in range(n)]
    # Mensajes variable->check inicializados al canal.
    msg_vc = { (j, i): Lch[j] for j in range(n) for i in c_neighbors[j] }
    dec = [0 if v >= 0 else 1 for v in Lch]
    for it in range(1, max_iterations + 1):
        # Check -> variable (regla tanh / boxplus en cadena).
        msg_cv = {}
        for i in range(m):
            neigh = v_neighbors[i]
            for j in neigh:
                # producto de signos y boxplus de magnitudes del resto
                sign = 1.0
                vals = []
                for jj in neigh:
                    if jj == j:
                        continue
                    v = msg_vc[(jj, i)]
                    sign *= 1.0 if v >= 0 else -1.0
                    vals.append(abs(v))
                if not vals:
                    msg_cv[(i, j)] = Lch[j]
                    continue
                # Suma de productos en LLR: 2 atanh(prod tanh(v/2))
                prod = 1.0
                for v in vals:
                    prod *= math.tanh(v / 2.0)
                mag = 2.0 * math.atanh(max(-1.0 + 1e-12, min(1.0 - 1e-12, prod)))
                msg_cv[(i, j)] = sign * abs(mag)
        # Variable -> check y decision.
        total = list(Lch)
        for j in range(n):
            for i in c_neighbors[j]:
                total[j] += msg_cv[(i, j)]
        dec = [0 if v >= 0 else 1 for v in total]
        if all(v == 0 for v in ldpc_syndrome(code, dec)):
            return dec, it, True
        for (j, i) in list(msg_vc.keys()):
            msg_vc[(j, i)] = total[j] - msg_cv[(i, j)]
    return dec, max_iterations, all(v == 0 for v in ldpc_syndrome(code, dec))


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


def polar_encode(info_bits: Sequence[int], n: int, frozen: Sequence[int]) -> List[int]:
    """Codificacion polar: coloca la informacion en posiciones no congeladas."""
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
    n = len(llrs)
    if n < 2 or (n & (n - 1)) != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud LLR debe ser potencia de dos >= 2")
    frozen_set = set(frozen)
    u_hat, x_hat = _sc_decode([float(v) for v in llrs], frozen_set, 0)
    info = [u_hat[i] for i in range(n) if i not in frozen_set]
    return info, x_hat

# ---------------------------------------------------------------------------
# Codigo turbo (RSC + BCJR max-log-MAP iterativo)
# ---------------------------------------------------------------------------

# Constituyente RSC tipo LTE: realimentacion 13 octal (1011),
# alimentacion 15 octal (1101), memoria 3. Estado: (a[n-1], a[n-2], a[n-3]).
# a[n] = u[n] ^ a[n-2] ^ a[n-3];  p[n] = a[n] ^ a[n-1] ^ a[n-3].
_TURBO_FB = (1, 0, 1, 1)
_TURBO_FF = (1, 1, 0, 1)


def _rsc_step(state: Tuple[int, int, int], u: int) -> Tuple[int, Tuple[int, int, int]]:
    """Un paso RSC: devuelve (paridad, nuevo_estado)."""
    a_cur = u ^ state[1] ^ state[2]
    parity = a_cur ^ state[0] ^ state[2]
    return parity, (a_cur, state[0], state[1])


def _rsc_transitions():
    states = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    trans = {}
    for s in states:
        for u in (0, 1):
            p, ns = _rsc_step(s, u)
            trans[(s, u)] = (p, ns)
    return states, trans


_TURBO_STATES, _TURBO_TRANS = _rsc_transitions()


def _rsc_encode(bits: Sequence[int]) -> Tuple[List[int], List[int]]:
    """Codifica un constituyente RSC: (sistematicos=bits, paridad)."""
    state = (0, 0, 0)
    parity: List[int] = []
    for u in bits:
        p, state = _rsc_step(state, int(u))
        parity.append(p)
    return list(bits), parity


def turbo_interleaver(n: int, seed: int = 4242) -> List[int]:
    """Permutacion sembrada: interleaved[i] = bits[perm[i]]."""
    if n < 1:
        raise SignalsError(SignalsStatus.INVALID, "n debe ser >= 1")
    rng = random.Random(seed)
    perm = list(range(n))
    rng.shuffle(perm)
    return perm


def turbo_encode(info_bits: Sequence[int], interleaver: Sequence[int]) -> Tuple[List[int], List[int], List[int]]:
    """Codificador turbo tasa 1/3: (sistematico, paridad1, paridad2).

    Sin terminacion de cola (estado inicial cero, decodificador con
    estados finales libres): convencion documentada del bloque.
    """
    info = _check_bits(info_bits)
    if len(interleaver) != len(info) or sorted(interleaver) != list(range(len(info))):
        raise SignalsError(SignalsStatus.INVALID, "El interleaver debe ser una permutacion de 0..n-1")
    interleaved = [info[interleaver[i]] for i in range(len(info))]
    sys1, par1 = _rsc_encode(info)
    _sys2, par2 = _rsc_encode(interleaved)
    return sys1, par1, par2


def _logsumexp(values: List[float]) -> float:
    """log(sum(exp(values))) estable (salvo -inf si todo es -inf)."""
    m = max(values)
    if m == float("-inf"):
        return m
    return m + math.log(sum(math.exp(v - m) for v in values))


def _bcjr_logmap(sys_llr: Sequence[float], par_llr: Sequence[float], prior_llr: Sequence[float]) -> Tuple[List[float], List[float]]:
    """BCJR log-MAP exacto (suma-producto) de un constituyente RSC.

    LLR convencion: L = log(P(bit=0)/P(bit=1)). A diferencia del
    max-log-MAP, el extrinseco log-MAP si depende de los priori de los
    demas bits (via las sumas log-sum-exp), por lo que la iteracion
    turbo aporta refinamiento real.
    """
    n = len(sys_llr)
    NEG = float("-inf")
    alpha = [{s: (0.0 if s == (0, 0, 0) else NEG) for s in _TURBO_STATES}]
    for t in range(n):
        cur = alpha[-1]
        acc = {s: [] for s in _TURBO_STATES}
        for s in _TURBO_STATES:
            if cur[s] == NEG:
                continue
            for u in (0, 1):
                p_par, ns = _TURBO_TRANS[(s, u)]
                gamma = 0.5 * (sys_llr[t] if u == 0 else -sys_llr[t])
                gamma += 0.5 * (par_llr[t] if p_par == 0 else -par_llr[t])
                gamma += 0.5 * (prior_llr[t] if u == 0 else -prior_llr[t])
                acc[ns].append(cur[s] + gamma)
        alpha.append({s: (_logsumexp(vals) if vals else NEG) for s, vals in acc.items()})
    beta_next = {s: 0.0 for s in _TURBO_STATES}
    posterior_rev: List[float] = []
    for t in range(n - 1, -1, -1):
        terms0: List[float] = []
        terms1: List[float] = []
        acc_beta = {s: [] for s in _TURBO_STATES}
        for s in _TURBO_STATES:
            if alpha[t][s] == NEG:
                continue
            for u in (0, 1):
                p_par, ns = _TURBO_TRANS[(s, u)]
                gamma = 0.5 * (sys_llr[t] if u == 0 else -sys_llr[t])
                gamma += 0.5 * (par_llr[t] if p_par == 0 else -par_llr[t])
                gamma += 0.5 * (prior_llr[t] if u == 0 else -prior_llr[t])
                val = alpha[t][s] + gamma + beta_next[ns]
                (terms0 if u == 0 else terms1).append(val)
                acc_beta[s].append(gamma + beta_next[ns])
        posterior_rev.append(_logsumexp(terms0) - _logsumexp(terms1))
        beta_next = {s: (_logsumexp(vals) if vals else NEG) for s, vals in acc_beta.items()}
    posterior = list(reversed(posterior_rev))
    extrinsic = [posterior[t] - prior_llr[t] - sys_llr[t] for t in range(n)]
    return posterior, extrinsic


def turbo_decode(
    sys_llr: Sequence[float],
    par1_llr: Sequence[float],
    par2_llr: Sequence[float],
    interleaver: Sequence[int],
    n_iterations: int = 6,
) -> Tuple[List[int], List[float]]:
    """Decodificacion turbo iterativa (BCJR log-MAP sobre ambos constituyentes).

    ``par2_llr`` esta en el orden entrelazado transmitido. Devuelve
    (bits decididos, LLR total final); L>0 -> bit 0.
    """
    n = len(sys_llr)
    if not (len(par1_llr) == n and len(par2_llr) == n):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "LLRs de igual longitud requeridos")
    if sorted(interleaver) != list(range(n)):
        raise SignalsError(SignalsStatus.INVALID, "El interleaver debe ser una permutacion")
    if n_iterations < 1:
        raise SignalsError(SignalsStatus.INVALID, "n_iterations debe ser >= 1")
    sys_interleaved = [float(sys_llr[interleaver[i]]) for i in range(n)]
    extrinsic2_deint = [0.0] * n
    posterior = [float(v) for v in sys_llr]
    for _it in range(n_iterations):
        _post1, ext1 = _bcjr_logmap(sys_llr, par1_llr, extrinsic2_deint)
        prior2 = [ext1[interleaver[i]] for i in range(n)]
        post2, ext2 = _bcjr_logmap(sys_interleaved, par2_llr, prior2)
        extrinsic2_deint = [0.0] * n
        for i in range(n):
            extrinsic2_deint[interleaver[i]] = ext2[i]
        posterior = [0.0] * n
        for i in range(n):
            posterior[interleaver[i]] = post2[i]
    bits = [0 if v >= 0 else 1 for v in posterior]
    return bits, posterior


def llr_bpsk(samples: Sequence[float], noise_var: float) -> List[float]:
    """LLR=log(P0/P1) para BPSK bit0->-1, bit1->+1 en AWGN(sigma2): L=-2y/sigma2."""
    if noise_var <= 0:
        raise SignalsError(SignalsStatus.INVALID, "noise_var debe ser > 0")
    return [-2.0 * float(y) / noise_var for y in samples]