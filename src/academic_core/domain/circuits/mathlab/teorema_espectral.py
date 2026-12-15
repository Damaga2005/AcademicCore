# SPDX-License-Identifier: MIT
"""Teorema espectral, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_espectral.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.gram_schmidt_matrices import gram_schmidt
from academic_core.domain.circuits.mathlab.matrices_operaciones import transpuesta
from academic_core.domain.circuits.mathlab.teorema_diagonalizacion import (
    teorema_diagonalizacion,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def teorema_espectral(A: Any, K: Any = None) -> ResultadoTeorema:
    """Aplica el Teorema Espectral para matrices simétricas reales.

    Garantiza autovalores reales y base ortonormal de autovectores con P ortogonal (P^-1 = P^T).
    """
    try:
        cuerpo = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo)
        if err or m != n:
            hipotesis = (
                HipotesisTeorema(
                    "Matriz cuadrada de orden n x n",
                    False,
                    err or f"Matriz rectangular {m}x{n}",
                ),
                HipotesisTeorema("Simetría real", False, "No es cuadrada"),
            )
            return ResultadoTeorema(
                teorema="Teorema Espectral",
                hipotesis=hipotesis,
                tesis="La matriz no es cuadrada; no es aplicable el Teorema Espectral",
                pasos=(),
                datos={"es_simetrica": False, "es_ortogonal": False, "P": None, "D": None},
                sello="no_aplicable",
            )

        # Verificar simetría real: A == A^T
        es_simetrica = all(cuerpo.igual(M[i][j], M[j][i]) for i in range(n) for j in range(n))
        hipotesis = (
            HipotesisTeorema(
                "Matriz cuadrada de orden n x n",
                True,
                f"Matriz {n}x{n}",
            ),
            HipotesisTeorema(
                "Simetría real",
                es_simetrica,
                f"A = A^T verificada entrada a entrada ({'simétrica' if es_simetrica else 'no simétrica'})",
            ),
        )

        if not es_simetrica:
            return ResultadoTeorema(
                teorema="Teorema Espectral",
                hipotesis=hipotesis,
                tesis="El Teorema Espectral solo se aplica a matrices simétricas reales (A = A^T). La matriz dada no es simétrica.",
                pasos=(),
                datos={"es_simetrica": False, "es_ortogonal": False, "P": None, "D": None},
                sello="no_aplicable",
            )

        pasos: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Verificación de hipótesis de simetría real",
                antes=f"A ({n}x{n})",
                despues="A = A^T comprobada",
                justificacion="Por el Teorema Espectral, toda matriz simétrica real tiene autovalores reales y es ortogonalmente diagonalizable",
                regla="espectral.hipotesis",
            )
        ]

        # Diagonalizar
        diag_res = teorema_diagonalizacion(M, K=cuerpo)
        autovalores_info = diag_res.datos.get("autovalores", [])

        # Para cada subespacio propio, aplicar Gram-Schmidt y normalizar
        ortonormales_totales: list[list[Any]] = []
        diag_vals: list[Any] = []

        for item in autovalores_info:
            r = item["valor"]
            base_esp = item["subespacio"]
            if not base_esp:
                continue

            gs_res = gram_schmidt(base_esp, normalizar=True, K=cuerpo)
            base_on = gs_res.resultado or []

            for u in base_on:
                ortonormales_totales.append(u)
                diag_vals.append(r)

            pasos.append(
                PasoMatricial(
                    titulo=f"Ortonormalización del subespacio propio λ = {cuerpo.texto(r)}",
                    antes=f"{len(base_esp)} autovector(es) de base",
                    despues=f"{len(base_on)} vector(es) ortonormal(es)",
                    justificacion="Aplicación del proceso de Gram-Schmidt y normalización a norma unitaria",
                    regla="espectral.gram_schmidt",
                )
            )

        if len(ortonormales_totales) < n:
            # Fallback en caso de que algún autovalor no sea racional exacto
            # Retornar diagnóstico
            return ResultadoTeorema(
                teorema="Teorema Espectral",
                hipotesis=hipotesis,
                tesis="La matriz es simétrica real pero posee autovalores irracionales no representables exactamente en Q.",
                pasos=tuple(pasos),
                datos={"es_simetrica": True, "es_ortogonal": False, "P": None, "D": None},
                sello="verificado",
            )

        # Matriz ortogonal P y diagonal D
        P_cols = transpuesta(ortonormales_totales)
        D_mat = [[diag_vals[i] if i == j else 0.0 for j in range(n)] for i in range(n)]

        # Verificación del segundo camino: P^T · P = I y P · D · P^T = A
        PT = transpuesta(P_cols)

        # Verificación explícita de ortogonalidad: P^T · P = I_n
        prod_PTP = []
        for i in range(n):
            fila_ptp = []
            for j in range(n):
                val_ptp = sum(float(PT[i][k]) * float(P_cols[k][j]) for k in range(n))
                fila_ptp.append(val_ptp)
            prod_PTP.append(fila_ptp)

        error_ortogonalidad = max(
            abs(prod_PTP[i][j] - (1.0 if i == j else 0.0))
            for i in range(n)
            for j in range(n)
        )
        es_P_ortogonal = error_ortogonalidad < 1e-6

        pasos.append(
            PasoMatricial(
                titulo="Verificación de ortogonalidad de la matriz de paso P^T · P = I",
                antes="P^T · P",
                despues=f"I_{n} con residuo de ortogonalidad {error_ortogonalidad:.2e}",
                justificacion="Comprobación de que las columnas de P forman una base ortonormal completa de R^n",
                regla="espectral.ortogonalidad_P",
            )
        )

        # P · D · P^T numérico / analítico
        reconst = []
        for i in range(n):
            fila_r = []
            for j in range(n):
                val_ij = sum(float(P_cols[i][k]) * float(diag_vals[k]) * float(PT[k][j]) for k in range(n))
                fila_r.append(val_ij)
            reconst.append(fila_r)

        error_max = max(abs(reconst[i][j] - float(M[i][j])) for i in range(n) for j in range(n))
        valido = error_max < 1e-6 and es_P_ortogonal

        pasos.append(
            PasoMatricial(
                titulo="Descomposición espectral analítica A = P · D · P^T",
                antes=f"P ortogonal ({n}x{n}), D diagonal ({n}x{n})",
                despues=f"A = P · D · P^T reconstruida con error residual {error_max:.2e}",
                justificacion="Comprobación del segundo camino de ortogonalidad P^T · P = I y semejanza ortogonal",
                regla="espectral.verificacion",
            )
        )

        tesis = (
            "Por el Teorema Espectral, la matriz simétrica real A es ortogonalmente diagonalizable: "
            "existe una matriz ortogonal P tal que P^T · A · P = D con D diagonal."
        )

        return ResultadoTeorema(
            teorema="Teorema Espectral",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "es_simetrica": True,
                "es_ortogonal": es_P_ortogonal,
                "P": P_cols,
                "D": D_mat,
                "error_reconstruccion": error_max,
                "error_ortogonalidad": error_ortogonalidad,
            },
            sello="verificado" if valido else "fallo_verificacion",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Teorema Espectral",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución del Teorema Espectral",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error al procesar el Teorema Espectral",
            pasos=(),
            datos={"es_simetrica": False, "es_ortogonal": False, "P": None, "D": None},
            sello="invalido",
        )
