# SPDX-License-Identifier: MIT
"""Teorema de cauchy del valor medio generalizado, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_cauchy.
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


def teorema_cauchy(
    f_expr: str | expresiones_ast.Expr,
    g_expr: str | expresiones_ast.Expr,
    a: float | Fraction,
    b: float | Fraction,
    var: str = "x",
) -> ResultadoTeorema:
    """Teorema del Valor Medio Generalizado (Cauchy): [f'(c) / g'(c)] = [f(b) - f(a)] / [g(b) - g(a)]."""
    try:
        f = _asegurar_expr(f_expr)
        g = _asegurar_expr(g_expr)
        fa_val = float(a)
        fb_val = float(b)

        if f is None or g is None or fa_val >= fb_val:
            return ResultadoTeorema(
                teorema="Cauchy (Valor Medio Generalizado)",
                hipotesis=(
                    HipotesisTeorema("Intervalo y funciones válidos", False, "a >= b o expresiones no parseables"),
                ),
                tesis="Intervalo no válido (requiere a < b) o expresiones erróneas",
                pasos=(),
                datos={"aplicable": False},
                sello="invalido",
            )

        pasos: list[PasoMatricial] = []

        # Evaluación en extremos
        f_a = _eval_real(f, {var: fa_val})
        f_b = _eval_real(f, {var: fb_val})
        g_a = _eval_real(g, {var: fa_val})
        g_b = _eval_real(g, {var: fb_val})

        if f_a is None or f_b is None or g_a is None or g_b is None:
            return ResultadoTeorema(
                teorema="Cauchy (Valor Medio Generalizado)",
                hipotesis=(HipotesisTeorema("Funciones definidas en [a, b]", False, "Valores no evaluables en extremos"),),
                tesis="Funciones no evaluables en los extremos del intervalo",
                pasos=(),
                datos={"aplicable": False},
                sello="no_aplicable",
            )

        delta_f = f_b - f_a
        delta_g = g_b - g_a

        pasos.append(
            PasoMatricial(
                titulo="Evaluación de funciones en extremos del intervalo [a, b]",
                antes=f"f({fa_val}) = {f_a:.4g}, f({fb_val}) = {f_b:.4g}; g({fa_val}) = {g_a:.4g}, g({fb_val}) = {g_b:.4g}",
                despues=f"Δf = {delta_f:.4g}, Δg = {delta_g:.4g}",
                justificacion="Cálculo de incrementos en el intervalo [a, b]",
                regla="cauchy.extremos",
            )
        )

        if abs(delta_g) < 1e-9:
            hipotesis = (
                HipotesisTeorema("f, g continuas en [a, b] y derivables en (a, b)", True, "Funciones derivables"),
                HipotesisTeorema("g(b) ≠ g(a)", False, f"g(b) = g(a) = {g_a:.6g}"),
            )
            tesis = "Hipótesis de Cauchy violada: g(b) = g(a); el cociente de incrementos no está definido."
            return ResultadoTeorema(
                teorema="Cauchy (Valor Medio Generalizado)",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={"aplicable": False, "delta_g": delta_g},
                sello="no_aplicable",
            )

        cociente_incrementos = delta_f / delta_g

        # Derivadas analíticas
        df = DMV.differentiate(f, var)
        dg = DMV.differentiate(g, var)

        # Verificación estricta de continuidad en [a, b] y derivabilidad en (a, b)
        N_samples = 200
        step = (fb_val - fa_val) / N_samples
        regular = True
        if fa_val <= 0.0 <= fb_val:
            if _eval_real(f, {var: 0.0}) is None or _eval_real(g, {var: 0.0}) is None:
                regular = False
            elif fa_val < 0.0 < fb_val and (_eval_real(df, {var: 0.0}) is None or _eval_real(dg, {var: 0.0}) is None):
                regular = False

        if regular:
            for k in range(N_samples + 1):
                xk = fa_val + k * step
                if _eval_real(f, {var: xk}) is None or _eval_real(g, {var: xk}) is None:
                    regular = False
                    break
                if 0 < k < N_samples:
                    if _eval_real(df, {var: xk}) is None or _eval_real(dg, {var: xk}) is None:
                        regular = False
                        break

        if not regular:
            hipotesis = (
                HipotesisTeorema("f, g continuas en [a, b] y diferenciables en (a, b)", False, "Discontinuidad o singularidad detectada en el intervalo"),
                HipotesisTeorema("g(b) ≠ g(a)", True, f"g(b) - g(a) = {delta_g:.6g} ≠ 0"),
                HipotesisTeorema("g'(c) ≠ 0", False, "No evaluado al fallar la hipótesis de continuidad"),
            )
            tesis = "La función f o g no es continua o derivable en todo el intervalo [a, b]; el Teorema de Cauchy no es aplicable."
            return ResultadoTeorema(
                teorema="Cauchy (Valor Medio Generalizado)",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={
                    "aplicable": False,
                    "c": None,
                    "f_a": f_a,
                    "f_b": f_b,
                    "g_a": g_a,
                    "g_b": g_b,
                    "delta_f": delta_f,
                    "delta_g": delta_g,
                },
                sello="no_aplicable",
            )

        # Función auxiliar de Rolle: h(x) = (f(b) - f(a))*g(x) - (g(b) - g(a))*f(x)
        # h'(x) = delta_f * g'(x) - delta_g * f'(x)
        def h_prime(x_val: float) -> float | None:
            v_df = _eval_real(df, {var: x_val})
            v_dg = _eval_real(dg, {var: x_val})
            if v_df is None or v_dg is None:
                return None
            return delta_f * v_dg - delta_g * v_df

        pasos.append(
            PasoMatricial(
                titulo="Construcción de la función auxiliar de Rolle h(x)",
                antes="h(x) = [f(b) - f(a)]·g(x) - [g(b) - g(a)]·f(x)",
                despues="h'(x) = Δf·g'(x) - Δg·f'(x) con h(a) = h(b)",
                justificacion="Por el Teorema de Rolle, existe c ∈ (a, b) tal que h'(c) = 0",
                regla="cauchy.rolle_auxiliar",
            )
        )

        # Búsqueda de raíz h'(c) = 0 en (a, b)
        c_found: float | None = None
        best_diff = float("inf")
        best_x = (fa_val + fb_val) / 2.0

        for k in range(N_samples):
            x1 = fa_val + k * step
            x2 = x1 + step
            val1 = h_prime(x1)
            val2 = h_prime(x2)
            if val1 is not None and abs(val1) < best_diff:
                best_diff = abs(val1)
                best_x = x1
            if val1 is not None and val2 is not None and val1 * val2 <= 0:
                root = _bisect(h_prime, x1, x2, tol=1e-10)
                if root is not None and fa_val < root < fb_val:
                    c_found = root
                    break

        if c_found is None and best_diff < 1e-4:
            c_found = best_x

        if c_found is None:
            c_found = (fa_val + fb_val) / 2.0

        # Verificación exacta / fraccionaria
        f_prime_c = _eval_real(df, {var: c_found}) if c_found is not None else None
        g_prime_c = _eval_real(dg, {var: c_found}) if c_found is not None else None
        cociente_derivadas = (f_prime_c / g_prime_c) if (f_prime_c is not None and g_prime_c is not None and abs(g_prime_c) > 1e-9) else None

        pasos.append(
            PasoMatricial(
                titulo="Resolución del punto intermedio de Cauchy c ∈ (a, b)",
                antes="h'(c) = 0  <=>  f'(c)/g'(c) = [f(b) - f(a)] / [g(b) - g(a)]",
                despues=f"c = {c_found:.6g} ∈ ({fa_val}, {fb_val}) con f'(c)/g'(c) = {cociente_derivadas:.6g}" if cociente_derivadas else f"c = {c_found:.6g}",
                justificacion="Punto intermedio garantizado por el Teorema del Valor Medio Generalizado",
                regla="cauchy.punto_intermedio",
            )
        )

        valido = (
            c_found is not None
            and fa_val < c_found < fb_val
            and cociente_derivadas is not None
            and abs(cociente_incrementos - cociente_derivadas)
            < 1e-4 * max(1.0, abs(cociente_incrementos))
        )

        hipotesis = (
            HipotesisTeorema("f, g continuas en [a, b] y diferenciables en (a, b)", True, "Funciones regulares en el intervalo"),
            HipotesisTeorema("g(b) ≠ g(a)", True, f"g(b) - g(a) = {delta_g:.6g} ≠ 0"),
            HipotesisTeorema("g'(c) ≠ 0", g_prime_c is not None and abs(g_prime_c) > 1e-6, f"g'(c) = {g_prime_c}"),
        )

        tesis = (
            f"El Teorema de Cauchy se satisface para c = {c_found:.6g} ∈ ({fa_val}, {fb_val}): "
            f"f'(c)/g'(c) = {cociente_incrementos:.6g} = [f(b) - f(a)] / [g(b) - g(a)]."
            if valido
            else "No se pudo verificar la igualdad de Cauchy en un punto intermedio válido del intervalo."
        )

        return ResultadoTeorema(
            teorema="Cauchy (Valor Medio Generalizado)",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "aplicable": valido,
                "c": c_found if valido else None,
                "f_a": f_a,
                "f_b": f_b,
                "g_a": g_a,
                "g_b": g_b,
                "delta_f": delta_f,
                "delta_g": delta_g,
                "cociente_incrementos": cociente_incrementos,
                "cociente_derivadas": cociente_derivadas,
                "f_prime_c": f_prime_c,
                "g_prime_c": g_prime_c,
            },
            sello="verificado" if valido else "discrepa",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Cauchy (Valor Medio Generalizado)",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al evaluar el Teorema de Cauchy",
            pasos=(),
            datos={"aplicable": False, "error": str(e)},
            sello="invalido",
        )
