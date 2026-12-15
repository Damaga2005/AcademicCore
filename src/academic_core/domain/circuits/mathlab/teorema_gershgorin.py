# SPDX-License-Identifier: MIT
"""Teorema de gershgorin, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_gershgorin.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _validar_y_convertir_matriz,
)


def teorema_gershgorin(A: Any) -> ResultadoTeorema:
    """Calcula y delimita la localización espectral mediante los círculos de Gershgorin

    por filas y columnas, evaluando la dominancia diagonal e invertibilidad.
    """
    try:
        cuerpo = L.Racionales()
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo)
        if err or m != n:
            hipotesis = (
                HipotesisTeorema(
                    "Matriz cuadrada de orden n x n",
                    False,
                    err or f"Matriz rectangular {m}x{n}; Gershgorin requiere matriz cuadrada",
                ),
            )
            return ResultadoTeorema(
                teorema="Gershgorin",
                hipotesis=hipotesis,
                tesis="La matriz no es cuadrada; no es aplicable el Teorema de Gershgorin",
                pasos=(),
                datos={
                    "circulos_filas": [],
                    "circulos_columnas": [],
                    "cota_real_filas": (0, 0),
                    "diagonalmente_dominante": False,
                },
                sello="no_aplicable",
            )

        hipotesis = (
            HipotesisTeorema(
                "Matriz cuadrada de orden n x n",
                True,
                f"Matriz {n}x{n}",
            ),
            HipotesisTeorema(
                "Definición de discos en el plano complejo",
                True,
                f"{n} círculos por filas y {n} círculos por columnas",
            ),
        )

        pasos: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Inicio del Teorema de los Círculos de Gershgorin",
                antes=f"A ({n}x{n})",
                despues="Cálculo de centros diagonales y radios fuera de la diagonal",
                justificacion="Todo autovalor λ de A pertenece a la unión de discos D_i = {z : |z - A_ii| ≤ R_i}",
                regla="gershgorin.inicio",
            )
        ]

        circulos_filas = []
        dominante_filas = True
        for i in range(n):
            centro = M[i][i]
            radio = sum(abs(M[i][j]) for j in range(n) if j != i)
            intervalo = (centro - radio, centro + radio)
            if abs(centro) <= radio:
                dominante_filas = False
            circulos_filas.append({
                "fila": i,
                "centro": centro,
                "radio": radio,
                "intervalo_real": intervalo,
            })
            pasos.append(
                PasoMatricial(
                    titulo=f"Círculo de Gershgorin de la fila {i + 1}",
                    antes=f"A[{i + 1},{i + 1}] = {cuerpo.texto(centro)}",
                    despues=f"Centro = {cuerpo.texto(centro)}, Radio = {cuerpo.texto(radio)}",
                    justificacion=f"Radio R_{i + 1} = sum(|A[{i + 1}, k]| para k ≠ {i + 1}) = {cuerpo.texto(radio)}; Intervalo real [{cuerpo.texto(intervalo[0])}, {cuerpo.texto(intervalo[1])}]",
                    regla="gershgorin.fila",
                )
            )

        circulos_cols = []
        dominante_cols = True
        for j in range(n):
            centro = M[j][j]
            radio = sum(abs(M[i][j]) for i in range(n) if i != j)
            intervalo = (centro - radio, centro + radio)
            if abs(centro) <= radio:
                dominante_cols = False
            circulos_cols.append({
                "columna": j,
                "centro": centro,
                "radio": radio,
                "intervalo_real": intervalo,
            })
            pasos.append(
                PasoMatricial(
                    titulo=f"Círculo de Gershgorin de la columna {j + 1}",
                    antes=f"A[{j + 1},{j + 1}] = {cuerpo.texto(centro)} (transpuesta A^T)",
                    despues=f"Centro = {cuerpo.texto(centro)}, Radio = {cuerpo.texto(radio)}",
                    justificacion=f"Radio R'_{j + 1} = sum(|A[k, {j + 1}]| para k ≠ {j + 1}) = {cuerpo.texto(radio)}",
                    regla="gershgorin.columna",
                )
            )

        # Cota sobre el eje real
        min_real = min(c["intervalo_real"][0] for c in circulos_filas)
        max_real = max(c["intervalo_real"][1] for c in circulos_filas)
        es_dominante = dominante_filas or dominante_cols

        pasos.append(
            PasoMatricial(
                titulo="Análisis de dominancia diagonal y localización espectral",
                antes=f"Intervalo espectral real acotado: [{cuerpo.texto(min_real)}, {cuerpo.texto(max_real)}]",
                despues=f"Estrictamente diagonal dominante: {'Sí (0 ∉ espectro -> invertible)' if es_dominante else 'No'}",
                justificacion="Si la matriz es estrictamente dominante por filas o columnas, ningún círculo contiene el origen y la matriz es invertible",
                regla="gershgorin.dominancia",
            )
        )

        tesis = (
            f"Todo autovalor λ de A pertenece a la unión de los círculos de Gershgorin por filas y por columnas. "
            f"El espectro real queda acotado en [{cuerpo.texto(min_real)}, {cuerpo.texto(max_real)}]."
            + (" La matriz es estrictamente dominante diagonal, garantizando invertibilidad (det ≠ 0)." if es_dominante else "")
        )

        return ResultadoTeorema(
            teorema="Gershgorin",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "circulos_filas": circulos_filas,
                "circulos_columnas": circulos_cols,
                "cota_real_filas": (min_real, max_real),
                "diagonalmente_dominante": es_dominante,
            },
            sello="verificado",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Gershgorin",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución del Teorema de Gershgorin",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error al procesar el Teorema de Gershgorin",
            pasos=(),
            datos={
                "circulos_filas": [],
                "circulos_columnas": [],
                "cota_real_filas": (0, 0),
                "diagonalmente_dominante": False,
            },
            sello="invalido",
        )
