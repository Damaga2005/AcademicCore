# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _asegurar_expr, _eval_real, _det_float, _inv_float, _bisect.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_parser,
)


def _asegurar_expr(e: Any) -> expresiones_ast.Expr | None:
    """Convierte con seguridad strings o nodos a expresiones_ast.Expr."""
    if isinstance(e, expresiones_ast.Expr):
        return e
    if isinstance(e, str) and e.strip():
        try:
            return mvexpr_parser.parse(e)
        except Exception:
            return None
    return None


def _eval_real(e: expresiones_ast.Expr, env: dict[str, float | Fraction]) -> float | None:
    """Evalúa de forma segura una expresión en un punto dado."""
    try:
        env_dict = {k: float(v) for k, v in env.items()}
        res = mvexpr_evaluacion_especiales.valor_real(e, env_dict)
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
