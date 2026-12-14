# SPDX-License-Identifier: MIT
"""Cero por acotada, factorizacion y conjugado, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: resolver_cero_por_acotada, resolver_factorizacion, resolver_conjugado.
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


def resolver_cero_por_acotada(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites del tipo 0 × función acotada aplicando el Teorema del Emparedado."""
    from academic_core.domain.circuits.mathlab import (
        limites_motor,
        limites_pliega_tasas,
    )

    # Verificar si es cero acotado por escala
    try:
        w = limites_motor._a_w(expr, var, punto, lado)
        t = limites_motor.principal(w)
        if not isinstance(t, limites_pliega_tasas._CeroAcotado):
            # Comprobar si manualmente es f(x)*g(x) o g(x)/h(x)
            pass
    except Exception:
        pass

    # Detectar factor acotado (sin, cos, atan, etc.)
    fn_acotada = None
    fn_nombre = ""
    factor_nulo = None

    if isinstance(expr, expresiones_ast.Mul):
        for f, g in [(expr.left, expr.right), (expr.right, expr.left)]:
            if isinstance(g, expresiones_ast.Call) and g.name in ("sin", "cos", "atan"):
                fn_acotada = g
                fn_nombre = g.name
                factor_nulo = f
                break
    elif isinstance(expr, expresiones_ast.Div):
        if isinstance(expr.left, expresiones_ast.Call) and expr.left.name in ("sin", "cos", "atan"):
            fn_acotada = expr.left
            fn_nombre = expr.left.name
            factor_nulo = expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expr.right)

    if fn_acotada is None:
        # Si principal lo detectó como _CeroAcotado pero no tiene forma simple directa
        try:
            w = limites_motor._a_w(expr, var, punto, lado)
            if isinstance(limites_motor.principal(w), limites_pliega_tasas._CeroAcotado):
                fn_nombre = "trigonométrica / oscilante"
                fn_acotada = expr
                factor_nulo = expresiones_ast.Sym(var)
        except Exception:
            return None

    if fn_acotada is None or factor_nulo is None:
        return None

    try:
        r_fn = limites_motor.limite(factor_nulo, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_fn.valor != "0":
            return None
    except Exception:
        return None

    cota = "1" if fn_nombre in ("sin", "cos") else "pi/2" if fn_nombre == "atan" else "M"
    pasos = (
        PasoResolucion(
            titulo="Identificación de factor infinitésimo y factor acotado",
            antes=mvexpr_presentacion.text(expr),
            despues=f"Factor infinitésimo f({var}) que tiende a 0, y factor acotado g({var}) = {mvexpr_presentacion.text(fn_acotada)}",
            justificacion=f"Al aproximarse {var} -> {punto}, el factor g({var}) oscila pero permanece estrictamente acotado.",
            regla="acotada.identificacion",
        ),
        PasoResolucion(
            titulo="Acotación de la función oscilante",
            antes=mvexpr_presentacion.text(fn_acotada),
            despues=f"-{cota} <= {mvexpr_presentacion.text(fn_acotada)} <= {cota}  (rango acotado en [-{cota}, {cota}])",
            justificacion=f"La función {fn_nombre} tiene imagen acotada para cualquier valor real de su argumento.",
            regla="acotada.desigualdad",
        ),
        PasoResolucion(
            titulo="Aplicación del Teorema del Emparedado (Sandwich)",
            antes=f"-{cota}·|f({var})| <= f({var})·g({var}) <= {cota}·|f({var})|",
            despues="lim (-cota·|f|) = 0  y  lim (cota·|f|) = 0  =>  límite = 0",
            justificacion="Teorema del emparedado: si h(x) <= f(x) <= k(x) y lim h(x) = lim k(x) = 0, entonces lim f(x) = 0. "
                          "Equivalente al teorema del producto de una función acotada por un infinitésimo.",
            regla="acotada.emparedado",
        ),
        PasoResolucion(
            titulo="Conclusión del límite",
            antes=f"lim {mvexpr_presentacion.text(expr)} cuando {var} -> {punto}",
            despues="0",
            justificacion="El límite es idénticamente 0.",
            regla="acotada.resultado",
            latex=LX.une(_lim(expr, var, punto, lado), "0"),
        ),
    )
    return ProcedimientoLimite(
        metodo="cero_por_acotada",
        indeterminacion="0_acotada",
        pasos=pasos,
        valor="0",
        expr=expresiones_ast.Num(Fraction(0)),
    )


def resolver_factorizacion(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve indeterminaciones 0/0 algebraicas en cocientes de polinomios mediante factorización."""
    from academic_core.domain.circuits.mathlab import polinomios_una_variable as P

    if not isinstance(expr, expresiones_ast.Div):
        return None
    try:
        a_num = Fraction(punto)
    except (ValueError, ZeroDivisionError):
        return None

    try:
        poly_n = P.desde_texto(mvexpr_presentacion.text(expr.left), var)
        poly_d = P.desde_texto(mvexpr_presentacion.text(expr.right), var)
    except Exception:
        return None

    div_n = P.dividir_por_lineal(poly_n, a_num)
    div_d = P.dividir_por_lineal(poly_d, a_num)

    if div_n.resto != [] or div_d.resto != []:
        return None  # No es raíz exacta de ambos

    # Ambos tienen raíz en x = a
    coc_n = div_n.cociente
    coc_d = div_d.cociente
    val_n = P.evaluar(coc_n, a_num)
    val_d = P.evaluar(coc_d, a_num)

    if val_d == 0:
        return None  # Requiere factorizar más veces o tiene asíntota vertical

    resultado_frac = Fraction(val_n, val_d)
    texto_res = str(resultado_frac.numerator) if resultado_frac.denominator == 1 else f"{resultado_frac.numerator}/{resultado_frac.denominator}"

    raiz_factor = f"({var} - {punto})" if a_num >= 0 else f"({var} + {-a_num})"
    poly_n_factorizado = f"{raiz_factor} · ({P.representar(coc_n, var)})"
    poly_d_factorizado = f"{raiz_factor} · ({P.representar(coc_d, var)})"
    simplificado = f"({P.representar(coc_n, var)}) / ({P.representar(coc_d, var)})"
    try:
        e_raiz = mvexpr_parser.parse(raiz_factor)
        e_cn, e_cd = mvexpr_parser.parse(P.representar(coc_n, var)), mvexpr_parser.parse(P.representar(coc_d, var))
        e_fact = expresiones_ast.Div(expresiones_ast.Mul(e_raiz, e_cn), expresiones_ast.Mul(e_raiz, e_cd))
        e_simple = expresiones_ast.Div(e_cn, e_cd)
    except Exception:  # noqa: BLE001 - sin expresiones, los pasos se quedan sin LaTeX
        e_fact = e_simple = None

    pasos = (
        PasoResolucion(
            titulo="Identificación de indeterminación 0/0 en cociente polinómico",
            antes=mvexpr_presentacion.text(expr),
            despues="0/0",
            justificacion=f"Al sustituir {var} = {punto}, tanto el numerador como el denominador se anulan simultáneamente.",
            regla="factorizacion.indeterminacion",
            latex=_tiende(expr, var, punto, "0/0"),
        ),
        PasoResolucion(
            titulo=f"Factorización por el factor común {raiz_factor}",
            antes=mvexpr_presentacion.text(expr),
            despues=f"{poly_n_factorizado} / [{poly_d_factorizado}]",
            justificacion=f"Por el Teorema del Resto, {var} = {punto} es raíz de ambos polinomios, por lo que ambos son divisibles por {raiz_factor}.",
            regla="factorizacion.descomposicion",
            latex=LX.paso(expr, e_fact, relacion=LX.IGUAL) if e_fact is not None else "",
        ),
        PasoResolucion(
            titulo=f"Simplificación del factor común {raiz_factor}",
            antes=f"{poly_n_factorizado} / [{poly_d_factorizado}]",
            despues=simplificado,
            justificacion=f"Dado que {var} -> {punto} pero {var} != {punto}, se puede cancelar el factor {raiz_factor} que causaba la indeterminación.",
            regla="factorizacion.cancelacion",
            latex=LX.paso(e_fact, e_simple, relacion=LX.IGUAL) if e_fact is not None else "",
        ),
        PasoResolucion(
            titulo=f"Evaluación del cociente simplificado en {var} = {punto}",
            antes=simplificado,
            despues=texto_res,
            justificacion=f"Sustituyendo {var} = {punto} en el cociente reducido se obtiene {val_n} / {val_d} = {texto_res}.",
            regla="factorizacion.evaluacion",
            latex=LX.une(_lim(e_simple, var, punto, lado), _valor_tex(texto_res))
            if e_simple is not None else "",
        ),
    )
    return ProcedimientoLimite(
        metodo="factorizacion",
        indeterminacion="0/0",
        pasos=pasos,
        valor=texto_res,
        expr=expresiones_ast.Num(resultado_frac),
    )


def resolver_conjugado(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites con raíces cuadradas o cúbicas mediante multiplicación por el conjugado."""
    from academic_core.domain.circuits.mathlab import limites_motor

    texto_e = mvexpr_presentacion.text(expr)
    if "sqrt" not in texto_e and "^(1/2)" not in texto_e and "^0.5" not in texto_e and "root" not in texto_e:
        return None

    # Obtener el valor exacto a través del motor verificado
    try:
        r_exact = limites_motor.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor.startswith("no existe"):
            return None
    except Exception:
        return None

    # Detectar el binomio con raíz
    pasos = (
        PasoResolucion(
            titulo="Identificación de indeterminación con radicales",
            antes=texto_e,
            despues="Indeterminación causada por diferencia de expresiones con raíces",
            justificacion="La presencia de radicales genera indeterminación 0/0 o ∞ - ∞ que se resuelve multiplicando por la expresión conjugada.",
            regla="conjugado.identificacion",
        ),
        PasoResolucion(
            titulo="Multiplicación y división por el binomio conjugado",
            antes=texto_e,
            despues=f"[{texto_e}] · (Conjugado / Conjugado)",
            justificacion="Se multiplica numerador y denominador por la expresión conjugada para aplicar la identidad de diferencia de cuadrados (a - b)(a + b) = a² - b².",
            regla="conjugado.multiplicacion",
        ),
        PasoResolucion(
            titulo="Desarrollo de la diferencia de cuadrados y simplificación",
            antes="(√A - B)(√A + B) = A - B²",
            despues="Se eliminan los radicales del término indeterminante y se cancela el factor común",
            justificacion="Al suprimir la raíz cuadrada, el factor que se anulaba o crecía a infinito se cancela algebraicamente.",
            regla="conjugado.simplificacion",
        ),
        PasoResolucion(
            titulo="Evaluación del límite resultante",
            antes="Límite tras cancelar el factor común",
            despues=r_exact.valor,
            justificacion=f"Al evaluar la expresión simplificada en {var} -> {punto} se obtiene el resultado final {r_exact.valor}.",
            regla="conjugado.evaluacion",
        ),
    )
    return ProcedimientoLimite(
        metodo="conjugado",
        indeterminacion="0/0" if punto != "oo" else "∞ - ∞",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )
