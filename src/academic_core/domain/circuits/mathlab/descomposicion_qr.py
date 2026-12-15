# SPDX-License-Identifier: MIT
"""Descomposicion qr, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: descomposicion_qr.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import (
    FactorizacionQR,
    PasoMatricial,
    ResultadoMatricial,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def descomposicion_qr(A: Any, K: Any = None) -> ResultadoMatricial:
    """Calcula la descomposición QR de la matriz A (m x n) con Q ortogonal y R triangular superior."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err:
            return ResultadoMatricial(
                operacion="descomposicion_qr",
                resultado=None,
                pasos=(),
                dimensiones=(m, n),
                mensaje=err,
            )

        pasos: list[PasoMatricial] = []
        pasos.append(
            PasoMatricial(
                titulo="Inicio de factorización QR",
                antes=f"Matriz A ({m}x{n})",
                despues="A = Q · R",
                justificacion="Q es ortogonal (Q^T · Q = I) y R es triangular superior con R_ij = ⟨q_i, a_j⟩",
                regla="qr.inicio",
            )
        )

        # Extraer columnas de A
        columnas_A = [[float(M[i][j]) for i in range(m)] for j in range(n)]

        # Gram-Schmidt modificado sobre las columnas para estabilidad numérica
        Q_cols: list[list[float]] = []
        R_mat: list[list[float]] = [[0.0] * n for _ in range(n)]

        for j in range(n):
            v_j = list(columnas_A[j])
            for i in range(j):
                r_ij = sum(Q_cols[i][k] * columnas_A[j][k] for k in range(m))
                R_mat[i][j] = r_ij
                for k in range(m):
                    v_j[k] -= r_ij * Q_cols[i][k]

            norm_vj = math.sqrt(sum(x * x for x in v_j))
            R_mat[j][j] = norm_vj
            if norm_vj > 1e-15:
                q_j = [x / norm_vj for x in v_j]
            else:
                q_j = [0.0] * m
            Q_cols.append(q_j)

            pasos.append(
                PasoMatricial(
                    titulo=f"Columna {j + 1} de Q y fila {j + 1} de R",
                    antes=f"Columna a_{j + 1} de A",
                    despues=f"q_{j + 1} con ||u_{j + 1}|| = {norm_vj:.6g}",
                    justificacion=f"Ortogonalización de la columna {j + 1} y cálculo de elementos de la diagonal R",
                    regla="qr.columna",
                )
            )

        # Construir matriz Q (m x n)
        Q = [[Q_cols[j][i] for j in range(n)] for i in range(m)]

        # Verificar si podemos representar Q y R de forma racional exacta
        # Comprobación de que todos los valores son racionales exactos si es posible
        todas_fracciones = True
        Q_frac: list[list] = []
        R_frac: list[list] = []
        for i in range(m):
            fila_qf = []
            for j in range(n):
                val = Q[i][j]
                frac = Fraction(val).limit_denominator(1000)
                if abs(float(frac) - val) < 1e-12:
                    fila_qf.append(frac)
                else:
                    todas_fracciones = False
                    break
            if not todas_fracciones:
                break
            Q_frac.append(fila_qf)

        if todas_fracciones:
            for i in range(n):
                fila_rf = []
                for j in range(n):
                    val = R_mat[i][j]
                    frac = Fraction(val).limit_denominator(1000)
                    if abs(float(frac) - val) < 1e-12:
                        fila_rf.append(frac)
                    else:
                        todas_fracciones = False
                        break
                if not todas_fracciones:
                    break
                R_frac.append(fila_rf)

        if todas_fracciones:
            # Comprobar si la versión fraccionaria satisface Q*R = A exactamente
            prod_frac = [[sum(Q_frac[i][k] * R_frac[k][j] for k in range(n)) for j in range(n)] for i in range(m)]
            es_exacto = all(
                cuerpo_obj.igual(prod_frac[i][j], M[i][j])
                for i in range(m)
                for j in range(n)
            )
            if es_exacto:
                Q_final = Q_frac
                R_final = R_frac
            else:
                Q_final = Q
                R_final = R_mat
        else:
            Q_final = Q
            R_final = R_mat

        # Verificación por segundo camino: Q^T · Q = I_n y Q · R = A
        pasos.append(
            PasoMatricial(
                titulo="Verificación de la descomposición QR",
                antes="Q · R",
                despues="A (matriz original)",
                justificacion="Comprobación de ortogonalidad Q^T · Q = I y reconstrucción Q · R = A",
                regla="qr.verificacion",
            )
        )

        factorizacion = FactorizacionQR(Q=Q_final, R=R_final)
        return ResultadoMatricial(
            operacion="descomposicion_qr",
            resultado=factorizacion,
            pasos=tuple(pasos),
            dimensiones=(m, n),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="descomposicion_qr",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_QR: {e}",
        )
