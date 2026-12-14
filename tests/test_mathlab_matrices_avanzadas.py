# SPDX-License-Identifier: MIT
"""Tests para el motor de matrices avanzadas (MathLab Task 1).

Cubre operaciones matriciales analíticas en dimensión arbitraria:
- Multiplicación y potencias (k=0, k>0, k<0).
- Transpuesta, traza, menores y cofactores.
- Matriz adjunta e inversa por adjunta.
- Regla de Cramer.
- Ortogonalización de Gram-Schmidt.
- Descomposición QR.
- Manejo defensivo contra excepciones (0 unhandled exceptions).
"""

from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial, ResultadoMatricial
from academic_core.domain.circuits.mathlab.matrices_operaciones import cofactor, menor_complementario, multiplicar_matrices, transpuesta, traza
from academic_core.domain.circuits.mathlab.descomposicion_qr import descomposicion_qr
from academic_core.domain.circuits.mathlab.gram_schmidt_matrices import gram_schmidt
from academic_core.domain.circuits.mathlab.matriz_adjunta import inversa_por_adjunta, matriz_adjunta
from academic_core.domain.circuits.mathlab.potencia_matriz import potencia_matriz
from academic_core.domain.circuits.mathlab.cramer_matrices import regla_cramer


def test_multiplicar_matrices_compatible():
    A = [[1, 2], [3, 4]]
    B = [[2, 0], [1, 2]]
    res = multiplicar_matrices(A, B)
    assert res.operacion == "multiplicacion"
    assert res.resultado == [[Fraction(4), Fraction(4)], [Fraction(10), Fraction(8)]]
    assert res.dimensiones == (2, 2)
    assert len(res.pasos) > 0
    assert isinstance(res.pasos[0], PasoMatricial)


def test_multiplicar_matrices_rectangular_y_normalizacion():
    # 2x3 multiplied by 3x2 with mixed int, float, string and Fraction
    A = [[1, "2", 0.5], [0, Fraction(1, 3), 4]]
    B = [[2, 1], [0, 3], [4, 2]]
    res = multiplicar_matrices(A, B)
    assert res.dimensiones == (2, 2)
    # A[0] . B[:,0] = 1*2 + 2*0 + 1/2*4 = 2 + 0 + 2 = 4
    # A[0] . B[:,1] = 1*1 + 2*3 + 1/2*2 = 1 + 6 + 1 = 8
    # A[1] . B[:,0] = 0*2 + 1/3*0 + 4*4 = 16
    # A[1] . B[:,1] = 0*1 + 1/3*3 + 4*2 = 1 + 8 = 9
    assert res.resultado == [[Fraction(4), Fraction(8)], [Fraction(16), Fraction(9)]]


def test_multiplicar_matrices_incompatible():
    A = [[1, 2]]
    B = [[1, 2]]
    res = multiplicar_matrices(A, B)
    assert res.resultado is None
    assert "DIMENSION_MISMATCH" in res.mensaje
    assert res.dimensiones == (1, 2)


def test_potencia_matriz_cero_positiva_y_negativa():
    A = [[1, 1], [0, 1]]
    # k = 0 -> Identidad
    res0 = potencia_matriz(A, 0)
    assert res0.resultado == [[Fraction(1), Fraction(0)], [Fraction(0), Fraction(1)]]
    assert len(res0.pasos) > 0

    # k = 3 -> [[1, 3], [0, 1]]
    res3 = potencia_matriz(A, 3)
    assert res3.resultado == [[Fraction(1), Fraction(3)], [Fraction(0), Fraction(1)]]

    # k = -1 -> Inversa [[1, -1], [0, 1]]
    res_neg1 = potencia_matriz(A, -1)
    assert res_neg1.resultado == [[Fraction(1), Fraction(-1)], [Fraction(0), Fraction(1)]]

    # k = -2 -> Inversa al cuadrado [[1, -2], [0, 1]]
    res_neg2 = potencia_matriz(A, -2)
    assert res_neg2.resultado == [[Fraction(1), Fraction(-2)], [Fraction(0), Fraction(1)]]


def test_potencia_matriz_singular_negativa():
    A = [[1, 2], [2, 4]]
    res = potencia_matriz(A, -1)
    assert res.resultado is None
    assert not res.invertible
    assert "SINGULAR" in res.mensaje


def test_potencia_matriz_no_cuadrada():
    A = [[1, 2, 3], [4, 5, 6]]
    res = potencia_matriz(A, 2)
    assert res.resultado is None
    assert "NOT_SQUARE" in res.mensaje


def test_transpuesta():
    A = [[1, 2, 3], [4, 5, 6]]
    assert transpuesta(A) == [[1, 4], [2, 5], [3, 6]]
    assert transpuesta([]) == []
    assert transpuesta([[5]]) == [[5]]


def test_traza():
    sq = [[2, 3], [4, 7]]
    assert traza(sq) == Fraction(9)
    # 3x3
    sq3 = [[1, 0, 0], [0, 5, 0], [0, 0, -2]]
    assert traza(sq3) == Fraction(4)
    # rectangular returns None
    assert traza([[1, 2, 3], [4, 5, 6]]) is None


def test_menor_complementario_y_cofactor():
    A = [[1, 2, 3], [0, 4, 5], [1, 0, 6]]
    # Menor (0, 0) elimina fila 0 y col 0 -> [[4, 5], [0, 6]]
    m00 = menor_complementario(A, 0, 0)
    assert m00 == [[Fraction(4), Fraction(5)], [Fraction(0), Fraction(6)]]
    # Cofactor (0, 0) = (-1)^(0+0) * det(m00) = 1 * (24 - 0) = 24
    assert cofactor(A, 0, 0) == Fraction(24)
    # Cofactor (0, 1) = (-1)^(0+1) * det([[0, 5], [1, 6]]) = -1 * (-5) = 5
    assert cofactor(A, 0, 1) == Fraction(5)


def test_matriz_adjunta_e_inversa():
    A = [[1, 2], [3, 4]]
    adj = matriz_adjunta(A)
    # det(A) = 1*4 - 2*3 = -2
    # cofactores: C00=4, C01=-3, C10=-2, C11=1 -> Adj = C^T = [[4, -2], [-3, 1]]
    assert adj.resultado == [[Fraction(4), Fraction(-2)], [Fraction(-3), Fraction(1)]]
    assert adj.dimensiones == (2, 2)
    assert len(adj.pasos) > 0

    inv = inversa_por_adjunta(A)
    # A^-1 = 1/(-2) * [[4, -2], [-3, 1]] = [[-2, 1], [3/2, -1/2]]
    assert inv.resultado == [[Fraction(-2), Fraction(1)], [Fraction(3, 2), Fraction(-1, 2)]]
    assert inv.invertible is True
    assert len(inv.pasos) > 0


def test_inversa_por_adjunta_3x3():
    A = [[1, 0, 2], [2, -1, 3], [4, 1, 8]]
    inv = inversa_por_adjunta(A)
    assert inv.resultado is not None
    assert inv.invertible is True
    # Check A * A^-1 == I
    prod = multiplicar_matrices(A, inv.resultado)
    identidad = [[Fraction(1 if i == j else 0) for j in range(3)] for i in range(3)]
    assert prod.resultado == identidad


def test_inversa_singular():
    A = [[1, 2], [2, 4]]
    inv = inversa_por_adjunta(A)
    assert inv.resultado is None
    assert not inv.invertible
    assert "SINGULAR" in inv.mensaje


def test_regla_cramer():
    # 2x2
    A = [[2, 1], [1, -1]]
    b = [5, 1]
    res = regla_cramer(A, b)
    assert res.resultado == [Fraction(2), Fraction(1)]
    assert res.operacion == "cramer"
    assert len(res.pasos) > 0

    # 3x3
    # x + y + z = 6
    # 2y + 5z = -4
    # 2x + 5y - z = 27
    A3 = [[1, 1, 1], [0, 2, 5], [2, 5, -1]]
    b3 = [6, -4, 27]
    res3 = regla_cramer(A3, b3)
    assert res3.resultado == [Fraction(5), Fraction(3), Fraction(-2)]


def test_regla_cramer_singular_e_incompatible():
    A_sing = [[1, 2], [2, 4]]
    res_sing = regla_cramer(A_sing, [1, 2])
    assert res_sing.resultado is None
    assert not res_sing.invertible
    assert "SINGULAR" in res_sing.mensaje

    # Dimension mismatch
    res_mismatch = regla_cramer([[1, 2], [3, 4]], [1, 2, 3])
    assert res_mismatch.resultado is None
    assert "DIMENSION_MISMATCH" in res_mismatch.mensaje


def test_gram_schmidt_sin_normalizar():
    v = [[1, 1, 0], [1, 0, 1], [0, 1, 1]]
    gs = gram_schmidt(v, normalizar=False)
    assert len(gs.resultado) == 3
    u1, u2, u3 = gs.resultado
    assert u1 == [Fraction(1), Fraction(1), Fraction(0)]
    assert u2 == [Fraction(1, 2), Fraction(-1, 2), Fraction(1)]
    assert u3 == [Fraction(-2, 3), Fraction(2, 3), Fraction(2, 3)]

    # Verificacion de ortogonalidad
    def dot(x, y):
        return sum(a * b for a, b in zip(x, y))

    assert dot(u1, u2) == 0
    assert dot(u1, u3) == 0
    assert dot(u2, u3) == 0


def test_gram_schmidt_con_normalizar():
    v = [[3, 0], [0, 4]]
    gs = gram_schmidt(v, normalizar=True)
    assert len(gs.resultado) == 2
    e1, e2 = gs.resultado
    assert e1 == [Fraction(1), Fraction(0)]
    assert e2 == [Fraction(0), Fraction(1)]


def test_descomposicion_qr():
    A = [[1, 1], [1, 0], [0, 1]]
    qr = descomposicion_qr(A)
    assert qr.resultado is not None
    assert qr.operacion == "descomposicion_qr"

    # Acceso por atributos, dict y desempaquetado
    assert qr.resultado.Q is not None
    assert qr.resultado.R is not None
    assert qr.resultado["Q"] == qr.resultado.Q
    assert qr.resultado["R"] == qr.resultado.R
    Q, R = qr.resultado

    # Dimensiones: Q es 3x2, R es 2x2
    assert len(Q) == 3 and len(Q[0]) == 2
    assert len(R) == 2 and len(R[0]) == 2

    # R es triangular superior: R[1][0] debe ser 0
    assert abs(float(R[1][0])) < 1e-10

    # Verificacion Q * R = A
    # Q(3x2) * R(2x2) = 3x2
    for i in range(3):
        for j in range(2):
            val = sum(float(Q[i][k]) * float(R[k][j]) for k in range(2))
            assert abs(val - float(A[i][j])) < 1e-7

    # Verificacion Q^T * Q = I_2
    for i in range(2):
        for j in range(2):
            val = sum(float(Q[k][i]) * float(Q[k][j]) for k in range(3))
            expected = 1.0 if i == j else 0.0
            assert abs(val - expected) < 1e-7


def test_resistencia_excepciones_y_casos_degenerados():
    # Matrices vacías o tipos inválidos
    assert multiplicar_matrices([], []).resultado is None
    assert multiplicar_matrices("no_es_matriz", [1, 2]).resultado is None
    assert potencia_matriz("invalido", 2).resultado is None
    assert traza("invalido") is None
    assert transpuesta("no_es_matriz") == []
    assert menor_complementario([[1]], 5, 5) == []
    assert cofactor([[1]], 5, 5) is None
    assert matriz_adjunta([[1, 2]]).resultado is None
    assert inversa_por_adjunta([[1, 2, 3]]).resultado is None
    assert regla_cramer([], []).resultado is None
    assert gram_schmidt([]).resultado == []
    assert descomposicion_qr([]).resultado is None


def test_cuerpos_personalizados():
    # Multiplicar en GF(5)
    A = [[2, 3], [1, 4]]
    B = [[1, 2], [3, 1]]
    # En Z_5:
    # C00 = 2*1 + 3*3 = 2 + 9 = 11 = 1
    # C01 = 2*2 + 3*1 = 4 + 3 = 7 = 2
    # C10 = 1*1 + 4*3 = 1 + 12 = 13 = 3
    # C11 = 1*2 + 4*1 = 2 + 4 = 6 = 1
    res = multiplicar_matrices(A, B, K="GF(5)")
    assert res.resultado == [[1, 2], [3, 1]]


def test_matriz_1x1_adjunta_y_cofactor():
    A = [[7]]
    adj = matriz_adjunta(A)
    assert adj.resultado == [[Fraction(1)]]
    assert cofactor(A, 0, 0) == Fraction(1)
    inv = inversa_por_adjunta(A)
    assert inv.resultado == [[Fraction(1, 7)]]


def test_gram_schmidt_normalizar_irracional():
    # Vector [1, 1], norm is sqrt(2) which is irrational
    v = [[1, 1]]
    gs = gram_schmidt(v, normalizar=True)
    assert len(gs.resultado) == 1
    e1 = gs.resultado[0]
    norm_sq = sum(x * x for x in e1)
    assert abs(norm_sq - 1.0) < 1e-10


def test_gram_schmidt_vectores_linealmente_dependientes():
    # v1 and v2 are collinear: v2 = 2 * v1
    v = [[1, 2], [2, 4]]
    gs = gram_schmidt(v, normalizar=False)
    assert len(gs.resultado) == 2
    u1, u2 = gs.resultado
    assert u1 == [Fraction(1), Fraction(2)]
    assert u2 == [Fraction(0), Fraction(0)]


def test_regla_cramer_no_cuadrada():
    A = [[1, 2, 3], [4, 5, 6]]
    res = regla_cramer(A, [1, 2])
    assert res.resultado is None
    assert "NOT_SQUARE" in res.mensaje


def test_adjunta_e_inversa_gf5():
    # Matriz en GF(5): det(A) = 1*4 - 2*3 = 4 - 6 = -2 = 3 != 0 mod 5
    A = [[1, 2], [3, 4]]
    # Menor y cofactor en GF(5)
    menor = menor_complementario(A, 0, 0, K="GF(5)")
    assert menor == [[4]]
    cof00 = cofactor(A, 0, 0, K="GF(5)")
    assert cof00 == 4
    cof01 = cofactor(A, 0, 1, K="GF(5)")
    assert cof01 == 2  # -3 mod 5 = 2

    # Adjunta en GF(5): C = [[4, 2], [3, 1]] -> C^T = [[4, 3], [2, 1]]
    adj = matriz_adjunta(A, K="GF(5)")
    assert adj.resultado == [[4, 3], [2, 1]]
    assert adj.invertible is True

    # Inversa en GF(5): inv(3) = 2; 2 * Adj = 2 * [[4, 3], [2, 1]] = [[3, 1], [4, 2]]
    inv = inversa_por_adjunta(A, K="GF(5)")
    assert inv.resultado == [[3, 1], [4, 2]]
    assert inv.invertible is True

    # Comprobacion cruzada A * A^-1 == I mod 5
    prod = multiplicar_matrices(A, inv.resultado, K="GF(5)")
    assert prod.resultado == [[1, 0], [0, 1]]


def test_adjunta_e_inversa_complejos():
    # Matriz diagonal sobre C: Q(i)
    A = [["1+i", "0"], ["0", "1-i"]]
    adj = matriz_adjunta(A, K="C")
    assert adj.resultado is not None
    inv = inversa_por_adjunta(A, K="C")
    assert inv.resultado is not None
    assert inv.invertible is True
    prod = multiplicar_matrices(A, inv.resultado, K="C")
    assert prod.resultado == [[(Fraction(1), Fraction(0)), (Fraction(0), Fraction(0))],
                             [(Fraction(0), Fraction(0)), (Fraction(1), Fraction(0))]]


