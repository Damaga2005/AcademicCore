# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``laplace.py``.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``laplace_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: decimales, Fraccion, transformada_termino.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

S = "s"


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


limpio = Q.limpio


def _cachea_valor_raiz_real() -> None:
    """Memoiza la valoración numérica de ``mx.RealRoot`` (no su definición exacta).

    ``mx._raiz_real`` vuelve a aislar por Sturm la raíz en cada aparición; con
    cinco raíces exactas en una inversa, ``limpio`` y la ida y vuelta repiten
    ese cálculo cientos de veces. El nodo es inmutable y su valor depende solo
    de (polinomio, índice), así que memorizarlo no cambia ningún resultado:
    acelera la comprobación numérica sin tocar la representación exacta.
    """
    from functools import lru_cache

    original = mx._raiz_real
    if getattr(original, "_con_cache", False):
        return

    @lru_cache(maxsize=1024)
    def cached(e):
        return original(e)

    cached._con_cache = True
    mx._raiz_real = cached


_cachea_valor_raiz_real()


def _racional(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        r = MI._racional(limpio(e))
        return r if r is not None else limpio(e)
    except Exception:  # noqa: BLE001
        return limpio(e)


# ---------------------------------------------------------------------------
# polinomios con coeficientes expresión (listas de grado bajo a alto)
# ---------------------------------------------------------------------------


def _p_suma(a, b):
    n = max(len(a), len(b))
    cero = mx.Num(Fraction(0))
    return [limpio(mx.Add(a[i] if i < len(a) else cero, b[i] if i < len(b) else cero))
            for i in range(n)]


def _p_mul(a, b):
    out = [mx.Num(Fraction(0))] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = mx.Add(out[i + j], mx.Mul(x, y))
    return [limpio(c) for c in out]


def _p_expr(p, var: str = S) -> mx.Expr:
    total = None
    for k, c in enumerate(p):
        if Q.es_cero(c):
            continue
        m = c if k == 0 else mx.Mul(c, mx.Sym(var) if k == 1 else mx.Pow(mx.Sym(var), mx.Num(k)))
        total = m if total is None else mx.Add(total, m)
    return limpio(total) if total is not None else mx.Num(Fraction(0))


def _exp_retardo(a: mx.Expr, var: str = S) -> str:
    """e^(−a·s) legible: e^(−s), e^(−2s), e^(−π·s)."""
    v = mx.exact_value(a)
    if v is not None and not mx.variables(a):
        v = Fraction(v)
        return f"e^(−{var})" if v == 1 else f"e^(−{v}{var})" if v.denominator == 1 else \
            f"e^(−({v}){var})"
    return f"e^(−{mx.pretty(a)}·{var})"


def decimales(texto: str) -> str:
    """Fracciones enormes (decimales binarios exactos) → ≈ con 10 cifras."""
    import re

    def cambia(m):
        a, b = int(m.group(1)), int(m.group(2))
        return f"{a / b:.10g}"
    return re.sub(r"(-?\d+)/(\d{7,})", cambia, texto)


def _poli_txt(p, var: str = S) -> str:
    """Polinomio en potencias decrecientes: «s^2 + 4·s + 13»."""
    partes = []
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if Q.es_cero(c):
            continue
        v = mx.exact_value(c)
        pot = "" if k == 0 else var if k == 1 else f"{var}^{k}"
        if v is not None and not mx.variables(c):
            v = Fraction(v)
            signo = "-" if v < 0 else "+"
            mag = abs(v)
            cuerpo = (str(mag) if not pot else (pot if mag == 1 else f"{mag}·{pot}"))
        else:
            ct = mx.text(c)
            signo = "+"
            if ct.startswith("-"):
                signo, ct = "-", ct[1:]
            if any(op in ct for op in " +-") and pot:
                ct = f"({ct})"
            cuerpo = ct if not pot else f"{ct}·{pot}"
        partes.append((signo, cuerpo))
    if not partes:
        return "0"
    texto = ("-" if partes[0][0] == "-" else "") + partes[0][1]
    for signo, cuerpo in partes[1:]:
        texto += f" {signo} {cuerpo}"
    return texto


def _q_a_expr(p: list[Fraction], var: str = S) -> mx.Expr:
    return _p_expr([mx.Num(c) if c >= 0 else mx.Neg(mx.Num(-c)) for c in p], var)


# ---------------------------------------------------------------------------
# directa
# ---------------------------------------------------------------------------


@dataclass
class Fraccion:
    """e^{−a·s}·num(s)/den(s): num con coeficientes expresión, den en ℚ si se puede."""

    retardo: mx.Expr
    num: list
    den: list            # list[Fraction] o list[mx.Expr]

    def expr(self) -> mx.Expr:
        r = mx.Div(_p_expr(self.num), _p_expr(self.den) if not isinstance(self.den[0], Fraction)
                   else _q_a_expr(self.den))
        r = _racional(r)
        if Q.es_cero(self.retardo):
            return r
        return mx.Mul(mx.Call("exp", (limpio(mx.Neg(mx.Mul(self.retardo, mx.Sym(S)))),)), r)


def _re_im(m: int, X: list, beta: mx.Expr, parte: str) -> list:
    """Re o Im de (X + iβ)^m con X un polinomio en s (coeficientes expresión)."""
    total = [mx.Num(Fraction(0))]
    Xk = [[mx.Num(Fraction(1))]]
    for _ in range(m):
        Xk.append(_p_mul(Xk[-1], X))
    for k in range(m + 1):
        if (parte == "re") != (k % 2 == 0):
            continue
        signo = (-1) ** (k // 2) if k % 2 == 0 else (-1) ** ((k - 1) // 2)
        c = limpio(mx.Mul(mx.Num(Fraction(signo * math.comb(m, k))),
                          mx.Pow(beta, mx.Num(Fraction(k))) if k else mx.Num(Fraction(1))))
        total = _p_suma(total, _p_mul(Xk[m - k], [c]))
    return total


def _como_q(p) -> list | None:
    out = []
    for c in p:
        v = mx.exact_value(c)
        if v is None or mx.variables(c):
            return None
        out.append(Fraction(v))
    return out


def transformada_termino(x: Q.Termino) -> Fraccion:
    """L{c·tⁿe^{αt}·f(βt)}."""
    X = [limpio(mx.Neg(x.alfa)), mx.Num(Fraction(1))]          # s − α
    fact = mx.Num(Fraction(math.factorial(x.n)))
    m = x.n + 1
    if x.tipo == "1":
        den = [mx.Num(Fraction(1))]
        for _ in range(m):
            den = _p_mul(den, X)
        num = [limpio(mx.Mul(fact, x.coef))]
    else:
        base = _p_suma(_p_mul(X, X), [limpio(mx.Pow(x.beta, mx.Num(2)))])
        den = [mx.Num(Fraction(1))]
        for _ in range(m):
            den = _p_mul(den, base)
        num = [limpio(mx.Mul(mx.Mul(fact, x.coef), c))
               for c in _re_im(m, X, x.beta, "re" if x.tipo == "cos" else "im")]
    dq = _como_q(den)
    return Fraccion(mx.Num(Fraction(0)), num, dq if dq is not None else den)


def _hojas(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent"):
        c = getattr(e, h, None)
        if isinstance(c, mx.Expr):
            yield from _hojas(c)
