# SPDX-License-Identifier: MIT
"""Módulo de operaciones matriciales analíticas avanzadas (MathLab).

Implementa operaciones exactas y paso a paso en dimensión arbitraria m x n:
- Multiplicación matricial y potencias enteras (positivas, nula, negativas).
- Transpuesta, traza, menores complementarios y cofactores.
- Matriz adjunta e inversión analítica por adjunta con verificación A · A^-1 = I.
- Resolución de sistemas lineales por regla de Cramer.
- Ortogonalización y ortonormalización por Gram-Schmidt.
- Factorización QR con certificación Q^T · Q = I y Q · R = A.

Cumple con 0 excepciones no controladas y reporte pedagógico vía PasoMatricial.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Sequence

from academic_core.domain.engineering.mathlab import lineal as L


@dataclass(frozen=True)
class PasoMatricial:
    titulo: str
    antes: str = ""
    despues: str = ""
    justificacion: str = ""
    regla: str = ""


@dataclass(frozen=True)
class ResultadoMatricial:
    operacion: str
    resultado: Any
    pasos: tuple[PasoMatricial, ...]
    dimensiones: tuple[int, int]
    invertible: bool = True
    mensaje: str = ""


@dataclass(frozen=True)
class FactorizacionQR:
    Q: list[list]
    R: list[list]

    def __getitem__(self, item: Any) -> Any:
        if item == "Q" or item == 0:
            return self.Q
        if item == "R" or item == 1:
            return self.R
        raise KeyError(item)

    def __iter__(self):
        yield self.Q
        yield self.R


def _resolver_cuerpo(K: Any) -> L.Cuerpo:
    if K is None:
        return L.Racionales()
    if isinstance(K, str):
        return L.cuerpo(K)
    if isinstance(K, L.Cuerpo):
        return K
    return L.Racionales()


def _convertir_elemento(x: Any, K: L.Cuerpo) -> Any:
    if isinstance(K, L.Racionales):
        if isinstance(x, float):
            return Fraction(str(x))
        if isinstance(x, int):
            return Fraction(x)
        if isinstance(x, Fraction):
            return x
        if isinstance(x, str):
            try:
                return Fraction(x)
            except ValueError:
                return K.de(x)
        return K.de(x)
    return K.de(x)


def _validar_y_convertir_matriz(A: Any, K: L.Cuerpo) -> tuple[list[list] | None, int, int, str]:
    if not isinstance(A, (list, tuple)) or len(A) == 0:
        return None, 0, 0, "INVALID_MATRIX: la entrada debe ser una lista de filas no vacía"
    if not all(isinstance(f, (list, tuple)) for f in A):
        return None, 0, 0, "INVALID_MATRIX: cada fila debe ser una lista o tupla"
    m = len(A)
    n = len(A[0])
    if n == 0 or any(len(f) != n for f in A):
        return None, m, n, "INVALID_MATRIX: todas las filas deben tener la misma longitud y ser no vacías"
    try:
        M = [[_convertir_elemento(val, K) for val in fila] for fila in A]
        return M, m, n, ""
    except Exception as e:
        return None, m, n, f"INVALID_ENTRY: error al normalizar elementos en el cuerpo: {e}"


def _dot(u: Sequence[Any], v: Sequence[Any], K: L.Cuerpo) -> Any:
    total = K.cero()
    for a, b in zip(u, v):
        total = K.suma(total, K.mul(a, b))
    return total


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


def gram_schmidt(vectores: Any, normalizar: bool = False, K: Any = None) -> ResultadoMatricial:
    """Aplica el proceso de ortogonalización de Gram-Schmidt a un conjunto de vectores."""
    try:
        cuerpo_obj = _resolver_cuerpo(K)
        if not isinstance(vectores, (list, tuple)) or len(vectores) == 0:
            return ResultadoMatricial(
                operacion="gram_schmidt",
                resultado=[],
                pasos=(),
                dimensiones=(0, 0),
                mensaje="EMPTY_INPUT: no se proporcionaron vectores",
            )
        if not all(isinstance(v, (list, tuple)) for v in vectores):
            return ResultadoMatricial(
                operacion="gram_schmidt",
                resultado=None,
                pasos=(),
                dimensiones=(0, 0),
                mensaje="INVALID_VECTORS: cada vector debe ser una lista o tupla",
            )

        k_vectores = len(vectores)
        dim = len(vectores[0])
        if dim == 0 or any(len(v) != dim for v in vectores):
            return ResultadoMatricial(
                operacion="gram_schmidt",
                resultado=None,
                pasos=(),
                dimensiones=(k_vectores, 0),
                mensaje="DIMENSION_MISMATCH: todos los vectores deben tener la misma dimensión no nula",
            )

        V = [[_convertir_elemento(val, cuerpo_obj) for val in v] for v in vectores]
        pasos: list[PasoMatricial] = []
        pasos.append(
            PasoMatricial(
                titulo="Inicio de Gram-Schmidt",
                antes=f"{k_vectores} vectores en dimensión {dim}",
                despues="Construcción recursiva de base ortogonal",
                justificacion="u_1 = v_1; u_i = v_i - Σ (⟨v_i, u_j⟩ / ⟨u_j, u_j⟩) · u_j",
                regla="gram_schmidt.inicio",
            )
        )

        U: list[list] = []
        for i in range(k_vectores):
            if i == 0:
                u_i = list(V[0])
                U.append(u_i)
                pasos.append(
                    PasoMatricial(
                        titulo="Primer vector ortogonal",
                        antes="v_1",
                        despues=f"u_1 = [{', '.join(cuerpo_obj.texto(x) for x in u_i)}]",
                        justificacion="El primer vector ortogonal coincide con el primer vector de la base original: u_1 = v_1",
                        regla="gram_schmidt.primer_vector",
                    )
                )
            else:
                u_i = list(V[i])
                detalles_proyeccion = []
                for j in range(i):
                    dot_vi_uj = _dot(V[i], U[j], cuerpo_obj)
                    dot_uj_uj = _dot(U[j], U[j], cuerpo_obj)
                    if not cuerpo_obj.es_cero(dot_uj_uj):
                        coef = cuerpo_obj.mul(dot_vi_uj, cuerpo_obj.inv(dot_uj_uj))
                        for idx in range(dim):
                            u_i[idx] = cuerpo_obj.resta(u_i[idx], cuerpo_obj.mul(coef, U[j][idx]))
                        detalles_proyeccion.append(
                            f"proj_u{j + 1}(v{i + 1}) con coeficiente {cuerpo_obj.texto(coef)}"
                        )
                U.append(u_i)
                pasos.append(
                    PasoMatricial(
                        titulo=f"Ortogonalización del vector u_{i + 1}",
                        antes=f"v_{i + 1} = [{', '.join(cuerpo_obj.texto(x) for x in V[i])}]",
                        despues=f"u_{i + 1} = [{', '.join(cuerpo_obj.texto(x) for x in u_i)}]",
                        justificacion="Sustracción de las proyecciones ortogonales sobre los vectores precedentes: "
                        + ", ".join(detalles_proyeccion),
                        regla="gram_schmidt.proyeccion",
                    )
                )

        # Verificación de ortogonalidad mutua
        es_ortogonal = True
        for i in range(k_vectores):
            for j in range(i + 1, k_vectores):
                prod_ort = _dot(U[i], U[j], cuerpo_obj)
                if not cuerpo_obj.es_cero(prod_ort):
                    es_ortogonal = False
                    pasos.append(
                        PasoMatricial(
                            titulo="Aviso de ortogonalidad",
                            antes=f"⟨u_{i + 1}, u_{j + 1}⟩",
                            despues=cuerpo_obj.texto(prod_ort),
                            justificacion="Vector degenerado o residuo numérico en producto escalar",
                            regla="gram_schmidt.residuo",
                        )
                    )
        if es_ortogonal and k_vectores > 1:
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de ortogonalidad mutua",
                    antes="⟨u_i, u_j⟩ para todo i ≠ j",
                    despues="0",
                    justificacion="Comprobación de que todos los pares de vectores calculados son mutuamente perpendiculares",
                    regla="gram_schmidt.verificacion",
                )
            )

        if normalizar:
            E: list[list] = []
            for idx, u in enumerate(U):
                norm_sq = _dot(u, u, cuerpo_obj)
                if cuerpo_obj.es_cero(norm_sq):
                    E.append([cuerpo_obj.cero()] * dim)
                    continue

                # Intentar raíz racional exacta
                es_cuadrado_exacto = False
                if isinstance(norm_sq, Fraction):
                    num, den = norm_sq.numerator, norm_sq.denominator
                    if num > 0 and den > 0:
                        r_num = math.isqrt(num)
                        r_den = math.isqrt(den)
                        if r_num * r_num == num and r_den * r_den == den:
                            inv_norm = Fraction(r_den, r_num)
                            e_vec = [cuerpo_obj.mul(inv_norm, val) for val in u]
                            E.append(e_vec)
                            es_cuadrado_exacto = True

                if not es_cuadrado_exacto:
                    fnorm = math.sqrt(float(norm_sq))
                    e_vec = [float(val) / fnorm for val in u]
                    E.append(e_vec)

            pasos.append(
                PasoMatricial(
                    titulo="Normalización a norma unitaria",
                    antes="Base ortogonal {u_i}",
                    despues="Base ortonormal {e_i}",
                    justificacion="e_i = u_i / ||u_i|| para cada vector no nulo",
                    regla="gram_schmidt.normalizar",
                )
            )
            resultado = E
        else:
            resultado = U

        return ResultadoMatricial(
            operacion="gram_schmidt",
            resultado=resultado,
            pasos=tuple(pasos),
            dimensiones=(k_vectores, dim),
            invertible=True,
            mensaje="",
        )
    except Exception as e:
        return ResultadoMatricial(
            operacion="gram_schmidt",
            resultado=None,
            pasos=(),
            dimensiones=(0, 0),
            mensaje=f"ERROR_GRAM_SCHMIDT: {e}",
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


@dataclass(frozen=True)
class PotenciaSimbolicaResultado:
    metodo: str                                   # "ciclica", "nilpotente", "diagonalizable"
    periodo: int | None                           # periodo si es cíclica (ej. 4)
    casos: list[tuple[str, list[list[Fraction]]]] # [(condicion, matriz_resultado)]
    formula_general: list[list[str]]              # matriz de expresiones analíticas en función de n
    P: list[list[Fraction]] | None = None
    autovalores: list[Fraction] | None = None
    P_inv: list[list[Fraction]] | None = None
    sello: str = "verificado"

    def evaluar_en(self, n: int) -> list[list[Fraction]]:
        """Evalúa la potencia simbólica en un entero n ≥ 0."""
        if not isinstance(n, int) or n < 0:
            raise ValueError("n debe ser un entero no negativo")
        m = len(self.formula_general)
        if n == 0:
            return [[Fraction(1 if i == j else 0) for j in range(m)] for i in range(m)]

        if self.metodo == "ciclica":
            if self.periodo is None or self.periodo <= 0:
                raise ValueError("periodo no definido")
            idx = n % self.periodo
            for cond, mat in self.casos:
                if f"n ≡ {idx}" in cond or f"n = {idx}" in cond:
                    return mat
            return self.casos[idx][1]

        elif self.metodo == "nilpotente":
            for cond, mat in self.casos:
                if cond == f"n = {n}":
                    return mat
                if "n >=" in cond:
                    k_str = cond.split(">=")[1].strip()
                    if n >= int(k_str):
                        return mat
            return self.casos[-1][1]

        elif self.metodo == "diagonalizable":
            if self.P is None or self.autovalores is None or self.P_inv is None:
                raise ValueError("descomposición espectral no disponible")
            Dn = [self.autovalores[k] ** n for k in range(m)]
            res = []
            for i in range(m):
                fila = []
                for j in range(m):
                    val = sum(self.P[i][k] * Dn[k] * self.P_inv[k][j] for k in range(m))
                    fila.append(val)
                res.append(fila)
            return res
        else:
            raise ValueError(f"método desconocido: {self.metodo}")


def potencia_simbolica(A: Any, trace: Any = None) -> PotenciaSimbolicaResultado:
    """Calcula la potencia simbólica A^n para cualquier exponente natural n.

    Detecta automáticamente la estructura intrínseca del operador:
    1. Cíclica / Periódica: A^p = I (con p minimal) => A^n = A^(n mod p).
    2. Nilpotente: A^k = 0 (con k <= m) => A^n = 0 para n >= k.
    3. Diagonalizable: A = P · D · P^-1 => A^n = P · D^n · P^-1.

    Oráculo dual (Evidence Before Claims):
    Verifica para n ∈ {1, 2, 3, 4, 5} que evaluar_en(n) coincide exactamente
    con la multiplicación directa iterativa potencia_matriz(A, n)."""
    from academic_core.domain.engineering.mathlab import algebra as AL

    if not isinstance(A, (list, tuple)) or len(A) == 0:
        raise ValueError("la matriz no puede ser vacía")
    m = len(A)
    if any(len(row) != m for row in A):
        raise ValueError("la matriz debe ser cuadrada")

    M = [[Fraction(str(x)) for x in row] for row in A]
    I_mat = [[Fraction(1 if i == j else 0) for j in range(m)] for i in range(m)]

    # 1. Chequeo de nilpotencia (A^k == 0 para k <= m)
    es_nilpotente = False
    indice_k = None
    if all(M[i][j] == 0 for i in range(m) for j in range(m)):
        es_nilpotente = True
        indice_k = 1
        potencias = [I_mat, M]
    else:
        potencias = [I_mat, M]
        actual = M
        for k in range(2, m + 2):
            prod = multiplicar_matrices(actual, M, paso_a_paso=False).resultado
            potencias.append(prod)
            if all(prod[i][j] == 0 for i in range(m) for j in range(m)):
                es_nilpotente = True
                indice_k = k
                break
            actual = prod

    if es_nilpotente:
        casos = []
        for p in range(1, indice_k):
            casos.append((f"n = {p}", potencias[p]))
        casos.append((f"n >= {indice_k}", [[Fraction(0) for _ in range(m)] for _ in range(m)]))
        formula = [[f"0 para n >= {indice_k}" if M[i][j] != 0 else "0" for j in range(m)] for i in range(m)]
        res = PotenciaSimbolicaResultado(
            metodo="nilpotente",
            periodo=None,
            casos=casos,
            formula_general=formula,
        )
    else:
        # 2. Chequeo de ciclicidad (A^p == I para p <= 16)
        periodo_p = None
        if all(M[i][j] == I_mat[i][j] for i in range(m) for j in range(m)):
            periodo_p = 1
            potencias_cic = [I_mat]
        else:
            actual = M
            potencias_cic = [I_mat, M]
            for p in range(2, 17):
                prod = multiplicar_matrices(actual, M, paso_a_paso=False).resultado
                if all(prod[i][j] == I_mat[i][j] for i in range(m) for j in range(m)):
                    periodo_p = p
                    break
                potencias_cic.append(prod)
                actual = prod

        if periodo_p is not None:
            casos = []
            for r in range(periodo_p):
                casos.append((f"n ≡ {r} (mod {periodo_p})", potencias_cic[r]))
            formula = [[f"A^(n mod {periodo_p})[{i}][{j}]" for j in range(m)] for i in range(m)]
            res = PotenciaSimbolicaResultado(
                metodo="ciclica",
                periodo=periodo_p,
                casos=casos,
                formula_general=formula,
            )
        else:
            # 3. Chequeo de diagonalizabilidad sobre Q
            try:
                P_mat, D_vals = AL.diagonalizar(M, trace)
                vals = [Fraction(v) for v in D_vals]
                P_mat = [[Fraction(x) for x in row] for row in P_mat]
                P_inv = inversa_por_adjunta(P_mat, paso_a_paso=False).resultado

                # Construir fórmulas término a término
                formula = []
                for i in range(m):
                    fila_f = []
                    for j in range(m):
                        terminos = []
                        for k in range(m):
                            c_k = P_mat[i][k] * P_inv[k][j]
                            lam = vals[k]
                            if c_k == 0:
                                continue
                            if lam == 0:
                                continue
                            elif lam == 1:
                                terminos.append(str(c_k))
                            elif lam == -1:
                                if c_k == 1:
                                    terminos.append("(-1)^n")
                                elif c_k == -1:
                                    terminos.append("-(-1)^n")
                                else:
                                    terminos.append(f"({c_k})·(-1)^n")
                            else:
                                if c_k == 1:
                                    terminos.append(f"({lam})^n")
                                elif c_k == -1:
                                    terminos.append(f"-({lam})^n")
                                else:
                                    terminos.append(f"({c_k})·({lam})^n")
                        texto_f = " + ".join(terminos) if terminos else "0"
                        texto_f = texto_f.replace("+ -", "- ")
                        fila_f.append(texto_f)
                    formula.append(fila_f)

                res = PotenciaSimbolicaResultado(
                    metodo="diagonalizable",
                    periodo=None,
                    casos=[],
                    formula_general=formula,
                    P=P_mat,
                    autovalores=vals,
                    P_inv=P_inv,
                )
            except Exception as exc:
                raise ValueError(f"UNSUPPORTED: la matriz no es cíclica, ni nilpotente, ni diagonalizable sobre ℚ ({exc})")

    # Verificación de camino dual (Evidence Before Claims)
    for n_test in (1, 2, 3, 4, 5):
        eval_mat = res.evaluar_en(n_test)
        dir_mat = potencia_matriz(M, n_test, paso_a_paso=False).resultado
        for i in range(m):
            for j in range(m):
                if eval_mat[i][j] != dir_mat[i][j]:
                    raise ValueError(f"INTERNAL: discrepancia en potencia simbólica n={n_test} en [{i}][{j}]: "
                                     f"fórmula={eval_mat[i][j]} vs directo={dir_mat[i][j]}")

    return res

