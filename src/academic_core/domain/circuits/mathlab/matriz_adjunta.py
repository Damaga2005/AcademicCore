# SPDX-License-Identifier: MIT
"""Matriz adjunta e inversa por adjunta, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: matriz_adjunta, inversa_por_adjunta.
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
    cofactor,
    transpuesta,
)


def matriz_adjunta(A: Any, K: Any = None, paso_a_paso: bool = True) -> ResultadoMatricial:
    """Calcula la matriz adjunta Adj(A) = C^T, donde C es la matriz de cofactores."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err:
            return ResultadoMatricial(
                operacion="adjunta",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=err,
            )
        if m != n:
            return ResultadoMatricial(
                operacion="adjunta",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=f"NOT_SQUARE: la matriz es de {m}x{n}; la adjunta solo existe para matrices cuadradas",
            )

        pasos: list[PasoMatricial] = []
        if n == 1:
            adj = [[cuerpo_obj.uno()]]
            det_val = M[0][0]
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo="Adjunta de matriz 1x1",
                        antes=f"A = [[{cuerpo_obj.texto(M[0][0])}]]",
                        despues="Adj(A) = [[1]]",
                        justificacion="Por convención, el cofactor de una matriz 1x1 es 1",
                        regla="adjunta.dimension1",
                    )
                )
            return ResultadoMatricial(
                operacion="adjunta",
                resultado=adj,
                pasos=tuple(pasos),
                dimensiones=(1, 1),
                invertible=not cuerpo_obj.es_cero(det_val),
                mensaje="",
            )

        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Definición de matriz adjunta",
                    antes=f"A ({n}x{n})",
                    despues="Adj(A) = C^T",
                    justificacion="Adj(A) es la transpuesta de la matriz de cofactores C_ij = (-1)^(i+j) · det(M_ij)",
                    regla="adjunta.definicion",
                )
            )

        C: list[list] = []
        for i in range(n):
            fila_c: list = []
            for j in range(n):
                c_ij = cofactor(M, i, j, cuerpo_obj)
                fila_c.append(c_ij)
                if paso_a_paso and n <= 4:
                    signo_str = "+" if (i + j) % 2 == 0 else "-"
                    pasos.append(
                        PasoMatricial(
                            titulo=f"Cofactor C[{i + 1},{j + 1}]",
                            antes=f"Menor M[{i + 1},{j + 1}] eliminando fila {i + 1} y columna {j + 1}",
                            despues=f"C[{i + 1},{j + 1}] = {cuerpo_obj.texto(c_ij)}",
                            justificacion=f"Signo (-1)^({i + 1}+{j + 1}) = {signo_str}",
                            regla="adjunta.cofactor",
                        )
                    )
            C.append(fila_c)

        adj = transpuesta(C)

        # Verificación por segundo camino: A · Adj(A) = det(A) · I_n
        det_A = L.determinante(M, cuerpo_obj)
        prod = L.producto(M, adj, cuerpo_obj)
        identidad_escalada = [
            [det_A if i == j else cuerpo_obj.cero() for j in range(n)]
            for i in range(n)
        ]
        valido = all(
            cuerpo_obj.igual(prod[i][j], identidad_escalada[i][j])
            for i in range(n)
            for j in range(n)
        )
        if not valido:
            return ResultadoMatricial(
                operacion="adjunta",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                mensaje="INTERNAL_ERROR: fallo de verificación en identidad A · Adj(A) = det(A) · I",
            )

        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de la relación fundamental",
                    antes="A · Adj(A)",
                    despues=f"det(A) · I con det(A) = {cuerpo_obj.texto(det_A)}",
                    justificacion="Comprobación analítica exacta de la propiedad A · Adj(A) = det(A) · I_n",
                    regla="adjunta.verificacion",
                )
            )

        return ResultadoMatricial(
            operacion="adjunta",
            resultado=adj,
            pasos=tuple(pasos),
            dimensiones=(n, n),
            invertible=not cuerpo_obj.es_cero(det_A),
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="adjunta",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_ADJUNTA: {e}",
        )


def inversa_por_adjunta(A: Any, K: Any = None, paso_a_paso: bool = True) -> ResultadoMatricial:
    """Calcula la matriz inversa analítica A^-1 = (1 / det(A)) · Adj(A)."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err:
            return ResultadoMatricial(
                operacion="inversa",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=err,
            )
        if m != n:
            return ResultadoMatricial(
                operacion="inversa",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=f"NOT_SQUARE: la matriz es de {m}x{n}; solo matrices cuadradas pueden ser invertibles",
            )

        pasos: list[PasoMatricial] = []
        det_A = L.determinante(M, cuerpo_obj)
        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Cálculo del determinante",
                    antes="det(A)",
                    despues=f"det(A) = {cuerpo_obj.texto(det_A)}",
                    justificacion="Una matriz es invertible si y solo si su determinante es no nulo",
                    regla="inversa.determinante",
                )
            )

        if cuerpo_obj.es_cero(det_A):
            if paso_a_paso:
                pasos.append(
                    PasoMatricial(
                        titulo="Condición de singularidad",
                        antes=f"det(A) = {cuerpo_obj.texto(det_A)}",
                        despues="Matriz no invertible",
                        justificacion="Determinante nulo implica rango deficiente y ausencia de matriz inversa",
                        regla="inversa.singular",
                    )
                )
            return ResultadoMatricial(
                operacion="inversa",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=False,
                mensaje="SINGULAR: matriz no invertible (determinante = 0)",
            )

        adj_res = matriz_adjunta(M, K=cuerpo_obj, paso_a_paso=paso_a_paso)
        pasos.extend(adj_res.pasos)
        if adj_res.resultado is None:
            return ResultadoMatricial(
                operacion="inversa",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=False,
                mensaje=adj_res.mensaje,
            )
        adj = adj_res.resultado

        inv_det = cuerpo_obj.inv(det_A)
        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Escalado por el inverso del determinante",
                    antes=f"A^-1 = (1 / det(A)) · Adj(A) con 1 / det(A) = {cuerpo_obj.texto(inv_det)}",
                    despues="Matriz inversa A^-1",
                    justificacion="Multiplicación de cada entrada de la matriz adjunta por 1 / det(A)",
                    regla="inversa.escalado",
                )
            )

        inv = [
            [cuerpo_obj.mul(inv_det, adj[i][j]) for j in range(n)]
            for i in range(n)
        ]

        # Segundo camino de verificación: A · A^-1 = I_n
        prod = L.producto(M, inv, cuerpo_obj)
        identidad = [[cuerpo_obj.uno() if i == j else cuerpo_obj.cero() for j in range(n)] for i in range(n)]
        es_identidad = all(
            cuerpo_obj.igual(prod[i][j], identidad[i][j])
            for i in range(n)
            for j in range(n)
        )
        if not es_identidad:
            return ResultadoMatricial(
                operacion="inversa",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(n, n),
                invertible=False,
                mensaje="INTERNAL_ERROR: fallo de verificación en A · A^-1 = I",
            )

        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de la inversa",
                    antes="A · A^-1",
                    despues="I_n (Matriz identidad)",
                    justificacion="Comprobación por producto cruzado A · A^-1 = I_n",
                    regla="inversa.verificacion",
                )
            )

        return ResultadoMatricial(
            operacion="inversa",
            resultado=inv,
            pasos=tuple(pasos),
            dimensiones=(n, n),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="inversa",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            invertible=False,
            mensaje=f"ERROR_INVERSA: {e}",
        )
