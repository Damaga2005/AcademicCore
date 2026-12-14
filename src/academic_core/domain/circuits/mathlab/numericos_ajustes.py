# SPDX-License-Identifier: MIT
"""Ajustes y minimax, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_ajustes.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Ajuste, ajuste_polinomico, ajuste_linealizado, gauss_newton, minimax_recta.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab.numericos_base import _d, _error, _f, leer
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Ajuste:
    modelo: str
    parametros: tuple
    ecm: float
    nota: str = ""
    medida: str = "suma de cuadrados de residuos"

    def texto(self) -> str:
        ps = ", ".join(p if isinstance(p, str) else (str(p) if isinstance(p, Fraction)
                                                     else f"{p:.10g}") for p in self.parametros)
        return f"{self.modelo}: ({ps}); {self.medida} = {self.ecm:.6g}" + \
            (f"; {self.nota}" if self.nota else "")


def ajuste_polinomico(puntos, grado: int, trace: Trace | None = None) -> Ajuste:
    """Mínimos cuadrados exactos por ecuaciones normales (VᵀV)c = Vᵀy."""
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores

    trace = trace if trace is not None else Trace()
    xs = [Fraction(str(p[0])) for p in puntos]
    ys = [Fraction(str(p[1])) for p in puntos]
    if len(xs) <= grado:
        raise _error("BAD_INPUT", "hacen falta más puntos que el grado")
    Vm = [[x ** k for k in range(grado + 1)] for x in xs]
    c, r2 = gram_schmidt_proyectores.minimos_cuadrados(Vm, ys, trace)
    poly = " + ".join(f"({v})·x^{k}" for k, v in enumerate(c))
    trace.regla("ajuste.polinomio", f"p(x) = {poly}")
    return Ajuste(f"polinomio de grado {grado} (c₀, c₁, …)", tuple(c), float(r2))


def ajuste_linealizado(puntos, modelo: str, trace: Trace | None = None) -> Ajuste:
    """exponencial y = a·e^(bx) (ln y), potencial y = a·x^b (log-log), inversa
    y = 1/(a + b·x) (1/y): recta por mínimos cuadrados en las variables transformadas."""
    trace = trace if trace is not None else Trace()
    xs = [float(Fraction(str(p[0]))) for p in puntos]
    ys = [float(Fraction(str(p[1]))) for p in puntos]
    if modelo == "exponencial":
        if any(y <= 0 for y in ys):
            raise _error("DOMAIN", "ln y exige y > 0")
        X, Y = xs, [math.log(y) for y in ys]
    elif modelo == "potencial":
        if any(y <= 0 for y in ys) or any(x <= 0 for x in xs):
            raise _error("DOMAIN", "log-log exige x > 0 e y > 0")
        X, Y = [math.log(x) for x in xs], [math.log(y) for y in ys]
    elif modelo == "inversa":
        if any(y == 0 for y in ys):
            raise _error("DOMAIN", "1/y exige y ≠ 0")
        X, Y = xs, [1 / y for y in ys]
    else:
        raise _error("BAD_INPUT", "modelo = exponencial | potencial | inversa")
    n = len(X)
    sx, sy = sum(X), sum(Y)
    sxx, sxy = sum(x * x for x in X), sum(x * y for x, y in zip(X, Y))
    den = n * sxx - sx * sx
    if den == 0:
        raise _error("BAD_INPUT", "todas las abscisas transformadas iguales")
    pend = (n * sxy - sx * sy) / den
    corte = (sy - pend * sx) / n
    if modelo == "exponencial":
        a, b = math.exp(corte), pend
        pred = [a * math.exp(b * x) for x in xs]
        forma = "y = a·e^(bx)"
    elif modelo == "potencial":
        a, b = math.exp(corte), pend
        pred = [a * x ** b for x in xs]
        forma = "y = a·x^b"
    else:
        a, b = corte, pend
        pred = [1 / (a + b * x) for x in xs]
        forma = "y = 1/(a + b·x)"
    ssr = sum((p - y) ** 2 for p, y in zip(pred, ys))
    trace.regla("ajuste.linealizado", f"{forma}: recta en las variables transformadas → "
                f"a = {a:.10g}, b = {b:.10g}",
                why="la transformación convierte el modelo en una recta; ojo: minimiza el "
                    "error transformado, no el original (Gauss-Newton lo afina)")
    return Ajuste(forma, (a, b), ssr, "residuos en las variables originales")


def gauss_newton(modelo, parametros: list[str], puntos, inicial: list[float],
                 x: str = "x", max_it: int = 100, trace: Trace | None = None) -> Ajuste:
    """Mínimos cuadrados no lineales: Jᵀ J Δ = −Jᵀ r con paso amortiguado si el
    residuo no baja; se diagnostica la no convergencia."""
    trace = trace if trace is not None else Trace()
    m = leer(modelo)
    dms = [_d(m, p) for p in parametros]
    xs = [float(Fraction(str(q[0]))) for q in puntos]
    ys = [float(Fraction(str(q[1]))) for q in puntos]
    theta = [float(v) for v in inicial]

    def resid(th):
        env = dict(zip(parametros, th))
        out = []
        for xi, yi in zip(xs, ys):
            v = _f(m, {**env, x: xi})
            if v is None:
                return None
            out.append(v - yi)
        return out
    r = resid(theta)
    if r is None:
        raise _error("DOMAIN", "el modelo no se evalúa con los parámetros iniciales")
    ssr = sum(v * v for v in r)
    filas = []
    for it in range(max_it):
        env = dict(zip(parametros, theta))
        J = [[_f(dm, {**env, x: xi}) for dm in dms] for xi in xs]
        if any(v is None for f_ in J for v in f_):
            raise _error("DOMAIN", "la jacobiana no se evalúa")
        k = len(parametros)
        JtJ = [[sum(J[i][a] * J[i][b] for i in range(len(xs))) for b in range(k)] for a in range(k)]
        Jtr = [sum(J[i][a] * r[i] for i in range(len(xs))) for a in range(k)]
        delta = _resuelve_float(JtJ, [-v for v in Jtr])
        if delta is None:
            raise _error("SINGULAR", "JᵀJ singular: parámetros no identificables con estos datos")
        paso = 1.0
        while paso > 1e-8:
            nuevo = [t + paso * d for t, d in zip(theta, delta)]
            rn = resid(nuevo)
            if rn is not None and sum(v * v for v in rn) <= ssr:
                break
            paso /= 2
        else:
            trace.aviso("gn.estancado", "ningún paso reduce el residuo: mínimo local o "
                        "inicio lejano")
            break
        theta, r = nuevo, rn
        nuevo_ssr = sum(v * v for v in r)
        filas.append((it + 1, *theta, nuevo_ssr, paso))
        trace.regla("gn.iteracion", f"it {it + 1}: θ = ({', '.join(f'{t:.8g}' for t in theta)}), "
                    f"SSR = {nuevo_ssr:.6g}, paso {paso:g}")
        if abs(ssr - nuevo_ssr) <= 1e-14 * max(1.0, ssr) and max(abs(d) for d in delta) * paso < 1e-12:
            ssr = nuevo_ssr
            break
        ssr = nuevo_ssr
    else:
        raise _error("DIVERGES", "Gauss-Newton no converge: prueba otro valor inicial "
                                 "(p. ej. el de la linealización)")
    grad = max(abs(sum(J[i][a] * r[i] for i in range(len(xs)))) for a in range(len(parametros)))
    trace.verificacion("gn.gradiente", f"‖Jᵀr‖∞ = {grad:.2e} ≈ 0 en el óptimo")
    return Ajuste(f"{mvexpr_presentacion.text(m)} con ({', '.join(parametros)})", tuple(theta), ssr,
                  f"{len(filas)} iteraciones")


def _resuelve_float(A, b):
    n = len(A)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(M[i][k]))
        if abs(M[p][k]) < 1e-300:
            return None
        M[k], M[p] = M[p], M[k]
        for i in range(k + 1, n):
            f = M[i][k] / M[k][k]
            for j in range(k, n + 1):
                M[i][j] -= f * M[k][j]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def minimax_recta(puntos, trace: Trace | None = None) -> Ajuste:
    """Recta y = a + b·x que minimiza el error máximo (discreto): se alcanza con
    tres puntos que equioscilan (Chebyshev); se prueban todas las ternas, exacto."""
    trace = trace if trace is not None else Trace()
    P = [(Fraction(str(p[0])), Fraction(str(p[1]))) for p in puntos]
    if len(P) < 3:
        raise _error("BAD_INPUT", "al menos tres puntos")
    mejor = None
    for (x1, y1), (x2, y2), (x3, y3) in itertools.combinations(sorted(P), 3):
        if x1 == x3:
            continue
        # y_i − (a + b x_i) = ±h alternando: y1 − a − b x1 = h, y2 − a − b x2 = −h,
        # y3 − a − b x3 = h
        b = (y3 - y1) / (x3 - x1)
        h = ((y1 - b * x1) - (y2 - b * x2)) / 2
        a = y1 - b * x1 - h
        err = max(abs(y - a - b * x) for x, y in P)
        if mejor is None or err < mejor[2]:
            mejor = (a, b, err)
    a, b, err = mejor
    trace.regla("minimax", f"y = {a} + {b}·x con error máximo {err}",
                why="teorema de equioscilación: el error máximo se alcanza con signos "
                    "alternos en tres puntos")
    return Ajuste("minimax y = a + b·x", (a, b), float(err), f"E = {err} exacto",
                  "error máximo")
