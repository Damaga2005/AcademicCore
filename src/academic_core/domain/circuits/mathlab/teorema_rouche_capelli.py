# SPDX-License-Identifier: MIT
"""Teorema de rouche-capelli, en el bloque escindido de ``teoremas_lineales.py``.

Procedencia: escisión por tema de ``teoremas_lineales.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_lineales_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: teorema_rouche_capelli.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import polinomios_una_variable as polys
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import (
    HipotesisTeorema,
    ResultadoTeorema,
    _a_polinomio_simbolico,
    _contiene_parametros,
    _convertir_elemento,
    _det_poly,
    _evaluar_poly,
    _formatear_vector,
    _resolver_cuerpo,
    _validar_y_convertir_matriz,
)


def teorema_rouche_capelli(
    A: Any,
    b: Any,
    parametros: list[str] | None = None,
    K: Any = None,
) -> ResultadoTeorema:
    """Clasifica y resuelve el sistema A · x = b mediante el Teorema de Rouché-Frobenius.

    Discute sistemas numéricos (SCD, SCI, SI) y sistemas paramétricos con valores críticos.
    """
    try:
        cuerpo = _resolver_cuerpo(K)
        es_param, param_nom = _contiene_parametros(A, b, parametros)

        # -------------------------------------------------------------
        # Caso 1: Discusión paramétrica
        # -------------------------------------------------------------
        if es_param:
            tiene_filas = isinstance(A, (list, tuple)) and len(A) > 0
            todas_filas_validas = tiene_filas and all(isinstance(f, (list, tuple)) and len(f) > 0 for f in A)
            m_rows = len(A) if tiene_filas else 0
            n_cols = len(A[0]) if (todas_filas_validas and len(A[0]) > 0) else 0
            dims_compatibles = (
                tiene_filas
                and todas_filas_validas
                and isinstance(b, (list, tuple))
                and len(A) == len(b)
                and all(len(f) == n_cols for f in A)
            )

            hipotesis = [
                HipotesisTeorema(
                    "Entrada matricial y vectorial estructurada",
                    isinstance(A, (list, tuple)) and isinstance(b, (list, tuple)),
                    f"Sistema lineal paramétrico dependiente de la variable «{param_nom}»",
                ),
                HipotesisTeorema(
                    "Dimensiones compatibles del sistema",
                    dims_compatibles,
                    f"Matriz de {m_rows} ecuaciones y {n_cols} incógnitas",
                ),
            ]
            if not all(h.cumplida for h in hipotesis):
                return ResultadoTeorema(
                    teorema="Rouché-Capelli",
                    hipotesis=tuple(hipotesis),
                    tesis="Entrada paramétrica no válida o dimensiones incompatibles",
                    pasos=(),
                    datos={
                        "tipo": "invalido",
                        "parametro": param_nom,
                        "rango_A": 0,
                        "rango_ampliada": 0,
                        "incognitas": n_cols,
                    },
                    sello="no_aplicable",
                )

            m, n = m_rows, n_cols
            pasos: list[PasoMatricial] = [
                PasoMatricial(
                    titulo="Inicio de discusión paramétrica por Rouché-Capelli",
                    antes=f"Sistema A({param_nom})·x = b({param_nom}) de orden {m}x{n}",
                    despues=f"Parámetro libre analizado: «{param_nom}»",
                    justificacion="Rouché-Capelli clasifica la compatibilidad según el rango en función del parámetro",
                    regla="rouche.parametrico.inicio",
                )
            ]

            # Convertir entradas a polinomios simbólicos
            A_poly = [[_a_polinomio_simbolico(val) for val in fila] for fila in A]
            b_poly = [_a_polinomio_simbolico(val) for val in b]

            criticos: list[Fraction] = []
            if m == n:
                det_p = _det_poly(A_poly)
                deg = P.degree_in(det_p, param_nom)
                coefs = [Fraction(0)] * (deg + 1)
                for mono, c in det_p.items():
                    exp = P.mono_exp(mono, param_nom)
                    coefs[exp] = c
                criticos = polys.raices_racionales(coefs)

                det_str = polys.representar(coefs, var=param_nom)
                pasos.append(
                    PasoMatricial(
                        titulo="Determinante de la matriz de coeficientes det(A)",
                        antes=f"det(A({param_nom}))",
                        despues=f"det(A) = {det_str}",
                        justificacion=f"Valores críticos donde el determinante se anula: {', '.join(str(c) for c in criticos) if criticos else 'ninguno'}",
                        regla="rouche.parametrico.determinante",
                    )
                )

            casos_particulares: dict[Fraction, dict[str, Any]] = {}
            for k_val in criticos:
                env = {param_nom: k_val}
                A_num = [[_evaluar_poly(p, env) for p in fila] for fila in A_poly]
                b_num = [_evaluar_poly(p, env) for p in b_poly]
                res_sub = teorema_rouche_capelli(A_num, b_num, parametros=None, K=cuerpo)
                casos_particulares[k_val] = {
                    "tipo": res_sub.datos.get("tipo"),
                    "rango_A": res_sub.datos.get("rango_A"),
                    "rango_ampliada": res_sub.datos.get("rango_ampliada"),
                    "solucion": res_sub.datos.get("solucion") or res_sub.datos.get("solucion_particular"),
                }
                pasos.append(
                    PasoMatricial(
                        titulo=f"Caso particular {param_nom} = {k_val}",
                        antes=f"Sustitución en el sistema: {param_nom} = {k_val}",
                        despues=f"rg(A) = {res_sub.datos.get('rango_A')}, rg([A|b]) = {res_sub.datos.get('rango_ampliada')} -> {res_sub.datos.get('tipo')}",
                        justificacion=f"Por Rouché-Capelli para {param_nom} = {k_val}",
                        regla="rouche.parametrico.caso_particular",
                    )
                )

            caso_general = {
                "condicion": f"{param_nom} ≠ " + ", ".join(str(c) for c in criticos) if criticos else "todo k",
                "tipo": "compatible determinado" if m == n else "general",
                "rango_A": n if m == n else m,
                "rango_ampliada": n if m == n else m,
            }
            pasos.append(
                PasoMatricial(
                    titulo="Caso general",
                    antes=caso_general["condicion"],
                    despues=f"Sistema {caso_general['tipo']}",
                    justificacion=f"det(A({param_nom})) ≠ 0 implica rg(A) = rg([A|b]) = {n}",
                    regla="rouche.parametrico.caso_general",
                )
            )

            discusion = {
                "parametro": param_nom,
                "valores_criticos": criticos,
                "caso_general": caso_general,
                "casos_particulares": casos_particulares,
            }

            tesis = (
                f"Discusión de Rouché-Capelli para {param_nom}: si {caso_general['condicion']}, "
                f"el sistema es {caso_general['tipo']}. Para valores críticos "
                f"{', '.join(map(str, criticos)) or 'ninguno'}, los casos particulares están en los pasos."
            )
            if m != n:                                      # sin determinante no se ha mirado dónde cambia el rango
                return ResultadoTeorema(teorema="Rouché-Capelli", hipotesis=(*hipotesis, HipotesisTeorema("Sistema cuadrado", False, f"{m} ecuaciones y {n} incógnitas: la discusión general está en «discusion_sistemas»")),
                                                tesis="Aquí solo se discuten sistemas con tantas ecuaciones como incógnitas", pasos=(), datos={"tipo": "no_aplicable", "parametro": param_nom, "incognitas": n}, sello="no_aplicable")

            return ResultadoTeorema(
                teorema="Rouché-Capelli",
                hipotesis=tuple(hipotesis),
                tesis=tesis,
                pasos=tuple(pasos),
                datos={"discusion": discusion, "tipo": "paramétrico", "incognitas": n},
                sello="verificado",
            )

        # -------------------------------------------------------------
        # Caso 2: Sistema numérico exacto
        # -------------------------------------------------------------
        M, m, n, err_A = _validar_y_convertir_matriz(A, cuerpo)
        if err_A or not isinstance(b, (list, tuple)) or len(b) != m:
            hipotesis = (
                HipotesisTeorema(
                    "Entrada de matriz y término independiente válida",
                    False,
                    err_A or f"Dimensión de b ({len(b) if isinstance(b, (list, tuple)) else 0}) distinta de filas de A ({m})",
                ),
            )
            return ResultadoTeorema(
                teorema="Rouché-Capelli",
                hipotesis=hipotesis,
                tesis="Entrada no válida para el Teorema de Rouché-Capelli",
                pasos=(),
                datos={"tipo": "invalido", "rango_A": 0, "rango_ampliada": 0, "incognitas": n},
                sello="invalido",
            )

        b_vec = [_convertir_elemento(x, cuerpo) for x in b]
        ampliada = [list(M[i]) + [b_vec[i]] for i in range(m)]

        # Escalonamiento y rangos
        esc_A = L.escalonar(M, cuerpo)
        esc_ampl = L.escalonar(ampliada, cuerpo)
        r_A = esc_A.rango
        r_ampl = esc_ampl.rango

        hipotesis = (
            HipotesisTeorema(
                "Matriz de coeficientes A de orden m x n y vector b de orden m x 1",
                True,
                f"A es de {m}x{n} y b tiene longitud {m} en el cuerpo {cuerpo.nombre}",
            ),
            HipotesisTeorema(
                "Comparación formal de rangos rg(A) y rg([A|b])",
                True,
                f"rg(A) = {r_A}, rg([A|b]) = {r_ampl}, número de incógnitas n = {n}",
            ),
        )

        pasos_num: list[PasoMatricial] = [
            PasoMatricial(
                titulo="Cálculo de rangos por eliminación de Gauss-Jordan",
                antes=f"A ({m}x{n}) y ampliada [A|b] ({m}x{n + 1})",
                despues=f"rg(A) = {r_A}, rg([A|b]) = {r_ampl}",
                justificacion="Número de pivotes no nulos en las formas escalonadas reducidas",
                regla="rouche.rangos",
            )
        ]

        # Veredicto de compatibilidad
        if r_A < r_ampl:
            tipo = "incompatible"
            tesis = f"El sistema es incompatible (sin solución) pues rg(A) = {r_A} < rg([A|b]) = {r_ampl}."
            pasos_num.append(
                PasoMatricial(
                    titulo="Veredicto de incompatibilidad (SI)",
                    antes=f"rg(A) = {r_A} < rg([A|b]) = {r_ampl}",
                    despues="Sistema incompatible",
                    justificacion="Aparece una fila del tipo [0 ... 0 | c] con c ≠ 0, generando una contradicción",
                    regla="rouche.incompatible",
                )
            )
            return ResultadoTeorema(
                teorema="Rouché-Capelli",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos_num),
                datos={
                    "tipo": tipo,
                    "rango_A": r_A,
                    "rango_ampliada": r_ampl,
                    "incognitas": n,
                    "solucion": None,
                    "base_nucleo": [],
                },
                sello="verificado",
            )

        # Sistema compatible: resolver con lineal.resolver_sistema
        sistema = L.resolver_sistema(M, b_vec, cuerpo)
        base_ker = sistema.nucleo
        x_particular = sistema.particular

        if r_A == n:
            tipo = "compatible determinado"
            tesis = f"El sistema es compatible determinado con solución única pues rg(A) = rg([A|b]) = n = {n}."
            pasos_num.append(
                PasoMatricial(
                    titulo="Solución única del sistema (SCD)",
                    antes=f"rg(A) = rg([A|b]) = n = {n}",
                    despues=f"x = {_formatear_vector(x_particular, cuerpo)}",
                    justificacion="Cero grados de libertad; solución obtenida directamente por sustitución regresiva",
                    regla="rouche.determinado",
                )
            )
            # Segundo camino de verificación: A · x = b
            ax = [sum(M[i][j] * x_particular[j] for j in range(n)) for i in range(m)]
            verificado = all(cuerpo.igual(ax[i], b_vec[i]) for i in range(m))
            pasos_num.append(
                PasoMatricial(
                    titulo="Verificación por sustitución directa",
                    antes="A · x",
                    despues=f"b = {_formatear_vector(b_vec, cuerpo)}",
                    justificacion="Comprobación del segundo camino A · x = b exacta en el cuerpo",
                    regla="rouche.verificacion",
                )
            )
            return ResultadoTeorema(
                teorema="Rouché-Capelli",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos_num),
                datos={
                    "tipo": tipo,
                    "rango_A": r_A,
                    "rango_ampliada": r_ampl,
                    "incognitas": n,
                    "solucion": x_particular,
                    "base_nucleo": [],
                },
                sello="verificado" if verificado else "fallo_verificacion",
            )
        else:
            tipo = "compatible indeterminado"
            grados_libertad = n - r_A
            tesis = (
                f"El sistema es compatible indeterminado con {grados_libertad} grado(s) de libertad "
                f"pues rg(A) = rg([A|b]) = {r_A} < n = {n}."
            )
            pasos_num.append(
                PasoMatricial(
                    titulo=f"Solución general con {grados_libertad} grado(s) de libertad (SCI)",
                    antes=f"rg(A) = rg([A|b]) = {r_A} < n = {n}",
                    despues=f"x_p = {_formatear_vector(x_particular, cuerpo)} + Span(base_nucleo)",
                    justificacion=f"Espacio afín de dimensión {grados_libertad} generado por la solución particular y el núcleo de A",
                    regla="rouche.indeterminado",
                )
            )
            # Segundo camino de verificación: A · x_p = b y A · v = 0 para todo v en el núcleo
            ax_p = [sum(M[i][j] * x_particular[j] for j in range(n)) for i in range(m)]
            verif_p = all(cuerpo.igual(ax_p[i], b_vec[i]) for i in range(m))
            verif_ker = all(
                all(cuerpo.igual(sum(M[i][j] * v[j] for j in range(n)), cuerpo.cero()) for i in range(m))
                for v in base_ker
            )
            pasos_num.append(
                PasoMatricial(
                    titulo="Verificación de solución particular y núcleo",
                    antes="A · x_p y A · v_k",
                    despues="b y 0",
                    justificacion="Comprobación de que x_p satisface el sistema y los generadores anulan la matriz homogénea",
                    regla="rouche.verificacion_sci",
                )
            )
            return ResultadoTeorema(
                teorema="Rouché-Capelli",
                hipotesis=hipotesis,
                tesis=tesis,
                pasos=tuple(pasos_num),
                datos={
                    "tipo": tipo,
                    "rango_A": r_A,
                    "rango_ampliada": r_ampl,
                    "incognitas": n,
                    "grados_libertad": grados_libertad,
                    "solucion_particular": x_particular,
                    "base_nucleo": base_ker,
                },
                sello="verificado" if (verif_p and verif_ker) else "fallo_verificacion",
            )
    except Exception as e:
        return ResultadoTeorema(
            teorema="Rouché-Capelli",
            hipotesis=(
                HipotesisTeorema(
                    "Ejecución defensiva de Rouché-Capelli",
                    False,
                    f"Error de ejecución: {e}",
                ),
            ),
            tesis="Error no recuperable al procesar el sistema por Rouché-Capelli",
            pasos=(),
            datos={"tipo": "invalido", "error": str(e)},
            sello="invalido",
        )
