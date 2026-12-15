# SPDX-License-Identifier: MIT
"""Numero e, l'hospital y taylor, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: resolver_numero_e, resolver_lhopital, resolver_taylor.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_parser,
    mvexpr_presentacion,
)
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab.limites_procedimiento_base import (
    PasoResolucion,
    ProcedimientoLimite,
    _lim,
    _tiende,
    _valor_tex,
)


def resolver_numero_e(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites exponenciales con indeterminación 1^∞ mediante la regla del número e."""
    from academic_core.domain.circuits.mathlab import limites_motor

    if not isinstance(expr, expresiones_ast.Pow):
        return None
    base, exp = expr.base, expr.exponent

    base_menos_1 = expresiones_ast.Sub(base, expresiones_ast.Num(Fraction(1)))
    prod_exp = expresiones_ast.Mul(exp, base_menos_1)

    try:
        r_L = limites_motor.limite(prod_exp, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
    except Exception:
        return None

    L_val = r_L.valor
    if L_val == "1":
        val_final = "e"
        expr_final = expresiones_ast.Const("e")
    elif L_val in ("+∞", "inf"):
        val_final = "+∞"
        expr_final = None
    elif L_val in ("−∞", "-inf"):
        val_final = "0"
        expr_final = expresiones_ast.Num(Fraction(0))
    elif L_val == "0":
        val_final = "1"
        expr_final = expresiones_ast.Num(Fraction(1))
    else:
        val_final = f"exp({L_val})"
        expr_final = expresiones_ast.Call("exp", (r_L.expr if r_L.expr is not None else mvexpr_parser.parse(L_val),))

    pasos = (
        PasoResolucion(
            titulo="Identificación de la indeterminación 1^∞",
            antes=mvexpr_presentacion.text(expr),
            despues="Base tiende a 1, exponente tiende a ∞ (Indeterminación 1^∞)",
            justificacion=f"Al aproximarse {var} -> {punto}, la base tiende a 1 mientras que el exponente crece indefinidamente.",
            regla="numero_e.indeterminacion",
        ),
        PasoResolucion(
            titulo="Aplicación de la regla del número e",
            antes=f"lim [{mvexpr_presentacion.text(base)}]^{mvexpr_presentacion.text(exp)}",
            despues=f"exp(lim [{mvexpr_presentacion.text(exp)}] · [{mvexpr_presentacion.text(base)} - 1])",
            justificacion="Para cualquier límite de la forma 1^∞, se cumple lim f(x)^g(x) = exp(lim g(x)·(f(x) - 1)).",
            regla="numero_e.formula",
            latex=LX.une(_lim(expr, var, punto, lado),
                         r"\mathrm{e}^{" + _lim(prod_exp, var, punto, lado) + "}"
                         if _lim(prod_exp, var, punto, lado) else ""),
        ),
        PasoResolucion(
            titulo="Cálculo del límite en el exponente",
            antes=f"lim [{mvexpr_presentacion.text(exp)}] · [{mvexpr_presentacion.text(base_menos_1)}]",
            despues=L_val,
            justificacion=f"El límite del exponente evaluado da {L_val}.",
            regla="numero_e.limite_exponente",
            latex=LX.une(_lim(prod_exp, var, punto, lado), _valor_tex(L_val)),
        ),
        PasoResolucion(
            titulo="Recomposición del resultado final",
            antes=f"exp({L_val})",
            despues=val_final,
            justificacion=f"Elevando la base natural e al límite del exponente ({L_val}) se obtiene {val_final}.",
            regla="numero_e.resultado",
            latex=LX.une(r"\mathrm{e}^{" + _valor_tex(L_val) + "}" if _valor_tex(L_val) else "",
                         _valor_tex(val_final)),
        ),
    )
    return ProcedimientoLimite(
        metodo="numero_e",
        indeterminacion="1^∞",
        pasos=pasos,
        valor=val_final,
        expr=expr_final,
    )


def resolver_lhopital(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1, max_iter: int = 3) -> ProcedimientoLimite | None:
    """Resuelve límites indeterminados 0/0 o ∞/∞ mediante la regla de L'Hôpital con derivadas sucesivas."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import (
        limites_motor,
        limites_pliega_tasas,
    )

    if not isinstance(expr, expresiones_ast.Div):
        return None

    tipo = limites_motor._tipo(expr, var, punto, lado)
    if tipo not in ("0/0", "∞/∞"):
        return None

    pasos: list[PasoResolucion] = [
        PasoResolucion(
            titulo="Comprobación de las hipótesis de la Regla de L'Hôpital",
            antes=mvexpr_presentacion.text(expr),
            despues=f"Indeterminación {tipo}",
            justificacion=f"Numerador f({var}) y denominador g({var}) tienden a 0 (o a infinito) cuando {var} -> {punto}, "
                          f"ambos son funciones derivables en un entorno reducido y g'({var}) != 0.",
            regla="lhopital.hipotesis",
            latex=_tiende(expr, var, punto, tipo),
        )
    ]

    f_act = expr.left
    g_act = expr.right
    val_final = None
    expr_final = None

    for it in range(1, max_iter + 1):
        try:
            df = DM.differentiate(f_act, var)
            dg = DM.differentiate(g_act, var)
        except Exception:
            return None

        df_clean = limites_pliega_tasas._limpio(df) if hasattr(limites_pliega_tasas, "_limpio") else df
        dg_clean = limites_pliega_tasas._limpio(dg) if hasattr(limites_pliega_tasas, "_limpio") else dg
        nuevo_cociente = expresiones_ast.Div(df_clean, dg_clean)

        pasos.append(PasoResolucion(
            titulo=f"Derivación de numerador y denominador (L'Hôpital - Iteración {it})",
            antes=f"[{mvexpr_presentacion.text(f_act)}] / [{mvexpr_presentacion.text(g_act)}]",
            despues=f"[{mvexpr_presentacion.text(df_clean)}] / [{mvexpr_presentacion.text(dg_clean)}]",
            justificacion="Por la regla de L'Hôpital, lim (f/g) = lim (f'/g'). Se derivan numerador y denominador por separado.",
            regla=f"lhopital.iteracion_{it}",
            latex=LX.une(_lim(expresiones_ast.Div(f_act, g_act), var, punto, lado),
                         _lim(nuevo_cociente, var, punto, lado)),
        ))

        try:
            r_it = limites_motor.limite(nuevo_cociente, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
            tipo_it = limites_motor._tipo(nuevo_cociente, var, punto, lado)
            if tipo_it not in ("0/0", "∞/∞") and not r_it.valor.startswith("no existe"):
                val_final = r_it.valor
                expr_final = r_it.expr
                pasos.append(PasoResolucion(
                    titulo="Evaluación del límite tras aplicar L'Hôpital",
                    antes=mvexpr_presentacion.text(nuevo_cociente),
                    despues=val_final,
                    justificacion=f"El nuevo cociente ya no es indeterminado y converge a {val_final}.",
                    regla="lhopital.evaluacion",
                    latex=LX.une(_lim(nuevo_cociente, var, punto, lado), _valor_tex(val_final)),
                ))
                break
        except Exception:
            return None

        f_act = df_clean
        g_act = dg_clean

    if val_final is None:
        return None

    return ProcedimientoLimite(
        metodo="lhopital",
        indeterminacion=tipo,
        pasos=tuple(pasos),
        valor=val_final,
        expr=expr_final,
    )


def resolver_taylor(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1, orden_max: int = 6) -> ProcedimientoLimite | None:
    """Resuelve indeterminaciones con cancelaciones complejas mediante desarrollos de Taylor / Maclaurin."""
    from academic_core.domain.circuits.mathlab import limites_motor

    try:
        r_exact = limites_motor.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor.startswith("no existe"):
            return None
    except Exception:
        return None

    import re

    from academic_core.domain.circuits.mathlab import taylor_maclaurin as SE

    texto_expr = mvexpr_presentacion.text(expr)
    presentes = set(re.findall(r"\b([a-z]+)\(", texto_expr))
    # desarrollos fijos solo para las que la tabla de series no conoce
    _FIJOS = {"asin": "asin(x) = x + (1/6)·x³ + (3/40)·x⁵ + o(x⁵)",
              "atan": "atan(x) = x - (1/3)·x³ + (1/5)·x⁵ + o(x⁵)"}
    desarrollos_txt = []
    for nombre in ("sin", "cos", "tan", "exp", "sinh", "cosh", "ln", "asin", "atan"):
        if nombre not in presentes:
            continue
        if nombre in _FIJOS:
            desarrollos_txt.append(_FIJOS[nombre])
            continue
        try:   # hasta el orden pedido (orden_max), de la tabla exacta de series
            serie = SE.maclaurin(nombre, orden_max, "x")
        except Exception:  # noqa: BLE001 - sin serie conocida: no se escribe
            continue
        arg = "1 + x" if nombre == "ln" else "x"
        desarrollos_txt.append(f"{nombre}({arg}) = {mvexpr_presentacion.text(serie.polinomio)} + o(x^{orden_max})")

    if not desarrollos_txt:
        return None

    pasos = (
        PasoResolucion(
            titulo="Detección de cancelación de orden superior",
            antes=texto_expr,
            despues="Cancelación mutua de los infinitésimos de primer orden",
            justificacion="Al sustituir los infinitésimos de orden 1 se produce una cancelación en resta (ej. x - x = 0), "
                          "lo que requiere expandir en serie de Taylor/Maclaurin hasta el orden del primer coeficiente no nulo.",
            regla="taylor.deteccion",
        ),
        PasoResolucion(
            titulo="Desarrollo en serie de Maclaurin de las funciones",
            antes="Funciones analíticas en x -> 0",
            despues="; ".join(desarrollos_txt),
            justificacion="Se desarrollan las funciones trigonométricas y trascendentes mediante sus polinomios de Taylor en torno a x = 0.",
            regla="taylor.desarrollos",
        ),
        PasoResolucion(
            titulo="Sustitución, cancelación de términos y término dominante",
            antes=texto_expr,
            despues=f"Término dominante de orden mínimo no nulo + o({var}³)",
            justificacion="Los términos lineales se anulan exactamente y el término de grado superior determina el límite.",
            regla="taylor.simplificacion",
        ),
        PasoResolucion(
            titulo="Evaluación del límite resultante",
            antes=f"lim {texto_expr}",
            despues=r_exact.valor,
            justificacion=f"El cociente de los términos principales converge exactamente a {r_exact.valor}.",
            regla="taylor.resultado",
            latex=LX.une(_lim(expr, var, punto, lado), _valor_tex(r_exact.valor)),
        ),
    )
    return ProcedimientoLimite(
        metodo="taylor",
        indeterminacion="0/0",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )
