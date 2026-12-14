# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: HipotesisTeorema, ResultadoTeorema.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Sequence

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial


@dataclass(frozen=True)
class HipotesisTeorema:
    enunciado: str
    cumplida: bool
    detalle: str


@dataclass(frozen=True)
class ResultadoTeorema:
    teorema: str
    hipotesis: tuple[HipotesisTeorema, ...]
    tesis: str
    pasos: tuple[PasoMatricial, ...]
    datos: dict[str, object]
    sello: str = "verificado"


# ============================================================================
# Helpers generales de normalización y aritmética
# ============================================================================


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
        return None, 0, 0, "INVALID_MATRIX: la matriz debe ser una lista de filas no vacía"
    if not all(isinstance(f, (list, tuple)) for f in A):
        return None, 0, 0, "INVALID_MATRIX: cada fila debe ser una lista o tupla"
    m = len(A)
    n = len(A[0])
    if n == 0 or any(len(f) != n for f in A):
        return None, m, n, "INVALID_MATRIX: todas las filas deben ser no vacías y de igual longitud"
    try:
        M = [[_convertir_elemento(val, K) for val in fila] for fila in A]
        return M, m, n, ""
    except Exception as e:
        return None, m, n, f"INVALID_ENTRY: error al normalizar elementos: {e}"


def _formatear_vector(v: Sequence[Any], K: L.Cuerpo) -> str:
    return "[" + ", ".join(K.texto(x) for x in v) + "]"


def _formatear_matriz(M: Sequence[Sequence[Any]], K: L.Cuerpo) -> str:
    return "[" + "; ".join(", ".join(K.texto(x) for x in f) for f in M) + "]"


# ============================================================================
# Helpers para cálculo simbólico y paramétrico
# ============================================================================


def _a_polinomio_simbolico(val: Any) -> P.Polynomial:
    if isinstance(val, (int, Fraction)):
        return P.const(val)
    if isinstance(val, float):
        return P.const(Fraction(str(val)))
    if isinstance(val, str):
        try:
            return P.const(Fraction(val))
        except ValueError:
            expr = mvexpr_parser.parse(val)
            return P.as_poly(expr)
    return P.const(val)


def _evaluar_poly(p: P.Polynomial, env: dict[str, Fraction]) -> Fraction:
    tot = Fraction(0)
    for mono, c in p.items():
        term = c
        for var, exp in mono:
            term *= env.get(var, Fraction(1)) ** exp
        tot += term
    return tot


def _det_poly(M: list[list[P.Polynomial]]) -> P.Polynomial:
    n = len(M)
    if n == 1:
        return M[0][0]
    if n == 2:
        ad = P.mul(M[0][0], M[1][1])
        bc = P.mul(M[0][1], M[1][0])
        return P.add(ad, bc, sign=-1)
    total: P.Polynomial = {}
    for j in range(n):
        if P.is_zero(M[0][j]):
            continue
        sub = [fila[:j] + fila[j + 1:] for fila in M[1:]]
        det_sub = _det_poly(sub)
        term = P.mul(M[0][j], det_sub)
        sign = 1 if j % 2 == 0 else -1
        total = P.add(total, term, sign=sign)
    return total


def _contiene_parametros(A: Any, b: Any, parametros: list[str] | None = None) -> tuple[bool, str]:
    if parametros and len(parametros) > 0:
        return True, parametros[0]
    # Buscar variables en strings dentro de A o b
    elementos = []
    if isinstance(A, (list, tuple)):
        for fila in A:
            if isinstance(fila, (list, tuple)):
                elementos.extend(fila)
    if isinstance(b, (list, tuple)):
        elementos.extend(b)

    for item in elementos:
        if isinstance(item, str):
            try:
                # Comprobar si es un número racional directo
                Fraction(item)
            except ValueError:
                # Contiene expresiones o símbolos
                try:
                    expr = mvexpr_parser.parse(item)
                    p = P.as_poly(expr)
                    vars_ = P.real_variables(p)
                    if vars_:
                        return True, sorted(vars_)[0]
                except Exception:
                    pass
    return False, ""
