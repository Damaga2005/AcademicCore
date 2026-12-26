# SPDX-License-Identifier: MIT
"""Gram-schmidt matricial, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: gram_schmidt.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import (
    PasoMatricial,
    ResultadoMatricial,
    _convertir_elemento,
    _dot,
    _resolver_cuerpo,
)


def _sub(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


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
                justificacion="u₁ = v₁, y a cada vector vᵢ se le resta (⟨vᵢ, uⱼ⟩ / ⟨uⱼ, uⱼ⟩)·uⱼ por cada uⱼ anterior",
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
                        antes="El primero se queda como está",
                        despues=f"u₁ = ({', '.join(cuerpo_obj.texto(x) for x in u_i)})",
                        justificacion="no hay ninguno antes al que quitarle nada",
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
                            f"la de u{_sub(j + 1)}, con coeficiente {cuerpo_obj.texto(coef)}"
                        )
                U.append(u_i)
                pasos.append(
                    PasoMatricial(
                        titulo=f"Ortogonalización del vector u_{i + 1}",
                        antes=f"v{_sub(i + 1)} = ({', '.join(cuerpo_obj.texto(x) for x in V[i])})",
                        despues=f"u{_sub(i + 1)} = ({', '.join(cuerpo_obj.texto(x) for x in u_i)})",
                        justificacion="se le quitan sus proyecciones sobre los anteriores: "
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
                    antes="El producto escalar de cada dos vectores distintos",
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
