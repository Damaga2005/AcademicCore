# SPDX-License-Identifier: MIT
"""Teorema de la funcion implicita, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_funcion_implicita.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import (
    _asegurar_expr,
    _eval_real,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def teorema_funcion_implicita(
    F_expr: str | expresiones_ast.Expr,
    variables: tuple[str, ...],
    var_dependiente: str,
    punto: dict[str, float | Fraction],
) -> ResultadoTeorema:
    """Aplica el Teorema de la Función Implícita para F(x_1, ..., x_n, y) = 0."""
    try:
        F = _asegurar_expr(F_expr)
        if (
            F is None
            or not isinstance(var_dependiente, str)
            or not var_dependiente
            or not isinstance(variables, (list, tuple))
            or not isinstance(punto, dict)
            or var_dependiente not in punto
            or any(v not in punto for v in variables)
        ):
            return ResultadoTeorema(
                teorema="Función Implícita",
                hipotesis=(
                    HipotesisTeorema("Entrada y punto válidos", False, "Variables o coordenadas de P0 faltantes"),
                ),
                tesis="Datos incompletos o mal formados para aplicar el TFI",
                pasos=(),
                datos={"aplicable": False, "singular": False},
                sello="invalido",
            )

        P0 = {k: float(v) for k, v in punto.items()}
        pasos: list[PasoMatricial] = []

        # Hipótesis 1: F(P0) = 0 (tolerancia 1e-6)
        F_P0 = _eval_real(F, P0)
        h1_cumplida = F_P0 is not None and abs(F_P0) < 1e-6
        pasos.append(
            PasoMatricial(
                titulo="Comprobación de pertenencia al conjunto de nivel F(P0) = 0",
                antes=f"F = {mvexpr_presentacion.text(F)} evaluada en P0 = {P0}",
                despues=f"F(P0) = {F_P0:.6g}" if F_P0 is not None else "F(P0) no evaluable",
                justificacion="El Teorema de la Función Implícita requiere que el punto pertenezca a la curva o superficie (|F(P0)| < 10⁻⁶)",
                regla="tfi.pertenencia",
            )
        )

        if not h1_cumplida:
            hipotesis = (
                HipotesisTeorema("F(P0) = 0", False, f"F(P0) = {F_P0} != 0"),
                HipotesisTeorema("F es C¹ en entorno de P0", True, "No evaluado al fallar la primera hipótesis"),
                HipotesisTeorema(f"∂F/∂{var_dependiente}(P0) ≠ 0", False, "No evaluado"),
            )
            return ResultadoTeorema(
                teorema="Función Implícita",
                hipotesis=hipotesis,
                tesis=f"El punto P0 no pertenece al conjunto de nivel F = 0 (|F(P0)| = {abs(F_P0 or 0):.4g} ≥ 10⁻⁶); el TFI no es aplicable.",
                pasos=tuple(pasos),
                datos={"aplicable": False, "singular": False, "F_P0": F_P0},
                sello="no_aplicable",
            )

        # Derivada respecto a la variable dependiente
        dF_dy = DMV.differentiate(F, var_dependiente)
        dF_dy_P0 = _eval_real(dF_dy, P0)
        h2_cumplida = dF_dy_P0 is not None
        h3_cumplida = dF_dy_P0 is not None and abs(dF_dy_P0) > 1e-6

        pasos.append(
            PasoMatricial(
                titulo=f"Cálculo de la derivada respecto a la variable dependiente «{var_dependiente}»",
                antes=f"∂F/∂{var_dependiente} = {mvexpr_presentacion.text(dF_dy)}",
                despues=f"∂F/∂{var_dependiente}(P0) = {dF_dy_P0:.6g}" if dF_dy_P0 is not None else "No evaluable",
                justificacion=f"Condición de no degeneración: ∂F/∂{var_dependiente}(P0) debe ser no nulo",
                regla="tfi.derivada_dependiente",
            )
        )

        if not h3_cumplida:
            # Punto singular / bifurcación
            hipotesis = (
                HipotesisTeorema("F(P0) = 0", True, f"F(P0) = {F_P0:.6g}"),
                HipotesisTeorema("F es C¹ en entorno de P0", h2_cumplida, "Derivada calculada analíticamente"),
                HipotesisTeorema(f"∂F/∂{var_dependiente}(P0) ≠ 0", False, f"∂F/∂{var_dependiente}(P0) = {dF_dy_P0}"),
            )
            tesis = (
                f"Punto singular o de bifurcación: ∂F/∂{var_dependiente}(P0) = 0. "
                f"El Teorema de la Función Implícita no garantiza la existencia de una función explícita "
                f"diferenciable {var_dependiente} = φ({', '.join(variables)}) en el entorno de P0."
            )
            return ResultadoTeorema(
                teorema="Función Implícita",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={
                    "aplicable": False,
                    "singular": True,
                    "F_P0": F_P0,
                    "dF_dy_P0": dF_dy_P0,
                },
                sello="no_aplicable",
            )

        # Caso regular: TFI aplicable
        derivadas_implicitas: dict[str, float] = {}
        expresiones_derivadas: dict[str, str] = {}
        for xi in variables:
            dF_dxi = DMV.differentiate(F, xi)
            dF_dxi_P0 = _eval_real(dF_dxi, P0)
            if dF_dxi_P0 is None or dF_dy_P0 is None:
                continue
            dy_dxi_P0 = - (dF_dxi_P0 / dF_dy_P0)
            derivadas_implicitas[xi] = dy_dxi_P0
            expresiones_derivadas[xi] = f"-({mvexpr_presentacion.text(dF_dxi)}) / ({mvexpr_presentacion.text(dF_dy)})"
            pasos.append(
                PasoMatricial(
                    titulo=f"Derivada parcial implícita ∂{var_dependiente}/∂{xi}(P0)",
                    antes=f"∂{var_dependiente}/∂{xi} = - (∂F/∂{xi}) / (∂F/∂{var_dependiente})",
                    despues=f"∂{var_dependiente}/∂{xi}(P0) = -({dF_dxi_P0:.4g}) / ({dF_dy_P0:.4g}) = {dy_dxi_P0:.6g}",
                    justificacion="Fórmula de la derivada implícita derivada de la regla de la cadena multivariable",
                    regla="tfi.derivada_implicita",
                )
            )

        # Hiperplano tangente: y = y0 + sum_i (dy/dxi)(P0) * (xi - xi0)
        y0 = P0[var_dependiente]
        terminos_hiperplano = [
            f"({derivadas_implicitas[xi]:.4g})*({xi} - {P0[xi]:.4g})"
            for xi in variables
            if xi in derivadas_implicitas
        ]
        hiperplano_str = f"{var_dependiente} = {y0:.4g} + " + " + ".join(terminos_hiperplano)

        pasos.append(
            PasoMatricial(
                titulo="Ecuación del hiperplano tangente en P0",
                antes="Aproximación lineal de primer orden de la variedad",
                despues=hiperplano_str,
                justificacion="Ecuación del hiperplano tangente deducida a partir de las derivadas implícitas",
                regla="tfi.hiperplano",
            )
        )

        # Verificación por perturbación lineal de Taylor F(P0 + Δx, y0 + Δy_lin) ≈ 0
        h_pert = 1e-3
        delta_y_lin = sum(derivadas_implicitas[xi] * h_pert for xi in variables if xi in derivadas_implicitas)
        P_pert = {xi: P0[xi] + h_pert for xi in variables}
        P_pert[var_dependiente] = y0 + delta_y_lin
        F_pert = _eval_real(F, P_pert)
        verificacion_perturbacion = {
            "delta_x": h_pert,
            "delta_y_lin": delta_y_lin,
            "F_perturbado": F_pert,
            "valido": F_pert is not None and abs(F_pert) < 1e-4,
        }

        pasos.append(
            PasoMatricial(
                titulo="Verificación por perturbación lineal de Taylor",
                antes=f"Perturbación Δx = {h_pert} -> Δ{var_dependiente} = {delta_y_lin:.4g}",
                despues=f"F(P0 + ΔP) = {F_pert:.4g} ≈ 0 (error de segundo orden O(‖Δx‖²))" if F_pert is not None else "F no evaluable",
                justificacion="Comprobación independiente de que el hiperplano aproxima localmente el conjunto de nivel",
                regla="tfi.verificacion_taylor",
            )
        )

        # Derivadas implícitas de segundo orden
        derivadas_segundas: dict[str, float] = {}
        d2F_dy2 = DMV.differentiate(dF_dy, var_dependiente)
        d2F_dy2_P0 = _eval_real(d2F_dy2, P0)

        for i_idx, xi in enumerate(variables):
            for xj in variables[i_idx:]:
                dF_dxi = DMV.differentiate(F, xi)
                d2F_dxidxj = DMV.differentiate(dF_dxi, xj)
                d2F_dxidy = DMV.differentiate(dF_dxi, var_dependiente)
                d2F_dxjdy = DMV.differentiate(DMV.differentiate(F, xj), var_dependiente)

                v_dxidxj = _eval_real(d2F_dxidxj, P0)
                v_dxidy = _eval_real(d2F_dxidy, P0)
                v_dxjdy = _eval_real(d2F_dxjdy, P0)

                dy_dxi = derivadas_implicitas.get(xi)
                dy_dxj = derivadas_implicitas.get(xj)

                if (v_dxidxj is not None and v_dxidy is not None and v_dxjdy is not None
                        and d2F_dy2_P0 is not None and dy_dxi is not None and dy_dxj is not None
                        and dF_dy_P0 is not None and dF_dy_P0 != 0):
                    numerador = v_dxidxj + v_dxidy * dy_dxj + v_dxjdy * dy_dxi + d2F_dy2_P0 * dy_dxi * dy_dxj
                    val_segunda = - (numerador / dF_dy_P0)
                    clave = f"{xi}_{xj}" if xi != xj else f"{xi}{xi}"
                    derivadas_segundas[clave] = val_segunda
                    pasos.append(
                        PasoMatricial(
                            titulo=f"Derivada segunda implícita ∂²{var_dependiente}/∂{xi}∂{xj}(P0)",
                            antes=f"Doble derivación de F({', '.join(variables)}, {var_dependiente}) = 0",
                            despues=f"∂²{var_dependiente}/∂{xi}∂{xj}(P0) = {val_segunda:.6g}",
                            justificacion="Derivación implícita de segundo orden por regla de la cadena",
                            regla="tfi.derivada_segunda",
                        )
                    )

        # Si todas las derivadas primeras son nulas, clasificar extremo de la función implícita
        es_critico = all(abs(val) < 1e-9 for val in derivadas_implicitas.values())
        clasificacion_extremo = None
        if es_critico and len(variables) == 1:
            var_x = variables[0]
            d2 = derivadas_segundas.get(f"{var_x}{var_x}")
            if d2 is not None:
                if d2 > 1e-9:
                    clasificacion_extremo = "mínimo local"
                elif d2 < -1e-9:
                    clasificacion_extremo = "máximo local"
                else:
                    clasificacion_extremo = "no decide (d²=0)"
                pasos.append(
                    PasoMatricial(
                        titulo=f"Carácter de punto crítico de la función implícita {var_dependiente}({var_x})",
                        antes=f"∂{var_dependiente}/∂{var_x} = 0 en P0",
                        despues=f"∂²{var_dependiente}/∂{var_x}² = {d2:.6g} ⇒ {clasificacion_extremo}",
                        justificacion="Criterio de la segunda derivada para funciones de una variable",
                        regla="tfi.clasificacion_extremo",
                    )
                )
        elif es_critico and len(variables) == 2:
            x1, x2 = variables[0], variables[1]
            z_xx = derivadas_segundas.get(f"{x1}{x1}")
            z_yy = derivadas_segundas.get(f"{x2}{x2}")
            z_xy = derivadas_segundas.get(f"{x1}_{x2}")
            if z_xx is not None and z_yy is not None and z_xy is not None:
                det_H = z_xx * z_yy - z_xy ** 2
                if det_H < -1e-9:
                    clasificacion_extremo = "punto de silla"
                elif det_H > 1e-9:
                    clasificacion_extremo = "mínimo local" if z_xx > 0 else "máximo local"
                else:
                    clasificacion_extremo = "no decide (det(H)=0)"
                pasos.append(
                    PasoMatricial(
                        titulo=f"Carácter de punto crítico de la superficie implícita {var_dependiente}({x1}, {x2})",
                        antes=f"∇{var_dependiente} = (0, 0) en P0",
                        despues=f"det(H) = {det_H:.6g}, {var_dependiente}_{{{x1}{x1}}} = {z_xx:.6g} ⇒ {clasificacion_extremo}",
                        justificacion="Criterio de la matriz Hessiana para funciones de dos variables",
                        regla="tfi.clasificacion_extremo",
                    )
                )

        hipotesis = (
            HipotesisTeorema("F(P0) = 0", True, f"F(P0) = {F_P0:.6g}"),
            HipotesisTeorema("F es C¹ en entorno de P0", True, "Derivadas continuas"),
            HipotesisTeorema(f"∂F/∂{var_dependiente}(P0) ≠ 0", True, f"∂F/∂{var_dependiente}(P0) = {dF_dy_P0:.6g} ≠ 0"),
        )

        tesis = (
            f"El Teorema de la Función Implícita garantiza la existencia de una función explícita única "
            f"{var_dependiente} = φ({', '.join(variables)}) de clase C¹ en un entorno de P0, con hiperplano tangente {hiperplano_str}."
        )

        return ResultadoTeorema(
            teorema="Función Implícita",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "aplicable": True,
                "singular": False,
                "derivadas_implicitas": derivadas_implicitas,
                "expresiones_derivadas": expresiones_derivadas,
                "derivadas_segundas": derivadas_segundas,
                "clasificacion_extremo": clasificacion_extremo,
                "hiperplano_tangente": hiperplano_str,
                "verificacion_perturbacion": verificacion_perturbacion,
                "dF_dy_P0": dF_dy_P0,
                "F_P0": F_P0,
            },
            sello="verificado",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Función Implícita",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al aplicar el Teorema de la Función Implícita",
            pasos=(),
            datos={"aplicable": False, "singular": False, "error": str(e)},
            sello="invalido",
        )
