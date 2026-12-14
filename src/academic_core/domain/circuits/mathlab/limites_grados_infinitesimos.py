# SPDX-License-Identifier: MIT
"""Grados en infinito e infinitesimos equivalentes, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: resolver_grados_infinito, resolver_infinitesimos.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_parser,
    mvexpr_presentacion,
)
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab.limites_procedimiento_base import (
    PasoResolucion,
    ProcedimientoLimite,
    _lim,
    _valor_tex,
)


def resolver_grados_infinito(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites de funciones racionales en el infinito por comparación de grados líderes."""
    from academic_core.domain.circuits.mathlab import polinomios_una_variable as P

    p_str = punto.strip().lstrip("+-")
    if p_str not in ("oo", "inf", "∞"):
        return None
    if not isinstance(expr, expresiones_ast.Div):
        return None

    try:
        poly_n = P.desde_texto(mvexpr_presentacion.text(expr.left), var)
        poly_d = P.desde_texto(mvexpr_presentacion.text(expr.right), var)
    except Exception:
        return None

    deg_n = P.grado(poly_n)
    deg_d = P.grado(poly_d)
    lead_n = poly_n[-1] if poly_n else Fraction(0)
    lead_d = poly_d[-1] if poly_d else Fraction(0)

    if deg_n == deg_d:
        cociente = Fraction(lead_n, lead_d)
        valor = str(cociente.numerator) if cociente.denominator == 1 else f"{cociente.numerator}/{cociente.denominator}"
        expr_res = expresiones_ast.Num(cociente)
        just_comp = f"Los grados son iguales ({deg_n} = {deg_d}). El límite es el cociente de los coeficientes líderes: {lead_n} / {lead_d} = {valor}."
    elif deg_n < deg_d:
        valor = "0"
        expr_res = expresiones_ast.Num(Fraction(0))
        just_comp = f"El grado del denominador ({deg_d}) es estrictamente mayor que el del numerador ({deg_n}), por lo que el denominador crece infinitamente más rápido y el límite es 0."
    else:
        signo = 1 if (lead_n / lead_d) > 0 else -1
        if punto.startswith("-") and (deg_n - deg_d) % 2 != 0:
            signo = -signo
        valor = "+∞" if signo > 0 else "−∞"
        expr_res = None
        just_comp = f"El grado del numerador ({deg_n}) supera al del denominador ({deg_d}), por lo que el numerador domina y la función diverge a {valor}."

    pasos = (
        PasoResolucion(
            titulo="Identificación de grados y coeficientes líderes en el infinito",
            antes=mvexpr_presentacion.text(expr),
            despues=f"Numerador: grado {deg_n} (término {lead_n}·{var}^{deg_n}), Denominador: grado {deg_d} (término {lead_d}·{var}^{deg_d})",
            justificacion=f"En el límite cuando {var} -> {punto}, el comportamiento asintótico de un polinomio está completamente dominado por su término de mayor grado.",
            regla="grados.identificacion",
        ),
        PasoResolucion(
            titulo="Comparación de grados asintóticos",
            antes=f"lim ({lead_n}·{var}^{deg_n}) / ({lead_d}·{var}^{deg_d})",
            despues=valor,
            justificacion=just_comp,
            regla="grados.comparacion",
            latex=_latex_grados(lead_n, deg_n, lead_d, deg_d, var, punto, valor),
        ),
    )
    return ProcedimientoLimite(
        metodo="grados_infinito",
        indeterminacion="∞/∞",
        pasos=pasos,
        valor=valor,
        expr=expr_res,
    )


def _latex_grados(lead_n, deg_n, lead_d, deg_d, var: str, punto: str, valor: str) -> str:
    x = expresiones_ast.Sym(var)
    termino = lambda c, g: expresiones_ast.Mul(expresiones_ast.Num(Fraction(c)), expresiones_ast.Pow(x, mvexpr_parser.num(g)))  # noqa: E731
    return LX.une(_lim(expresiones_ast.Div(termino(lead_n, deg_n), termino(lead_d, deg_d)), var, punto),
                  _valor_tex(valor))


def resolver_infinitesimos(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites aplicando la tabla de infinitésimos equivalentes en factores de productos y cocientes."""
    from academic_core.domain.circuits.mathlab import limites_motor

    equiv_usados: list[str] = []
    equiv_tex: list[str] = []      # las mismas equivalencias, en LaTeX

    def _tiende_a_cero(e: expresiones_ast.Expr) -> bool:
        try:
            r = limites_motor.limite(e, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
            return r.valor == "0"
        except Exception:
            return False

    def _reemplaza(node: expresiones_ast.Expr) -> expresiones_ast.Expr:
        if isinstance(node, expresiones_ast.Call) and node.name in ("sin", "tan", "asin", "atan", "sinh", "tanh") and len(node.args) == 1:
            u = node.args[0]
            if _tiende_a_cero(u):
                equiv_usados.append(f"{node.name}({mvexpr_presentacion.text(u)}) ~ {mvexpr_presentacion.text(u)}")
                equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                return u
        if isinstance(node, expresiones_ast.Sub):
            if isinstance(node.left, expresiones_ast.Num) and node.left.value == 1 and isinstance(node.right, expresiones_ast.Call) and node.right.name == "cos":
                u = node.right.args[0]
                if _tiende_a_cero(u):
                    equiv_usados.append(f"1 - cos({mvexpr_presentacion.text(u)}) ~ ({mvexpr_presentacion.text(u)})²/2")
                    eq = expresiones_ast.Div(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), expresiones_ast.Num(Fraction(2)))
                    equiv_tex.append(LX.paso(node, eq, relacion=r"\;\sim\;"))
                    return eq
            if isinstance(node.left, expresiones_ast.Call) and node.left.name == "exp" and isinstance(node.right, expresiones_ast.Num) and node.right.value == 1:
                u = node.left.args[0]
                if _tiende_a_cero(u):
                    equiv_usados.append(f"exp({mvexpr_presentacion.text(u)}) - 1 ~ {mvexpr_presentacion.text(u)}")
                    equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                    return u
        if isinstance(node, expresiones_ast.Call) and node.name == "ln" and len(node.args) == 1:
            arg = node.args[0]
            if isinstance(arg, expresiones_ast.Add):
                if isinstance(arg.left, expresiones_ast.Num) and arg.left.value == 1:
                    u = arg.right
                    if _tiende_a_cero(u):
                        equiv_usados.append(f"ln(1 + {mvexpr_presentacion.text(u)}) ~ {mvexpr_presentacion.text(u)}")
                        equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                        return u
                elif isinstance(arg.right, expresiones_ast.Num) and arg.right.value == 1:
                    u = arg.left
                    if _tiende_a_cero(u):
                        equiv_usados.append(f"ln(1 + {mvexpr_presentacion.text(u)}) ~ {mvexpr_presentacion.text(u)}")
                        equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                        return u

        if isinstance(node, expresiones_ast.Mul):
            return expresiones_ast.Mul(_reemplaza(node.left), _reemplaza(node.right))
        if isinstance(node, expresiones_ast.Div):
            return expresiones_ast.Div(_reemplaza(node.left), _reemplaza(node.right))
        return node

    nueva = _reemplaza(expr)
    if not equiv_usados or mvexpr_presentacion.text(nueva) == mvexpr_presentacion.text(expr):
        return None

    try:
        r_exact = limites_motor.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        r_nueva = limites_motor.limite(nueva, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor != r_nueva.valor:
            if (r_exact.expr is None or r_nueva.expr is None or
                    abs(float(mvexpr_evaluacion_especiales.valor_real(r_exact.expr, {}) or 0) - float(mvexpr_evaluacion_especiales.valor_real(r_nueva.expr, {}) or 0)) > 1e-9):
                return None
    except Exception:
        return None

    pasos = (
        PasoResolucion(
            titulo="Identificación de infinitésimos equivalentes",
            antes=mvexpr_presentacion.text(expr),
            despues="; ".join(equiv_usados),
            justificacion=f"Cuando {var} -> {punto}, los argumentos de las funciones trascendentes tienden a 0, permitiendo sustituir por sus infinitésimos equivalentes canónicos.",
            regla="infinitesimos.identificacion",
            latex=r";\quad ".join(equiv_tex) if equiv_tex and all(equiv_tex) else "",
        ),
        PasoResolucion(
            titulo="Sustitución en la expresión",
            antes=mvexpr_presentacion.text(expr),
            despues=mvexpr_presentacion.text(nueva),
            justificacion="Principio de sustitución de infinitésimos: en factores que multiplican o dividen a toda la expresión, reemplazar una función por su infinitésimo equivalente preserva exactamente el límite.",
            regla="infinitesimos.sustitucion",
            latex=LX.une(_lim(expr, var, punto, lado), _lim(nueva, var, punto, lado)),
        ),
        PasoResolucion(
            titulo="Simplificación y cálculo del límite",
            antes=mvexpr_presentacion.text(nueva),
            despues=r_exact.valor,
            justificacion=f"Tras simplificar algebraicamente los factores comunes, el límite evaluado resulta {r_exact.valor}.",
            regla="infinitesimos.resultado",
            latex=LX.une(_lim(nueva, var, punto, lado), _valor_tex(r_exact.valor)),
        ),
    )
    return ProcedimientoLimite(
        metodo="infinitesimos",
        indeterminacion="0/0",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )
