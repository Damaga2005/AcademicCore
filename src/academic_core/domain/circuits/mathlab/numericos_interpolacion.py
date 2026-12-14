# SPDX-License-Identifier: MIT
"""Interpolacion y splines, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_interpolacion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: newton_divididas, Spline, spline_cubico.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion
from academic_core.domain.circuits.mathlab.numericos_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


def newton_divididas(puntos, x: str = "x", trace: Trace | None = None) -> expresiones_ast.Expr:
    """Polinomio de Newton por diferencias divididas (exacto); igual al de Lagrange."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX
    from academic_core.domain.circuits.mathlab import multiple_base, multiple_integrando
    from academic_core.domain.circuits.mathlab import verify as V

    trace = trace if trace is not None else Trace()
    xs = [Fraction(str(p[0])) for p in puntos]
    ys = [Fraction(str(p[1])) for p in puntos]
    if len(set(xs)) != len(xs):
        raise _error("BAD_INPUT", "abscisas repetidas")
    tabla = [list(ys)]
    for k in range(1, len(xs)):
        prev = tabla[-1]
        tabla.append([(prev[i + 1] - prev[i]) / (xs[i + k] - xs[i]) for i in range(len(prev) - 1)])
        trace.regla("newton.dd", f"orden {k}: " + ", ".join(map(str, tabla[-1])))
    coefs = [col[0] for col in tabla]
    P = multiple_base.leer(coefs[0])
    prod: expresiones_ast.Expr = expresiones_ast.Num(Fraction(1))
    for k in range(1, len(xs)):
        prod = expresiones_ast.Mul(prod, expresiones_ast.Sub(expresiones_ast.Sym(x), multiple_base.leer(xs[k - 1])))
        P = expresiones_ast.Add(P, expresiones_ast.Mul(multiple_base.leer(coefs[k]), prod))
    P = multiple_integrando._limpio(P)
    trace.regla("newton.polinomio", f"P(x) = {mvexpr_presentacion.text(P)}",
                why="P = f[x₀] + f[x₀,x₁](x − x₀) + …")
    L = CX.lagrange([(a, b) for a, b in zip(xs, ys)])
    iguales, _, _ = V.check_equivalence(P, L)
    if not iguales:
        raise _error("INTERNAL", "Newton y Lagrange no coinciden")
    trace.verificacion("newton.lagrange", "coincide con el polinomio de Lagrange (unicidad)")
    return P


def _pol_mul(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    r = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return r


def _pol_add(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)]


def _pol_eval(c: list[Fraction], x: Fraction, der: int = 0) -> Fraction:
    for _ in range(der):
        c = [k * c[k] for k in range(1, len(c))] or [Fraction(0)]
    return sum((ck * x ** k for k, ck in enumerate(c)), Fraction(0))


@dataclass(frozen=True)
class Spline:
    """Trazador cúbico: un polinomio (coeficientes de grado creciente) por tramo."""

    nodos: tuple
    tramos: tuple          # tuple[tuple[Fraction, ...], ...]
    momentos: tuple        # M_i = S''(x_i)
    tipo: str

    def texto(self, x: str = "x") -> str:
        partes = []
        for (a, b), c in zip(zip(self.nodos, self.nodos[1:]), self.tramos):
            from academic_core.domain.circuits.mathlab import multiple_integrando
            P: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
            for k, ck in enumerate(c):
                if ck:
                    P = expresiones_ast.Add(P, expresiones_ast.Mul(expresiones_ast.Num(ck), expresiones_ast.Pow(expresiones_ast.Sym(x), expresiones_ast.Num(Fraction(k)))))
            partes.append(f"[{a}, {b}]: {mvexpr_presentacion.pretty(multiple_integrando._limpio(P))}")
        return f"S(x) ({self.tipo}) = " + "; ".join(partes)


def spline_cubico(puntos, tipo: str = "natural", d0=None, dn=None,
                  trace: Trace | None = None) -> Spline:
    """Trazador cúbico interpolante exacto (natural o sujeto).

    Se plantean los momentos M_i = S''(x_i): en cada nodo interior
    h_{i−1}M_{i−1} + 2(h_{i−1}+h_i)M_i + h_iM_{i+1} = 6(Δ_i − Δ_{i−1}), con
    Δ_i = (y_{i+1} − y_i)/h_i. Natural: M_0 = M_n = 0. Sujeto: S'(x_0) = d0 y
    S'(x_n) = dn. Segundo camino: con los tramos ya expandidos se comprueba
    exactamente la interpolación, la continuidad de S, S' y S'' en los nodos
    interiores y las condiciones de frontera.
    """
    trace = trace if trace is not None else Trace()
    pts = sorted((Fraction(str(a)), Fraction(str(b))) for a, b in puntos)
    xs = [a for a, _ in pts]
    ys = [b for _, b in pts]
    n = len(xs) - 1
    if n < 1:
        raise _error("BAD_INPUT", "hacen falta al menos dos puntos")
    if len(set(xs)) != len(xs):
        raise _error("BAD_INPUT", "abscisas repetidas")
    tipo = str(tipo).lower()
    if tipo not in ("natural", "sujeto"):
        raise _error("BAD_INPUT", "tipo «natural» o «sujeto»")
    if tipo == "sujeto" and (d0 is None or dn is None):
        raise _error("BAD_INPUT", "el spline sujeto necesita d0 = S'(x₀) y dn = S'(xₙ)")
    h = [xs[i + 1] - xs[i] for i in range(n)]
    D = [(ys[i + 1] - ys[i]) / h[i] for i in range(n)]
    A = [[Fraction(0)] * (n + 1) for _ in range(n + 1)]
    r = [Fraction(0)] * (n + 1)
    for i in range(1, n):
        A[i][i - 1], A[i][i], A[i][i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        r[i] = 6 * (D[i] - D[i - 1])
    if tipo == "natural":
        A[0][0] = A[n][n] = Fraction(1)
        trace.hipotesis("spline.frontera", "natural: S''(x₀) = S''(xₙ) = 0", "cumple")
    else:
        f0, fn = Fraction(str(d0)), Fraction(str(dn))
        A[0][0], A[0][1], r[0] = 2 * h[0], h[0], 6 * (D[0] - f0)
        A[n][n - 1], A[n][n], r[n] = h[n - 1], 2 * h[n - 1], 6 * (fn - D[n - 1])
        trace.hipotesis("spline.frontera", f"sujeto: S'(x₀) = {f0}, S'(xₙ) = {fn}", "cumple")
    # sistema tridiagonal (diagonal dominante): eliminación exacta
    m = n + 1
    for k in range(m):
        piv = next(i for i in range(k, m) if A[i][k] != 0)
        A[k], A[piv], r[k], r[piv] = A[piv], A[k], r[piv], r[k]
        for i in range(k + 1, m):
            f = A[i][k] / A[k][k]
            if f:
                A[i] = [a - f * b for a, b in zip(A[i], A[k])]
                r[i] -= f * r[k]
    M = [Fraction(0)] * m
    for k in range(m - 1, -1, -1):
        M[k] = (r[k] - sum(A[k][j] * M[j] for j in range(k + 1, m))) / A[k][k]
    trace.regla("spline.momentos", "M = (" + ", ".join(map(str, M)) + ")",
                why="sistema tridiagonal de continuidad de S' en los nodos interiores")
    tramos = []
    for i in range(n):
        a, b, hi = xs[i], xs[i + 1], h[i]
        bx, xa = [b, Fraction(-1)], [-a, Fraction(1)]       # (b − x), (x − a)
        c = _pol_add(_pol_mul([M[i] / (6 * hi)], _pol_mul(bx, _pol_mul(bx, bx))),
                     _pol_mul([M[i + 1] / (6 * hi)], _pol_mul(xa, _pol_mul(xa, xa))))
        c = _pol_add(c, _pol_mul([ys[i] / hi - M[i] * hi / 6], bx))
        c = _pol_add(c, _pol_mul([ys[i + 1] / hi - M[i + 1] * hi / 6], xa))
        tramos.append(tuple(c))
        trace.regla("spline.tramo", f"tramo [{a}, {b}] con M_{i} = {M[i]}, M_{i + 1} = {M[i + 1]}")
    # segundo camino: condiciones exactas sobre los tramos expandidos
    for i, c in enumerate(tramos):
        if _pol_eval(list(c), xs[i]) != ys[i] or _pol_eval(list(c), xs[i + 1]) != ys[i + 1]:
            raise _error("INTERNAL", "el spline no interpola")
    for i in range(1, n):
        for d in (1, 2):
            if _pol_eval(list(tramos[i - 1]), xs[i], d) != _pol_eval(list(tramos[i]), xs[i], d):
                raise _error("INTERNAL", f"S^({d}) no es continua en x = {xs[i]}")
    if tipo == "natural":
        ok = _pol_eval(list(tramos[0]), xs[0], 2) == 0 and _pol_eval(list(tramos[-1]), xs[n], 2) == 0
    else:
        ok = (_pol_eval(list(tramos[0]), xs[0], 1) == Fraction(str(d0))
              and _pol_eval(list(tramos[-1]), xs[n], 1) == Fraction(str(dn)))
    if not ok:
        raise _error("INTERNAL", "no se cumplen las condiciones de frontera")
    trace.verificacion("spline.condiciones",
                       "interpola, S, S' y S'' continuas en los nodos, frontera cumplida (exacto)")
    return Spline(tuple(xs), tuple(tramos), tuple(M), tipo)
