# SPDX-License-Identifier: MIT
"""Qué es cada punto de Lagrange: máximo, mínimo o ninguno de los dos.

En un punto regular de g = 0 con ∇f = Σ λᵢ·∇gᵢ manda la segunda derivada de L = f − Σ λᵢ·gᵢ, mirada solo en las direcciones tangentes a
la restricción: si es siempre positiva hay un mínimo relativo, si es siempre negativa un máximo, y si cambia de signo ninguno. Si se
anula en alguna dirección no se dice nada. Cuando la restricción no se va al infinito, el mayor y el menor valor son además absolutos.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import derive_mv
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace

_CASI = 1e-9


def _escalon(m: list[list[float]], columnas: int) -> tuple[list[list[float]], list[int]]:
    m, pivotes, fila = [list(f) for f in m], [], 0
    for c in range(columnas):
        p = max(range(fila, len(m)), key=lambda i: abs(m[i][c]), default=None)
        if p is None or abs(m[p][c]) < _CASI:
            continue
        m[fila], m[p] = m[p], m[fila]
        m[fila] = [v / m[fila][c] for v in m[fila]]
        for i in range(len(m)):
            if i != fila:
                m[i] = [a - m[i][c] * b for a, b in zip(m[i], m[fila], strict=True)]
        pivotes.append(c)
        fila += 1
    return m, pivotes


def _signo(m: list[list[float]]) -> int | None:
    """1 si la matriz simétrica es definida positiva, −1 si negativa, 0 si cambia de signo; None si no se sabe (algún autovalor casi nulo)."""
    m, signos, n = [list(f) for f in m], set(), len(m)
    talla = max((abs(v) for f in m for v in f), default=0.0)
    if talla < _CASI:
        return None
    for k in range(n):                                         # eliminación simétrica: los signos de los pivotes son los de los autovalores
        p = max(range(k, n), key=lambda i: abs(m[i][i]))
        if abs(m[p][p]) < 1e-8 * talla:
            fuera = max((abs(m[i][j]) for i in range(k, n) for j in range(k, n) if i != j), default=0.0)
            return 0 if fuera > 1e-6 * talla else 0 if signos == {1, -1} else None
        m[k], m[p] = m[p], m[k]
        for f in m:
            f[k], f[p] = f[p], f[k]
        signos.add(1 if m[k][k] > 0 else -1)
        for i in range(k + 1, n):
            t = m[i][k] / m[k][k]
            m[i] = [a - t * b for a, b in zip(m[i], m[k], strict=True)]
    return 0 if len(signos) == 2 else signos.pop()


def clase(f: mx.Expr, gs: list[mx.Expr], letras: list[str], punto: tuple) -> int | None:
    """1 mínimo, −1 máximo, 0 ninguno, None si la segunda derivada no lo decide o el punto no es regular."""
    env = {}
    for v, c in zip(letras, punto, strict=True):
        env[v] = float(c) if not isinstance(c, mx.Expr) else mx.valor_real(c, {})
    n = len(letras)

    def vale(e: mx.Expr) -> float:
        r = mx.valor_real(e, env)
        if r is None:
            raise ValueError
        return float(r)

    try:
        df, dg = ([[derive_mv.differentiate(h, v, Trace()) for v in letras] for h in hs] for hs in ([f], gs))
        gf, gg = [vale(d) for d in df[0]], [[vale(d) for d in fila] for fila in dg]
        # ∇f = Σ λᵢ·∇gᵢ
        sistema, pivotes = _escalon([[gg[i][j] for i in range(len(gs))] + [gf[j]] for j in range(n)], len(gs))
        if len(pivotes) < len(gs) or any(abs(fila[-1]) > 1e-6 * (1 + max(map(abs, gf))) for fila in sistema[len(gs):]):
            return None
        lam = [sistema[i][-1] for i in range(len(gs))]
        h = [[vale(derive_mv.differentiate(df[0][i], letras[j], Trace())) - sum(k * vale(derive_mv.differentiate(dg[q][i], letras[j], Trace())) for q, k in enumerate(lam))
              for j in range(n)] for i in range(n)]
    except (ValueError, ArithmeticError, TypeError):
        return None
    tangente, pivotes = _escalon(gg, n)
    base = []
    for libre in (c for c in range(n) if c not in pivotes):
        v = [0.0] * n
        v[libre] = 1.0
        for fila, p in enumerate(pivotes):
            v[p] = -tangente[fila][libre]
        base.append(v)
    return _signo([[sum(u[i] * h[i][j] * w[j] for i in range(n) for j in range(n)) for w in base] for u in base]) if base else None


def nombres(f: mx.Expr, gs: list[mx.Expr], letras: list[str], puntos: list[tuple], acotada: bool, trace: Trace) -> list[str]:
    """Cómo se llama cada punto; "" si no se ha podido decidir."""
    valores = [float(v) if not isinstance(v, mx.Expr) else float(mx.valor_real(v, {})) for _p, v in puntos]
    alto, bajo = max(valores), min(valores)
    salen, segunda = [], False
    for (p, _v), v in zip(puntos, valores, strict=True):
        if acotada and alto - bajo > 1e-9 * (1 + abs(alto)) and (abs(v - alto) < 1e-9 * (1 + abs(alto)) or abs(v - bajo) < 1e-9 * (1 + abs(bajo))):
            salen.append("máximo absoluto" if abs(v - alto) < 1e-9 * (1 + abs(alto)) else "mínimo absoluto")
            continue
        s = clase(f, gs, letras, p)
        segunda = segunda or s is not None
        salen.append({1: "mínimo relativo", -1: "máximo relativo", 0: "ni máximo ni mínimo", None: ""}[s])
    if segunda:
        trace.regla("mv.lagrange_segunda", "En los demás puntos se mira el signo de la segunda derivada de f − λ·g en las direcciones tangentes a la restricción" if acotada else
                    "Se mira el signo de la segunda derivada de f − λ·g en las direcciones tangentes a la restricción",
                    why="positivo en todas, un mínimo relativo; negativo en todas, un máximo; si cambia de signo, ninguno de los dos")
    return salen


__all__ = ["clase", "nombres"]
