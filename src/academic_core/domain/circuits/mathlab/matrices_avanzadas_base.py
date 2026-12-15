# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: PasoMatricial, ResultadoMatricial, FactorizacionQR.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Sequence

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L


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
