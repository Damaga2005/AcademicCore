# SPDX-License-Identifier: MIT
"""Valor exacto y raices, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_valor_exacto.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: exact_value, exact_integer.
"""

from __future__ import annotations

import math
from fractions import Fraction
from functools import lru_cache
from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Derivative, Div, Expr, Integral, Limit, Mul, Neg, Num, Pow, RealRoot, Root, RootSum, Sub, Sum, Sym, no_rule)


def exact_value(e: Expr) -> Fraction | None:
    """Exact rational value of a *closed* expression, or ``None``.

    A calculus object is never a value: ``exact_value(integral(x^2, x))`` is
    ``None``, because an indefinite integral is a *function*, not a number, and
    the engine that solves it is what turns it into one.

    A bare Python number is refused rather than coerced. Coercing would be
    convenient and wrong in the other direction: ``exact_value(4)`` returning 4
    hides the mistake one frame later, in whatever arithmetic was meant to receive
    an expression, as an attribute error about ``left``.
    """
    if not isinstance(e, Expr):
        raise no_rule(
            f"exact_value recibe una expresión y recibió {type(e).__name__}; "
            f"envuélvelo con Num({e!r})")
    """Exact rational value of a closed expression, or ``None``.

    ``None`` means "not an exact rational": a variable, a transcendental
    function, ``pi``/``e``/``i``, or a root that is not exact.
    """
    if isinstance(e, Num):
        return e.value
    if isinstance(e, (Sym, Const, Integral, Limit, Sum, Derivative, RootSum, RealRoot)):
        # a calculus object is a *function*, not a number: it is never a value
        return None
    if isinstance(e, Neg):
        v = exact_value(e.arg)
        return None if v is None else -v
    if isinstance(e, Pow):
        b, x = exact_value(e.base), exact_value(e.exponent)
        if b is None or x is None or x.denominator != 1 or abs(x) > 64 or (b == 0 and x < 0):
            return None
        return b ** int(x)
    if isinstance(e, Root):
        r = exact_value(e.radicand)
        if r is None or e.degree > 32:
            return None
        if r >= 0:
            k = _exact_root(r, e.degree)
            return k
        if e.degree % 2 == 0:
            return None  # no real even root of a negative number
        k = _exact_root(-r, e.degree)
        return None if k is None else -k
    if isinstance(e, Call):
        return _entero_exacto(e)
    a, b = exact_value(e.left), exact_value(e.right)
    if a is None or b is None:
        return None
    if isinstance(e, Add):
        return a + b
    if isinstance(e, Sub):
        return a - b
    if isinstance(e, Mul):
        return a * b
    return None if b == 0 else a / b


def _entero_exacto(e: "Call") -> Fraction | None:
    """n!, C(n, k), mcd y mcm de enteros, exactos (con tope para no explotar)."""
    import math as _m

    if e.name not in ("factorial", "binomial", "gcd", "lcm"):
        return None
    vals = [exact_value(a) for a in e.args]
    if any(v is None or v.denominator != 1 for v in vals):
        return None
    ns = [int(v) for v in vals]
    if e.name == "factorial":
        return Fraction(_m.factorial(ns[0])) if 0 <= ns[0] <= 2000 else None
    if e.name == "binomial":
        n, k = ns
        return Fraction(_m.comb(n, k)) if 0 <= n <= 100000 and k >= 0 else None
    if e.name == "gcd":
        return Fraction(_m.gcd(*ns))
    return Fraction(_m.lcm(*ns))


def _exact_root(value: Fraction, degree: int) -> Fraction | None:
    """Exact ``degree``-th root of a nonnegative rational, or ``None``.

    Integer bisection only: no floating point is used, so ``sqrt(4)`` is
    exactly ``2`` and ``sqrt(2)`` is honestly ``None`` (§5.1, §5.4).
    """
    if value == 0:
        return Fraction(0)
    if value < 0 or degree > 32:
        return None
    rn, rd = _perfect_root(value.numerator, degree), _perfect_root(value.denominator, degree)
    if rn is None or rd is None:
        return None
    return Fraction(rn, rd)


MAX_ROOT_BITS = 4096  # keeps the bisection bounded on absurd numerators


def _perfect_root(n: int, degree: int) -> int | None:
    """Exact non-negative integer ``degree``-th root of ``n``, or ``None``."""
    if n < 0 or n.bit_length() > MAX_ROOT_BITS:
        return None
    if n in (0, 1):
        return n
    lo, hi = 1, 1 << ((n.bit_length() + degree - 1) // degree + 1)
    while lo <= hi:
        mid = (lo + hi) // 2
        power = mid ** degree
        if power == n:
            return mid
        if power < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return None


def _coeficientes(e: Expr, var: str) -> list[Fraction] | None:
    """Exact ascending coefficients of a polynomial in ``var``, or ``None``.

    Structural and exact — no floats anywhere: only Num, the variable itself,
    sums, differences, products (convolved, so factored forms work too), integer
    powers and division by a nonzero rational. Anything else (a root, a log,
    another variable) is honestly ``None``: this is what turns the displayed
    polynomial of a RootSum back into the numbers the root finder needs.
    """
    if isinstance(e, Num):
        return [e.value]
    if isinstance(e, Sym):
        return [Fraction(0), Fraction(1)] if e.name == var else None
    if isinstance(e, Neg):
        c = _coeficientes(e.arg, var)
        return None if c is None else [-v for v in c]
    if isinstance(e, (Add, Sub)):
        a, b = _coeficientes(e.left, var), _coeficientes(e.right, var)
        if a is None or b is None:
            return None
        n = max(len(a), len(b))
        a += [Fraction(0)] * (n - len(a))
        b += [Fraction(0)] * (n - len(b))
        return [u + v for u, v in zip(a, b)] if isinstance(e, Add) else \
            [u - v for u, v in zip(a, b)]
    if isinstance(e, Mul):
        a, b = _coeficientes(e.left, var), _coeficientes(e.right, var)
        if a is None or b is None:
            return None
        out = [Fraction(0)] * (len(a) + len(b) - 1)
        for i, u in enumerate(a):
            for j, v in enumerate(b):
                out[i + j] += u * v
        return out
    if isinstance(e, Pow):
        base = _coeficientes(e.base, var)
        k = exact_integer(e.exponent)
        if base is None or k is None or k < 0:
            return None
        out: list[Fraction] = [Fraction(1)]
        for _ in range(k):
            nuevo = [Fraction(0)] * (len(out) + len(base) - 1)
            for i, u in enumerate(out):
                for j, v in enumerate(base):
                    nuevo[i + j] += u * v
            out = nuevo
        return out
    if isinstance(e, Div):
        a, b = _coeficientes(e.left, var), _coeficientes(e.right, var)
        if a is None or b is None or any(b[1:]) or not b[0]:
            return None
        return [v / b[0] for v in a]
    return None


def _raices_rootsum(e: "RootSum") -> list[complex]:
    """The roots the sum runs over, most-derived-first: exact coefficients out
    of the displayed polynomial, monic normalization, deterministic finder."""
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    coefs = _coeficientes(e.poli, e.var)
    if coefs is None:
        raise ValueError("la suma sobre raíces necesita un polinomio en su variable")
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    if len(coefs) < 2 or coefs[-1] == 0:
        raise ValueError("la suma sobre raíces necesita grado al menos 1")
    return AL.raices_complejas([c / coefs[-1] for c in coefs])


@lru_cache(maxsize=1024)
def _raiz_real(e: "RealRoot") -> float:
    """The value: the real roots of the exact polynomial, ascending, the k-th.

    Memoized: the node is immutable, isolating the root again costs a Sturm run, and
    a curve through an answer with five of these roots asks for them thousands of times.
    """
    from academic_core.domain.circuits.mathlab import raices as RZ

    coefs = _coeficientes(e.poli, e.var)
    if coefs is None:
        raise ValueError("raizpol necesita un polinomio en su variable")
    reales = sorted(r.x for r in RZ.raices_polinomio(coefs).raices)
    if not 1 <= e.indice <= len(reales):
        raise ValueError(f"el polinomio no tiene {e.indice} raíces reales")
    return reales[e.indice - 1]


# ---------------------------------------------------------------------------
# numeric evaluation (verification only, never for a displayed exact value)
# ---------------------------------------------------------------------------

_CONST_NUMERIC = {"pi": complex(math.pi), "e": complex(math.e), "i": complex(0, 1),
                  "gamma": complex(0.57721566490153286060651209),
                  # solo como límite superior de una suma: ``suma(f, k, 0, oo)``
                  "oo": complex(math.inf)}

#: numeric evaluation is for *verification and graphs* only (§5.3, §6).
#: ``cmath`` handles the whole plane, so no branch is wrong off the real axis.
def _reciproca(z: complex) -> complex:
    """``1/z``, refusing the poles instead of returning a huge wrong number."""
    if z == 0:
        raise ZeroDivisionError("la recíproca de cero no existe")
    return 1 / z


def _real(z: complex) -> float:
    if abs(z.imag) > 1e-12 * max(1.0, abs(z.real)):
        raise ValueError("función especial con argumento complejo")
    return z.real


def _lambert(a: float, rama: int) -> float:
    lim = -1 / math.e
    if a < lim - 1e-15 or (rama == -1 and not lim - 1e-15 <= a < 0):
        raise ValueError("W fuera de su dominio real")
    if abs(a - lim) < 1e-15:
        return -1.0
    if rama == 0:
        w = math.log1p(a) if a > -0.3 else -1 + math.sqrt(2 * (1 + math.e * a))
    else:
        w = -1 - math.sqrt(2 * (1 + math.e * a)) if a < -0.25 else \
            math.log(-a) - math.log(-math.log(-a))
    for _ in range(100):
        ew = math.exp(w)
        f = w * ew - a
        d = ew * (w + 1)
        if d == 0:
            break
        nuevo = w - f / (d - (w + 2) * f / (2 * w + 2))
        if abs(nuevo - w) < 1e-16 * max(1.0, abs(w)):
            return nuevo
        w = nuevo
    return w


def exact_integer(e: Expr) -> int | None:
    """Integer value of a closed expression, or ``None``."""
    v = exact_value(e)
    if v is None or v.denominator != 1:
        return None
    return int(v)
