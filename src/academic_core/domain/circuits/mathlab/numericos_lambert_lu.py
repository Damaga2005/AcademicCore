# SPDX-License-Identifier: MIT
"""Lambert w, lu e iterativo, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_lambert_lu.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: lambert_w, resolver_x_exp, lu, iterativo.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
)
from academic_core.domain.circuits.mathlab.numericos_base import _error, _f, leer
from academic_core.domain.circuits.mathlab.numericos_raices import Tabla
from academic_core.domain.circuits.mathlab.trace import Trace


def lambert_w(a, rama: int = 0, trace: Trace | None = None) -> tuple[object, float]:
    """W_rama(a): la solución w de w·e^w = a (rama 0: w ≥ −1; rama −1: w ≤ −1)."""
    from academic_core.domain.circuits.mathlab import multiple_base, multiple_integrando

    trace = trace if trace is not None else Trace()
    ae = leer(a)
    av = float(mvexpr_evaluacion_especiales.valor_real(ae, {}))
    lim = -1 / math.e
    if av < lim - 1e-15:
        raise _error("DOMAIN", f"W solo es real para a ≥ −1/e ≈ {lim:.6g}")
    if rama == -1 and not (lim - 1e-15 <= av < 0):
        raise _error("DOMAIN", "la rama −1 existe solo para −1/e ≤ a < 0")
    if rama not in (0, -1):
        raise _error("BAD_INPUT", "rama 0 o −1")
    if abs(av - lim) < 1e-15:
        w = -1.0
    else:
        w = (math.log1p(av) if av > -0.3 else -0.5) if rama == 0 else \
            (math.log(-av) - math.log(-math.log(-av)) if av < -0.25 else -2.0)
        if rama == -1 and av < -0.3:
            w = -1 - math.sqrt(2 * (1 + math.e * av))
        for _ in range(100):                      # Halley
            ew = math.exp(w)
            fw = w * ew - av
            dw = ew * (w + 1)
            if dw == 0:
                break
            nuevo = w - fw / (dw - (w + 2) * fw / (2 * w + 2)) if w != -1 else w
            if abs(nuevo - w) < 1e-16 * max(1.0, abs(w)):
                w = nuevo
                break
            w = nuevo
    if abs(w * math.exp(w) - av) > 1e-12 * max(1.0, abs(av)):
        raise _error("INTERNAL", "w·e^w ≠ a")
    # forma exacta: a = k·e^k con k racional sencillo
    exacto = None
    q = Fraction(w).limit_denominator(100)
    if abs(float(q) - w) < 1e-12:
        cand = multiple_integrando._limpio(expresiones_ast.Mul(multiple_base.leer(q), expresiones_ast.Call("exp", (multiple_base.leer(q),))))
        diff = multiple_integrando._limpio(expresiones_ast.Sub(cand, ae))
        dv = _f(diff, {})
        if mvexpr_valor_exacto.exact_value(diff) == 0 or (dv is not None and abs(dv) < 1e-15):
            exacto = multiple_base.leer(q)
    trace.regla("lambert.w", f"W_{rama}({mvexpr_presentacion.text(ae)}) = " +
                (mvexpr_presentacion.text(exacto) if exacto is not None else f"≈ {w:.15g}"),
                why="Halley sobre w·e^w − a = 0 (convergencia cúbica)")
    trace.verificacion("lambert.comprobacion", f"w·e^w = {w * math.exp(w):.15g} ≈ a")
    return exacto, w


def resolver_x_exp(a, b, c, trace: Trace | None = None) -> list[tuple[object, float]]:
    """a·x·e^(b·x) = c ⇒ x = W(b·c/a)/b (las ramas que existan)."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    trace = trace if trace is not None else Trace()
    ae, be, ce = leer(a), leer(b), leer(c)
    if float(mvexpr_evaluacion_especiales.valor_real(ae, {})) == 0 or float(mvexpr_evaluacion_especiales.valor_real(be, {})) == 0:
        raise _error("BAD_INPUT", "a y b no nulos")
    arg = multiple_integrando._limpio(expresiones_ast.Div(expresiones_ast.Mul(be, ce), ae))
    trace.regla("lambert.forma", f"a·x·e^(bx) = c ⇔ (bx)·e^(bx) = bc/a = {mvexpr_presentacion.text(arg)} "
                "⇔ x = W(bc/a)/b")
    out = []
    av = float(mvexpr_evaluacion_especiales.valor_real(arg, {}))
    ramas = [0] + ([-1] if -1 / math.e <= av < 0 else [])
    if av < -1 / math.e:
        trace.regla("lambert.sin", "bc/a < −1/e: no hay solución real")
        return []
    for r in ramas:
        ex, w = lambert_w(arg, r, trace)
        x = w / float(mvexpr_evaluacion_especiales.valor_real(be, {}))
        if ex is None:                       # forma cerrada con la propia W
            ex = expresiones_ast.Call("W" if r == 0 else "Wm1", (arg,))
        xe = multiple_integrando._limpio(expresiones_ast.Div(ex, be))
        out.append((xe, x))
    return out


# ---------------------------------------------------------------------------
# sistemas lineales
# ---------------------------------------------------------------------------


def _fr(M):
    return [[Fraction(str(x)) for x in fila] for fila in M]


def lu(A, b=None, trace: Trace | None = None):
    """PA = LU (Doolittle con pivoteo parcial) exacta; con b resuelve Ly = Pb, Ux = y."""
    trace = trace if trace is not None else Trace()
    A = _fr(A)
    n = len(A)
    if any(len(f) != n for f in A):
        raise _error("NOT_SQUARE", "matriz cuadrada")
    U = [list(f) for f in A]
    L = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    perm = list(range(n))
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(U[i][k]))
        if U[p][k] == 0:
            raise _error("SINGULAR", f"columna {k + 1} sin pivote: A singular")
        if p != k:
            U[k], U[p] = U[p], U[k]
            perm[k], perm[p] = perm[p], perm[k]
            for j in range(k):
                L[k][j], L[p][j] = L[p][j], L[k][j]
            trace.regla("lu.pivote", f"F{k + 1} ↔ F{p + 1}", why="pivoteo parcial: el mayor "
                        "en valor absoluto (estabilidad)")
        for i in range(k + 1, n):
            m = U[i][k] / U[k][k]
            L[i][k] = m
            U[i] = [U[i][j] - m * U[k][j] for j in range(n)]
            trace.regla("lu.eliminar", f"l_{i + 1}{k + 1} = {m}; F{i + 1} ← F{i + 1} − {m}·F{k + 1}")
    PA = [A[perm[i]] for i in range(n)]
    LU_ = [[sum(L[i][k] * U[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    if LU_ != PA:
        raise _error("INTERNAL", "PA ≠ LU")
    trace.verificacion("lu.comprobacion", "PA = LU comprobado exactamente")
    x = None
    if b is not None:
        bb = [Fraction(str(v)) for v in b]
        pb = [bb[perm[i]] for i in range(n)]
        y = []
        for i in range(n):
            y.append(pb[i] - sum(L[i][j] * y[j] for j in range(i)))
        x = [Fraction(0)] * n
        for i in reversed(range(n)):
            x[i] = (y[i] - sum(U[i][j] * x[j] for j in range(i + 1, n))) / U[i][i]
        trace.regla("lu.sustitucion", f"Ly = Pb ⇒ y = ({', '.join(map(str, y))}); "
                    f"Ux = y ⇒ x = ({', '.join(map(str, x))})")
        if any(sum(A[i][j] * x[j] for j in range(n)) != bb[i] for i in range(n)):
            raise _error("INTERNAL", "Ax ≠ b")
        trace.verificacion("lu.ax_b", "Ax = b sustituido")
    return L, U, perm, x


def iterativo(A, b, metodo: str = "jacobi", x0=None, tol: float = 1e-10,
              max_it: int = 1000, trace: Trace | None = None) -> Tabla:
    """Jacobi o Gauss-Seidel con el radio espectral de la matriz de iteración."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    trace = trace if trace is not None else Trace()
    Af = [[float(Fraction(str(v))) for v in f] for f in A]
    bf = [float(Fraction(str(v))) for v in b]
    n = len(Af)
    if any(Af[i][i] == 0 for i in range(n)):
        raise _error("HYPOTHESIS", "un elemento diagonal es 0: reordena las ecuaciones")
    dominante = all(abs(Af[i][i]) > sum(abs(Af[i][j]) for j in range(n) if j != i)
                    for i in range(n))
    # matriz de iteración exacta
    Aq = _fr(A)
    if metodo == "jacobi":
        Bm = [[Fraction(0) if i == j else -Aq[i][j] / Aq[i][i] for j in range(n)]
              for i in range(n)]
    elif metodo == "gauss_seidel":
        # B = −(D + L)⁻¹U
        from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as LI

        K = LI.cuerpo("Q")
        DL = [[Aq[i][j] if j <= i else Fraction(0) for j in range(n)] for i in range(n)]
        U = [[Aq[i][j] if j > i else Fraction(0) for j in range(n)] for i in range(n)]
        inv = LI.inversa([[K.de(v) for v in f] for f in DL], K)
        Bm = [[-sum(Fraction(inv[i][k]) * U[k][j] for k in range(n)) for j in range(n)]
              for i in range(n)]
    else:
        raise _error("BAD_INPUT", "metodo = jacobi | gauss_seidel")
    rho = max(abs(z) for z in autovalores_exactos.autovalores_numericos(Bm))
    trace.regla("iter.radio", f"radio espectral de la matriz de iteración ρ(B) = {rho:.6g}",
                why="el método converge para todo x₀ si y solo si ρ(B) < 1")
    if dominante:
        trace.regla("iter.dominante", "A es diagonalmente dominante por filas: converge")
    if rho >= 1:
        raise _error("DIVERGES", f"ρ(B) = {rho:.6g} ≥ 1: {metodo} no converge (en general)")
    x = [0.0] * n if x0 is None else [float(v) for v in x0]
    filas = []
    for k in range(max_it):
        nuevo = list(x)
        for i in range(n):
            fuente = nuevo if metodo == "gauss_seidel" else x
            s = sum(Af[i][j] * fuente[j] for j in range(n) if j != i)
            nuevo[i] = (bf[i] - s) / Af[i][i]
        dif = max(abs(a - c) for a, c in zip(nuevo, x))
        filas.append((k + 1, *nuevo, dif))
        x = nuevo
        if dif < tol:
            break
    else:
        raise _error("DIVERGES", "no converge en el máximo de iteraciones")
    res = max(abs(sum(Af[i][j] * x[j] for j in range(n)) - bf[i]) for i in range(n))
    trace.verificacion("iter.residuo", f"‖Ax − b‖∞ = {res:.2e}")
    return Tabla({"jacobi": "Jacobi", "gauss_seidel": "Gauss-Seidel"}[metodo],
                 ("k", *[f"x{i + 1}" for i in range(n)], "‖Δx‖∞"), tuple(filas), x,
                 f"{len(filas)} iteraciones; ρ(B) = {rho:.4g}")
