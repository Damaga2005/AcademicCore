# SPDX-License-Identifier: MIT
"""Clasificacion y reduccion de indeterminaciones, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: clasificar_indeterminacion, reducir_indeterminacion.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab.limites_procedimiento_base import (
    PasoResolucion,
)


def clasificar_indeterminacion(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> tuple[str, str]:
    """Identifica el tipo de indeterminación matemática y proporciona su explicación didáctica."""
    from academic_core.domain.circuits.mathlab import (
        limites_motor,
        limites_pliega_tasas,
    )

    # 1. Comprobar si es 0 por acotada (ej. x*sin(1/x) cuando x->0, o sin(x)/x cuando x->oo)
    try:
        w = limites_motor._a_w(expr, var, punto, lado)
        t = limites_motor.principal(w)
        if isinstance(t, limites_pliega_tasas._CeroAcotado):
            return "0_acotada", "Producto de un factor que tiende a 0 por una función acotada (teorema del emparedado)."
    except Exception:
        pass

    tipo_raw = limites_motor._tipo(expr, var, punto, lado)
    if tipo_raw == "0/0":
        return "0/0", "Indeterminación 0/0: el numerador y el denominador tienden simultáneamente a cero."
    if tipo_raw == "∞/∞":
        return "∞/∞", "Indeterminación ∞/∞: el numerador y el denominador crecen indefinidamente."
    if tipo_raw == "0·∞":
        return "0·∞", "Indeterminación 0·∞: producto de un factor nulo por uno infinito."
    if tipo_raw == "1^∞":
        return "1^∞", "Indeterminación 1^∞: la base tiende a 1 y el exponente a infinito."
    if tipo_raw in ("0⁰", "0^0"):
        return "0^0", "Indeterminación 0^0: la base y el exponente tienden a cero."
    if tipo_raw in ("∞⁰", "∞^0"):
        return "∞^0", "Indeterminación ∞^0: la base tiende a infinito y el exponente a cero."
    if "∞ − ∞" in tipo_raw or "∞ - ∞" in tipo_raw:
        return "∞ - ∞", "Indeterminación ∞ - ∞: resta de términos de orden comparable que crecen a infinito."

    # Comprobar restas de términos infinitos (e.g. sqrt(x^2+x) - x en oo o 1/x - 1/sin(x) en 0)
    if isinstance(expr, expresiones_ast.Sub):
        try:
            w_left = limites_motor._a_w(expr.left, var, punto, lado)
            w_right = limites_motor._a_w(expr.right, var, punto, lado)
            t_left = limites_motor.principal(w_left)
            t_right = limites_motor.principal(w_right)
            if (t_left and t_right and hasattr(t_left, "tiende") and hasattr(t_right, "tiende") and
                    t_left.tiende() in ("inf", "-inf") and t_right.tiende() in ("inf", "-inf")):
                return "∞ - ∞", "Indeterminación ∞ - ∞: resta de términos que crecen a infinito."
        except Exception:
            pass

    return "determinada", "Límite determinado: no presenta indeterminación."


def reducir_indeterminacion(expr: expresiones_ast.Expr, var: str, punto: str, tipo: str) -> tuple[expresiones_ast.Expr, list[PasoResolucion]]:
    """Transforma una indeterminación compleja a una forma cociente (0/0 o ∞/∞) o exponencial."""
    pasos: list[PasoResolucion] = []
    if tipo == "1^∞":
        if isinstance(expr, expresiones_ast.Pow):
            base, exp = expr.base, expr.exponent
            uno = expresiones_ast.Num(Fraction(1))
            base_menos_uno = expresiones_ast.Sub(base, uno)
            prod = expresiones_ast.Mul(exp, base_menos_uno)
            nueva = expresiones_ast.Call("exp", (prod,))
            pasos.append(PasoResolucion(
                titulo="Aplicación de la regla del número e para indeterminaciones 1^∞",
                antes=mvexpr_presentacion.text(expr),
                despues=f"exp({mvexpr_presentacion.text(exp)} · ({mvexpr_presentacion.text(base)} - 1))",
                justificacion="Para indeterminaciones de tipo 1^∞, se cumple lim f(x)^g(x) = exp(lim g(x)·(f(x) - 1)).",
                regla="indeterminacion.numero_e",
                latex=LX.paso(expr, nueva),
            ))
            return nueva, pasos
    elif tipo == "0·∞":
        if isinstance(expr, expresiones_ast.Mul):
            f, g = expr.left, expr.right
            if "ln" in mvexpr_presentacion.text(g) or (isinstance(g, expresiones_ast.Call) and g.name == "ln"):
                num, den = g, expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), f)
            else:
                num, den = f, expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), g)
            nueva = expresiones_ast.Div(num, den)
            pasos.append(PasoResolucion(
                titulo="Transformación de 0·∞ en cociente",
                antes=mvexpr_presentacion.text(expr),
                despues=mvexpr_presentacion.text(nueva),
                justificacion="Reescritura algebraica a·b = b / (1/a) para convertir la indeterminación 0·∞ en 0/0 o ∞/∞ apta para L'Hôpital.",
                regla="indeterminacion.cero_por_infinito",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos
    elif tipo in ("0^0", "∞^0"):
        if isinstance(expr, expresiones_ast.Pow):
            base, exp = expr.base, expr.exponent
            prod = expresiones_ast.Mul(exp, expresiones_ast.Call("ln", (base,)))
            nueva = expresiones_ast.Call("exp", (prod,))
            pasos.append(PasoResolucion(
                titulo=f"Transformación exponencial para {tipo}",
                antes=mvexpr_presentacion.text(expr),
                despues=f"exp({mvexpr_presentacion.text(exp)} · ln({mvexpr_presentacion.text(base)}))",
                justificacion=f"Se aplica la identidad f^g = exp(g · ln(f)) para transformar la indeterminación {tipo} en un producto en el exponente.",
                regla="indeterminacion.exponencial",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos
    elif tipo == "∞ - ∞":
        if isinstance(expr, expresiones_ast.Sub) and isinstance(expr.left, expresiones_ast.Div) and isinstance(expr.right, expresiones_ast.Div):
            a, b = expr.left.left, expr.left.right
            c, d = expr.right.left, expr.right.right
            num = expresiones_ast.Sub(expresiones_ast.Mul(a, d), expresiones_ast.Mul(b, c))
            den = expresiones_ast.Mul(b, d)
            nueva = expresiones_ast.Div(num, den)
            pasos.append(PasoResolucion(
                titulo="Reducción a común denominador en ∞ - ∞",
                antes=mvexpr_presentacion.text(expr),
                despues=mvexpr_presentacion.text(nueva),
                justificacion="Se reducen las fracciones a común denominador A/B - C/D = (A·D - B·C)/(B·D) transformando ∞ - ∞ en 0/0.",
                regla="indeterminacion.comun_denominador",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos

    return expr, pasos
