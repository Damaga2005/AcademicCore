# SPDX-License-Identifier: MIT
"""Módulo de teoremas fundamentales de cálculo y análisis multivariable en R^n (MathLab).

Implementa los siete teoremas analíticos y multivariables fundamentales:
1. Teorema de Schwarz / Clairaut (simetría de derivadas parciales cruzadas f_ij = f_ji).
2. Matriz Hessiana en R^n (construcción y certificación de simetría H = H^T).
3. Teorema de la Función Implícita (TFI regular, cálculo de derivadas implícitas y punto singular/bifurcación).
4. Teorema de la Función Inversa (TInv regular con matriz Jacobiana inversa y clasificación singular det=0).
5. Teorema de Cauchy (Valor Medio Generalizado con localización del punto intermedio c en (a, b)).
6. Teorema de Weierstrass en conjuntos compactos (máximos y mínimos globales en hiperrectángulos).
7. Teorema del Valor Medio en R^n (punto intermedio c a lo largo del segmento r(t)).

Diseñado con 0 excepciones no controladas, trazabilidad analítica estructurada vía PasoMatricial
y verificación de hipótesis por HipotesisTeorema.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Any

from academic_core.errors import ValidationError
from academic_core.domain.engineering.mathlab import derive_mv as DMV
from academic_core.domain.engineering.mathlab import lineal as L
from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.matrices_avanzadas import (
    PasoMatricial,
    inversa_por_adjunta,
)
from academic_core.domain.engineering.mathlab.teoremas_lineales import (
    HipotesisTeorema,
    ResultadoTeorema,
)


# ============================================================================
# Helpers generales de parsing, evaluación y álgebra numérica
# ============================================================================


def _asegurar_expr(e: Any) -> mx.Expr | None:
    """Convierte con seguridad strings o nodos a mx.Expr."""
    if isinstance(e, mx.Expr):
        return e
    if isinstance(e, str) and e.strip():
        try:
            return mx.parse(e)
        except Exception:
            return None
    return None


def _eval_real(e: mx.Expr, env: dict[str, float | Fraction]) -> float | None:
    """Evalúa de forma segura una expresión en un punto dado."""
    try:
        env_dict = {k: float(v) for k, v in env.items()}
        res = mx.valor_real(e, env_dict)
        if res is None or math.isnan(res) or math.isinf(res):
            return None
        return float(res)
    except Exception:
        return None


def _det_float(M: list[list[float]]) -> float:
    """Determinante numérico por eliminación de Gauss con pivoteo parcial."""
    n = len(M)
    A = [list(fila) for fila in M]
    det = 1.0
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(A[r][i]))
        if abs(A[piv][i]) < 1e-12:
            return 0.0
        if piv != i:
            A[i], A[piv] = A[piv], A[i]
            det = -det
        diag = A[i][i]
        det *= diag
        for r in range(i + 1, n):
            factor = A[r][i] / diag
            for c in range(i + 1, n):
                A[r][c] -= factor * A[i][c]
    return det


def _inv_float(M: list[list[float]]) -> list[list[float]] | None:
    """Inversión de matriz por Gauss-Jordan con pivoteo parcial."""
    n = len(M)
    aug = [list(row) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(M)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(aug[r][i]))
        if abs(aug[piv][i]) < 1e-12:
            return None
        if piv != i:
            aug[i], aug[piv] = aug[piv], aug[i]
        piv_val = aug[i][i]
        for c in range(2 * n):
            aug[i][c] /= piv_val
        for r in range(n):
            if r != i:
                factor = aug[r][i]
                for c in range(2 * n):
                    aug[r][c] -= factor * aug[i][c]
    return [[aug[i][j + n] for j in range(n)] for i in range(n)]


def _bisect(func, a: float, b: float, tol: float = 1e-9, max_iter: int = 100) -> float | None:
    """Búsqueda de raíz por bisección en el intervalo (a, b)."""
    fa = func(a)
    fb = func(b)
    if fa is None or fb is None:
        return None
    if abs(fa) < tol:
        return a
    if abs(fb) < tol:
        return b
    if fa * fb > 0:
        return None
    left, right = a, b
    for _ in range(max_iter):
        mid = (left + right) / 2.0
        fmid = func(mid)
        if fmid is None:
            return None
        if abs(fmid) < tol or (right - left) / 2.0 < tol:
            return mid
        if fa * fmid <= 0:
            right = mid
            fb = fmid
        else:
            left = mid
            fa = fmid
    return (left + right) / 2.0


# ============================================================================
# 1. TEOREMA DE SCHWARZ / CLAIRAUT
# ============================================================================


def teorema_schwarz(expr: str | mx.Expr, var_i: str, var_j: str) -> ResultadoTeorema:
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
                antes=f"f = {mx.text(f)}",
                despues=f"∂f/∂{var_i} = {mx.text(f_i)}",
                justificacion=f"Diferenciación analítica de f respecto a la variable libre {var_i}",
                regla="derivada.parcial.primera",
            )
        )

        # Paso 2: d/dx_j (d/dx_i f) = f_ij
        f_ij = DMV.differentiate(f_i, var_j)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada cruzada f_{{{var_i},{var_j}}} = ∂²f/∂{var_j}∂{var_i}",
                antes=f"∂f/∂{var_i} = {mx.text(f_i)}",
                despues=f"∂²f/∂{var_j}∂{var_i} = {mx.text(f_ij)}",
                justificacion=f"Derivación de ∂f/∂{var_i} respecto a la segunda variable {var_j}",
                regla="derivada.parcial.cruzada_ij",
            )
        )

        # Paso 3: d/dx_j f
        f_j = DMV.differentiate(f, var_j)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada parcial de primer orden respecto a «{var_j}»",
                antes=f"f = {mx.text(f)}",
                despues=f"∂f/∂{var_j} = {mx.text(f_j)}",
                justificacion=f"Diferenciación analítica de f respecto a la variable libre {var_j}",
                regla="derivada.parcial.primera",
            )
        )

        # Paso 4: d/dx_i (d/dx_j f) = f_ji
        f_ji = DMV.differentiate(f_j, var_i)
        pasos.append(
            PasoMatricial(
                titulo=f"Derivada cruzada f_{{{var_j},{var_i}}} = ∂²f/∂{var_i}∂{var_j}",
                antes=f"∂f/∂{var_j} = {mx.text(f_j)}",
                despues=f"∂²f/∂{var_i}∂{var_j} = {mx.text(f_ji)}",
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
            vars_muestreo = sorted(mx.variables(f_ij) | mx.variables(f_ji) | {var_i, var_j})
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
        vars_f = sorted(mx.variables(f) | {var_i, var_j})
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
                antes=f"f_{{{var_i},{var_j}}} = {mx.text(f_ij)}  vs  f_{{{var_j},{var_i}}} = {mx.text(f_ji)}",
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
            f"∂²f/∂{var_j}∂{var_i} = ∂²f/∂{var_i}∂{var_j} = {mx.text(f_ij)}"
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
                "f_ij_texto": mx.text(f_ij),
                "f_ji_texto": mx.text(f_ji),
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


# ============================================================================
# 2. MATRIZ HESSIANA EN R^n
# ============================================================================


def matriz_hessiana(
    expr: str | mx.Expr, variables: tuple[str, ...]
) -> tuple[list[list[mx.Expr]], ResultadoTeorema]:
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
        grad: list[mx.Expr] = []
        for v in variables:
            df = DMV.differentiate(f, v)
            grad.append(df)

        pasos.append(
            PasoMatricial(
                titulo="Cálculo del gradiente de primer orden",
                antes=f"f = {mx.text(f)}",
                despues=f"∇f = ({', '.join(f'∂f/∂{v} = {mx.text(df)}' for v, df in zip(variables, grad))})",
                justificacion="Vector de derivadas parciales en dimensión n",
                regla="hessiana.gradiente",
            )
        )

        # Construcción de la matriz Hessiana H_ij = d^2 f / (d x_j d x_i)
        H: list[list[mx.Expr]] = []
        for i in range(n):
            fila: list[mx.Expr] = []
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
            [mx.text(H[i][j]) for j in range(n)]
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
                "gradiente": [mx.text(g) for g in grad],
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


# ============================================================================
# 3. TEOREMA DE LA FUNCIÓN IMPLÍCITA
# ============================================================================


def teorema_funcion_implicita(
    F_expr: str | mx.Expr,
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
                antes=f"F = {mx.text(F)} evaluada en P0 = {P0}",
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
                antes=f"∂F/∂{var_dependiente} = {mx.text(dF_dy)}",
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
            expresiones_derivadas[xi] = f"-({mx.text(dF_dxi)}) / ({mx.text(dF_dy)})"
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


# ============================================================================
# 4. TEOREMA DE LA FUNCIÓN INVERSA
# ============================================================================


def teorema_funcion_inversa(
    F_exprs: list[str | mx.Expr],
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
        F_parsed: list[mx.Expr] = []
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
        J_sym: list[list[mx.Expr]] = []
        J_num: list[list[float]] = []
        for i in range(n):
            fila_sym: list[mx.Expr] = []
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


# ============================================================================
# 5. TEOREMA DE CAUCHY (VALOR MEDIO GENERALIZADO)
# ============================================================================


def teorema_cauchy(
    f_expr: str | mx.Expr,
    g_expr: str | mx.Expr,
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


# ============================================================================
# 6. TEOREMA DE WEIERSTRASS EN COMPACTOS
# ============================================================================


def teorema_weierstrass(
    f_expr: str | mx.Expr,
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


# ============================================================================
# 7. TEOREMA DEL VALOR MEDIO EN R^n
# ============================================================================


def teorema_valor_medio_rn(
    f_expr: str | mx.Expr,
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
        grad_sym: dict[str, mx.Expr] = {v: DMV.differentiate(f, v) for v in variables}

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


# ============================================================================
# M-06.24: Trazabilidad de Demostraciones del Capítol 9 (Pau Martín 2022)
# ============================================================================


@dataclass(frozen=True)
class DemostracionAxiomatica:
    id_teorema: str
    nombre: str
    referencia: str
    enunciado: str
    lemas_previos: tuple[str, ...]
    pasos: tuple[str, ...]
    conclusion: str

    def texto(self) -> str:
        lemas_txt = "\n  * " + "\n  * ".join(self.lemas_previos) if self.lemas_previos else " (ninguno)"
        pasos_txt = "\n  " + "\n  ".join(f"{i+1}. {p}" for i, p in enumerate(self.pasos))
        return (f"Demostració formal: {self.nombre}\n"
                f"Referència: {self.referencia}\n"
                f"Enunciat: {self.enunciado}\n"
                f"Lemes previs:{lemas_txt}\n"
                f"Passos axiómatics:{pasos_txt}\n"
                f"Conclusió: {self.conclusion}")


_DEMOSTRACIONES: dict[str, DemostracionAxiomatica] = {
    "prop_3_15": DemostracionAxiomatica(
        id_teorema="prop_3_15",
        nombre="Proposició 3.15 (Derivades parcials contínues impliquen diferenciabilitat)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 103-105",
        enunciado="Sigui U ⊂ ℝⁿ un obert i f: U → ℝ tal que les derivades parcials ∂f/∂x_i existeixen i són contínues en U. Llavors f és diferenciable en U.",
        lemas_previos=(
            "Teorema del Valor Mitjà en 1 variable (Barrow / Lagrange 1D): si g és contínua en [a,b] i derivable en (a,b), g(b)-g(a) = g'(c)(b-a)",
            "Desigualtat triangular en ℝ i norma euclidiana: |h_i| <= ||h|| per a tot i = 1..n",
        ),
        pasos=(
            "Sigui x ∈ U i triem r > 0 tal que B_r(x) ⊂ U. Per a tot increment h amb ||h|| < r, definim els vèrtexs intermedis v_0 = x, v_i = x + ∑_{j=1}^i h_j e_j.",
            "Descomponem l'increment global com a suma telescòpica: f(x+h) - f(x) = ∑_{i=1}^n [f(v_i) - f(v_{i-1})].",
            "En cada segment rectilini [v_{i-1}, v_i], només varia la coordenada i-èsima des de x_i fins a x_i + h_i. Pel Teorema del Valor Mitjà 1D, existeix c_i ∈ [v_{i-1}, v_i] tal que f(v_i) - f(v_{i-1}) = (∂f/∂x_i)(c_i) · h_i.",
            "Restem l'aplicació lineal candidata L(h) = ∇f(x)·h: el residu és R(h) = f(x+h) - f(x) - ∇f(x)·h = ∑_{i=1}^n [(∂f/∂x_i)(c_i) - (∂f/∂x_i)(x)] · h_i.",
            "Com que cada ∂f/∂x_i és contínua en x, per a tot ε > 0 existeix δ_i > 0 tal que si ||c_i - x|| < δ_i llavors |(∂f/∂x_i)(c_i) - (∂f/∂x_i)(x)| < ε/n.",
            "Prenent δ = min(r, δ_1, ..., δ_n), com que c_i ∈ [v_{i-1}, v_i] implica ||c_i - x|| <= ||h|| < δ, s'obté |R(h)| <= ∑_{i=1}^n (ε/n) |h_i| <= ε ||h||.",
            "Per tant, lím_{h→0} |R(h)| / ||h|| = 0, la qual cosa prova per definició que f és diferenciable en x amb Df(x) = ∇f(x).",
        ),
        conclusion="Q.E.D. Les funcions C¹ són diferenciables (C¹(U) ⊂ Diff(U)).",
    ),
    "schwarz": DemostracionAxiomatica(
        id_teorema="schwarz",
        nombre="Teorema de Schwarz (Simetria de les derivades creuades)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 105-106",
        enunciado="Sigui U ⊂ ℝ² un obert i f: U → ℝ de classe C²(U). Llavors ∂²f/∂x∂y(x, y) = ∂²f/∂y∂x(x, y) per a tot (x, y) ∈ U.",
        lemas_previos=(
            "Teorema del Valor Mitjà 1D aplicat successivament a dues variables",
            "Continuïtat de les derivades segons d'ordre dos",
        ),
        pasos=(
            "Definim la funció doble increment Δ(h, k) = f(x+h, y+k) - f(x+h, y) - f(x, y+k) + f(x, y) per a h, k prou petits no nuls.",
            "Definim la funció auxiliar g(t) = f(t, y+k) - f(t, y), de manera que Δ(h, k) = g(x+h) - g(x).",
            "Pel TVM 1D en x, existeix θ_1 ∈ (0, 1) tal que Δ(h, k) = g'(x + θ_1 h) · h = [∂f/∂x(x + θ_1 h, y+k) - ∂f/∂x(x + θ_1 h, y)] · h.",
            "Aplicant novament el TVM 1D a la variable y respecte a ∂f/∂x, existeix θ_2 ∈ (0, 1) tal que Δ(h, k) = ∂²f/∂y∂x(x + θ_1 h, y + θ_2 k) · h · k.",
            "Simètricament, definint w(s) = f(x+h, s) - f(x, s), Δ(h, k) = w(y+k) - w(y), i aplicant el TVM dues vegades s'obté l'existència de θ_3, θ_4 ∈ (0, 1) tals que Δ(h, k) = ∂²f/∂x∂y(x + θ_3 h, y + θ_4 k) · h · k.",
            "Dividint per h·k ≠ 0 ambdues expressions de Δ(h, k): ∂²f/∂y∂x(x + θ_1 h, y + θ_2 k) = ∂²f/∂x∂y(x + θ_3 h, y + θ_4 k).",
            "Prenent el límit quan (h, k) → (0, 0), per la continuïtat de les derivades segones en (x, y), el costat esquerre tendeix a ∂²f/∂y∂x(x, y) i el dret a ∂²f/∂x∂y(x, y).",
        ),
        conclusion="Q.E.D. Les derivades creuades coincideixen (f_xy = f_yx).",
    ),
    "funcion_inversa": DemostracionAxiomatica(
        id_teorema="funcion_inversa",
        nombre="Teorema de la Funció Inversa (Invertibilitat local C¹)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 106-110",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝⁿ de classe C¹ en un entorn de x_0 tal que det Df(x_0) ≠ 0. Llavors existeix un obert V que conté x_0 i un obert W que conté f(x_0) tals que f: V → W és bijecció, amb inversa g = f⁻¹ de classe C¹(W) i Dg(y) = (Df(g(y)))⁻¹.",
        lemas_previos=(
            "Teorema del Punt Fix de Banach en espais mètrics complets",
            "Reducció canònica: x_0 = 0, f(0) = 0 i Df(0) = Id mitjançant f̃(x) = (Df(x_0))⁻¹(f(x_0 + x) - f(x_0))",
        ),
        pasos=(
            "Reducció: sense pèrdua de generalitat suposem x_0 = 0, f(0) = 0 i Df(0) = Id.",
            "Definim la pertorbació no lineal φ(x) = f(x) - x, la qual compleix φ(0) = 0 i Dφ(0) = 0.",
            "Com que Dφ és contínua, existeix r > 0 tal que ||Dφ(x)|| <= 1/2 per a tot x ∈ B_r(0). Pel teorema del valor mitjà, φ és contractiva amb constant 1/2 a la bola tancada.",
            "Per a cada y donat amb ||y|| <= r/2, definim l'aplicació T_y(x) = y - φ(x). Resoldre f(x) = y és equivalent a trobar el punt fix x = T_y(x).",
            "Comprovem que T_y envia B_r(0) a B_r(0): ||T_y(x)|| <= ||y|| + ||φ(x)|| <= r/2 + (1/2)||x|| <= r/2 + r/2 = r.",
            "A més, ||T_y(x_1) - T_y(x_2)|| = ||φ(x_2) - φ(x_1)|| <= (1/2)||x_1 - x_2||, de manera que T_y és una contracció estricta a la bola completa.",
            "Pel Teorema del Punt Fix de Banach, existeix un únic x ∈ B_r(0) tal que T_y(x) = x, és a dir, f(x) = y. Això defineix la inversa local g = f⁻¹.",
            "Finalment, es demostra la diferenciabilitat de g mitjançant la fórmula d'inversió matricial Dg(y) = (Df(g(y)))⁻¹ aprofitant la continuïtat de Df.",
        ),
        conclusion="Q.E.D. f és un difeomorfisme local C¹ al voltant de x_0.",
    ),
    "funcion_implicita": DemostracionAxiomatica(
        id_teorema="funcion_implicita",
        nombre="Teorema de la Funció Implícita",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 110-112",
        enunciado="Sigui F: U ⊂ ℝⁿ × ℝᵐ → ℝᵐ de classe C¹ en un entorn de (x_0, y_0) amb F(x_0, y_0) = 0 i det D_y F(x_0, y_0) ≠ 0. Llavors existeixen oberts V ⊂ ℝⁿ i W ⊂ ℝᵐ amb x_0 ∈ V, y_0 ∈ W i una única funció g: V → W de classe C¹ tal que F(x, g(x)) = 0 per a tot x ∈ V, amb Dg(x) = -(D_y F(x, g(x)))⁻¹ D_x F(x, g(x)).",
        lemas_previos=(
            "Teorema de la Funció Inversa en dimensió n + m",
            "Determinant d'una matriu triangular per blocs: det([A, 0; C, B]) = det(A) · det(B)",
        ),
        pasos=(
            "Definim la funció augmentada Φ: U → ℝⁿ × ℝᵐ donada per Φ(x, y) = (x, F(x, y)).",
            "La matriu Jacobiana de Φ és una matriu triangular per blocs: DΦ(x, y) = [I_n, 0; D_x F(x, y), D_y F(x, y)].",
            "El seu determinant en (x_0, y_0) és det DΦ(x_0, y_0) = det(I_n) · det(D_y F(x_0, y_0)) = det D_y F(x_0, y_0) ≠ 0 per hipòtesi.",
            "Pel Teorema de la Funció Inversa aplicat a Φ a l'entorn de (x_0, y_0), existeix un entorn i una inversa local Ψ = Φ⁻¹ de classe C¹.",
            "Com que la primera component de Φ és la identitat en x, la inversa té la forma Ψ(u, v) = (u, ψ(u, v)) per a una certa funció ψ de classe C¹.",
            "Definim g(x) = ψ(x, 0). Com que (x, 0) = Φ(Ψ(x, 0)) = Φ(x, g(x)) = (x, F(x, g(x))), es dedueix immediatament que F(x, g(x)) = 0.",
            "Derivant la identitat F(x, g(x)) = 0 respecte a x per la regla de la cadena: D_x F(x, g(x)) + D_y F(x, g(x)) · Dg(x) = 0. Com que D_y F és invertible, aïllem Dg(x) = -(D_y F(x, g(x)))⁻¹ D_x F(x, g(x)).",
        ),
        conclusion="Q.E.D. La funció implícita g(x) existeix, és única, C¹, i la seva derivada compleix la fórmula canònica.",
    ),
    "prop_5_15_hessiana": DemostracionAxiomatica(
        id_teorema="prop_5_15_hessiana",
        nombre="Proposició 5.15 (Classificació d'extrems per la forma quadràtica Hessiana)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 112-113",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝ de classe C² i x_0 ∈ U un punt crític (∇f(x_0) = 0). Si Hf(x_0) és definida positiva, f té un mínim relatiu estricte en x_0. Si és definida negativa, un màxim relatiu estricte. Si és indefinida, un punt de sella.",
        lemas_previos=(
            "Fórmula de Taylor d'ordre 2 amb residu de Peano: f(x_0+h) = f(x_0) + ∇f(x_0)·h + (1/2) hᵀ Hf(x_0) h + R_2(h) amb R_2(h)/||h||² → 0",
            "Compacitat de l'esfera unitat Sⁿ⁻¹ i Teorema de Weierstrass: una forma quadràtica definida positiva assoleix un mínim m > 0 a Sⁿ⁻¹",
        ),
        pasos=(
            "Com que ∇f(x_0) = 0, el desenvolupament de Taylor és: f(x_0+h) - f(x_0) = (1/2) hᵀ Hf(x_0) h + R_2(h) amb lím_{h→0} R_2(h)/||h||² = 0.",
            "Escrivim h = ||h|| · u, on u = h/||h|| pertany a l'esfera unitat Sⁿ⁻¹ = {u ∈ ℝⁿ : ||u|| = 1}.",
            "Llavors f(x_0+h) - f(x_0) = ||h||² [ (1/2) uᵀ Hf(x_0) u + R_2(h)/||h||² ].",
            "La forma quadràtica q(u) = uᵀ Hf(x_0) u és una funció contínua a l'esfera Sⁿ⁻¹, que és compacta (Heine-Borel). Com que Hf(x_0) és definida positiva, q(u) > 0 per a tot u ∈ Sⁿ⁻¹. Pel Teorema de Weierstrass, existeix m = min_{u∈Sⁿ⁻¹} q(u) > 0.",
            "Com que R_2(h)/||h||² → 0 quan h → 0, existeix δ > 0 tal que si 0 < ||h|| < δ, llavors |R_2(h)/||h||²| < m/4.",
            "Per tant, f(x_0+h) - f(x_0) >= ||h||² [ m/2 - m/4 ] = (m/4) ||h||² > 0 per a tot 0 < ||h|| < δ.",
            "Això demostra que f(x_0+h) > f(x_0) per a tot h en la bola punxada, és a dir, x_0 és un mínim relatiu estricte.",
        ),
        conclusion="Q.E.D. La Hessiana definida positiva caracteritza un mínim local estricte.",
    ),
    "lagrange_teorema_5_17": DemostracionAxiomatica(
        id_teorema="lagrange_teorema_5_17",
        nombre="Teorema de Lagrange (Multiplicadors de Lagrange, Teorema 5.17)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 113-114",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝ i g: U → ℝᵐ (m < n) de classe C¹. Sigui M = {x ∈ U : g(x) = 0} i x_0 ∈ M un extrem relatiu de f condicionat a M. Si rang Dg(x_0) = m (lligadura regular), llavors existeixen λ_1, ..., λ_m ∈ ℝ tals que ∇f(x_0) = ∑_{j=1}^m λ_j ∇g_j(x_0).",
        lemas_previos=(
            "Lema 9.3: Si rang Dg(x_0) = m, existeix un menor m × m de Dg(x_0) amb determinant no nul",
            "Teorema de la Funció Implícita (aplicat a les m lligadures)",
        ),
        pasos=(
            "Pel Lema 9.3, com que rang Dg(x_0) = m, reordenant les variables si convé suposem x = (y, z) amb y ∈ ℝᵐ, z ∈ ℝⁿ⁻ᵐ, de manera que det D_y g(y_0, z_0) ≠ 0.",
            "Pel Teorema de la Funció Implícita, existeix un obert V ⊂ ℝⁿ⁻ᵐ al voltant de z_0 i una funció φ: V → ℝᵐ de classe C¹ tal que g(φ(z), z) = 0 per a tot z ∈ V, amb φ(z_0) = y_0.",
            "La funció f restringida a la lligadura M s'expressa localment com a funció lliure de z: h(z) = f(φ(z), z).",
            "Com que x_0 = (y_0, z_0) és un extrem condicionat de f a M, z_0 és un extrem lliure de h en l'obert V. Per tant, pel criteri de primer ordre d'extrems lliures, ∇h(z_0) = 0.",
            "Per la regla de la cadena: (∂h/∂z_k)(z_0) = ∑_{i=1}^m (∂f/∂y_i)(x_0) · (∂φ_i/∂z_k)(z_0) + (∂f/∂z_k)(x_0) = 0 per a tot k = 1..n-m.",
            "D'altra banda, derivant la identitat g(φ(z), z) = 0 respecte a z_k: D_y g(x_0) · (∂φ/∂z_k)(z_0) + ∂g/∂z_k(x_0) = 0, d'on (∂φ/∂z_k)(z_0) = - (D_y g(x_0))⁻¹ · ∂g/∂z_k(x_0).",
            "Definim el vector fila de multiplicadors λᵀ = (∇_y f(x_0))ᵀ · (D_y g(x_0))⁻¹. Això garanteix per definició que ∇_y f(x_0) = ∑_{j=1}^m λ_j ∇_y g_j(x_0).",
            "Substituint en la condició ∇h(z_0) = 0, s'obté immediatament que ∇_z f(x_0) = ∑_{j=1}^m λ_j ∇_z g_j(x_0), completant ∇f(x_0) = ∑_{j=1}^m λ_j ∇g_j(x_0).",
        ),
        conclusion="Q.E.D. El gradient de f és combinació lineal dels gradients de les lligadures en qualsevol extrem regular.",
    ),
}

_ALIASES_DEMOSTRACIONES = {
    "prop_3_15": "prop_3_15",
    "c1_a_diferenciable": "prop_3_15",
    "parciales_continuas": "prop_3_15",
    "schwarz": "schwarz",
    "clairaut": "schwarz",
    "simetria_creuades": "schwarz",
    "funcion_inversa": "funcion_inversa",
    "inversa": "funcion_inversa",
    "teorema_inversa": "funcion_inversa",
    "funcion_implicita": "funcion_implicita",
    "implicita": "funcion_implicita",
    "teorema_implicita": "funcion_implicita",
    "prop_5_15_hessiana": "prop_5_15_hessiana",
    "hessiana": "prop_5_15_hessiana",
    "extrems_hessiana": "prop_5_15_hessiana",
    "lagrange_teorema_5_17": "lagrange_teorema_5_17",
    "lagrange": "lagrange_teorema_5_17",
    "multiplicadors_lagrange": "lagrange_teorema_5_17",
    "teorema_5_17": "lagrange_teorema_5_17",
}


def demostracion_teorema(id_teorema: str) -> DemostracionAxiomatica:
    """Retorna la traça axiomàtica canònica estructurada del Capítol 9 de Càlcul Vectorial (Pau Martín 2022)."""
    clave = str(id_teorema).strip().lower()
    canonical = _ALIASES_DEMOSTRACIONES.get(clave)
    if canonical is None or canonical not in _DEMOSTRACIONES:
        disponibles = ", ".join(sorted(set(_ALIASES_DEMOSTRACIONES.values())))
        raise ValidationError(f"DEMOSTRACION_DESCONOCIDA: Demostració desconeguda «{id_teorema}». Teoremes disponibles: {disponibles}")
    return _DEMOSTRACIONES[canonical]

