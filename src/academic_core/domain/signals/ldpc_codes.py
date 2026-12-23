from __future__ import annotations
import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.convolutional_codes import _check_bits
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry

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


@engine_entry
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
    require_finite("ldpc_encode", locals())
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
    require_finite("ldpc_syndrome", locals())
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
    require_finite("ldpc_decode_bp", locals())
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


