"""Exact rational linear solve over `Fraction`.

No numpy/scipy (none exist anywhere in this repo; see F8-B audit) and no
floats: every matrix/vector entry is a `fractions.Fraction`, so elimination
introduces zero rounding error and singularity is `pivot == 0` exactly.

Two algorithms, same contract:

- `solve_exact` (2026-11-12, CI-6 §8.15): **sparse** Gaussian elimination.
  Rows are dicts of their non-zero entries, so the work is proportional to
  the fill-in, not to n³ (a 100-node ladder went from ~950 000 `Fraction`
  operations to a few thousand). Pivot (Markowitz-like, deterministic): the
  free column with the fewest candidate rows, then among those the row with
  the fewest non-zeros (ties: lowest index). With exact
  arithmetic the pivot order cannot change the result: a unique solution is
  unique, and the rank is an invariant of the matrix, so UNIQUE / SINGULAR /
  INCONSISTENT and `rank` are those of the dense algorithm.
- `solve_exact_denso`: the original dense Gauss-Jordan (rows scanned in
  index order). Kept as an independent reference: `grafo_solver` (the T6-2
  second path) uses it, and the tests contrast both on random and singular
  systems.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from math import gcd, lcm


class LinearSolveStatus(Enum):
    UNIQUE = "unique"
    SINGULAR = "singular"
    INCONSISTENT = "inconsistent"


@dataclass(frozen=True)
class LinearSolveOutcome:
    status: LinearSolveStatus
    solution: tuple[Fraction, ...] | None
    rank: int


def solve_exact(matrix: list[list[Fraction]], rhs: list[Fraction]) -> LinearSolveOutcome:
    """Solve `matrix @ x = rhs` over the rationals by integer-cleared sparse elimination.

    Same contract and same bit-for-bit exact `Fraction` result as `solve_exact_denso`:
    each row is scaled by the LCM of its denominators so elimination runs in exact
    arbitrary-precision Python `int` (one `gcd` per eliminated row instead of two
    `gcd`s per non-zero entry), with periodic row-content reduction to keep integers
    compact. Back-substitution produces exact `Fraction` values.
    """
    n = len(matrix)
    if any(len(row) != n for row in matrix) or len(rhs) != n:
        raise ValueError("solve_exact requires a square matrix matching rhs length")

    # Convert each row + rhs entry to exact integer row by scaling with row LCM
    filas: list[dict[int, int]] = []
    b: list[int] = [0] * n
    for i, row in enumerate(matrix):
        rb = rhs[i]
        fb = rb if type(rb) is Fraction else Fraction(rb)
        den = fb.denominator
        nz: list[tuple[int, Fraction]] = []
        for j, v in enumerate(row):
            if v:
                fv = v if type(v) is Fraction else Fraction(v)
                nz.append((j, fv))
                if fv.denominator != 1:
                    den = lcm(den, fv.denominator)
        if den == 1:
            filas.append({j: fv.numerator for j, fv in nz})
            b[i] = fb.numerator
        else:
            filas.append({j: fv.numerator * (den // fv.denominator) for j, fv in nz})
            b[i] = fb.numerator * (den // fb.denominator)

    # columna -> filas aún no pivotadas que la tienen
    por_col: list[set[int]] = [set() for _ in range(n)]
    for i, f in enumerate(filas):
        for j in f:
            por_col[j].add(i)

    pivotes: list[tuple[int, int]] = []          # (columna, fila)
    libres = set(range(n))                       # columnas sin pivote
    while True:
        col = -1
        mejor = n + 1
        for c in libres:
            k = len(por_col[c])
            if 0 < k < mejor or (k == mejor and c < col):
                col, mejor = c, k
                if mejor == 1 and col == 0:
                    break
        if col < 0:
            break
        libres.discard(col)
        cand = por_col[col]
        p = min(cand, key=lambda r: (len(filas[r]), r))
        fp = filas[p]
        vp = fp[col]
        bp = b[p]
        for j in fp:
            por_col[j].discard(p)
        fp_rest = [(j, v) for j, v in fp.items() if j != col]
        for r in list(cand):
            fr = filas[r]
            vr = fr.pop(col)
            por_col[col].discard(r)
            g = gcd(vp, vr)
            m_r = vp // g
            m_p = vr // g
            if m_r < 0:
                m_r = -m_r
                m_p = -m_p
            if m_r != 1:
                for j in fr:
                    fr[j] *= m_r
                if b[r]:
                    b[r] *= m_r
            for j, v in fp_rest:
                if j in fr:
                    nuevo = fr[j] - m_p * v
                    if nuevo:
                        fr[j] = nuevo
                    else:
                        del fr[j]
                        por_col[j].discard(r)
                else:
                    fr[j] = -m_p * v
                    por_col[j].add(r)
            if bp:
                b[r] -= m_p * bp
            # Reduce row content when integers grow large (keeps bit-length bounded)
            if fr:
                first_v = next(iter(fr.values()))
                if first_v.bit_length() > 64 or b[r].bit_length() > 64:
                    rg = gcd(b[r], *fr.values())
                    if rg > 1:
                        for j in fr:
                            fr[j] //= rg
                        b[r] //= rg
        pivotes.append((col, p))

    rank = len(pivotes)
    if rank < n:
        pivotadas = {r for _c, r in pivotes}
        for r in range(n):
            if r not in pivotadas and b[r] != 0:   # su parte de la matriz ya es 0
                return LinearSolveOutcome(LinearSolveStatus.INCONSISTENT, None, rank)
        return LinearSolveOutcome(LinearSolveStatus.SINGULAR, None, rank)

    x: list[Fraction] = [Fraction(0)] * n
    for col, r in reversed(pivotes):
        fr = filas[r]
        acc = Fraction(b[r])
        for j, v in fr.items():
            if j != col:
                xj = x[j]
                if xj:
                    acc -= v * xj
        x[col] = acc / fr[col]
    return LinearSolveOutcome(LinearSolveStatus.UNIQUE, tuple(x), rank)


def solve_exact_denso(matrix: list[list[Fraction]], rhs: list[Fraction]) -> LinearSolveOutcome:
    """Solve `matrix @ x = rhs` over the rationals via dense Gauss-Jordan.

    The original algorithm (reference for `solve_exact`).

    `matrix` must be square (n x n); `rhs` must have length n. Returns
    UNIQUE with the solution when the system has full rank; SINGULAR when
    rank-deficient but consistent (infinitely many solutions); INCONSISTENT
    when rank-deficient and contradictory (no solution).
    """
    n = len(matrix)
    if any(len(row) != n for row in matrix) or len(rhs) != n:
        raise ValueError("solve_exact requires a square matrix matching rhs length")

    # augmented matrix, row-major, deep copy so caller's matrix is untouched
    aug = [[Fraction(matrix[i][j]) for j in range(n)] + [Fraction(rhs[i])] for i in range(n)]

    pivot_row_of_col: dict[int, int] = {}
    row = 0
    for col in range(n):
        pivot_row = None
        for r in range(row, n):
            if aug[r][col] != 0:
                pivot_row = r
                break
        if pivot_row is None:
            continue
        aug[row], aug[pivot_row] = aug[pivot_row], aug[row]
        pivot_val = aug[row][col]
        aug[row] = [v / pivot_val for v in aug[row]]
        for r in range(n):
            if r == row:
                continue
            factor = aug[r][col]
            if factor != 0:
                aug[r] = [aug[r][k] - factor * aug[row][k] for k in range(n + 1)]
        pivot_row_of_col[col] = row
        row += 1

    rank = row
    if rank < n:
        for r in range(rank, n):
            if all(aug[r][k] == 0 for k in range(n)) and aug[r][n] != 0:
                return LinearSolveOutcome(LinearSolveStatus.INCONSISTENT, None, rank)
        return LinearSolveOutcome(LinearSolveStatus.SINGULAR, None, rank)

    solution = [Fraction(0)] * n
    for col, r in pivot_row_of_col.items():
        solution[col] = aug[r][n]
    return LinearSolveOutcome(LinearSolveStatus.UNIQUE, tuple(solution), rank)
