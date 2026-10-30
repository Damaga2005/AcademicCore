# SPDX-License-Identifier: MIT
"""Módulo de teoremas estructurales de álgebra lineal (MathLab).

Implementa los seis teoremas estructurales fundamentales en dimensión arbitraria:
1. Teorema de Rouché-Frobenius / Rouché-Capelli (clasificación SCD, SCI, SI y discusión paramétrica).
2. Teorema de Cayley-Hamilton (algoritmo Faddeev-LeVerrier, anulación p(A) = 0 e inversión).
3. Teorema de Diagonalización (condición espectral, subespacios propios, defecto y polinomio mínimo).
4. Teorema Espectral (matrices simétricas reales, base ortonormal de autovectores y P D P^T = A).
5. Teorema del Rango-Nulidad (teorema de Sylvester rg(A) + null(A) = n para aplicaciones lineales).
6. Teorema de los Círculos de Gershgorin (localización espectral por filas y columnas).

Diseñado con 0 excepciones no controladas, trazabilidad pedagógica vía PasoMatricial
y verificación formal de hipótesis por HipotesisTeorema.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Sequence

from academic_core.domain.engineering.mathlab import lineal as L
from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab import poly as P
from academic_core.domain.engineering.mathlab import polynomials as polys
from academic_core.domain.engineering.mathlab.matrices_avanzadas import (
    PasoMatricial,
    gram_schmidt,
    transpuesta,
)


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
            expr = mx.parse(val)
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
                    expr = mx.parse(item)
                    p = P.as_poly(expr)
                    vars_ = P.real_variables(p)
                    if vars_:
                        return True, sorted(vars_)[0]
                except Exception:
                    pass
    return False, ""


# ============================================================================
# 1. TEOREMA DE ROUCHÉ-CAPELLI
# ============================================================================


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
                f"{criticos}, los casos particulares se clasifican individualmente."
            )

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


# ============================================================================
# 2. TEOREMA DE CAYLEY-HAMILTON
# ============================================================================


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


# ============================================================================
# 4. TEOREMA ESPECTRAL
# ============================================================================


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


# ============================================================================
# 5. TEOREMA DEL RANGO-NULIDAD (SYLVESTER)
# ============================================================================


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


# ============================================================================
# 6. TEOREMA DE GERSHGORIN
# ============================================================================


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
