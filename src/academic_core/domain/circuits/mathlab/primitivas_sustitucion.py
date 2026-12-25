# SPDX-License-Identifier: MIT
"""Sustitucion trigonometrica, en el bloque escindido de ``primitivas.py``.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``primitivas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: sustitucion_trigonometrica, comprueba.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.primitivas_base import (
    _desplaza,
    _no,
    _num,
    _poly_expr,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _forma_raiz(e: expresiones_ast.Expr, x: str) -> tuple[Fraction, list[Fraction], int] | None:
    """k·(quadratic)^(±1/2) → (k, quadratic coefficients, ±1)."""
    k = Fraction(1)
    while True:
        if isinstance(e, expresiones_ast.Neg):
            k, e = -k, e.arg
            continue
        if isinstance(e, expresiones_ast.Mul) and mvexpr_valor_exacto.exact_value(e.left) is not None:
            k, e = k * mvexpr_valor_exacto.exact_value(e.left), e.right
            continue
        if isinstance(e, expresiones_ast.Div) and mvexpr_valor_exacto.exact_value(e.right) is not None and \
                mvexpr_valor_exacto.exact_value(e.left) is None:
            k, e = k / mvexpr_valor_exacto.exact_value(e.right), e.left
            continue
        break
    signo = 1
    if isinstance(e, expresiones_ast.Div) and mvexpr_valor_exacto.exact_value(e.left) is not None:
        k, e, signo = k * mvexpr_valor_exacto.exact_value(e.left), e.right, -1
    base = None
    if isinstance(e, expresiones_ast.Root) and e.degree == 2:
        base = e.radicand
    elif isinstance(e, expresiones_ast.Pow) and mvexpr_valor_exacto.exact_value(e.exponent) in (Fraction(1, 2), Fraction(-1, 2)):
        base = e.base
        if mvexpr_valor_exacto.exact_value(e.exponent) < 0:
            signo = -signo
    elif isinstance(e, expresiones_ast.Call) and e.name in ("sqrt", "raiz", "raiz2"):
        base = e.args[0]
    if base is None:
        return None
    q = RZ._polinomio_de(base, x)
    if q is None or len(RZ._recorta(q)) != 3:
        return None
    return k, RZ._recorta(q), signo


def sustitucion_trigonometrica(f: expresiones_ast.Expr, x: str, trace: Trace | None = None) -> expresiones_ast.Expr:
    trace = trace if trace is not None else Trace()
    forma = _forma_raiz(f, x)
    if forma is None:
        raise _no("no es k·√(ax² + bx + c) ni k/√(ax² + bx + c)")
    k, (c, b, a), signo = forma
    h = b / (2 * a)
    resto = c - b * b / (4 * a)                  # a·(x + h)² + resto
    u = _desplaza(expresiones_ast.Sym(x), -h)
    X = expresiones_ast.Sym(x)
    trace.regla("sustitucion.completar", f"{mvexpr_presentacion.text(_poly_expr([c, b, a], x))} = "
                                         f"{a}·({mvexpr_presentacion.text(u)})² + {resto}",
                why="completar el cuadrado deja una de las tres formas estándar")
    m2 = abs(resto / a)
    m = expresiones_ast.Root(2, expresiones_ast.Num(m2)) if m2 else expresiones_ast.Num(Fraction(0))
    sa = expresiones_ast.Root(2, expresiones_ast.Num(abs(a)))
    if a < 0 and resto > 0:
        tipo = "√(m² − u²)"
        cambio = "u = m·sen t (cos t ≥ 0 en [−π/2, π/2]: √(m² − m²sen²t) = m·cos t)"
        uq = expresiones_ast.Div(u, m)
        if signo > 0:
            base = expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), expresiones_ast.Add(
                expresiones_ast.Mul(u, expresiones_ast.Root(2, expresiones_ast.Sub(expresiones_ast.Num(m2), expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2)))))),
                expresiones_ast.Mul(expresiones_ast.Num(m2), expresiones_ast.Call("asin", (uq,)))))
            prim = expresiones_ast.Mul(sa, base)
        else:
            prim = expresiones_ast.Div(expresiones_ast.Call("asin", (uq,)), sa)
    elif a > 0 and resto > 0:
        tipo = "√(u² + m²)"
        cambio = "u = m·senh t (cosh t > 0: √(m²senh²t + m²) = m·cosh t)"
        raiz = expresiones_ast.Root(2, expresiones_ast.Add(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), expresiones_ast.Num(m2)))
        if signo > 0:
            prim = expresiones_ast.Mul(sa, expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), expresiones_ast.Add(
                expresiones_ast.Mul(u, raiz), expresiones_ast.Mul(expresiones_ast.Num(m2), expresiones_ast.Call("ln", (expresiones_ast.Add(u, raiz),))))))
        else:
            prim = expresiones_ast.Div(expresiones_ast.Call("ln", (expresiones_ast.Add(u, raiz),)), sa)
    elif a > 0 and resto < 0:
        tipo = "√(u² − m²)"
        cambio = "u = m·cosh t (t ≥ 0, senh t ≥ 0: √(m²cosh²t − m²) = m·senh t)"
        raiz = expresiones_ast.Root(2, expresiones_ast.Sub(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), expresiones_ast.Num(m2)))
        if signo > 0:
            prim = expresiones_ast.Mul(sa, expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), expresiones_ast.Sub(
                expresiones_ast.Mul(u, raiz), expresiones_ast.Mul(expresiones_ast.Num(m2), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Add(u, raiz),)),))))))
        else:
            prim = expresiones_ast.Div(expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Add(u, raiz),)),)), sa)
    else:
        raise _no("el radicando no es positivo en ningún intervalo")
    trace.metodo("sustitucion.trigonometrica", f"forma {tipo}: {cambio}",
                 why="la identidad pitagórica (trigonométrica o hiperbólica) convierte la raíz "
                     "en una función sin raíz")
    resultado = LM._limpio(expresiones_ast.Mul(_num(k), prim))
    trace.regla("sustitucion.resultado", f"∫ = {mvexpr_presentacion.text(resultado)} + C",
                why="se deshace el cambio con t = arcsen(u/m), argsenh(u/m) o argcosh(u/m)")
    del X
    return resultado


def _integra_cuadratico_repetido(q0: Fraction, q1: Fraction, j: int, B: Fraction,
                                  C: Fraction, x: str, trace) -> expresiones_ast.Expr:
    """∫(Bx+C)/(x²+q1·x+q0)^j con j > 1 y discriminante negativo.

    Bx+C = (B/2)(2x+q1) + (C−Bq1/2): la primera parte es inmediata
    −(B/2)/((j−1)·quad^{j−1}); la segunda usa la reducción
    J_j = u/(2m²(j−1)·quad^{j−1}) + (2j−3)/(2m²(j−1))·J_{j−1} con
    u = x+q1/2, m² = Δ/4, hasta J_1 = (2/√Δ)·atan((2x+q1)/√Δ).
    Con Δ ≤ 0 se rechaza con su motivo (no es irreducible sobre ℝ).
    """
    delta = 4 * q0 - q1 * q1
    if delta <= 0:
        raise _no("potencia de una cuadrática con discriminante ≤ 0: no es irreducible "
                  "sobre ℝ y la reducción con atan no vale")
    quad = _poly_expr([q0, q1, Fraction(1)], x)
    total: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    if B != 0:
        total = expresiones_ast.Div(expresiones_ast.Mul(_num(B / 2), expresiones_ast.Num(Fraction(-1))),
                       expresiones_ast.Mul(expresiones_ast.Num(Fraction(j - 1)),
                              expresiones_ast.Pow(quad, expresiones_ast.Num(Fraction(j - 1)))))
        trace.regla("fracciones.reduccion_directa",
                    f"∫(B/2)(2x+q1)/quad^{j} = {mvexpr_presentacion.text(total)}",
                    why="el numerador es la derivada del denominador salvo constante")
    k2 = C - B * q1 / 2
    if k2 != 0:
        total = expresiones_ast.Add(total, expresiones_ast.Mul(_num(k2), _cadena_j(q0, q1, j, x, trace)))
    return LM._limpio(total)


def _cadena_j(q0: Fraction, q1: Fraction, j: int, x: str, trace) -> expresiones_ast.Expr:
    """J_j = ∫dx/quad^j por reducción hasta J_1 (atan).

    J_nivel = a·u/quad^{nivel−1} + b·J_{nivel−1} con a = 1/(2m²(nivel−1)),
    b = (2nivel−3)/(2m²(nivel−1)): se despliega de j hacia abajo acumulando
    el producto de los b superiores.
    """
    X = expresiones_ast.Sym(x)
    delta = 4 * q0 - q1 * q1
    m2 = delta / 4
    raiz = expresiones_ast.Root(2, expresiones_ast.Num(delta))
    u = _desplaza(X, -q1 / 2)
    quad = _poly_expr([q0, q1, Fraction(1)], x)
    j1 = expresiones_ast.Mul(expresiones_ast.Mul(_num(Fraction(2)), expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), raiz)),
                expresiones_ast.Call("atan", (expresiones_ast.Div(_desplaza(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X), -q1),
                                                raiz),)))
    if j == 1:
        return j1
    resto: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    coef = Fraction(1)
    for nivel in range(j, 1, -1):
        a = Fraction(1, 2 * m2 * (nivel - 1))
        b = Fraction(2 * nivel - 3, 2 * m2 * (nivel - 1))
        termino_u = expresiones_ast.Mul(_num(a * coef),
                           expresiones_ast.Div(u, expresiones_ast.Pow(quad, expresiones_ast.Num(Fraction(nivel - 1)))))
        resto = expresiones_ast.Add(resto, termino_u)
        coef = coef * b
    resultado = expresiones_ast.Add(resto, expresiones_ast.Mul(_num(coef), j1))
    trace.regla("fracciones.reduccion", f"J_{j} reducido a J_1 con Δ = {delta}",
                why="J_j = u/(2m²(j−1)·quad^{j−1}) + (2j−3)/(2m²(j−1))·J_{j−1}, "
                    "exacto por derivación del producto")
    return LM._limpio(resultado)


def sin_constante(F, var: str):
    """x + 3/2 es la misma primitiva que x: el número suelto se quita."""
    E = expresiones_ast
    if isinstance(F, (E.Add, E.Sub)):
        if isinstance(F.right, E.Num) and var in mvexpr_walk.variables(F.left):
            return sin_constante(F.left, var)
        if isinstance(F, E.Add) and isinstance(F.left, E.Num) and var in mvexpr_walk.variables(F.right):
            return sin_constante(F.right, var)
    return F


def sin_raiz_del_cuadrado(F, f, var: str):
    """El cambio u = x² deja √(x²) donde se quiere leer x. Se quita si la derivada sigue siendo f a los dos lados del 0."""
    from dataclasses import fields, replace

    from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_walk
    from academic_core.domain.circuits.mathlab import expresiones_ast as A

    raiz = A.Root(2, A.Pow(A.Sym(var), A.Num(Fraction(2))))

    def cambia(e):
        if e == raiz:
            return A.Sym(var)
        nuevos = {}
        for c in fields(e):
            v = getattr(e, c.name)
            nuevos[c.name] = cambia(v) if isinstance(v, A.Expr) else tuple(cambia(x) if isinstance(x, A.Expr) else x for x in v) if isinstance(v, tuple) else v
        return replace(e, **nuevos)
    if not isinstance(F, A.Expr) or (G := cambia(F)) == F:
        return F
    d, otras, vistos = derive_mv.differentiate(G, var, Trace()), sorted(mvexpr_walk.variables(f) - {var}), [0, 0]
    for i, x in enumerate((-2.7, -0.83, -0.31, 0.29, 0.77, 2.3)):
        valores = {var: x} | {v: 1.3 + 0.4 * k for k, v in enumerate(otras)}
        a, b = (mvexpr_evaluacion_especiales.valor_real(t, valores) for t in (d, f))
        if a is None or b is None:
            continue
        if abs(a - b) > 1e-9 * (1 + abs(b)):
            return F
        vistos[i > 2] += 1
    if min(vistos) == 0:
        return F
    from academic_core.domain.circuits.mathlab.calculadoras_base import _presentable

    return _presentable(G, Trace(), profunda=True)              # x·x² → x³


def comprueba(primitiva: expresiones_ast.Expr, integrando: expresiones_ast.Expr, x: str) -> tuple[bool, str]:
    """Differentiate back (central differences) at points where both are defined."""
    from academic_core.domain.circuits.mathlab import verify as V

    malos, buenos = 0, 0
    letras = sorted((mvexpr_walk.variables(primitiva) | mvexpr_walk.variables(integrando)) - {x})
    puntos = V.sample_values(count=24)
    for i, p in enumerate(puntos + [p * k for k in (0.1, 0.01, 25.0) for p in puntos]):
        if i >= len(puntos) and buenos + malos >= 4:         # lo demás, solo si la función vive en un trozo pequeño o lejos del 0: √(4 − 9x²), ln(x − 20)
            break
        # los parámetros, positivos y distintos en cada punto
        fijos = {n: 0.4 + (0.37 * (i + 1) * (j + 1)) % 1.9 for j, n in enumerate(letras)}
        h = 1e-6 * (max(1.0, abs(p)) if i < len(puntos) else abs(p))
        try:
            a = mvexpr_evaluacion_especiales.valor_real(primitiva, {**fijos, x: p + h})
            b = mvexpr_evaluacion_especiales.valor_real(primitiva, {**fijos, x: p - h})
            f = mvexpr_evaluacion_especiales.valor_real(integrando, {**fijos, x: p})
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
        if None in (a, b, f):
            continue
        d = (a - b) / (2 * h)
        if abs(d - f) > 1e-5 * max(1.0, abs(f)):
            malos += 1
        else:
            buenos += 1
    return malos == 0 and buenos >= 4, f"F′ = f en {buenos} puntos" + (f" ({', '.join(letras)} > 0)" if letras else "") + (
        f", falla en {malos}" if malos else "")
