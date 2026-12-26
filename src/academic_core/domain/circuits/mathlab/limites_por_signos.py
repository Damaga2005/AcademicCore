# SPDX-License-Identifier: MIT
"""lím (a·x + b) en el infinito: +∞ si a > 0 y −∞ si a < 0, valga lo que valga b.

Para cuando el límite depende solo del signo de las letras: se calcula con números de cada signo y de varios tamaños, y si dentro de cada signo sale siempre
+∞, siempre −∞ o siempre 0, se juntan los casos. No es una demostración, y así lo dice el sello. Si con el mismo signo salen cosas distintas, no se da nada.
"""

from __future__ import annotations

import itertools
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_TAMANOS = ((Fraction(1, 3), Fraction(5, 7), Fraction(2, 5)), (Fraction(3, 2), Fraction(2, 7), Fraction(3)), (Fraction(2, 3), Fraction(4), Fraction(1, 2)), (Fraction(5, 2), Fraction(7, 3), Fraction(5, 4)))
_SOLO = ("+∞", "−∞", "0")


def _uno(f: mx.Expr, var: str, punto: str, lado: str) -> str | None:
    from academic_core.domain.circuits.mathlab import limites_motor

    try:
        r = limites_motor.limite(f, var, punto, lado, Trace())
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
        return None
    v = "0" if r.expr is not None and mx.valor_real(r.expr, {}) == 0 else r.valor
    return v if v in _SOLO else None


def casos(f: mx.Expr, var: str, punto: str, lado: str) -> dict[str, str] | None:
    """{«a > 0»: «+∞», …}, con las letras que no cambian nada quitadas."""
    letras = sorted(mx.variables(f) - {var})
    if not 1 <= len(letras) <= 3:
        return None
    sale: dict[tuple[int, ...], str] = {}
    for signos in itertools.product((1, -1), repeat=len(letras)):
        vistos = set()
        for tamano in _TAMANOS:
            g = f
            for v, s, k in zip(letras, signos, tamano):
                g = mx.substitute(g, v, mx.Num(s * k))
            vistos.add(_uno(g, var, punto, lado))
        if len(vistos) != 1 or None in vistos:
            return None
        sale[signos] = vistos.pop()                                     # type: ignore[assignment]
    cuentan = [i for i in range(len(letras)) if any(sale[s] != sale[(*s[:i], -s[i], *s[i + 1:])] for s in sale)]
    if not cuentan:
        return {"": next(iter(sale.values()))}
    juntos: dict[str, str] = {}
    for s, v in sale.items():
        # solo las letras que en este signo cambian algo, si con ellas ya queda decidido
        minimo = next(c for n in range(1, len(cuentan) + 1) for c in itertools.combinations(cuentan, n)
                      if all(w == v for t, w in sale.items() if all(t[i] == s[i] for i in c)))
        juntos[" y ".join(f"{letras[i]} {'>' if s[i] > 0 else '<'} 0" for i in minimo)] = v
    return juntos


__all__ = ["casos"]
