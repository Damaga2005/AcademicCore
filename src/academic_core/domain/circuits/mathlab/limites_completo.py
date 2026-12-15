# SPDX-License-Identifier: MIT
"""Resolucion completa y por caminos, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: resolver_limite_completo, resolver_limite_camino.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab.limites_cero_conjugado import (
    resolver_cero_por_acotada,
    resolver_conjugado,
    resolver_factorizacion,
)
from academic_core.domain.circuits.mathlab.limites_clasificar import (
    clasificar_indeterminacion,
)
from academic_core.domain.circuits.mathlab.limites_e_lhopital_taylor import (
    resolver_lhopital,
    resolver_numero_e,
    resolver_taylor,
)
from academic_core.domain.circuits.mathlab.limites_grados_infinitesimos import (
    resolver_grados_infinito,
    resolver_infinitesimos,
)
from academic_core.domain.circuits.mathlab.limites_procedimiento_base import (
    _LADO_TEXTO,
    ContextoLimite,
    PasoResolucion,
    ProcedimientoLimite,
    _lim,
    _valor_tex,
)
from academic_core.domain.circuits.mathlab.trace import Trace

_RESOLVIENDO: bool = False


def _coincide(proc: "ProcedimientoLimite", ref) -> bool:
    """¿El método pedagógico llega al valor del motor exacto?"""
    if ref is None:
        return False
    if ref.laterales or ref.valor == "no existe":
        return False
    if proc.valor == ref.valor:
        return True
    if proc.expr is None or ref.expr is None:
        return False
    a, b = mvexpr_evaluacion_especiales.evaluate(proc.expr), mvexpr_evaluacion_especiales.evaluate(ref.expr)
    return a is not None and b is not None and abs(a - b) <= 1e-12 * max(1.0, abs(b))


def resolver_limite_completo(
    expr: expresiones_ast.Expr,
    var: str,
    punto: str,
    lado: str = "",
    contexto: ContextoLimite | None = None,
    trace: Trace | None = None,
) -> ProcedimientoLimite | None:
    """Orquestador principal: selecciona y aplica el método pedagógico más adecuado.

    El valor manda el motor exacto (``limite.limite``), que estudia los dos
    laterales. Un método pedagógico solo se muestra si llega al MISMO valor:
    los métodos trabajan por un lado (|t|/t daba 1 cuando el límite no existe).
    Devuelve ``None`` si se llama de forma reentrante desde el propio motor.
    """
    from academic_core.domain.circuits.mathlab import limites_motor

    global _RESOLVIENDO
    if _RESOLVIENDO:
        return None
    _RESOLVIENDO = True
    ficha_lado = _LADO_TEXTO.set(lado)
    try:
        s = 1 if lado != "-" else -1
        try:
            r_ref = limites_motor.limite(expr, var, punto, lado)
        except Exception:  # noqa: BLE001 - sin referencia no se valida nada
            r_ref = None
        ctx = contexto if contexto is not None else ContextoLimite(vars=(var,), punto={var: punto}, lado=lado)

        # 1. Probar cero por acotada
        res = resolver_cero_por_acotada(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 2. Probar número e (1^∞)
        res = resolver_numero_e(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 3. Probar grados en el infinito (si punto es oo o -oo)
        p_inf = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
        if p_inf:
            res = resolver_grados_infinito(expr, var, punto, s)
            if res is not None and _coincide(res, r_ref):
                if trace is not None:
                    res.a_trace(trace)
                return res

        # 4. Probar factorización polinómica (si punto es finito)
        if not p_inf:
            res = resolver_factorizacion(expr, var, punto, s)
            if res is not None and _coincide(res, r_ref):
                if trace is not None:
                    res.a_trace(trace)
                return res

        # 5. Probar conjugado con radicales
        res = resolver_conjugado(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 6. Probar infinitésimos equivalentes
        res = resolver_infinitesimos(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 7. Probar Taylor en cancelaciones
        res = resolver_taylor(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 8. Probar L'Hôpital
        res = resolver_lhopital(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 9. Fallback general: motor de escala asintótica y series de Laurent (limites_motor.limite)
        r_core = r_ref if r_ref is not None else limites_motor.limite(expr, var, punto, lado)
        if trace is not None:
            trace.regla("limite.ordenes", f"lim {mvexpr_presentacion.text(expr)} cuando {var} → {punto}",
                        after=r_core.texto(),
                        why="motor exacto de órdenes y laterales",
                        latex=LX.une(_lim(expr, var, punto, s), _valor_tex(r_core.valor)))
        tipo_indet, expl_indet = clasificar_indeterminacion(expr, var, punto, s)

        pasos = [
            PasoResolucion(
                titulo="Clasificación del límite",
                antes=mvexpr_presentacion.text(expr),
                despues=f"Indeterminación: {tipo_indet}",
                justificacion=expl_indet,
                regla="limite.clasificacion",
            ),
            PasoResolucion(
                titulo="Comparación de órdenes de crecimiento y escala asintótica",
                antes=f"lim {mvexpr_presentacion.text(expr)} cuando {var} -> {punto}",
                despues=r_core.valor,
                justificacion="Se calcula mediante la jerarquía de órdenes (potencia · exponencial · logaritmo) "
                              "y series de Laurent exactas en caso de cancelaciones.",
                regla="limite.ordenes",
                latex=LX.une(_lim(expr, var, punto, s), _valor_tex(r_core.valor)),
            ),
        ]
        proc = ProcedimientoLimite(
            metodo="escala_asintotica",
            indeterminacion=tipo_indet if tipo_indet != "determinada" else "",
            pasos=tuple(pasos),
            valor=r_core.valor,
            expr=r_core.expr,
            laterales=r_core.laterales,
            contexto=ctx,
        )
        return proc
    finally:
        _LADO_TEXTO.reset(ficha_lado)
        _RESOLVIENDO = False


def resolver_limite_camino(
    f: expresiones_ast.Expr,
    vars: tuple[str, ...],
    punto: dict[str, str],
    camino_nombre: str,
    camino_sust: dict[str, expresiones_ast.Expr],
    var_camino: str = "x",
    lado: str = "",
    trace: Trace | None = None,
) -> ProcedimientoLimite:
    """Resuelve el límite multivariable parametrizado a lo largo de una curva o dirección."""
    expr_camino = f
    for v, val_expr in camino_sust.items():
        expr_camino = mvexpr_walk.substitute(expr_camino, v, val_expr)

    p0 = punto.get(var_camino, "0")
    ctx = ContextoLimite(vars=vars, punto=punto, lado=lado, camino=camino_nombre)

    proc_1v = resolver_limite_completo(expr_camino, var_camino, p0, lado, contexto=ctx, trace=trace)

    paso_camino = PasoResolucion(
        titulo=f"Parametrización multivariable por el camino {camino_nombre}",
        antes=f"f({', '.join(vars)}) = {mvexpr_presentacion.text(f)}",
        despues=f"f_camino({var_camino}) = {mvexpr_presentacion.text(expr_camino)}",
        justificacion=f"Para comprobar la existencia del límite multivariable en {punto}, "
                      f"se aproxima a través de la curva {camino_nombre}. Si dos caminos distintos "
                      f"arrojan valores diferentes, el límite multivariable NO existe.",
        regla="multivariable.camino",
        latex=_latex_camino(f, vars, expr_camino, var_camino),
    )
    nuevos_pasos = (paso_camino,) + proc_1v.pasos

    return ProcedimientoLimite(
        metodo=f"multivariable.{proc_1v.metodo}",
        indeterminacion=proc_1v.indeterminacion,
        pasos=nuevos_pasos,
        valor=proc_1v.valor,
        expr=proc_1v.expr,
        laterales=proc_1v.laterales,
        contexto=ctx,
    )


def _latex_camino(f: expresiones_ast.Expr, vars: tuple[str, ...], expr_camino: expresiones_ast.Expr, var: str) -> str:
    """``f(x, y) = … ⟹ f(x) = …`` a lo largo del camino (todo o nada)."""
    lf, lc = LX.latex_o_vacio(f), LX.latex_o_vacio(expr_camino)
    nombres = [LX.latex_o_vacio(expresiones_ast.Sym(v)) for v in (*vars, var)]
    if not lf or not lc or not all(nombres):
        return ""
    return (rf"f\left({', '.join(nombres[:-1])}\right) = {lf}\;\Longrightarrow\;"
            rf"f\left({nombres[-1]}\right) = {lc}")
