# SPDX-License-Identifier: MIT
"""Matriz hessiana, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: matriz_hessiana.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teorema_schwarz import teorema_schwarz
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import _asegurar_expr
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def matriz_hessiana(
    expr: str | expresiones_ast.Expr, variables: tuple[str, ...]
) -> tuple[list[list[expresiones_ast.Expr]], ResultadoTeorema]:
    """Construye la matriz Hessiana n x n y certifica su simetría por el Teorema de Schwarz."""
    try:
        f = _asegurar_expr(expr)
        if f is None or not isinstance(variables, (list, tuple)) or len(variables) == 0:
            return [], ResultadoTeorema(
                teorema="Matriz Hessiana",
                hipotesis=(
                    HipotesisTeorema("Entrada y variables válidas", False, "Variables vacías o expresión inválida"),
                ),
                tesis="No es posible construir la matriz Hessiana con variables vacías",
                pasos=(),
                datos={"simetrica": False, "orden": 0},
                sello="invalido",
            )

        n = len(variables)
        pasos: list[PasoMatricial] = []

        # Gradiente: primeras derivadas
        grad: list[expresiones_ast.Expr] = []
        for v in variables:
            df = DMV.differentiate(f, v)
            grad.append(df)

        pasos.append(
            PasoMatricial(
                titulo="Cálculo del gradiente de primer orden",
                antes=f"f = {mvexpr_presentacion.text(f)}",
                despues=f"∇f = ({', '.join(f'∂f/∂{v} = {mvexpr_presentacion.text(df)}' for v, df in zip(variables, grad))})",
                justificacion="Vector de derivadas parciales en dimensión n",
                regla="hessiana.gradiente",
            )
        )

        # Construcción de la matriz Hessiana H_ij = d^2 f / (d x_j d x_i)
        H: list[list[expresiones_ast.Expr]] = []
        for i in range(n):
            fila: list[expresiones_ast.Expr] = []
            for j in range(n):
                # H_ij = d/dx_j (d/dx_i f)
                d2f = DMV.differentiate(grad[i], variables[j])
                fila.append(d2f)
            H.append(fila)

        # Verificación de simetría de Schwarz para cada par (i, j) con i < j
        simetrica = True
        detalles_simetria: list[str] = []
        for i in range(n):
            for j in range(i + 1, n):
                res_schwarz = teorema_schwarz(f, variables[i], variables[j])
                if not res_schwarz.datos.get("simetricas", False):
                    simetrica = False
                detalles_simetria.append(
                    f"H[{i+1},{j+1}] == H[{j+1},{i+1}] ({variables[i]}, {variables[j]}): {res_schwarz.datos.get('simetricas', False)}"
                )

        hessiana_texto = [
            [mvexpr_presentacion.text(H[i][j]) for j in range(n)]
            for i in range(n)
        ]

        pasos.append(
            PasoMatricial(
                titulo="Construcción y simetría de la Matriz Hessiana",
                antes=f"Matriz {n}x{n} de derivadas de segundo orden",
                despues=f"H(f) = [{'; '.join(', '.join(f) for f in hessiana_texto)}]",
                justificacion="H = H^T garantizada por el Teorema de Schwarz para funciones dos veces diferenciables",
                regla="hessiana.construccion",
            )
        )

        hipotesis = (
            HipotesisTeorema(
                f"Función diferenciable de orden 2 en R^{n}",
                True,
                f"Construidas las {n}x{n} = {n*n} derivadas de segundo orden",
            ),
            HipotesisTeorema(
                "Simetría de la matriz Hessiana (H = H^T)",
                simetrica,
                "; ".join(detalles_simetria) if detalles_simetria else "Matriz escalar 1x1 trivialmente simétrica",
            ),
        )

        tesis = (
            f"La matriz Hessiana de orden {n}x{n} es simétrica (H = H^T) en R^{n} por el Teorema de Schwarz."
            if simetrica
            else "La matriz Hessiana no es simétrica debido a discrepancias en las derivadas cruzadas."
        )

        resultado = ResultadoTeorema(
            teorema="Matriz Hessiana",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "simetrica": simetrica,
                "orden": n,
                "variables": list(variables),
                "hessiana_texto": hessiana_texto,
                "gradiente": [mvexpr_presentacion.text(g) for g in grad],
            },
            sello="verificado" if simetrica else "discrepa",
        )
        return H, resultado
    except Exception as e:
        res_error = ResultadoTeorema(
            teorema="Matriz Hessiana",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al calcular la matriz Hessiana",
            pasos=(),
            datos={"simetrica": False, "orden": 0, "error": str(e)},
            sello="invalido",
        )
        return [], res_error
