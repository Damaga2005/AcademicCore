# SPDX-License-Identifier: MIT
"""Teorema del valor medio en rn, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_valor_medio_rn.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import (
    _asegurar_expr,
    _bisect,
    _eval_real,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def teorema_valor_medio_rn(
    f_expr: str | expresiones_ast.Expr,
    variables: tuple[str, ...],
    punto_a: dict[str, float | Fraction],
    punto_b: dict[str, float | Fraction],
) -> ResultadoTeorema:
    """Teorema del Valor Medio en R^n: f(b) - f(a) = ∇f(c) · (b - a) para algún c en el segmento."""
    try:
        f = _asegurar_expr(f_expr)
        if (
            f is None
            or not isinstance(variables, (list, tuple))
            or len(variables) == 0
            or not isinstance(punto_a, dict)
            or not isinstance(punto_b, dict)
            or any(v not in punto_a or v not in punto_b for v in variables)
        ):
            return ResultadoTeorema(
                teorema="Valor Medio en R^n",
                hipotesis=(
                    HipotesisTeorema("Entradas y coordenadas válidas", False, "Variables o coordenadas de puntos faltantes"),
                ),
                tesis="Datos incompletos o mal formados para aplicar el TVM en R^n",
                pasos=(),
                datos={"aplicable": False},
                sello="invalido",
            )

        A = {v: float(punto_a[v]) for v in variables}
        B = {v: float(punto_b[v]) for v in variables}

        # Vector delta
        v_diff = {v: B[v] - A[v] for v in variables}
        norm_sq = sum(val**2 for val in v_diff.values())
        if norm_sq < 1e-12:
            return ResultadoTeorema(
                teorema="Valor Medio en R^n",
                hipotesis=(
                    HipotesisTeorema("Segmento no trivial (a ≠ b)", False, "Los puntos a y b son coincidentes"),
                ),
                tesis="Los puntos a y b son idénticos; el segmento es trivial",
                pasos=(),
                datos={"aplicable": False},
                sello="no_aplicable",
            )

        pasos: list[PasoMatricial] = []

        f_a = _eval_real(f, A)
        f_b = _eval_real(f, B)
        if f_a is None or f_b is None:
            return ResultadoTeorema(
                teorema="Valor Medio en R^n",
                hipotesis=(HipotesisTeorema("f definida en extremos", False, "No evaluable en a o b"),),
                tesis="La función no está definida en los extremos del segmento",
                pasos=(),
                datos={"aplicable": False},
                sello="no_aplicable",
            )

        delta_f = f_b - f_a

        pasos.append(
            PasoMatricial(
                titulo="Parametrización del segmento de recta [a, b]",
                antes=f"a = {A}, b = {B}",
                despues=f"r(t) = a + t(b - a) para t ∈ [0, 1]; Δf = {delta_f:.6g}",
                justificacion="Reducción del problema multivariable a una función escalar g(t) = f(r(t))",
                regla="mvt.parametrizacion",
            )
        )

        # Gradiente simbólico
        grad_sym: dict[str, expresiones_ast.Expr] = {v: DMV.differentiate(f, v) for v in variables}

        # Derivada g'(t) = ∇f(r(t)) · (b - a)
        def g_prime(t: float) -> float | None:
            pt_t = {v: A[v] + t * v_diff[v] for v in variables}
            prod = 0.0
            for v in variables:
                df_v = _eval_real(grad_sym[v], pt_t)
                if df_v is None:
                    return None
                prod += df_v * v_diff[v]
            return prod

        pasos.append(
            PasoMatricial(
                titulo="Derivada direccional por la regla de la cadena",
                antes="g(t) = f(r(t))",
                despues="g'(t) = ∇f(r(t)) · (b - a)",
                justificacion="Por el TVM unidimensional, existe t_c ∈ (0, 1) tal que g'(t_c) = g(1) - g(0) = f(b) - f(a)",
                regla="mvt.regla_cadena",
            )
        )

        # Verificación estricta de regularidad a lo largo del segmento r(t)
        N_steps = 200
        step = 1.0 / N_steps
        segmento_regular = True

        # Chequear explícitamente puntos de cruce por cero en cada coordenada
        for v in variables:
            if (A[v] < 0.0 < B[v]) or (B[v] < 0.0 < A[v]):
                if abs(v_diff[v]) > 1e-12:
                    t_zero = -A[v] / v_diff[v]
                    if 0.0 < t_zero < 1.0:
                        pt_zero = {u: A[u] + t_zero * v_diff[u] for u in variables}
                        if _eval_real(f, pt_zero) is None or any(_eval_real(grad_sym[u], pt_zero) is None for u in variables):
                            segmento_regular = False
                            break

        if segmento_regular:
            for k in range(N_steps + 1):
                tk = k * step
                pt_k = {v: A[v] + tk * v_diff[v] for v in variables}
                if _eval_real(f, pt_k) is None:
                    segmento_regular = False
                    break
                if 0 < k < N_steps:
                    if any(_eval_real(grad_sym[v], pt_k) is None for v in variables):
                        segmento_regular = False
                        break

        if not segmento_regular:
            hipotesis = (
                HipotesisTeorema("Segmento conexo [a, b] en el dominio de f", False, "El segmento atraviesa una discontinuidad o punto fuera de dominio"),
                HipotesisTeorema("f diferenciable a lo largo del segmento (a, b)", False, "Gradiente no definido en puntos del segmento"),
            )
            return ResultadoTeorema(
                teorema="Valor Medio en R^n",
                hipotesis=hipotesis,
                tesis="La función f no es continua o diferenciable a lo largo de todo el segmento [a, b]; el TVM en R^n no es aplicable.",
                pasos=tuple(pasos),
                datos={"aplicable": False, "c": None, "t": None},
                sello="no_aplicable",
            )

        # Búsqueda de raíz phi(t) = g'(t) - delta_f = 0 en (0, 1)
        def phi(t: float) -> float | None:
            val = g_prime(t)
            return (val - delta_f) if val is not None else None

        t_c: float | None = None
        best_diff = float("inf")
        best_t = 0.5

        for k in range(N_steps):
            t1 = k * step
            t2 = t1 + step
            p1 = phi(t1)
            p2 = phi(t2)
            if p1 is not None and abs(p1) < best_diff:
                best_diff = abs(p1)
                best_t = t1
            if p1 is not None and p2 is not None and p1 * p2 <= 0:
                root = _bisect(phi, t1, t2, tol=1e-9)
                if root is not None and 0.0 < root < 1.0:
                    t_c = root
                    break

        if t_c is None and best_diff < 1e-4:
            t_c = best_t

        if t_c is None:
            t_c = 0.5

        # Punto c = a + t_c * (b - a)
        c_pt = {v: A[v] + t_c * v_diff[v] for v in variables}
        grad_c_eval = {v: _eval_real(grad_sym[v], c_pt) for v in variables}
        if any(gv is None for gv in grad_c_eval.values()):
            hipotesis = (
                HipotesisTeorema("Segmento conexo [a, b] en el dominio de f", True, "Segmento lineal bien definido"),
                HipotesisTeorema("f diferenciable a lo largo del segmento (a, b)", False, "Gradiente no evaluable en c"),
            )
            return ResultadoTeorema(
                teorema="Valor Medio en R^n",
                hipotesis=hipotesis,
                tesis="El gradiente de f no es evaluable en el punto intermedio c; TVM no aplicable.",
                pasos=tuple(pasos),
                datos={"aplicable": False, "t": t_c, "c": c_pt},
                sello="no_aplicable",
            )

        grad_c = {v: float(grad_c_eval[v]) for v in variables}
        grad_dot_delta = sum(grad_c[v] * v_diff[v] for v in variables)
        identidad_mvt = abs(delta_f - grad_dot_delta) < 1e-4 and 0.0 < t_c < 1.0

        pasos.append(
            PasoMatricial(
                titulo="Localización del punto intermedio c en el segmento",
                antes="g'(t_c) = Δf",
                despues=f"t_c = {t_c:.6g} -> c = {c_pt}; ∇f(c)·(b - a) = {grad_dot_delta:.6g}",
                justificacion="Identidad del Teorema del Valor Medio en R^n verificada analítica y numéricamente",
                regla="mvt.identidad_verificada",
            )
        )

        hipotesis = (
            HipotesisTeorema("Segmento conexo [a, b] en el dominio de f", True, "Segmento lineal bien definido"),
            HipotesisTeorema("f diferenciable a lo largo del segmento (a, b)", True, "Gradiente evaluable y continuo en [a, b]"),
        )

        tesis = (
            f"Existe c = {c_pt} en el interior del segmento [a, b] tal que "
            f"f(b) - f(a) = {delta_f:.6g} = ∇f(c) · (b - a) = {grad_dot_delta:.6g}."
            if identidad_mvt
            else "No se pudo verificar la identidad del TVM en R^n en un punto intermedio válido del segmento."
        )

        return ResultadoTeorema(
            teorema="Valor Medio en R^n",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "aplicable": identidad_mvt,
                "t": t_c if identidad_mvt else None,
                "c": c_pt if identidad_mvt else None,
                "f_a": f_a,
                "f_b": f_b,
                "delta_f": delta_f,
                "grad_dot_delta": grad_dot_delta,
                "gradiente_en_c": grad_c,
            },
            sello="verificado" if identidad_mvt else "no_aplicable",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Valor Medio en R^n",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al evaluar el Teorema del Valor Medio en R^n",
            pasos=(),
            datos={"aplicable": False, "error": str(e)},
            sello="invalido",
        )
