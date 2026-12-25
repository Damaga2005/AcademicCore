# SPDX-License-Identifier: MIT
"""Cambio de base, nucleo, imagen y antiimagen, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_cambio_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: cambio_base_coords, matriz_en_base, aplicacion_desde_base, nucleo_imagen, antiimagen.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.espacios_base import (
    _K,
    _a_matriz,
    _error,
    _fracs,
)
from academic_core.domain.circuits.mathlab.espacios_bases import base_de, coordenadas
from academic_core.domain.circuits.mathlab.trace import Trace


def _K_rango(B) -> int:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    return L.rango(_a_matriz(B), _K())


def cambio_base_coords(c1, B1, B2, trace: Trace | None = None) -> list[Fraction]:
    """Coordenadas en B1 → coordenadas en B2 pasando por la canónica."""
    trace = trace if trace is not None else Trace()
    B1, B2 = _fracs(B1), _fracs(B2)
    c1 = [Fraction(str(x)) for x in c1]
    for cual, B in (("primera", B1), ("segunda", B2)):
        if B and all(len(b) == len(B) for b in B) and _K_rango(B) < len(B):
            raise _error("NOT_A_BASE", f"los vectores de la {cual} base son linealmente dependientes: no forman una base")
    if not (len(B1) == len(B2) and all(len(b) == len(B1) for b in B1 + B2)
            and len(c1) == len(B1)):
        raise _error("BAD_INPUT", "bases cuadradas del mismo tamaño que las coords")
    v = [sum(B1[j][i] * c1[j] for j in range(len(B1))) for i in range(len(B1[0]))]
    trace.regla("espacios.por_canonica", "v en canónicas = B1·c1",
                why="se pasa por la base canónica: es el camino que no falla")
    c2 = coordenadas(v, B2, trace)
    if [sum(B2[j][i] * c2[j] for j in range(len(B2))) for i in range(len(B2[0]))] != v:
        raise _error("INTERNAL", "el cambio de base no reconstruye el vector")
    trace.verificacion("espacios.cambio_sub", "B2·c2 = v comprobado")
    return c2


def matriz_en_base(A, P, trace: Trace | None = None) -> list[list[Fraction]]:
    """P⁻¹·A·P con la traza y el determinante preservados (verificado)."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    A, P = _fracs(A), _fracs(P)
    n = len(A)
    if any(len(f) != n for f in A + P) or len(P) != n:
        raise _error("BAD_INPUT", "matriz y base cuadradas del mismo tamaño")
    K = _K()
    try:
        inv = L.inversa(_a_matriz(P), K, trace)
    except Exception as exc:
        raise _error("NOT_A_BASE", f"las columnas no forman base ({exc})") from None
    B = L.producto(L.producto([[Fraction(x) for x in fila] for fila in inv],
                               [[Fraction(x) for x in fila] for fila in A], K),
                   [[Fraction(x) for x in fila] for fila in P], K)
    B = [[Fraction(x) for x in fila] for fila in B]
    trace.regla("espacios.matriz_base", "B = P⁻¹·A·P",
                why="cambio de base en un endomorfismo: coordenadas nuevas a ambos lados")
    if sum(B[i][i] for i in range(n)) != sum(A[i][i] for i in range(n)):
        raise _error("INTERNAL", "la traza no se preserva")
    if L.determinante(_a_matriz(B), K) != L.determinante(_a_matriz(A), K):
        raise _error("INTERNAL", "el determinante no se preserva")
    trace.verificacion("espacios.semejanza", "traza y determinante iguales")
    return B


def aplicacion_desde_base(imagenes, B=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz canónica de f dada por las imágenes de una base (canónica si no se da)."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    F = _fracs(imagenes)
    if B is None:
        M = [[F[j][i] for j in range(len(F))] for i in range(len(F[0]))]
        trace.regla("espacios.aplicacion", "columnas = imágenes de la canónica",
                    why="f(eⱼ) es la columna j en bases canónicas")
        return M
    B = _fracs(B)
    K = _K()
    try:
        inv = L.inversa(_a_matriz(B), K, trace)
    except Exception as exc:
        raise _error("NOT_A_BASE", f"el dominio no es base ({exc})") from None
    Fcol = [[F[j][i] for j in range(len(F))] for i in range(len(F[0]))]
    M = L.producto([[Fraction(x) for x in fila] for fila in Fcol],
                   [[Fraction(x) for x in fila] for fila in inv], K)
    M = [[Fraction(x) for x in fila] for fila in M]
    trace.regla("espacios.aplicacion_base", "M = F·B⁻¹",
                why="imagen por coordenadas en la base del dominio")
    for b, fb in zip(B, F):
        col = [sum(M[i][j] * b[j] for j in range(len(b))) for i in range(len(M))]
        if col != [Fraction(x) for x in fb]:
            raise _error("INTERNAL", "M no lleva un vector de la base a su imagen")
    trace.verificacion("espacios.aplic_sub", "M·b = f(b) en cada vector de la base")
    return M


def nucleo_imagen(M, trace: Trace | None = None):
    """Núcleo, imagen (columnas independientes) y rango, con rango-nulidad."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    m, n = len(M), len(M[0])
    ker = [[Fraction(x) for x in u] for u in L.nucleo(_a_matriz(M), _K(), trace)]
    cols = [[M[i][j] for i in range(m)] for j in range(n)]
    ima, rango = base_de(cols, trace)
    if rango + len(ker) != n:
        raise _error("INTERNAL", "rango + dim Ker ≠ nº columnas")
    for k in ker:
        if [sum(M[i][j] * k[j] for j in range(n)) for i in range(m)] != [Fraction(0)] * m:
            raise _error("INTERNAL", "un vector del núcleo no se anula")
    trace.verificacion("espacios.rango_nulidad", f"{rango} + {len(ker)} = {n}")
    return ker, ima, rango


def antiimagen(M, w, trace: Trace | None = None):
    """Una anti-imagen particular más el núcleo; incompatible, con su motivo."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    w = [Fraction(str(x)) for x in w]
    if len(w) != len(M):
        raise _error("BAD_INPUT", "el vector no vive en el codominio")
    K = _K()
    sistema = L.resolver_sistema(_a_matriz(M), [K.de(x) for x in w], K, trace)
    if sistema.particular is None:
        raise _error("NO_PREIMAGE", f"({', '.join(map(str, w))}) no es imagen de ningún vector: el sistema es incompatible")
    p = [Fraction(x) for x in sistema.particular]
    ker, _, _ = nucleo_imagen(M, trace)
    if [sum(M[i][j] * p[j] for j in range(len(p))) for i in range(len(M))] != w:
        raise _error("INTERNAL", "la particular no cumple M·x = w")
    trace.regla("espacios.antiimagen", "particular + Ker",
                why="todas las anti-imágenes difieren en el núcleo")
    trace.verificacion("espacios.anti_sub", "M·p = w sustituido")
    return p, ker
