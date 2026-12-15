# SPDX-License-Identifier: MIT
"""Regla de cramer, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: regla_cramer.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import (
    PasoMatricial,
    ResultadoMatricial,
    _convertir_elemento,
    _dot,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def regla_cramer(A: Any, b: Any, K: Any = None, paso_a_paso: bool = True) -> ResultadoMatricial:
    """Resuelve el sistema lineal A · x = b mediante la regla de Cramer para A cuadrada e invertible."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err:
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=err,
            )
        if m != n:
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=f"NOT_SQUARE: la matriz es de {m}x{n}; la regla de Cramer requiere matriz de coeficientes cuadrada",
            )

        if not isinstance(b, (list, tuple)):
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=(),
                dimensiones=(n, 1),
                mensaje="INVALID_VECTOR: el término independiente b debe ser una lista o tupla",
            )
        if len(b) != n:
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=(),
                dimensiones=(n, 1),
                mensaje=f"DIMENSION_MISMATCH: el vector b tiene longitud {len(b)}, se esperaba {n}",
            )

        b_vec = [_convertir_elemento(val, cuerpo_obj) for val in b]
        pasos: list[PasoMatricial] = []

        det_A = L.determinante(M, cuerpo_obj)
        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Determinante de la matriz de coeficientes",
                    antes="det(A)",
                    despues=f"det(A) = {cuerpo_obj.texto(det_A)}",
                    justificacion="Cramer requiere det(A) ≠ 0 para garantizar compatibilidad determinada",
                    regla="cramer.determinante",
                )
            )

        if cuerpo_obj.es_cero(det_A):
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo="Condición de regularidad no cumplida",
                        antes=f"det(A) = {cuerpo_obj.texto(det_A)}",
                        despues="Sistema no determinado o incompatible",
                        justificacion="La regla de Cramer solo es aplicable cuando det(A) ≠ 0",
                        regla="cramer.singular",
                    )
                )
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, 1),
                invertible=False,
                mensaje="SINGULAR: el determinante de coeficientes es 0; la regla de Cramer requiere matriz regular",
            )

        inv_det_A = cuerpo_obj.inv(det_A)
        solucion: list = []
        for i in range(n):
            # Matriz A_i sustituyendo la columna i por el vector b
            A_i = [
                [b_vec[r] if c == i else M[r][c] for c in range(n)]
                for r in range(n)
            ]
            det_i = L.determinante(A_i, cuerpo_obj)
            x_i = cuerpo_obj.mul(det_i, inv_det_A)
            solucion.append(x_i)
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo=f"Incógnita x_{i + 1}",
                        antes=f"det(A_{i + 1}) = {cuerpo_obj.texto(det_i)} sustituyendo columna {i + 1} por b",
                        despues=f"x_{i + 1} = {cuerpo_obj.texto(x_i)}",
                        justificacion=f"x_{i + 1} = det(A_{i + 1}) / det(A) = {cuerpo_obj.texto(det_i)} / {cuerpo_obj.texto(det_A)}",
                        regla="cramer.incognita",
                    )
                )

        # Segundo camino de verificación: comprobar A · x = b
        ax = [_dot(M[r], solucion, cuerpo_obj) for r in range(n)]
        es_valido = all(cuerpo_obj.igual(ax[r], b_vec[r]) for r in range(n))
        if not es_valido:
            return ResultadoMatricial(
                operacion="cramer",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, 1),
                mensaje="INTERNAL_ERROR: la solución de Cramer no satisface A · x = b",
            )

        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de la solución",
                    antes="A · x",
                    despues=f"b = [{', '.join(cuerpo_obj.texto(v) for v in b_vec)}]",
                    justificacion="Sustitución directa de las incógnitas calculadas en el sistema de ecuaciones",
                    regla="cramer.verificacion",
                )
            )

        return ResultadoMatricial(
            operacion="cramer",
            resultado=solucion,
            pasos=tuple(pasos),
            dimensiones=(n, 1),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="cramer",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_CRAMER: {e}",
        )
