# SPDX-License-Identifier: MIT
"""Transpuesta, traza, menores, cofactores y producto, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: transpuesta, traza, menor_complementario, cofactor, multiplicar_matrices.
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


def transpuesta(A: Any) -> list[list]:
    """Calcula la matriz transpuesta A^T para dimensión m x n."""
    try:
        if not isinstance(A, (list, tuple)) or len(A) == 0:
            return []
        if not all(isinstance(f, (list, tuple)) for f in A):
            return []
        m = len(A)
        n = len(A[0])
        if any(len(f) != n for f in A):
            return []
        return [[A[i][j] for i in range(m)] for j in range(n)]
    except Exception:
        return []


def traza(A: Any, K: Any = None) -> object:
    """Calcula la traza tr(A) = sum(A_ii) para matriz cuadrada. Devuelve None si no es cuadrada."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err or m != n:
            return None
        total = cuerpo_obj.cero()
        for i in range(n):
            total = cuerpo_obj.suma(total, M[i][i])
        return total
    except Exception:
        return None


def menor_complementario(A: Any, fila: int, col: int, K: Any = None) -> list[list]:
    """Submatriz resultante de eliminar la fila y la columna indicadas (0-indexed)."""
    try:
        if not isinstance(A, (list, tuple)) or len(A) == 0:
            return []
        if not all(isinstance(f, (list, tuple)) for f in A):
            return []
        m = len(A)
        n = len(A[0])
        if any(len(f) != n for f in A):
            return []
        if fila < 0 or fila >= m or col < 0 or col >= n:
            return []
        cuerpo_obj = _resolver_cuerpo(K) if K is not None else None
        res = []
        for i in range(m):
            if i == fila:
                continue
            fila_res = []
            for j in range(n):
                if j == col:
                    continue
                val = A[i][j]
                if cuerpo_obj is not None:
                    val = _convertir_elemento(val, cuerpo_obj)
                fila_res.append(val)
            res.append(fila_res)
        return res
    except Exception:
        return []


def cofactor(A: Any, fila: int, col: int, K: Any = None) -> object:
    """Calcula el cofactor C_ij = (-1)^(i+j) * det(M_ij)."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo_obj)
        if err or m != n:
            return None
        if fila < 0 or fila >= m or col < 0 or col >= n:
            return None
        if m == 1:
            return cuerpo_obj.uno()
        submatriz = menor_complementario(M, fila, col, K=cuerpo_obj)
        det_menor = L.determinante(submatriz, cuerpo_obj)
        if (fila + col) % 2 == 0:
            return det_menor
        return cuerpo_obj.resta(cuerpo_obj.cero(), det_menor)
    except Exception:
        return None


def multiplicar_matrices(A: Any, B: Any, K: Any = None, paso_a_paso: bool = True) -> ResultadoMatricial:
    """Multiplica dos matrices compatibles A (m x k) y B (k x n)."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        M_A, m_A, k_A, err_A = _validar_y_convertir_matriz(A, cuerpo_obj)
        M_B, k_B, n_B, err_B = _validar_y_convertir_matriz(B, cuerpo_obj)

        if err_A or err_B:
            return ResultadoMatricial(
                operacion="multiplicacion",
                resultado=None,
                pasos=(),
                dimensiones=(m_A if M_A else 0, n_B if M_B else 0),
                mensaje=err_A or err_B,
            )

        if k_A != k_B:
            return ResultadoMatricial(
                operacion="multiplicacion",
                resultado=None,
                pasos=(),
                dimensiones=(m_A, n_B),
                mensaje=f"DIMENSION_MISMATCH: columnas de A ({k_A}) no coinciden con filas de B ({k_B})",
            )

        pasos: list[PasoMatricial] = []
        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Definición del producto matricial",
                    antes=f"A ({m_A}x{k_A}), B ({k_B}x{n_B})",
                    despues=f"C ({m_A}x{n_B})",
                    justificacion="C_ij = Σ_r A_ir · B_rj para r = 1..k",
                    regla="multiplicacion.definicion",
                )
            )

        C: list[list] = []
        for i in range(m_A):
            fila_c: list = []
            for j in range(n_B):
                val = _dot(M_A[i], [M_B[r][j] for r in range(k_B)], cuerpo_obj)
                fila_c.append(val)
                if paso_a_paso and m_A * n_B <= 16:
                    terminos = " + ".join(
                        f"({cuerpo_obj.texto(M_A[i][r])} · {cuerpo_obj.texto(M_B[r][j])})"
                        for r in range(k_B)
                    )
                    pasos.append(
                        PasoMatricial(
                            titulo=f"Cálculo del elemento C[{i + 1},{j + 1}]",
                            antes=f"Fila {i + 1} de A · Columna {j + 1} de B",
                            despues=f"C[{i + 1},{j + 1}] = {cuerpo_obj.texto(val)}",
                            justificacion=terminos,
                            regla="multiplicacion.elemento",
                        )
                    )
            C.append(fila_c)

        # Verificación por segundo camino: comparar con lineal.producto
        C_alt = L.producto(M_A, M_B, cuerpo_obj)
        coincide = all(
            cuerpo_obj.igual(C[i][j], C_alt[i][j])
            for i in range(m_A)
            for j in range(n_B)
        )
        if not coincide:
            return ResultadoMatricial(
                operacion="multiplicacion",
                resultado=None,
                pasos=tuple(pasos),
                dimensiones=(m_A, n_B),
                mensaje="INTERNAL_ERROR: discrepancia en segundo camino de multiplicación",
            )

        if paso_a_paso:
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de dimensiones y resultado",
                    antes=f"Dimensiones de entrada: ({m_A}x{k_A}) y ({k_B}x{n_B})",
                    despues=f"Matriz resultado C ({m_A}x{n_B})",
                    justificacion="Verificación de consistencia del producto por doble vía",
                    regla="multiplicacion.verificacion",
                )
            )

        return ResultadoMatricial(
            operacion="multiplicacion",
            resultado=C,
            pasos=tuple(pasos),
            dimensiones=(m_A, n_B),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="multiplicacion",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_INICIALIZACION: {e}",
        )
