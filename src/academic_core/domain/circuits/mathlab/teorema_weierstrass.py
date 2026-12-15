# SPDX-License-Identifier: MIT
"""Teorema de weierstrass en compactos, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_weierstrass.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import derive_mv as DMV
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_calculo_base import (
    _asegurar_expr,
    _bisect,
    _eval_real,
    _inv_float,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema


def teorema_weierstrass(
    f_expr: str | expresiones_ast.Expr,
    variables: tuple[str, ...],
    dominio: dict[str, tuple[float, float]],
) -> ResultadoTeorema:
    """Teorema de Weierstrass: una función continua sobre un compacto K alcanza mínimo y máximo absolutos."""
    try:
        f = _asegurar_expr(f_expr)
        if (
            f is None
            or not isinstance(variables, (list, tuple))
            or len(variables) == 0
            or not isinstance(dominio, dict)
            or any(v not in dominio for v in variables)
            or any(float(dominio[v][0]) >= float(dominio[v][1]) for v in variables)
        ):
            # Entrada mal formada: no es una cuestión de hipótesis sino de datos.
            return ResultadoTeorema(
                teorema="Weierstrass",
                hipotesis=(
                    HipotesisTeorema("Datos válidos", False,
                                     "Expresión no legible, variables vacías o intervalos con a ≥ b"),
                ),
                tesis="Expresión mal formada o dominio mal descrito",
                pasos=(),
                datos={"compacto": False},
                sello="invalido",
            )
        if any(not math.isfinite(float(dominio[v][0])) or not math.isfinite(float(dominio[v][1]))
               for v in variables):
            return ResultadoTeorema(
                teorema="Weierstrass",
                hipotesis=(
                    HipotesisTeorema("Dominio compacto", False,
                                     "Algún intervalo no está acotado: el recinto no es compacto"),
                ),
                tesis="Dominio no compacto: el Teorema de Weierstrass no garantiza máximo ni mínimo",
                pasos=(),
                datos={"compacto": False},
                sello="no_aplicable",
            )

        n = len(variables)
        pasos: list[PasoMatricial] = []

        pasos.append(
            PasoMatricial(
                titulo="Verificación de compacidad del dominio K",
                antes=f"K = ∏ [{', '.join(f'{v} ∈ [{dominio[v][0]}, {dominio[v][1]}]' for v in variables)}]",
                despues="K es cerrado y acotado en R^n (conjunto compacto)",
                justificacion="Por el teorema de Heine-Borel, un subconjunto de R^n es compacto si y solo si es cerrado y acotado",
                regla="weierstrass.compacidad",
            )
        )

        candidatos: list[dict[str, float]] = []
        criticos_interiores: list[dict[str, float]] = []

        # Caso 1D
        if n == 1:
            var = variables[0]
            a, b = dominio[var]
            candidatos.append({var: a})
            candidatos.append({var: b})
            if a <= 0.0 <= b:
                candidatos.append({var: 0.0})
            # Derivada para puntos críticos interiores
            df = DMV.differentiate(f, var)
            N_grid = 200
            step = (b - a) / N_grid
            for k in range(N_grid):
                x1 = a + k * step
                x2 = x1 + step
                v1 = _eval_real(df, {var: x1})
                v2 = _eval_real(df, {var: x2})
                if v1 is not None and v2 is not None and v1 * v2 <= 0:
                    r = _bisect(lambda x: _eval_real(df, {var: x}), x1, x2, tol=1e-10)
                    if r is not None and a < r < b:
                        pt_crit = {var: r}
                        candidatos.append(pt_crit)
                        criticos_interiores.append(pt_crit)

        # Caso 2D
        elif n == 2:
            v1, v2 = variables[0], variables[1]
            a1, b1 = dominio[v1]
            a2, b2 = dominio[v2]
            # 4 vértices
            candidatos.extend([
                {v1: a1, v2: a2},
                {v1: a1, v2: b2},
                {v1: b1, v2: a2},
                {v1: b1, v2: b2},
            ])
            if a1 <= 0.0 <= b1 and a2 <= 0.0 <= b2:
                candidatos.append({v1: 0.0, v2: 0.0})

            # Fronteras 1D (aristas)
            df_y = DMV.differentiate(f, v2)
            for x_fix in (a1, b1):
                for ky in range(40):
                    y1 = a2 + ky * (b2 - a2) / 40.0
                    y2 = y1 + (b2 - a2) / 40.0
                    val1 = _eval_real(df_y, {v1: x_fix, v2: y1})
                    val2 = _eval_real(df_y, {v1: x_fix, v2: y2})
                    if val1 is not None and val2 is not None and val1 * val2 <= 0:
                        r = _bisect(lambda y: _eval_real(df_y, {v1: x_fix, v2: y}), y1, y2, tol=1e-10)
                        if r is not None and a2 <= r <= b2:
                            candidatos.append({v1: x_fix, v2: r})

            df_x = DMV.differentiate(f, v1)
            for y_fix in (a2, b2):
                for kx in range(40):
                    x1 = a1 + kx * (b1 - a1) / 40.0
                    x2 = x1 + (b1 - a1) / 40.0
                    val1 = _eval_real(df_x, {v1: x1, v2: y_fix})
                    val2 = _eval_real(df_x, {v1: x2, v2: y_fix})
                    if val1 is not None and val2 is not None and val1 * val2 <= 0:
                        r = _bisect(lambda x: _eval_real(df_x, {v1: x, v2: y_fix}), x1, x2, tol=1e-10)
                        if r is not None and a1 <= r <= b1:
                            candidatos.append({v1: r, v2: y_fix})

            # Puntos críticos interiores (gradiente nulo: df_x = 0, df_y = 0)
            d2f_xx = DMV.differentiate(df_x, v1)
            d2f_xy = DMV.differentiate(df_x, v2)
            d2f_yy = DMV.differentiate(df_y, v2)

            semillas = [
                ((a1 + b1) / 2.0, (a2 + b2) / 2.0),
                (0.0, 0.0) if a1 <= 0.0 <= b1 and a2 <= 0.0 <= b2 else None,
            ]
            for ix in (1, 2, 3):
                for iy in (1, 2, 3):
                    semillas.append((a1 + ix * (b1 - a1) / 4.0, a2 + iy * (b2 - a2) / 4.0))

            for sem in semillas:
                if sem is None:
                    continue
                sx, sy = sem
                for _ in range(20):
                    gx = _eval_real(df_x, {v1: sx, v2: sy})
                    gy = _eval_real(df_y, {v1: sx, v2: sy})
                    if gx is None or gy is None:
                        break
                    if max(abs(gx), abs(gy)) < 1e-9:
                        if a1 < sx < b1 and a2 < sy < b2:
                            pt_crit = {v1: sx, v2: sy}
                            candidatos.append(pt_crit)
                            criticos_interiores.append(pt_crit)
                        break
                    hxx = _eval_real(d2f_xx, {v1: sx, v2: sy})
                    hxy = _eval_real(d2f_xy, {v1: sx, v2: sy})
                    hyy = _eval_real(d2f_yy, {v1: sx, v2: sy})
                    if hxx is None or hxy is None or hyy is None:
                        break
                    det_h = hxx * hyy - hxy * hxy
                    if abs(det_h) < 1e-12:
                        break
                    dx = -(hyy * gx - hxy * gy) / det_h
                    dy = -(-hxy * gx + hxx * gy) / det_h
                    sx += dx
                    sy += dy
                    if max(abs(dx), abs(dy)) < 1e-10:
                        if a1 < sx < b1 and a2 < sy < b2:
                            pt_crit = {v1: sx, v2: sy}
                            candidatos.append(pt_crit)
                            criticos_interiores.append(pt_crit)
                        break

        # Caso general n >= 3
        else:
            import itertools
            for corner in itertools.product(*[[dominio[v][0], dominio[v][1]] for v in variables]):
                candidatos.append({v: corner[i] for i, v in enumerate(variables)})
            centro = {v: (dominio[v][0] + dominio[v][1]) / 2.0 for v in variables}
            candidatos.append(centro)
            if all(dominio[v][0] <= 0.0 <= dominio[v][1] for v in variables):
                candidatos.append({v: 0.0 for v in variables})

            grad_all = [DMV.differentiate(f, v) for v in variables]
            hess_all = [[DMV.differentiate(grad_all[i], variables[j]) for j in range(n)] for i in range(n)]

            p0 = [centro[v] for v in variables]
            for _ in range(20):
                env_p = {v: p0[i] for i, v in enumerate(variables)}
                g_vals = [_eval_real(grad_all[i], env_p) for i in range(n)]
                if any(gv is None for gv in g_vals):
                    break
                if max(abs(gv) for gv in g_vals) < 1e-9:
                    if all(dominio[v][0] < p0[i] < dominio[v][1] for i, v in enumerate(variables)):
                        pt_crit = {v: p0[i] for i, v in enumerate(variables)}
                        candidatos.append(pt_crit)
                        criticos_interiores.append(pt_crit)
                    break
                H_vals = [[_eval_real(hess_all[i][j], env_p) for j in range(n)] for i in range(n)]
                if any(any(hv is None for hv in row) for row in H_vals):
                    break
                H_inv = _inv_float(H_vals)
                if H_inv is None:
                    break
                delta = [-sum(H_inv[i][j] * g_vals[j] for j in range(n)) for i in range(n)]
                for i in range(n):
                    p0[i] += delta[i]
                if max(abs(d) for d in delta) < 1e-10:
                    if all(dominio[v][0] < p0[i] < dominio[v][1] for i, v in enumerate(variables)):
                        pt_crit = {v: p0[i] for i, v in enumerate(variables)}
                        candidatos.append(pt_crit)
                        criticos_interiores.append(pt_crit)
                    break

        # Evaluación en todos los candidatos y verificación de continuidad
        continua = True
        detalle_discontinuidad = ""
        puntos_evaluados: list[tuple[float, dict[str, float]]] = []
        for cand in candidatos:
            val = _eval_real(f, cand)
            if val is None:
                continua = False
                detalle_discontinuidad = f"Singularidad o valor no definido en punto candidato {cand}"
                break
            puntos_evaluados.append((val, cand))

        # Muestreo regular en el dominio para verificar continuidad
        if continua:
            if n == 1:
                v0 = variables[0]
                a0, b0 = dominio[v0]
                for k in range(50):
                    xk = a0 + k * (b0 - a0) / 49.0
                    if _eval_real(f, {v0: xk}) is None:
                        continua = False
                        detalle_discontinuidad = f"Discontinuidad detectada en x = {xk:.4g}"
                        break
            elif n == 2:
                v1, v2 = variables[0], variables[1]
                a1, b1 = dominio[v1]
                a2, b2 = dominio[v2]
                for ix in range(10):
                    px = a1 + ix * (b1 - a1) / 9.0
                    for iy in range(10):
                        py = a2 + iy * (b2 - a2) / 9.0
                        if _eval_real(f, {v1: px, v2: py}) is None:
                            continua = False
                            detalle_discontinuidad = f"Discontinuidad detectada en ({px:.4g}, {py:.4g})"
                            break
                    if not continua:
                        break

        if not continua or not puntos_evaluados:
            hipotesis = (
                HipotesisTeorema("K es cerrado y acotado (compacto) en R^n", True, "Hiperrectángulo cerrado acotado"),
                HipotesisTeorema("f es continua en K", False, detalle_discontinuidad or "Función no continua en K"),
            )
            return ResultadoTeorema(
                teorema="Weierstrass",
                hipotesis=hipotesis,
                tesis="La función f no es continua en el conjunto compacto K; el Teorema de Weierstrass no garantiza la existencia de extremos globales.",
                pasos=tuple(pasos),
                datos={"compacto": True, "continua": False},
                sello="no_aplicable",
            )

        min_val, min_pt = min(puntos_evaluados, key=lambda p: p[0])
        max_val, max_pt = max(puntos_evaluados, key=lambda p: p[0])

        pasos.append(
            PasoMatricial(
                titulo="Análisis de puntos críticos interiores y frontera",
                antes=f"Evaluación de {len(puntos_evaluados)} puntos candidatos en K y su frontera ∂K",
                despues=f"Mínimo = {min_val:.6g} en {min_pt}; Máximo = {max_val:.6g} en {max_pt}",
                justificacion="El Teorema de Weierstrass garantiza la existencia y alcance de extremos globales",
                regla="weierstrass.optimizacion",
            )
        )

        hipotesis = (
            HipotesisTeorema("K es cerrado y acotado (compacto) en R^n", True, "Hiperrectángulo cerrado acotado"),
            HipotesisTeorema("f es continua en K", True, "Función evaluable sin singularidades en K"),
        )

        tesis = (
            f"Por el Teorema de Weierstrass, f alcanza su mínimo global ({min_val:.6g}) y su máximo global ({max_val:.6g}) "
            f"dentro del conjunto compacto K."
        )

        return ResultadoTeorema(
            teorema="Weierstrass",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "compacto": True,
                "minimo": {"punto": min_pt, "valor": min_val},
                "maximo": {"punto": max_pt, "valor": max_val},
                "puntos_criticos_interiores": criticos_interiores,
                "candidatos_analizados": len(puntos_evaluados),
            },
            sello="verificado",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Weierstrass",
            hipotesis=(HipotesisTeorema("Ejecución sin errores no controlados", False, f"Error: {e}"),),
            tesis="Fallo inesperado al evaluar el Teorema de Weierstrass",
            pasos=(),
            datos={"compacto": False, "error": str(e)},
            sello="invalido",
        )
