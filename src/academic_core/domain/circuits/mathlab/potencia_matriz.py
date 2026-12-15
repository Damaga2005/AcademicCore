# SPDX-License-Identifier: MIT
"""Potencia matricial, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: potencia_matriz.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import (
    PasoMatricial,
    ResultadoMatricial,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)
from academic_core.domain.circuits.mathlab.matrices_operaciones import (
    multiplicar_matrices,
)
from academic_core.domain.circuits.mathlab.matriz_adjunta import inversa_por_adjunta


def potencia_matriz(A: Any, k: int, K: Any = None, paso_a_paso: bool = True) -> ResultadoMatricial:
    """Calcula la potencia A^k para k entero (positivo, 0 o negativo si A es regular)."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err:
            return ResultadoMatricial(
                operacion="potencia",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=err,
            )

        if m != n:
            return ResultadoMatricial(
                operacion="potencia",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=f"NOT_SQUARE: la matriz es de {m}x{n}, debe ser cuadrada para calcular potencias",
            )

        if not isinstance(k, int):
            return ResultadoMatricial(
                operacion="potencia",
                resultado=None,
                pasos=(),
                dimensiones=(n, n),
                mensaje="INVALID_EXPONENT: el exponente k debe ser un entero",
            )

        pasos: list[PasoMatricial] = []

        # Caso k == 0: Matriz identidad
        if k == 0:
            I = [[cuerpo_obj.uno() if i == j else cuerpo_obj.cero() for j in range(n)] for i in range(n)]
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo="Potencia nula",
                        antes="A^0",
                        despues="I_n",
                        justificacion="Por axioma algebraico, toda matriz cuadrada elevada a la potencia 0 es la matriz identidad I",
                        regla="potencia.cero",
                    )
                )
            return ResultadoMatricial(
                operacion="potencia",
                resultado=I,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=True,
                mensaje="",
            )

        # Caso k > 0
        if k > 0:
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo=f"Cálculo de potencia A^{k}",
                        antes=f"Matriz base A ({n}x{n})",
                        despues=f"Objetivo: A^{k}",
                        justificacion=f"Cálculo iterativo de A^{k} mediante productos matriciales sucesivos",
                        regla="potencia.positiva",
                    )
                )
            actual = [list(f) for f in M]
            for p in range(2, k + 1):
                prod_res = multiplicar_matrices(actual, M, K=cuerpo_obj, paso_a_paso=False)
                actual = prod_res.resultado
                if paso_a_paso:
                    pasos.append(
                        PasoMatricial(
                            titulo=f"Potencia parcial A^{p}",
                            antes=f"A^{p - 1} · A",
                            despues=f"A^{p}",
                            justificacion=f"Multiplicación de la potencia acumulada A^{p - 1} por la matriz base A",
                            regla="potencia.iteracion",
                        )
                    )
            return ResultadoMatricial(
                operacion="potencia",
                resultado=actual,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=True,
                mensaje="",
            )

        # Caso k < 0: Exponente negativo requiere A^-1
        det_A = L.determinante(M, cuerpo_obj)
        if cuerpo_obj.es_cero(det_A):
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo="Verificación de invertibilidad",
                        antes=f"det(A) = {cuerpo_obj.texto(det_A)}",
                        despues="Matriz singular",
                        justificacion="El determinante es 0; la matriz no tiene inversa",
                        regla="potencia.singular",
                    )
                )
            return ResultadoMatricial(
                operacion="potencia",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=False,
                mensaje=f"SINGULAR: la matriz no es invertible (det = 0); no se puede calcular A^{k}",
            )

        inv_res = inversa_por_adjunta(M, K=cuerpo_obj, paso_a_paso=paso_a_paso)
        if not inv_res.invertible or inv_res.resultado is None:
            return ResultadoMatricial(
                operacion="potencia",
                resultado=None,
                pasos=tuple(pasos) + inv_res.pasos,
                dimensiones=(n, n),
                invertible=False,
                mensaje=f"SINGULAR: no se pudo calcular la inversa para exponente negativo: {inv_res.mensaje}",
            )

        pasos.extend(inv_res.pasos)
        abs_k = abs(k)
        if abs_k == 1:
            return ResultadoMatricial(
                operacion="potencia",
                resultado=inv_res.resultado,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=True,
                mensaje="",
            )

        pow_res = potencia_matriz(inv_res.resultado, abs_k, K=cuerpo_obj, paso_a_paso=paso_a_paso)
        pasos.extend(pow_res.pasos)
        return ResultadoMatricial(
            operacion="potencia",
            resultado=pow_res.resultado,
            pasos=tuple(pasos),
            dimensiones=(n, n),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="potencia",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_POTENCIA: {e}",
        )
