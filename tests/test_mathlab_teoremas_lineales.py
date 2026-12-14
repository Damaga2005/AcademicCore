# SPDX-License-Identifier: MIT
"""Tests para el motor de teoremas lineales estructurales (MathLab Task 2).

Cubre los seis teoremas estructurales de álgebra lineal en dimensión arbitraria:
1. Teorema de Rouché-Capelli (SCD, SCI, SI y discusión paramétrica).
2. Teorema de Cayley-Hamilton (Faddeev-LeVerrier, p(A) = 0 e inversión).
3. Teorema de Diagonalización (condición espectral, subespacios, defecto y polinomio mínimo).
4. Teorema Espectral (matrices simétricas reales, base ortonormal y P D P^T = A).
5. Teorema del Rango-Nulidad (Sylvester rg(A) + null(A) = n para m x n).
6. Teorema de Gershgorin (círculos por filas/columnas y delimitación espectral).
Manejo defensivo integral con 0 excepciones no controladas.
"""

from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema
from academic_core.domain.circuits.mathlab.teorema_cayley_hamilton import teorema_cayley_hamilton
from academic_core.domain.circuits.mathlab.teorema_diagonalizacion import teorema_diagonalizacion
from academic_core.domain.circuits.mathlab.teorema_espectral import teorema_espectral
from academic_core.domain.circuits.mathlab.teorema_gershgorin import teorema_gershgorin
from academic_core.domain.circuits.mathlab.teorema_rango_nulidad import teorema_rango_nulidad
from academic_core.domain.circuits.mathlab.teorema_rouche_capelli import teorema_rouche_capelli


# ============================================================================
# 1. TEOREMA DE ROUCHÉ-CAPELLI
# ============================================================================


def test_rouche_capelli_scd():
    """Sistema compatible determinado (solución única)."""
    A = [[1, 2], [3, 4]]
    b = [5, 11]
    res = teorema_rouche_capelli(A, b)

    assert isinstance(res, ResultadoTeorema)
    assert res.teorema == "Rouché-Capelli"
    assert res.sello == "verificado"
    assert res.datos["tipo"] == "compatible determinado"
    assert res.datos["rango_A"] == 2
    assert res.datos["rango_ampliada"] == 2
    assert res.datos["incognitas"] == 2
    # x = 1, y = 2
    assert res.datos["solucion"] == [Fraction(1), Fraction(2)]
    assert len(res.pasos) > 0
    assert all(isinstance(p, PasoMatricial) for p in res.pasos)
    assert all(isinstance(h, HipotesisTeorema) for h in res.hipotesis)


def test_rouche_capelli_sci():
    """Sistema compatible indeterminado con infinitas soluciones y grados de libertad."""
    A = [[1, 1, 1], [0, 1, 1]]
    b = [2, 1]
    res = teorema_rouche_capelli(A, b)

    assert res.sello == "verificado"
    assert res.datos["tipo"] == "compatible indeterminado"
    assert res.datos["rango_A"] == 2
    assert res.datos["rango_ampliada"] == 2
    assert res.datos["incognitas"] == 3
    assert res.datos["grados_libertad"] == 1
    assert "solucion_particular" in res.datos
    assert len(res.datos["base_nucleo"]) == 1
    # Verificar sustitución A * x_p = b
    xp = res.datos["solucion_particular"]
    cuerpo = L.Racionales()
    for row, bi in zip(A, b):
        dot_val = sum(Fraction(r) * x for r, x in zip(row, xp))
        assert dot_val == Fraction(bi)


def test_rouche_capelli_si():
    """Sistema incompatible (sin solución)."""
    A = [[1, 1], [1, 1]]
    b = [1, 2]
    res = teorema_rouche_capelli(A, b)

    assert res.datos["tipo"] == "incompatible"
    assert res.datos["rango_A"] == 1
    assert res.datos["rango_ampliada"] == 2
    assert res.datos["solucion"] is None
    assert "incompatible" in res.tesis.lower()


def test_rouche_capelli_parametrico_clasico():
    """Discusión paramétrica de un sistema dependiente de k.

    k*x + y + z = 1
    x + k*y + z = k
    x + y + k*z = k^2
    det(A) = (k - 1)^2 * (k + 2). Raíces críticas: k = 1 y k = -2.
    """
    A = [
        ["k", 1, 1],
        [1, "k", 1],
        [1, 1, "k"],
    ]
    b = [1, "k", "k^2"]
    res = teorema_rouche_capelli(A, b, parametros=["k"])

    assert res.sello == "verificado"
    assert "discusion" in res.datos
    disc = res.datos["discusion"]
    assert disc["parametro"] == "k"
    criticos = disc["valores_criticos"]
    assert Fraction(1) in criticos
    assert Fraction(-2) in criticos

    # Caso general: k != 1 y k != -2 -> SCD
    assert disc["caso_general"]["tipo"] == "compatible determinado"

    # Caso particular k = 1: todas las filas iguales [[1,1,1]|1] -> SCI con 2 grados de libertad
    assert disc["casos_particulares"][Fraction(1)]["tipo"] == "compatible indeterminado"

    # Caso particular k = -2: incompatible (filas dependientes con término independiente inconsistente)
    assert disc["casos_particulares"][Fraction(-2)]["tipo"] == "incompatible"


def test_rouche_capelli_defensivo():
    """Entradas inválidas o vacías manejan el error sin excepciones."""
    res_vacio = teorema_rouche_capelli([], [])
    assert res_vacio.sello != "verificado" or res_vacio.datos.get("tipo") == "invalido"
    assert not all(h.cumplida for h in res_vacio.hipotesis)

    # Paramétrico con matrices vacías no lanza IndexError
    res_param_vacio = teorema_rouche_capelli([], [], parametros=["k"])
    assert res_param_vacio.sello == "no_aplicable"
    assert any(h.enunciado == "Dimensiones compatibles del sistema" and not h.cumplida for h in res_param_vacio.hipotesis)

    res_incompatible_dims = teorema_rouche_capelli([[1, 2]], [1, 2, 3])
    assert not all(h.cumplida for h in res_incompatible_dims.hipotesis)


# ============================================================================
# 2. TEOREMA DE CAYLEY-HAMILTON
# ============================================================================


def test_cayley_hamilton_2x2():
    """A = [[1, 2], [3, 4]] -> p(lambda) = lambda^2 - 5*lambda - 2."""
    A = [[1, 2], [3, 4]]
    res = teorema_cayley_hamilton(A)

    assert res.sello == "verificado"
    assert res.teorema == "Cayley-Hamilton"
    # Coeficientes: c1 = -5, c2 = -2
    assert res.datos["c_k"] == [Fraction(-5), Fraction(-2)]
    # p(A) = 0
    p_A = res.datos["p_A"]
    for row in p_A:
        for val in row:
            assert val == Fraction(0)
    assert res.datos["es_cero"] is True
    assert res.datos["invertible"] is True

    # Comprobar registro explícito de términos de potencias ponderadas y suma
    pasos_terminos = [p for p in res.pasos if p.regla == "cayley_hamilton.termino"]
    assert len(pasos_terminos) == 3  # A^2, A^1, A^0
    assert any(p.regla == "cayley_hamilton.suma_explicita" for p in res.pasos)

    # Inversa calculada vía Cayley-Hamilton
    inv_ch = res.datos["inversa"]
    # Comparar con producto A * inv_ch = I
    I_test = L.producto(A, inv_ch, L.Racionales())
    assert I_test == [[Fraction(1), Fraction(0)], [Fraction(0), Fraction(1)]]


def test_cayley_hamilton_3x3_singular():
    """Matriz 3x3 con determinante 0: verifica p(A) = 0 y no invertible."""
    A = [
        [1, 2, 3],
        [2, 4, 6],
        [0, 1, 1],
    ]
    res = teorema_cayley_hamilton(A)

    assert res.sello == "verificado"
    p_A = res.datos["p_A"]
    for row in p_A:
        for val in row:
            assert val == Fraction(0)
    assert res.datos["es_cero"] is True
    assert res.datos["invertible"] is False
    assert res.datos["inversa"] is None

    # Términos explícitos en 3x3: A^3, A^2, A^1, A^0 (4 términos)
    pasos_terminos = [p for p in res.pasos if p.regla == "cayley_hamilton.termino"]
    assert len(pasos_terminos) == 4
    assert any(p.regla == "cayley_hamilton.suma_explicita" for p in res.pasos)


def test_cayley_hamilton_no_cuadrada():
    """Matriz no cuadrada devuelve resultado con hipótesis no cumplida y 0 excepciones."""
    A = [[1, 2, 3], [4, 5, 6]]
    res = teorema_cayley_hamilton(A)
    assert any(not h.cumplida for h in res.hipotesis)
    assert res.datos["p_A"] is None


# ============================================================================
# 3. TEOREMA DE DIAGONALIZACIÓN
# ============================================================================


def test_diagonalizacion_autovalores_distintos():
    """A = [[1, 2], [3, 2]] -> p(lambda) = lambda^2 - 3*lambda - 4 = (lambda - 4)(lambda + 1)."""
    A = [[1, 2], [3, 2]]
    res = teorema_diagonalizacion(A)

    assert res.sello == "verificado"
    assert res.datos["diagonalizable"] is True
    P = res.datos["P"]
    D = res.datos["D"]
    P_inv = res.datos["P_inv"]

    # Comprobar P * D * P^-1 = A
    K = L.Racionales()
    PD = L.producto(P, D, K)
    PDP_inv = L.producto(PD, P_inv, K)
    assert PDP_inv == [[Fraction(1), Fraction(2)], [Fraction(3), Fraction(2)]]


def test_diagonalizacion_multiplicidad_multiple():
    """Matriz simétrica con autovalor doble diagonalizable: [[2, 1], [1, 2]] o diagonal."""
    A = [[2, 0, 0], [0, 3, 0], [0, 0, 3]]
    res = teorema_diagonalizacion(A)

    assert res.sello == "verificado"
    assert res.datos["diagonalizable"] is True
    autovalores = res.datos["autovalores"]
    # lambda = 3 tiene ma = 2, mg = 2
    item3 = next(item for item in autovalores if item["valor"] == Fraction(3))
    assert item3["m_a"] == 2
    assert item3["m_g"] == 2


def test_diagonalizacion_matriz_defectiva_no_diagonalizable():
    """Bloque de Jordan 2x2: A = [[2, 1], [0, 2]]. ma = 2, pero mg = 1."""
    A = [[2, 1], [0, 2]]
    res = teorema_diagonalizacion(A)

    assert res.sello == "verificado"
    assert res.datos["diagonalizable"] is False
    assert res.datos["P"] is None
    assert res.datos["D"] is None
    # Defecto geométrico identificado
    defectos = res.datos["defecto_geometrico"]
    assert defectos[Fraction(2)] == 1  # ma(2) - mg(2) = 2 - 1 = 1
    # Polinomio mínimo m(lambda) = (lambda - 2)^2
    assert "polinomio_minimo" in res.datos


def test_diagonalizacion_autovalores_no_racionales():
    """Rotación 90 grados: [[0, -1], [1, 0]] -> lambda^2 + 1 = 0 (no tiene raíces en Q)."""
    A = [[0, -1], [1, 0]]
    res = teorema_diagonalizacion(A)

    assert res.datos["diagonalizable"] is False
    assert "no escinde" in res.tesis.lower() or "no diagonalizable" in res.tesis.lower()


# ============================================================================
# 4. TEOREMA ESPECTRAL
# ============================================================================


def test_espectral_simetrica_2x2():
    """A = [[2, 1], [1, 2]] es simétrica real -> diagonalizable con base ortonormal."""
    A = [[2, 1], [1, 2]]
    res = teorema_espectral(A)

    assert res.sello == "verificado"
    assert res.datos["es_simetrica"] is True
    assert res.datos["es_ortogonal"] is True
    assert res.datos["error_ortogonalidad"] < 1e-6
    assert any(p.regla == "espectral.ortogonalidad_P" for p in res.pasos)
    P = res.datos["P"]
    D = res.datos["D"]

    # Verificar que las columnas de P son ortogonales/ortonormales
    # y que P * D * P^T = A
    cuerpo = L.Racionales()
    PT = [[P[j][i] for j in range(2)] for i in range(2)]
    # P * D * P^T
    PD = [[sum(P[i][k] * D[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    reconst = [[sum(PD[i][k] * PT[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    for i in range(2):
        for j in range(2):
            assert abs(float(reconst[i][j]) - float(A[i][j])) < 1e-7


def test_espectral_simetrica_3x3_autovalores_multiples():
    """A simétrica 3x3 con autovalor múltiple: subespacio ortogonalizado por Gram-Schmidt."""
    A = [
        [3, 0, 0],
        [0, 2, 1],
        [0, 1, 2],
    ]
    res = teorema_espectral(A)

    assert res.sello == "verificado"
    assert res.datos["es_simetrica"] is True
    assert res.datos["es_ortogonal"] is True


def test_espectral_no_simetrica():
    """A no simétrica: la hipótesis de simetría no se cumple."""
    A = [[1, 2], [3, 4]]
    res = teorema_espectral(A)

    assert not res.datos["es_simetrica"]
    assert res.sello == "no_aplicable"
    assert any(h.enunciado == "Simetría real" and not h.cumplida for h in res.hipotesis)


# ============================================================================
# 5. TEOREMA DEL RANGO-NULIDAD (SYLVESTER)
# ============================================================================


def test_rango_nulidad_cuadrada_invertible():
    """rg(A) = 2, null(A) = 0, n = 2 -> 2 + 0 = 2."""
    A = [[1, 2], [3, 4]]
    res = teorema_rango_nulidad(A)

    assert res.sello == "verificado"
    assert res.datos["rango"] == 2
    assert res.datos["nulidad"] == 0
    assert res.datos["dimension_dominio"] == 2
    assert res.datos["suma_verificada"] is True
    assert len(res.datos["base_col"]) == 2
    assert len(res.datos["base_nucleo"]) == 0


def test_rango_nulidad_rectangular_2x3():
    """A (2 x 3): dominio R^3, n = 3. rg(A) = 2, null(A) = 1 -> 2 + 1 = 3."""
    A = [
        [1, 2, 0],
        [0, 1, 1],
    ]
    res = teorema_rango_nulidad(A)

    assert res.sello == "verificado"
    assert res.datos["rango"] == 2
    assert res.datos["nulidad"] == 1
    assert res.datos["dimension_dominio"] == 3
    assert res.datos["suma_verificada"] is True
    assert len(res.datos["base_col"]) == 2
    assert len(res.datos["base_nucleo"]) == 1

    # Comprobar A * v = 0 para cada v en base_nucleo
    v = res.datos["base_nucleo"][0]
    for row in A:
        assert sum(Fraction(r) * vi for r, vi in zip(row, v)) == Fraction(0)


def test_rango_nulidad_matriz_nula():
    """Matriz 3x3 nula: rg = 0, nulidad = 3, n = 3 -> 0 + 3 = 3."""
    A = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
    res = teorema_rango_nulidad(A)

    assert res.datos["rango"] == 0
    assert res.datos["nulidad"] == 3
    assert res.datos["dimension_dominio"] == 3
    assert res.datos["suma_verificada"] is True


def test_rango_nulidad_defensivo():
    """Entradas vacías o no rectangulares."""
    res = teorema_rango_nulidad([])
    assert res.datos["suma_verificada"] is False or res.sello != "verificado"
    assert any(not h.cumplida for h in res.hipotesis)


# ============================================================================
# 6. TEOREMA DE GERSHGORIN
# ============================================================================


def test_gershgorin_diagonalmente_dominante():
    """Matriz estrictamente dominante diagonal:
    A = [[10, 1, 2], [1, 8, 2], [2, 1, 7]]
    Fila 1: centro 10, radio 3
    Fila 2: centro 8, radio 3
    Fila 3: centro 7, radio 3
    Dominante estricta: |A_ii| > R_i para todo i.
    """
    A = [
        [10, 1, 2],
        [1, 8, 2],
        [2, 1, 7],
    ]
    res = teorema_gershgorin(A)

    assert res.sello == "verificado"
    assert res.datos["diagonalmente_dominante"] is True

    circulos_f = res.datos["circulos_filas"]
    assert len(circulos_f) == 3
    assert circulos_f[0]["centro"] == Fraction(10)
    assert circulos_f[0]["radio"] == Fraction(3)
    assert circulos_f[1]["centro"] == Fraction(8)
    assert circulos_f[1]["radio"] == Fraction(3)
    assert circulos_f[2]["centro"] == Fraction(7)
    assert circulos_f[2]["radio"] == Fraction(3)

    circulos_c = res.datos["circulos_columnas"]
    assert len(circulos_c) == 3
    # Col 1: A_11 = 10, fuera de diag: |1| + |2| = 3
    # Col 2: A_22 = 8, fuera de diag: |1| + |1| = 2
    # Col 3: A_33 = 7, fuera de diag: |2| + |2| = 4
    assert circulos_c[1]["centro"] == Fraction(8)
    assert circulos_c[1]["radio"] == Fraction(2)
    assert circulos_c[2]["radio"] == Fraction(4)

    # Cotas reales
    cota_min, cota_max = res.datos["cota_real_filas"]
    # min(10-3, 8-3, 7-3) = 4
    # max(10+3, 8+3, 7+3) = 13
    assert cota_min == Fraction(4)
    assert cota_max == Fraction(13)


def test_gershgorin_no_dominante():
    """Matriz no estrictamente dominante diagonal: contiene círculos que engloban el 0."""
    A = [
        [1, 2],
        [3, 1],
    ]
    res = teorema_gershgorin(A)

    assert res.sello == "verificado"
    assert res.datos["diagonalmente_dominante"] is False
    # Fila 1: centro 1, radio 2 -> intervalo [-1, 3]
    # Fila 2: centro 1, radio 3 -> intervalo [-2, 4]
    cota_min, cota_max = res.datos["cota_real_filas"]
    assert cota_min == Fraction(-2)
    assert cota_max == Fraction(4)


def test_gershgorin_no_cuadrada():
    """Matriz rectangular maneja el error defensivamente."""
    A = [[1, 2, 3], [4, 5, 6]]
    res = teorema_gershgorin(A)
    assert any(not h.cumplida for h in res.hipotesis)
    assert res.sello == "no_aplicable"
