# SPDX-License-Identifier: MIT
"""Teorema de la funcion inversa, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_funcion_inversa.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.matriz_adjunta import inversa_por_adjunta
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import (
    _asegurar_expr,
    _det_float,
    _eval_real,
    _inv_float,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def teorema_funcion_inversa(
    F_exprs: list[str | expresiones_ast.Expr],
    variables: tuple[str, ...],
    punto: dict[str, float | Fraction],
) -> ResultadoTeorema:
    """Aplica el Teorema de la Función Inversa a un campo F: R^n -> R^n en P0."""
    try:
        if (
            not isinstance(F_exprs, (list, tuple))
            or not isinstance(variables, (list, tuple))
            or not isinstance(punto, dict)
            or len(F_exprs) != len(variables)
            or len(variables) == 0
            or any(v not in punto for v in variables)
        ):
            return ResultadoTeorema(
                teorema="Función Inversa",
                hipotesis=(
                    HipotesisTeorema("Dimensiones y punto compatibles", False, "Dimensión de F no coincide con variables"),
                ),
                tesis="Dimensiones incompatibles para aplicar el Teorema de la Función Inversa",
                pasos=(),
                datos={"invertible_local": False, "singular": True},
                sello="no_aplicable",
            )

        n = len(variables)
        F_parsed: list[expresiones_ast.Expr] = []
        for fi in F_exprs:
            parsed = _asegurar_expr(fi)
            if parsed is None:
                return ResultadoTeorema(
                    teorema="Función Inversa",
                    hipotesis=(HipotesisTeorema("Expresiones válidas", False, f"Expresión inválida: {fi}"),),
                    tesis="No es posible parsear las componentes de F",
                    pasos=(),
                    datos={"invertible_local": False, "singular": True},
                    sello="invalido",
                )
            F_parsed.append(parsed)

        P0 = {k: float(v) for k, v in punto.items()}
        pasos: list[PasoMatricial] = []

        # Matriz Jacobiana simbólica y numérica en P0: J_ij = d f_i / d x_j
        J_sym: list[list[expresiones_ast.Expr]] = []
        J_num: list[list[float]] = []
        for i in range(n):
            fila_sym: list[expresiones_ast.Expr] = []
            fila_num: list[float] = []
            for j in range(n):
                df_ij = DMV.differentiate(F_parsed[i], variables[j])
                val_ij = _eval_real(df_ij, P0)
                if val_ij is None:
                    return ResultadoTeorema(
                        teorema="Función Inversa",
                        hipotesis=(HipotesisTeorema("Derivadas evaluables en P0", False, "Derivada parcial no evaluable"),),
                        tesis="No se pudo evaluar el Jacobiano en P0",
                        pasos=(),
                        datos={"invertible_local": False, "singular": True},
                        sello="no_aplicable",
                    )
                fila_sym.append(df_ij)
                fila_num.append(val_ij)
            J_sym.append(fila_sym)
            J_num.append(fila_num)

        det_J = _det_float(J_num)

        pasos.append(
            PasoMatricial(
                titulo="Construcción y evaluación de la matriz Jacobiana J_F(P0)",
                antes=f"F: R^{n} -> R^{n} evaluada en P0",
                despues=f"J_F(P0) = [{'; '.join(', '.join(f'{x:.4g}' for x in row) for row in J_num)}]",
                justificacion="Matriz de primeras derivadas parciales del campo vectorial",
                regla="tfinv.jacobiano",
            )
        )

        pasos.append(
            PasoMatricial(
                titulo="Cálculo del determinante Jacobiano det(J_F(P0))",
                antes="det(J_F(P0))",
                despues=f"det(J_F(P0)) = {det_J:.6g}",
                justificacion="La condición necesaria y suficiente de difeomorfismo local es det(J_F(P0)) ≠ 0",
                regla="tfinv.determinante",
            )
        )

        invertible = abs(det_J) > 1e-9

        if not invertible:
            hipotesis = (
                HipotesisTeorema(f"Campo F es C¹ en entorno de P0 en R^{n}", True, "Derivadas calculadas con éxito"),
                HipotesisTeorema("det(J_F(P0)) ≠ 0", False, f"det(J_F(P0)) = {det_J:.4g} = 0 (singular)"),
            )
            tesis = (
                "Punto singular: det(J_F(P0)) = 0. El Teorema de la Función Inversa no garantiza la existencia "
                "de inversa local diferenciable en ningún entorno de P0."
            )
            return ResultadoTeorema(
                teorema="Función Inversa",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={
                    "invertible_local": False,
                    "singular": True,
                    "determinante_jacobiano": det_J,
                    "jacobiano_evaluado": J_num,
                },
                sello="no_aplicable",
            )

        # Invertible local: difeomorfismo local
        J_inv = _inv_float(J_num)
        if J_inv is None:
            # Fallback a matrices_avanzadas
            res_inv = inversa_por_adjunta(J_num, K=L.Reales())
            J_inv = res_inv.resultado

        pasos.append(
            PasoMatricial(
                titulo="Cálculo de la matriz Jacobiana de la función inversa J_{F⁻¹}(F(P0))",
                antes="J_{F⁻¹} = [J_F(P0)]⁻¹",
                despues=f"J_{{F⁻¹}} = [{'; '.join(', '.join(f'{x:.4g}' for x in row) for row in J_inv)}]" if J_inv else "Error inverso",
                justificacion="Propiedad fundamental: el Jacobiano de la inversa es la inversa del Jacobiano",
                regla="tfinv.inversa_jacobiana",
            )
        )

        # Verificación de identidad: J_F · J_{F⁻¹} = I_n
        identidad_ok = False
        if J_inv is not None:
            prod = [
                [sum(J_num[i][k] * J_inv[k][j] for k in range(n)) for j in range(n)]
                for i in range(n)
            ]
            identidad_ok = all(
                abs(prod[i][j] - (1.0 if i == j else 0.0)) < 1e-4
                for i in range(n)
                for j in range(n)
            )

        pasos.append(
            PasoMatricial(
                titulo="Verificación de la relación inversa J_F · J_{F⁻¹} = I_n",
                antes="J_F(P0) · [J_F(P0)]⁻¹",
                despues=f"Matriz identidad verificada: {identidad_ok}",
                justificacion="Comprobación por segundo camino de la inversión analítica del Jacobiano",
                regla="tfinv.verificacion_identidad",
            )
        )

        hipotesis = (
            HipotesisTeorema(f"Campo F es C¹ en entorno de P0 en R^{n}", True, "Derivadas continuas"),
            HipotesisTeorema("det(J_F(P0)) ≠ 0", True, f"det(J_F(P0)) = {det_J:.6g} ≠ 0"),
        )

        tesis = "El Teorema de la Función Inversa garantiza que F es un difeomorfismo local en un entorno de P0. Existe una inversa local F⁻¹ de clase C¹ con J_{F⁻¹}(F(P0)) = [J_F(P0)]⁻¹."

        return ResultadoTeorema(
            teorema="Función Inversa",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "invertible_local": True,
                "singular": False,
                "determinante_jacobiano": det_J,
                "jacobiano_evaluado": J_num,
                "jacobiano_inverso": J_inv,
                "identidad_verificada": identidad_ok,
            },
            sello="verificado" if identidad_ok else "discrepa",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Función Inversa",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al aplicar el Teorema de la Función Inversa",
            pasos=(),
            datos={"invertible_local": False, "singular": True, "error": str(e)},
            sello="invalido",
        )
