# SPDX-License-Identifier: MIT
"""Teorema de diagonalizacion, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_diagonalizacion.
"""

from __future__ import annotations

import itertools
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import polinomios_una_variable as polys
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.matrices_operaciones import transpuesta
from academic_core.domain.circuits.mathlab.teorema_cayley_hamilton import (
    _evaluar_polinomio_matricial,
    teorema_cayley_hamilton,
)
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _formatear_matriz,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def teorema_diagonalizacion(A: Any, K: Any = None) -> ResultadoTeorema:
    """Determina si A es diagonalizable analíticamente, calculando autovalores, autovectores,

    matriz de paso P, matriz diagonal D, o identificando defecto y polinomio mínimo si no lo es.
    """
    try:
        cuerpo = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo)
        if err or m != n:
            hipotesis = (
                HipotesisTeorema(
                    "Matriz cuadrada de orden n x n",
                    False,
                    err or f"Matriz rectangular {m}x{n}; la diagonalización requiere matriz cuadrada",
                ),
            )
            return ResultadoTeorema(
                teorema="Diagonalización",
                hipotesis=hipotesis,
                tesis="La matriz no es cuadrada; no es aplicable la diagonalización",
                pasos=(),
                datos={"diagonalizable": False, "autovalores": [], "P": None, "D": None, "P_inv": None},
                sello="no_aplicable",
            )

        pasos: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Inicio del estudio de diagonalización",
                antes=f"Matriz A ({n}x{n}) sobre {cuerpo.nombre}",
                despues="Cálculo del polinomio característico p(λ) y autovalores",
                justificacion="A es diagonalizable ssi el espectro escinde y m_g(λ) = m_a(λ) para todo autovalor",
                regla="diagonalizacion.inicio",
            )
        ]

        # 1. Polinomio característico vía Cayley-Hamilton / Faddeev-LeVerrier
        ch_res = teorema_cayley_hamilton(M, K=cuerpo)
        c_k = ch_res.datos.get("c_k", [])
        # Coeficientes en orden ascendente: c_n, c_{n-1}, ..., c_1, 1
        p_ascendente = list(reversed(c_k)) + [cuerpo.uno()]

        # 2. Búsqueda de autovalores racionales
        raices_q = polys.raices_racionales(p_ascendente)
        autovalores_info: list[dict[str, Any]] = []
        suma_ma = 0
        suma_mg = 0
        es_diagonalizable = True
        defectos: dict[Fraction, int] = {}
        todos_autovectores: list[list] = []
        diag_elementos: list[Any] = []

        for r in raices_q:
            # Multiplicidad algebraica
            ma = 0
            temp_p = list(p_ascendente)
            while len(temp_p) > 1 and polys.evaluar(temp_p, r) == 0:
                temp_p = polys.dividir_por_lineal(temp_p, r).cociente
                ma += 1
            suma_ma += ma

            # Subespacio propio: ker(A - r · I)
            A_menos_rI = [
                [cuerpo.resta(M[i][j], r if i == j else cuerpo.cero()) for j in range(n)]
                for i in range(n)
            ]
            base_E = L.nucleo(A_menos_rI, cuerpo)
            mg = len(base_E)
            suma_mg += mg

            autovalores_info.append({
                "valor": r,
                "m_a": ma,
                "m_g": mg,
                "subespacio": base_E,
            })

            pasos.append(
                PasoMatricial(
                    titulo=f"Autovalor λ = {cuerpo.texto(r)}",
                    antes=f"E_λ = ker(A - ({cuerpo.texto(r)})·I)",
                    despues=f"m_a = {ma}, m_g = {mg}, base dim = {mg}",
                    justificacion="Base del subespacio propio obtenida por eliminación del núcleo homogéneo",
                    regla="diagonalizacion.subespacio",
                )
            )

            if mg < ma:
                es_diagonalizable = False
                defectos[r] = ma - mg

            for v in base_E:
                todos_autovectores.append(v)
                diag_elementos.append(r)

        escinde_completamente = (suma_ma == n)

        hipotesis = (
            HipotesisTeorema(
                "Matriz cuadrada de orden n x n",
                True,
                f"Matriz {n}x{n}",
            ),
            HipotesisTeorema(
                "Polinomio característico escinde en el cuerpo",
                escinde_completamente,
                f"Suma de multiplicidades algebraicas en {cuerpo.nombre}: {suma_ma} (esperado {n})",
            ),
            HipotesisTeorema(
                "Multiplicidad algebraica igual a multiplicidad geométrica",
                es_diagonalizable and escinde_completamente,
                f"Suma geométrica = {suma_mg}, suma algebraica = {suma_ma}",
            ),
        )

        if escinde_completamente and es_diagonalizable:
            # Construir matriz de paso P (columnas = autovectores) y D diagonal
            P_mat = transpuesta(todos_autovectores)
            D_mat = [[diag_elementos[i] if i == j else cuerpo.cero() for j in range(n)] for i in range(n)]
            P_inv = L.inversa(P_mat, cuerpo)

            # Verificación del segundo camino: P · D · P^-1 = A
            PD = L.producto(P_mat, D_mat, cuerpo)
            PDP_inv = L.producto(PD, P_inv, cuerpo)
            coincide = all(cuerpo.igual(PDP_inv[i][j], M[i][j]) for i in range(n) for j in range(n))

            pasos.append(
                PasoMatricial(
                    titulo="Construcción de matriz de paso P y matriz diagonal D",
                    antes=f"Base de {n} autovectores linealmente independientes",
                    despues=f"P = {_formatear_matriz(P_mat, cuerpo)}, D = {_formatear_matriz(D_mat, cuerpo)}",
                    justificacion="P contiene en columnas los autovectores y D los autovalores correspondientes",
                    regla="diagonalizacion.descomposicion",
                )
            )
            pasos.append(
                PasoMatricial(
                    titulo="Verificación de la factorización P · D · P^-1 = A",
                    antes="P · D · P^-1",
                    despues=f"A = {_formatear_matriz(M, cuerpo)}",
                    justificacion=f"Comprobación exacta de similitud diagonal ({'conforme' if coincide else 'discrepancia'})",
                    regla="diagonalizacion.verificacion",
                )
            )

            tesis = (
                f"La matriz A es diagonalizable en {cuerpo.nombre}: todos sus autovalores escinden "
                f"y sus multiplicidades algebraicas y geométricas coinciden. Existe P regular tal que P^-1 · A · P = D."
            )

            return ResultadoTeorema(
                teorema="Diagonalización",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={
                    "diagonalizable": True,
                    "autovalores": autovalores_info,
                    "P": P_mat,
                    "D": D_mat,
                    "P_inv": P_inv,
                },
                sello="verificado" if coincide else "fallo_verificacion",
            )
        else:
            # Matriz no diagonalizable: calcular defecto y polinomio mínimo
            # Polinomio mínimo m(λ): mónico de menor grado tal que m(A) = 0
            # Candidatos divisores de p(λ) que contienen todas las raíces distintas
            polinomio_minimo = None
            if raices_q:
                # Probar potencias (d_1, ..., d_k) con 1 <= d_i <= ma_i en orden creciente de suma
                rangos_d = [range(1, autovalores_info[i]["m_a"] + 1) for i in range(len(raices_q))]
                candidatos = list(itertools.product(*rangos_d))
                candidatos.sort(key=sum)

                for tupla_d in candidatos:
                    # Construir polinomio mónico producto de (λ - r_i)^d_i
                    q = [cuerpo.uno()]
                    for i, r_val in enumerate(raices_q):
                        for _ in range(tupla_d[i]):
                            q = polys.multiplicar(q, [-r_val, cuerpo.uno()])
                    # Evaluar q(A)
                    q_A = _evaluar_polinomio_matricial(q, M, cuerpo)
                    if all(cuerpo.es_cero(q_A[r_idx][c_idx]) for r_idx in range(n) for c_idx in range(n)):
                        polinomio_minimo = q
                        break

            if polinomio_minimo is None:
                polinomio_minimo = p_ascendente

            pasos.append(
                PasoMatricial(
                    titulo="Identificación de defecto geométrico y polinomio mínimo",
                    antes=f"Defectos: {defectos if defectos else 'espectro no escindido'}",
                    despues=f"Polinomio mínimo m(λ) = {polys.representar(polinomio_minimo, 'λ')}",
                    justificacion="El polinomio mínimo es el anulador mónico de menor grado que comparte los factores irreducibles de p(λ)",
                    regla="diagonalizacion.polinomio_minimo",
                )
            )

            razon = "el polinomio característico no escinde completamente en el cuerpo" if not escinde_completamente else "existen autovalores defectuosos donde m_g(λ) < m_a(λ)"
            tesis = f"La matriz no es diagonalizable en {cuerpo.nombre} puesto que {razon}."

            return ResultadoTeorema(
                teorema="Diagonalización",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos),
                datos={
                    "diagonalizable": False,
                    "autovalores": autovalores_info,
                    "defecto_geometrico": defectos,
                    "polinomio_minimo": polinomio_minimo,
                    "P": None,
                    "D": None,
                    "P_inv": None,
                },
                sello="verificado",
            )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Diagonalización",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución de diagonalización",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error al procesar el Teorema de Diagonalización",
            pasos=(),
            datos={"diagonalizable": False, "autovalores": [], "P": None, "D": None, "P_inv": None},
            sello="invalido",
        )
