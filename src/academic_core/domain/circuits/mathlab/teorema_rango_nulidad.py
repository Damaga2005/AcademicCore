# SPDX-License-Identifier: MIT
"""Teorema del rango y la nulidad, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_rango_nulidad.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def teorema_rango_nulidad(A: Any, K: Any = None) -> ResultadoTeorema:
    """Demuestra y aplica el Teorema del Rango-Nulidad (Sylvester) para aplicaciones lineales m x n:

    dim(V) = rg(A) + null(A) = n, generando bases para Col(A) y ker(A).
    """
    try:
        cuerpo = _resolver_cuerpo(K)
        M, m, n, err = _validar_y_convertir_matriz(A, cuerpo)
        if err:
            hipotesis = (
                HipotesisTeorema(
                    "Aplicación lineal T: K^n -> K^m representada por matriz",
                    False,
                    err,
                ),
            )
            return ResultadoTeorema(
                teorema="Rango-Nulidad",
                hipotesis=hipotesis,
                tesis="Matriz no válida para el Teorema del Rango-Nulidad",
                pasos=(),
                datos={
                    "rango": 0,
                    "nulidad": 0,
                    "dimension_dominio": 0,
                    "dimension_codominio": 0,
                    "suma_verificada": False,
                    "base_col": [],
                    "base_nucleo": [],
                },
                sello="invalido",
            )

        hipotesis = (
            HipotesisTeorema(
                "Aplicación lineal T: K^n -> K^m representada por matriz",
                True,
                f"Matriz de orden {m}x{n} sobre {cuerpo.nombre}; espacio de partida V de dimensión n = {n}",
            ),
            HipotesisTeorema(
                "Espacio vectorial de partida de dimensión finita",
                True,
                f"dim(V) = {n}",
            ),
        )

        pasos: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Inicio del Teorema del Rango-Nulidad (Sylvester)",
                antes=f"A ({m}x{n}) representa T: K^{n} -> K^{m}",
                despues=f"dim(Dominio) = {n}, dim(Codominio) = {m}",
                justificacion="El Teorema de Sylvester establece que dim(V) = dim(Im(T)) + dim(ker(T))",
                regla="rango_nulidad.inicio",
            )
        ]

        # 1. Rango y columnas pivote (Base de Col(A))
        esc = L.escalonar(M, cuerpo)
        r = esc.rango
        pivotes = esc.pivotes
        base_col = [[M[i][col] for i in range(m)] for col in pivotes]

        pasos.append(
            PasoMatricial(
                titulo="Cálculo del rango y base del espacio columna Col(A)",
                antes=f"Columnas pivote en índices: {list(pivotes)}",
                despues=f"rg(A) = dim(Col(A)) = {r}",
                justificacion="Las columnas de A correspondientes a los pivotes de la forma escalonada reducida forman una base de Col(A)",
                regla="rango_nulidad.col",
            )
        )

        # 2. Núcleo y nulidad (Base de ker(A))
        base_ker = L.nucleo(M, cuerpo)
        nu = len(base_ker)

        pasos.append(
            PasoMatricial(
                titulo="Cálculo de la nulidad y base del núcleo ker(A)",
                antes="Ecuación homogénea A · v = 0",
                despues=f"nulidad(A) = dim(ker(A)) = {nu}",
                justificacion=f"{n} variables - {r} variables principales = {nu} variables libres en la solución general",
                regla="rango_nulidad.ker",
            )
        )

        # 3. Demostración formal de Sylvester
        suma_valida = (r + nu == n)

        pasos.append(
            PasoMatricial(
                titulo="Demostración de la igualdad de Sylvester",
                antes=f"rg(A) + null(A) = {r} + {nu}",
                despues=f"{r + nu} = {n} = dim(Dominio)",
                justificacion="Se cumple exactamente el teorema del rango y la nulidad",
                regla="rango_nulidad.demostracion",
            )
        )

        # 4. Segundo camino de verificación: A · v = 0 para cada v en base_ker
        verif_ker = all(
            all(cuerpo.igual(sum(M[i][j] * v[j] for j in range(n)), cuerpo.cero()) for i in range(m))
            for v in base_ker
        )

        tesis = (
            f"Por el Teorema del Rango-Nulidad (Sylvester): rg(A) + dim(ker(A)) = dim(V) = n. "
            f"Aquí: {r} + {nu} = {n}."
        )

        return ResultadoTeorema(
            teorema="Rango-Nulidad",
            hipotesis=hipotesis,
            tesis=tesis,
            pasos=tuple(pasos),
            datos={
                "rango": r,
                "nulidad": nu,
                "dimension_dominio": n,
                "dimension_codominio": m,
                "suma_verificada": suma_valida and verif_ker,
                "base_col": base_col,
                "base_nucleo": base_ker,
            },
            sello="verificado" if (suma_valida and verif_ker) else "fallo_verificacion",
        )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Rango-Nulidad",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución de Rango-Nulidad",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error al procesar el Teorema del Rango-Nulidad",
            pasos=(),
            datos={
                "rango": 0,
                "nulidad": 0,
                "dimension_dominio": 0,
                "dimension_codominio": 0,
                "suma_verificada": False,
                "base_col": [],
                "base_nucleo": [],
            },
            sello="invalido",
        )
