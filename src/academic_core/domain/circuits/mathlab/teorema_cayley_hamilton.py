# SPDX-License-Identifier: MIT
"""Teorema de cayley-hamilton, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_cayley_hamilton.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _formatear_matriz,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def teorema_cayley_hamilton(A: Any, K: Any = None) -> ResultadoTeorema:
    """Demuestra y aplica el Teorema de Cayley-Hamilton vía Faddeev-LeVerrier.

    Comprueba que toda matriz cuadrada anula su polinomio característico p(A) = 0
    y calcula su inversa analítica si c_n ≠ 0.
    """
    try:
        cuerpo = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo)
        if err or m != n:
            hipotesis = (
                HipotesisTeorema(
                    "Matriz cuadrada de orden n x n",
                    False,
                    err or f"Matriz rectangular {m}x{n}; Cayley-Hamilton requiere matriz cuadrada",
                ),
            )
            return ResultadoTeorema(
                teorema="Cayley-Hamilton",
                hipotesis=hipotesis,
                tesis="La matriz no es cuadrada; no es aplicable el Teorema de Cayley-Hamilton",
                pasos=(),
                datos={"c_k": [], "p_A": None, "es_cero": False, "invertible": False, "inversa": None},
                sello="no_aplicable",
            )

        hipotesis = (
            HipotesisTeorema(
                "Matriz cuadrada de orden n x n",
                True,
                f"Matriz de dimensión {n}x{n} sobre {cuerpo.nombre}",
            ),
            HipotesisTeorema(
                "Existencia de polinomio característico mónico p(λ)",
                True,
                f"Algoritmo de Faddeev-LeVerrier en {n} iteraciones exactas",
            ),
        )

        pasos: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Inicio del algoritmo de Faddeev-LeVerrier",
                antes=f"A ({n}x{n}), M_0 = I_{n}",
                despues="Construcción recurrente de coeficientes c_k y matrices auxiliares M_k",
                justificacion="A_k = A · M_{k-1}, c_k = -tr(A_k)/k, M_k = A_k + c_k · I",
                regla="faddeev.inicio",
            )
        ]

        # Identidad inicial
        I_n = [[cuerpo.uno() if i == j else cuerpo.cero() for j in range(n)] for i in range(n)]
        c_k: list[Any] = []
        M_k = [list(f) for f in I_n]
        M_previas: list[list[list]] = [M_k]

        for k in range(1, n + 1):
            A_k = L.producto(M, M_k, cuerpo)
            tr_Ak = sum(A_k[i][i] for i in range(n))
            c_val = cuerpo.mul(cuerpo.inv(cuerpo.de(-k)), tr_Ak)
            c_k.append(c_val)

            M_next = [
                [cuerpo.suma(A_k[i][j], c_val if i == j else cuerpo.cero()) for j in range(n)]
                for i in range(n)
            ]
            M_previas.append(M_next)
            M_k = M_next

            pasos.append(
                PasoMatricial(
                    titulo=f"Paso {k} de Faddeev-LeVerrier",
                    antes=f"tr(A_{k}) = {cuerpo.texto(tr_Ak)}",
                    despues=f"c_{k} = {cuerpo.texto(c_val)}",
                    justificacion=f"c_{k} = -tr(A · M_{k - 1}) / {k}; M_{k} = A_{k} + c_{k}·I",
                    regla="faddeev.paso",
                )
            )

        # Matriz nula M_n de Faddeev-LeVerrier
        M_n = M_k
        es_M_n_cero = all(cuerpo.es_cero(M_n[i][j]) for i in range(n) for j in range(n))

        # -------------------------------------------------------------
        # Evaluación matricial explícita término a término p(A)
        # p(A) = A^n + c_1 A^{n-1} + ... + c_n I_n = 0_{n x n}
        # -------------------------------------------------------------
        # Cálculo de potencias explícitas A^0, A^1, ..., A^n
        potencias_A: list[list[list]] = [I_n]
        A_actual = [list(f) for f in I_n]
        for p_idx in range(1, n + 1):
            A_actual = L.producto(A_actual, M, cuerpo)
            potencias_A.append(A_actual)

        # Coeficientes para potencias descendentes: a_n = 1, a_{n-1} = c_1, ..., a_0 = c_n
        S_suma = [[cuerpo.cero() for _ in range(n)] for _ in range(n)]

        for d in range(n, -1, -1):
            coef_d = cuerpo.uno() if d == n else c_k[n - 1 - d]
            A_d = potencias_A[d]
            T_d = [
                [cuerpo.mul(coef_d, A_d[i][j]) for j in range(n)]
                for i in range(n)
            ]
            for i in range(n):
                for j in range(n):
                    S_suma[i][j] = cuerpo.suma(S_suma[i][j], T_d[i][j])

            pasos.append(
                PasoMatricial(
                    titulo=f"Término de potencia A^{d}: ({cuerpo.texto(coef_d)}) · A^{d}",
                    antes=f"A^{d} = {_formatear_matriz(A_d, cuerpo)}",
                    despues=f"T_{d} = {_formatear_matriz(T_d, cuerpo)}",
                    justificacion=f"Escalado de la potencia matricial A^{d} por el coeficiente correspondiente {cuerpo.texto(coef_d)}",
                    regla="cayley_hamilton.termino",
                )
            )

        p_A = S_suma
        es_p_A_cero = all(cuerpo.es_cero(p_A[i][j]) for i in range(n) for j in range(n))

        pasos.append(
            PasoMatricial(
                titulo="Suma matricial explícita p(A) = A^n + c_1 A^{n-1} + ... + c_n I",
                antes=f"p(λ) = λ^{n} + " + " + ".join(f"({cuerpo.texto(c_k[idx])})·λ^{n - 1 - idx}" for idx in range(n)),
                despues=f"p(A) = {_formatear_matriz(p_A, cuerpo)}",
                justificacion=(
                    "Suma acumulada término a término de todas las potencias ponderadas: "
                    + ("p(A) = 0_nxn comprobado" if es_p_A_cero else "p(A) ≠ 0_nxn: la comprobación falla")
                ),
                regla="cayley_hamilton.suma_explicita",
            )
        )

        c_n = c_k[-1]
        invertible = not cuerpo.es_cero(c_n)
        inversa = None
        es_inv_valida = True

        if invertible:
            # A^-1 = -(1 / c_n) · M_{n-1}
            M_nm1 = M_previas[n - 1]
            factor_inv = cuerpo.inv(cuerpo.resta(cuerpo.cero(), c_n))
            inversa = [
                [cuerpo.mul(factor_inv, M_nm1[i][j]) for j in range(n)]
                for i in range(n)
            ]
            # Verificación del segundo camino: A · A^-1 = I
            prod_verif = L.producto(M, inversa, cuerpo)
            es_inv_valida = all(cuerpo.igual(prod_verif[i][j], I_n[i][j]) for i in range(n) for j in range(n))
            pasos.append(
                PasoMatricial(
                    titulo="Cálculo de la inversa mediante Cayley-Hamilton",
                    antes=f"c_{n} = {cuerpo.texto(c_n)} ≠ 0",
                    despues=f"A^-1 = -(1/c_{n}) · M_{n - 1} = {_formatear_matriz(inversa, cuerpo)}",
                    justificacion=f"Despeje algebraico de A en la ecuación característica; verificación A · A^-1 = I ({'exitosa' if es_inv_valida else 'fallida'})",
                    regla="cayley_hamilton.inversa",
                )
            )
        else:
            pasos.append(
                PasoMatricial(
                    titulo="Matriz singular detectada",
                    antes=f"c_{n} = 0",
                    despues="La matriz A no es invertible",
                    justificacion="det(A) = (-1)^n · c_n = 0; no existe A^-1",
                    regla="cayley_hamilton.singular",
                )
            )

        tesis = (
            (f"La matriz A satisface su propia ecuación característica: p(A) = 0_{n}x{n}. "
             if es_p_A_cero else
             f"La evaluación explícita da p(A) ≠ 0_{n}x{n}: la comprobación no se sostiene. ")
            + (f"Es invertible con A^-1 calculada vía M_{n - 1}." if invertible else "Es singular (det = 0).")
        )

        return ResultadoTeorema(
            teorema="Cayley-Hamilton",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "c_k": c_k,
                "p_A": p_A,
                "es_cero": es_M_n_cero and es_p_A_cero,
                "invertible": invertible,
                "inversa": inversa,
            },
            sello="verificado" if (es_M_n_cero and es_p_A_cero and es_inv_valida) else "fallo_verificacion",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Cayley-Hamilton",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución de Cayley-Hamilton",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error al procesar el Teorema de Cayley-Hamilton",
            pasos=(),
            datos={"c_k": [], "p_A": None, "es_cero": False, "invertible": False, "inversa": None},
            sello="invalido",
        )


# ============================================================================
# 3. TEOREMA DE DIAGONALIZACIÓN
# ============================================================================


def _evaluar_polinomio_matricial(p_coefs: list[Fraction], M: list[list[Fraction]], cuerpo: L.Cuerpo) -> list[list[Fraction]]:
    """Evalúa p(A) = sum(c_k * A^k) para coeficientes en orden ascendente."""
    n = len(M)
    I = [[cuerpo.uno() if i == j else cuerpo.cero() for j in range(n)] for i in range(n)]
    res = [[cuerpo.cero() for _ in range(n)] for _ in range(n)]
    A_pow = [list(f) for f in I]
    for c in p_coefs:
        if not cuerpo.es_cero(c):
            for i in range(n):
                for j in range(n):
                    res[i][j] = cuerpo.suma(res[i][j], cuerpo.mul(c, A_pow[i][j]))
        A_pow = L.producto(A_pow, M, cuerpo)
    return res
