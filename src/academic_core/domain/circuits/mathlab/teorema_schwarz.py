# SPDX-License-Identifier: MIT
"""Teorema de schwarz, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_schwarz.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_presentacion,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import (
    _asegurar_expr,
    _eval_real,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def teorema_schwarz(expr: str | expresiones_ast.Expr, var_i: str, var_j: str) -> ResultadoTeorema:
    """Verifica el Teorema de Schwarz / Clairaut sobre la simetría de derivadas cruzadas."""
    try:
        f = _asegurar_expr(expr)
        if f is None or not isinstance(var_i, str) or not isinstance(var_j, str) or not var_i or not var_j:
            return ResultadoTeorema(
                teorema="Schwarz/Clairaut",
                hipotesis=(
                    HipotesisTeorema("Expresión y variables válidas", False, "Expresión mal formada o variables vacías"),
                ),
                tesis="No es posible verificar el Teorema de Schwarz ante entradas inválidas",
                pasos=(),
                datos={"simetricas": False},
                sello="invalido",
            )

        pasos: list[PasoMatricial] = []

        # Paso 1: d/dx_i f
        f_i = DMV.differentiate(f, var_i)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada parcial de primer orden respecto a «{var_i}»",
                antes=f"f = {mvexpr_presentacion.text(f)}",
                despues=f"∂f/∂{var_i} = {mvexpr_presentacion.text(f_i)}",
                justificacion=f"Diferenciación analítica de f respecto a la variable libre {var_i}",
                regla="derivada.parcial.primera",
            )
        )

        # Paso 2: d/dx_j (d/dx_i f) = f_ij
        f_ij = DMV.differentiate(f_i, var_j)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada cruzada f_{{{var_i},{var_j}}} = ∂²f/∂{var_j}∂{var_i}",
                antes=f"∂f/∂{var_i} = {mvexpr_presentacion.text(f_i)}",
                despues=f"∂²f/∂{var_j}∂{var_i} = {mvexpr_presentacion.text(f_ij)}",
                justificacion=f"Derivación de ∂f/∂{var_i} respecto a la segunda variable {var_j}",
                regla="derivada.parcial.cruzada_ij",
            )
        )

        # Paso 3: d/dx_j f
        f_j = DMV.differentiate(f, var_j)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada parcial de primer orden respecto a «{var_j}»",
                antes=f"f = {mvexpr_presentacion.text(f)}",
                despues=f"∂f/∂{var_j} = {mvexpr_presentacion.text(f_j)}",
                justificacion=f"Diferenciación analítica de f respecto a la variable libre {var_j}",
                regla="derivada.parcial.primera",
            )
        )

        # Paso 4: d/dx_i (d/dx_j f) = f_ji
        f_ji = DMV.differentiate(f_j, var_i)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada cruzada f_{{{var_j},{var_i}}} = ∂²f/∂{var_i}∂{var_j}",
                antes=f"∂f/∂{var_j} = {mvexpr_presentacion.text(f_j)}",
                despues=f"∂²f/∂{var_i}∂{var_j} = {mvexpr_presentacion.text(f_ji)}",
                justificacion=f"Derivación de ∂f/∂{var_j} respecto a la primera variable {var_i}",
                regla="derivada.parcial.cruzada_ji",
            )
        )

        # Doble vía de verificación de igualdad: analítica y numérica
        simetricas = False
        solo_numerico = False
        if var_i == var_j:
            simetricas = True
        else:
            try:
                eq_sym = V.check_equivalence(f_ij, f_ji)[0]
            except Exception:
                eq_sym = False

            # Muestreo numérico determinista independiente
            vars_muestreo = sorted(mvexpr_walk.variables(f_ij) | mvexpr_walk.variables(f_ji) | {var_i, var_j})
            muestreo_ok = True
            puntos_evaluados = 0
            for pt in V.sampled_points(vars_muestreo):
                v_ij = _eval_real(f_ij, pt)
                v_ji = _eval_real(f_ji, pt)
                if v_ij is None or v_ji is None:
                    continue
                puntos_evaluados += 1
                if abs(v_ij - v_ji) > 1e-7 * max(1.0, abs(v_ij), abs(v_ji)):
                    muestreo_ok = False
                    break
            simetricas = eq_sym or (muestreo_ok and puntos_evaluados > 0)
            solo_numerico = simetricas and not eq_sym

        # Puntos notables (origen y ejes): si f existe allí pero sus derivadas
        # segundas no, la clase C² falla en ese punto y la igualdad no queda
        # garantizada (contraejemplo clásico xy(x²−y²)/(x²+y²) en el origen).
        vars_f = sorted(mvexpr_walk.variables(f) | {var_i, var_j})
        candidatos = [{v: 0.0 for v in vars_f}]
        for v in vars_f:
            for s_ in (1.0, -1.0):
                pt = {w: 0.0 for w in vars_f}
                pt[v] = s_
                candidatos.append(pt)
        singulares = [
            pt for pt in candidatos
            if _eval_real(f_ij, pt) is None or _eval_real(f_ji, pt) is None
        ]
        c2_global = not singulares
        texto_sing = ", ".join(
            "(" + ", ".join(f"{k}={v:g}" for k, v in pt.items()) + ")" for pt in singulares
        )

        pasos.append(
            PasoMatricial(
                titulo="Verificación de la simetría de Schwarz",
                antes=f"f_{{{var_i},{var_j}}} = {mvexpr_presentacion.text(f_ij)}  vs  f_{{{var_j},{var_i}}} = {mvexpr_presentacion.text(f_ji)}",
                despues=f"Igualdad verificada: {simetricas}",
                justificacion="El Teorema de Schwarz garantiza f_ij = f_ji si las derivadas segundas son continuas",
                regla="schwarz.verificacion",
            )
        )

        hipotesis = (
            HipotesisTeorema(
                "Existencia de derivadas de primer y segundo orden en el dominio",
                True,
                f"Las derivadas parciales cruzadas de f({var_i}, {var_j}) han sido calculadas con éxito",
            ),
            HipotesisTeorema(
                "Continuidad de las derivadas cruzadas (clase C²)",
                c2_global,
                "Derivadas segundas definidas en los puntos notables explorados"
                if c2_global else
                f"Derivadas segundas no definidas en {texto_sing}: allí no hay clase C²",
            ),
        )

        tesis = (
            f"Por el Teorema de Schwarz/Clairaut, las derivadas parciales cruzadas coinciden idénticamente: "
            f"∂²f/∂{var_j}∂{var_i} = ∂²f/∂{var_i}∂{var_j} = {mvexpr_presentacion.text(f_ij)}"
            + ("" if c2_global else
               f". Solo vale donde f es C²: en {texto_sing} las derivadas segundas no existen "
               "como expresión y el teorema no garantiza la igualdad (hay que estudiarla por definición).")
            if simetricas
            else "Las derivadas cruzadas discrepan; la función no satisface la hipótesis de clase C² en todo el dominio."
        )

        return ResultadoTeorema(
            teorema="Schwarz/Clairaut",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "simetricas": simetricas,
                "f_ij": f_ij,
                "f_ji": f_ji,
                "f_i": f_i,
                "f_j": f_j,
                "f_ij_texto": mvexpr_presentacion.text(f_ij),
                "f_ji_texto": mvexpr_presentacion.text(f_ji),
                "c2_global": c2_global,
                "puntos_singulares": singulares,
            },
            sello=("discrepa" if not simetricas
                   else "no_aplicable" if not c2_global
                   else "solo_numerico" if solo_numerico
                   else "verificado"),
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Schwarz/Clairaut",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al evaluar el Teorema de Schwarz",
            pasos=(),
            datos={"simetricas": False, "error": str(e)},
            sello="invalido",
        )
