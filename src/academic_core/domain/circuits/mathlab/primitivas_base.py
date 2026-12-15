# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``primitivas.py``.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``primitivas.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _integrando, _tex_frac, _tex_desc, _tex_division, _tex_fact, _no, _num, _desplaza, _poly_expr, _resta, _mul, _pow, _raiz_a_mx, _b_de_mx, _b_de_mx_args.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.errors import UnsupportedError


def _integrando(entera, N, D, x: str) -> expresiones_ast.Expr:
    """``entera + N/D``: el integrando que las fracciones simples descomponen."""
    f = expresiones_ast.Div(_poly_expr(list(N), x), _poly_expr(list(D), x))
    if entera is not None and any(entera):
        f = expresiones_ast.Add(_poly_expr(list(entera), x), f)
    return f


def _tex_frac(entera, N, D, x: str, primitiva) -> str:
    """``∫ (entera + N/D) dx = F + C`` (todo o nada)."""
    try:
        f = _integrando(entera, N, D, x)
    except Exception:  # noqa: BLE001 - coeficientes que no caben en una expresión
        return ""
    return LX.integral_igual(f, x, primitiva, mas_c=True)


def _tex_desc(entera, N, D, x: str, desc: str) -> str:
    """``entera + N/D = descomposición`` (todo o nada)."""
    try:
        f = LX.latex_o_vacio(_integrando(entera, N, D, x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(f, LX.de_texto(desc))


def _tex_division(N0, D, entera, resto, x: str) -> str:
    """``N/D = cociente + resto/D`` (todo o nada)."""
    try:
        izq = LX.latex_o_vacio(expresiones_ast.Div(_poly_expr(list(N0), x), _poly_expr(list(D), x)))
        der = LX.latex_o_vacio(_integrando(entera, resto, D, x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(izq, der)


def _tex_fact(D, x: str, lider, texto_fact: str) -> str:
    """``D(x) = líder·(factores)`` (todo o nada)."""
    try:
        d = LX.latex_o_vacio(_poly_expr(list(D), x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(d, LX.de_texto(f"{lider}*" + texto_fact.replace(" · ", "*")))

def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def _num(q) -> expresiones_ast.Expr:
    """Un coeficiente como expresión: los racionales con su signo, y los
    elementos de una torre con sus generadores sin desarrollar."""
    if hasattr(q, "t"):                       # Elem de algebraico
        return _raiz_a_mx(q, q.t)
    q = Fraction(q)
    return expresiones_ast.Num(q) if q >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-q))


def _desplaza(X: expresiones_ast.Expr, r: Fraction) -> expresiones_ast.Expr:
    """x − r written as x, x − r or x + |r|."""
    if r == 0:
        return X
    return expresiones_ast.Sub(X, expresiones_ast.Num(r)) if r > 0 else expresiones_ast.Add(X, expresiones_ast.Num(-r))


def _poly_expr(c, x: str) -> expresiones_ast.Expr:
    """El polinomio de coeficientes c como expresión, tolerando coeficientes
    algebraicos: sobre la extensión no todo cabe en un expresiones_ast.Num.

    Los racionales entran con su signo de fuera, como «a − b». Los algebraicos no:
    un elemento de la torre no tiene orden con el que decidir eso, y _num ya
    escribe el signo dentro, así que se suman tal cual.
    """
    total = None
    for k in range(len(c) - 1, -1, -1):
        if c[k] == 0:
            continue
        pot = expresiones_ast.Num(Fraction(1)) if k == 0 else (expresiones_ast.Sym(x) if k == 1 else
                                                  expresiones_ast.Pow(expresiones_ast.Sym(x), expresiones_ast.Num(Fraction(k))))
        if hasattr(c[k], "t"):
            # algebraico: no hay orden con el que decidir entre + y −, pero _num
            # deja el signo de fuera cuando lo hay, y eso basta para restarlo
            coef = _num(c[k])
            negativo = isinstance(coef, expresiones_ast.Neg)
            coef = coef.arg if negativo else coef
            t = coef if k == 0 else (pot if coef == expresiones_ast.Num(Fraction(1)) else expresiones_ast.Mul(coef, pot))
            if total is None:
                total = expresiones_ast.Neg(t) if negativo else t
            else:
                total = expresiones_ast.Sub(total, t) if negativo else expresiones_ast.Add(total, t)
            continue
        t = expresiones_ast.Num(abs(c[k])) if k == 0 else (pot if abs(c[k]) == 1 else
                                              expresiones_ast.Mul(expresiones_ast.Num(abs(c[k])), pot))
        if total is None:
            total = t if c[k] > 0 else expresiones_ast.Neg(t)
        else:
            total = expresiones_ast.Add(total, t) if c[k] > 0 else expresiones_ast.Sub(total, t)
    return total if total is not None else expresiones_ast.Num(Fraction(0))




def _resta(a, b):
    """Resta de polinomios sobre el cuerpo de los coeficientes, sin quitar ceros."""
    n = max(len(a), len(b))
    return [(a[k] if k < len(a) else a[0] * 0) - (b[k] if k < len(b) else b[0] * 0)
            for k in range(n)]


def _mul(a, b):
    r = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return r


def _pow(a, k):
    r = [Fraction(1)]
    for _ in range(k):
        r = _mul(r, a)
    return r


# ---------------------------------------------------------------------------
# factoring over ℚ
# ---------------------------------------------------------------------------


def _raiz_a_mx(e, torre) -> expresiones_ast.Expr:
    """Un Elem de la torre como expresión de expresiones_ast.Expr.

    Los cuatro coeficientes racionales salen como Fraction y los generadores
    como raíces: √a, √b y √a·√b. El motor sabe escribirlas y derivarlas aunque
    no las simplifique, y por eso el resultado sale con las raíces sin
    desarrollar.

    El signo va fuera, como en «3/4 − √2/8» y no «3/4 + −√2/8». Eso no es
    estética: una suma con un término negativo explícito se lee mal y cualquier
    copiarla-pegaría al usuario arrastra el signo suelto.
    """
    a = expresiones_ast.Root(2, expresiones_ast.Num(torre.a))
    if torre.b0 is None:
        generadores = (None, a, None, None)
    else:
        b = expresiones_ast.Root(2, _b_de_mx(torre))
        generadores = (None, a, b, expresiones_ast.Mul(a, b))
    total: expresiones_ast.Expr | None = None
    for coef, gen in zip((e.p, e.q, e.r, e.s), generadores):
        if coef == 0:
            continue
        pos = abs(coef)
        if gen is None:
            base = _num(pos)
        elif pos == 1:
            base = gen
        else:
            base = expresiones_ast.Mul(_num(pos), gen)
        if total is None:
            total = expresiones_ast.Neg(base) if coef < 0 else base
        else:
            total = expresiones_ast.Sub(total, base) if coef < 0 else expresiones_ast.Add(total, base)
    return expresiones_ast.Num(Fraction(0)) if total is None else total


def _b_de_mx(torre) -> expresiones_ast.Expr:
    """b = b₀ + b₁√a, como expresión: el radicando del segundo generador."""
    if torre.b0 is None:
        raise ValueError("la torre no tiene segundo generador")
    return _b_de_mx_args(torre.a, torre.b0, torre.b1)


def _b_de_mx_args(a, b0, b1) -> expresiones_ast.Expr:
    """b₀ + b₁√a escrito con el signo fuera: «2 − √2» y no «2 + (-1)·√2».

    Los dos sumandos llevan su propio signo y el operador se elige a partir de
    ellos, que es lo único que evita las dos formas raras a la vez.
    """
    raiz_a = expresiones_ast.Root(2, expresiones_ast.Num(a))
    if b1 == 0:
        return expresiones_ast.Num(b0)
    if b0 == 0:
        return expresiones_ast.Mul(expresiones_ast.Num(abs(b1)), raiz_a) if b1 > 0 \
            else expresiones_ast.Neg(expresiones_ast.Mul(expresiones_ast.Num(-b1), raiz_a))
    racional = expresiones_ast.Num(b0) if b0 > 0 else expresiones_ast.Neg(expresiones_ast.Num(-b0))
    radical = raiz_a if abs(b1) == 1 else expresiones_ast.Mul(expresiones_ast.Num(abs(b1)), raiz_a)
    if b1 > 0:
        return expresiones_ast.Add(racional, radical) if b0 > 0 else expresiones_ast.Sub(racional, radical)
    return expresiones_ast.Sub(racional, radical) if b0 > 0 else expresiones_ast.Add(racional, radical)
