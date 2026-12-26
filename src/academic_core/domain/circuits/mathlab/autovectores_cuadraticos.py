# SPDX-License-Identifier: MIT
"""Los autovectores de una matriz con números racionales cuando el autovalor es a ± √D, también con D negativo: [0 −1; 1 0] tiene λ = ± i.

Se resuelve (A − λI)·v = 0 por Gauss con números u + w·√D (u y w fracciones), sin decimales, y se comprueba A·v = λ·v en cada uno.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import autovalores_exactos, diagonalizacion, mvexpr_presentacion, valores_exactos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.errors import UnsupportedError, ValidationError

Par = tuple[Fraction, Fraction]                             # u + w·√D


def _por(x: Par, y: Par, d: Fraction) -> Par:
    return x[0] * y[0] + x[1] * y[1] * d, x[0] * y[1] + x[1] * y[0]


def _inverso(x: Par, d: Fraction) -> Par:
    n = x[0] ** 2 - d * x[1] ** 2                           # no es 0: D no es un cuadrado
    return x[0] / n, -x[1] / n


def _menos(x: Par, y: Par) -> Par:
    return x[0] - y[0], x[1] - y[1]


def _leido(v: object) -> tuple[Par, Fraction] | None:
    """λ como (u, w) y su D; None si no es de grado dos."""
    if isinstance(v, Fraction | int):
        return (Fraction(v), Fraction(0)), Fraction(-1)
    complejo = isinstance(v, tuple)
    parte = v[1] if complejo else v
    if isinstance(parte, Fraction | int):
        c = (Fraction(parte), Fraction(0), 1)
    else:
        c = diagonalizacion._cuad_mx(parte)
    if c is None:
        return None
    p, q, d = c
    if complejo:                                            # re + im·i, con im = p o im = q·√d
        if p and q or not isinstance(v[0], Fraction | int):
            return None
        return ((Fraction(v[0]), p), Fraction(-1)) if not q else ((Fraction(v[0]), q), -Fraction(d))
    return (p, q), Fraction(d)


def _nucleo(m: list[list[Par]], d: Fraction) -> list[list[Par]]:
    n, m, pivotes, fila = len(m), [list(f) for f in m], [], 0
    cero, uno = (Fraction(0), Fraction(0)), (Fraction(1), Fraction(0))
    for col in range(n):
        p = next((r for r in range(fila, n) if any(m[r][col])), None)
        if p is None:
            continue
        m[fila], m[p] = m[p], m[fila]
        inv = _inverso(m[fila][col], d)
        m[fila] = [_por(x, inv, d) for x in m[fila]]
        for r in range(n):
            if r != fila and any(m[r][col]):
                f = m[r][col]
                m[r] = [_menos(x, _por(f, y, d)) for x, y in zip(m[r], m[fila], strict=True)]
        pivotes.append(col)
        fila += 1
    base = []
    for libre in (j for j in range(n) if j not in pivotes):
        v = [cero] * n
        v[libre] = uno
        for k, c in enumerate(pivotes):
            v[c] = _menos(cero, m[k][libre])
        base.append(v)
    return base


def _escrito(x: Par, d: Fraction) -> str:
    """u + w·√D, con la i fuera si D es negativo."""
    u, w = x
    if not w:
        return str(u)
    raiz = valores_exactos.exactos(A.Root(2, A.Num(w * w * abs(d))))
    t = mvexpr_presentacion.pretty(raiz)
    if d < 0:
        t = "i" if t == "1" else f"{t}i" if t.isdigit() else f"{t}·i"
    return f"{'-' if w < 0 else ''}{t}" if not u else f"{u} {'-' if w < 0 else '+'} {t}"


def vectores(m: list[list[Fraction]], trace) -> dict[str, list[str]]:
    """Cada autovalor, escrito, con sus vectores."""
    n, out = len(m), {}
    for v in autovalores_exactos.autovalores(m, trace):
        nombre = autovalores_exactos.texto_autovalor(v)
        if nombre in out:
            continue
        leido = _leido(v)
        if leido is None:
            raise UnsupportedError("NO_RULE: solo se dan los autovectores exactos si cada autovalor sale de una ecuación de grado uno o dos")
        lam, d = leido
        base = _nucleo([[(Fraction(m[i][j]) - (lam[0] if i == j else 0), -lam[1] if i == j else Fraction(0)) for j in range(n)] for i in range(n)], d)
        for w in base:
            for i in range(n):
                suma = (sum((m[i][k] * w[k][0] for k in range(n)), Fraction(0)), sum((m[i][k] * w[k][1] for k in range(n)), Fraction(0)))
                if suma != _por(lam, w[i], d):
                    raise ValidationError(f"DISCREPANT: A·v no da λ·v con λ = {nombre}")
        out[nombre] = ["(" + ", ".join(_escrito(x, d) for x in w) + ")" for w in base]
        trace.regla("algebra.nucleo", f"λ = {nombre}: (A − λI)·v = 0 da v = " + ", ".join(out[nombre]))
    return out


__all__ = ["vectores"]
