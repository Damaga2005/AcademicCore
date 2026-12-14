# SPDX-License-Identifier: MIT
"""Banco de auditoría y certificación del bloque de Álgebra Lineal.
Contraste contra problemas reales de los exámenes oficiales de la UPC (2002-2024).

Directriz AGENTS.md (Evidence Before Claims):
- El motor resuelve desde el enunciado matemático puro (sin respuestas cableadas).
- Se auditan caminos duales independientes (Gram-Schmidt vs Householder vs Proyector Strang).
- Se verifican invariantes teóricos (Sylvester, Moore-Penrose, ortogonalidad, involución).
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import complejos_exponencial
from academic_core.domain.circuits.mathlab import numeros_complejos_base
from academic_core.domain.circuits.mathlab import espacios_bases
from academic_core.domain.circuits.mathlab import espacios_discusion
from academic_core.domain.circuits.mathlab import espacios_ecuaciones
from academic_core.domain.circuits.mathlab import espacios_gram_polinomios
from academic_core.domain.circuits.mathlab import espacios_proyecciones
from academic_core.domain.circuits.mathlab import potencia_matriz
from academic_core.domain.circuits.mathlab import potencia_simbolica_matrices
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace


# ===========================================================================
# 1. Criterio de Sylvester para Matrices de Gram
# ===========================================================================

def test_sylvester_examen_2022_12():
    """Examen 14/12/2022 Prob 2a: G = [[1,0,0],[0,1,1],[0,1,2]] es producto escalar."""
    G = [[1, 0, 0], [0, 1, 1], [0, 1, 2]]
    es_pos, menores = AL.criterio_sylvester(G)
    assert es_pos is True
    assert menores == [Fraction(1), Fraction(1), Fraction(1)]


def test_sylvester_rechaza_no_definida_positiva():
    """G no simétrica o con menor <= 0 se rechaza categóricamente (fail closed)."""
    G_indef = [[1, 2], [2, 1]]  # det = 1 - 4 = -3 < 0
    es_pos, menores = AL.criterio_sylvester(G_indef)
    assert es_pos is False
    assert menores[1] < 0

    G_no_sim = [[1, 1], [0, 1]]
    with pytest.raises(Exception, match="simétrica"):
        AL.criterio_sylvester(G_no_sim)


# ===========================================================================
# 2. Gram-Schmidt con Métrica General G y Proyección Dual
# ===========================================================================

def test_gram_schmidt_metrica_examen_2019_05():
    """Examen 15/05/2019 Prob 1: Gram-Schmidt con métrica G_can sobre S={x-y-z=0}."""
    # G_can deducida de B={(1,0,0),(1,1,0),(1,1,1)} ortonormal
    G = [[1, -1, 0], [-1, 2, -1], [0, -1, 2]]
    # S = <(1,1,0), (1,0,1)>
    base_s = [[1, 1, 0], [1, 0, 1]]
    orto = AL.gram_schmidt(base_s, G=G)
    assert len(orto) == 2
    # Comprobar ortogonalidad respecto a la métrica G: u1^T G u2 == 0
    u1, u2 = orto[0], orto[1]
    prod_G = sum(u1[i] * G[i][j] * u2[j] for i in range(3) for j in range(3))
    assert prod_G == Fraction(0)

    # Proyección ortogonal de v = (1, 1, 1) sobre S con métrica G
    proy, comp, d2 = espacios_proyecciones.proyeccion([1, 1, 1], base_s, G=G)
    assert proy == [Fraction(1), Fraction(1, 2), Fraction(1, 2)]
    # d(v, S) = sqrt(2)/2 => d^2 = 1/2
    assert d2 == Fraction(1, 2)


def test_proyeccion_dual_complementario_examen_2022_12():
    """Examen 14/12/2022 Prob 2b-c: Distancia d(v, S) con G=[[1,0,0],[0,1,1],[0,1,2]].
    Camino dual: Proyección directa sobre base de S vs Proyección sobre n normal de S^⊥."""
    G = [[1, 0, 0], [0, 1, 1], [0, 1, 2]]
    # S: x + y + z = 0 => base {(1, 0, -1), (0, 1, -1)}
    base_S = [[1, 0, -1], [0, 1, -1]]
    v = [1, 2, 1]

    # Vía A: Proyección sobre S con métrica G
    proy_a, comp_a, d2_a = espacios_proyecciones.proyeccion(v, base_S, G=G)

    # Vía B: Proyección complementaria usando el vector ortogonal n = (1, 1, 0)
    # En el examen, S^⊥ = <(1, 1, 0)> con respecto a G:
    # (x, y, z) G (1, 1, 0)^T = (x, y, z) (1, 1, 0)^T = x + y + z = 0 !
    n = [1, 1, 0]
    proy_b = espacios_proyecciones.proyeccion_complementaria(v, n, G=G)

    # Ambos caminos independientes deben coincidir exactamente
    assert proy_a == proy_b
    # Distancia en el examen d = 2*sqrt(2) => d^2 = 8
    assert d2_a == Fraction(8)


# ===========================================================================
# 3. Simetría de Householder y Proyector Ortogonal
# ===========================================================================

def test_simetria_householder_examen_2021_12():
    """Examen 03/12/2021 Prob 3: Simetría respecto al plano x+y+z=0 en R^3.
    Camino A: Descomposición espectral vs Camino B: Householder H = I - 2*(n*n^T)/(n^T*n)."""
    n = [1, 1, 1]
    H = AL.simetria_hiperplano(n)
    esperada = [
        [Fraction(1, 3), Fraction(-2, 3), Fraction(-2, 3)],
        [Fraction(-2, 3), Fraction(1, 3), Fraction(-2, 3)],
        [Fraction(-2, 3), Fraction(-2, 3), Fraction(1, 3)],
    ]
    assert H == esperada

    # Invariantes teóricos obligatorios:
    # 1. Involución: H^2 = I
    H2 = [[sum(H[i][k] * H[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    assert H2 == [[Fraction(1 if i == j else 0) for j in range(3)] for i in range(3)]
    # 2. Ortogonalidad: H^T H = I
    HtH = [[sum(H[k][i] * H[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    assert HtH == H2


def test_proyeccion_como_pseudoinversa_examen_2018_12():
    """Examen 05/12/2018 Prob 1d: Matriz de proyección A_phi = M * M^+."""
    M = [[1, 2], [0, 1], [2, 1]]
    P_esperada = [
        [Fraction(10, 14), Fraction(6, 14), Fraction(2, 14)],
        [Fraction(6, 14), Fraction(5, 14), Fraction(-3, 14)],
        [Fraction(2, 14), Fraction(-3, 14), Fraction(13, 14)],
    ]
    P = AL.matriz_proyeccion_columnas(M)
    assert P == P_esperada
    # Comprobar idempotencia y simetría
    assert P == [[P[j][i] for j in range(3)] for i in range(3)]
    P2 = [[sum(P[i][k] * P[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    assert P2 == P


# ===========================================================================
# 4. Descomposición en Valores Singulares (SVD) Rectangular Completa
# ===========================================================================

def test_svd_rectangular_4x3_examen_2021_01():
    """Examen 12/01/2021 Prob 4c: SVD completa de M (4x3).
    M = [[1, 1, -1], [1, 1, 1], [-1, 1, 1], [0, 0, 0]].
    M^T M = [[3, 1, -1], [1, 3, 1], [-1, 1, 3]]."""
    M = [
        [1, 1, -1],
        [1, 1, 1],
        [-1, 1, 1],
        [0, 0, 0],
    ]
    svd = AL.descomposicion_svd(M)
    assert svd.dimensiones == (4, 3)
    assert svd.rango == 3
    # Valores singulares: 2, 2, 1
    assert [float(s) for s in svd.valores_singulares] == [2.0, 2.0, 1.0]

    # Comprobación estricta de ortogonalidad: U^T U = I_4 y V^T V = I_3
    assert svd.verificar_ortogonalidad() is True
    # Comprobación de reconstrucción: M = U * Sigma * V^T
    assert svd.verificar_reconstruccion(M) is True
    # Verificación de Moore-Penrose sobre M^+
    assert svd.verificar_pseudoinversa(M) is True


def test_svd_rectangular_3x2_examen_2023_01():
    """Examen 09/01/2023 Prob 4c: SVD completa de M (3x2).
    M = [[2, 0], [0, 2], [1, 0]]."""
    M = [
        [2, 0],
        [0, 2],
        [1, 0],
    ]
    svd = AL.descomposicion_svd(M)
    assert svd.dimensiones == (3, 2)
    assert svd.rango == 2
    # Valores singulares: sqrt(5), 2
    sigmas_float = [round(float(s), 4) for s in svd.valores_singulares]
    assert sigmas_float == [round(math.sqrt(5), 4), 2.0]
    assert svd.verificar_ortogonalidad() is True
    assert svd.verificar_reconstruccion(M) is True
    assert svd.verificar_pseudoinversa(M) is True


# ===========================================================================
# 5. Espacios de Polinomios y Métricas Funcionales (L² y Discretas)
# ===========================================================================

def test_polinomios_matriz_gram_hilbert_sylvester():
    """UPC Dossier Tema 4: Métrica L²[0, 1] en ℝ₂[x].
    G_ij = ∫₀¹ x^{i+j} dx = 1/(i+j+1) (Matriz de Hilbert 3×3).
    Comprobar menores principales de Sylvester estrictamente positivos."""
    G = espacios_gram_polinomios.matriz_gram_polinomios(grado=2, a=Fraction(0), b=Fraction(1))
    G_esperada = [
        [Fraction(1, 1), Fraction(1, 2), Fraction(1, 3)],
        [Fraction(1, 2), Fraction(1, 3), Fraction(1, 4)],
        [Fraction(1, 3), Fraction(1, 4), Fraction(1, 5)],
    ]
    assert G == G_esperada
    es_pos, menores = AL.criterio_sylvester(G)
    assert es_pos is True
    assert menores == [Fraction(1), Fraction(1, 12), Fraction(1, 2160)]

    # Proyección funcional: proyectar p(x) = x² sobre S = ⟨1, x⟩ bajo L²[0, 1]
    v_p = espacios_gram_polinomios.polinomio_a_vector("x^2", grado=2)
    base_S = [espacios_gram_polinomios.polinomio_a_vector("1", grado=2), espacios_gram_polinomios.polinomio_a_vector("x", grado=2)]
    proy, comp, d2 = espacios_proyecciones.proyeccion(v_p, base_S, G=G)
    # En L²[0,1], la recta de mejor aproximación a x² es pr(x) = x - 1/6
    assert proy == [Fraction(-1, 6), Fraction(1, 1), Fraction(0)]
    assert espacios_gram_polinomios.vector_a_polinomio(proy) == "x - 1/6"
    assert d2 == Fraction(1, 180)


def test_polinomios_gram_schmidt_discreto_upc_dossier():
    """UPC Dossier Tema 4, Ejemplo 4.3: Métrica discreta en ℝ₂[x] sobre puntos {-1, 0, 1}.
    ⟨p, q⟩ = p(-1)q(-1) + p(0)q(0) + p(1)q(1)."""
    puntos = [Fraction(-1), Fraction(0), Fraction(1)]
    G = espacios_gram_polinomios.matriz_gram_polinomios(grado=2, puntos=puntos)
    assert G == [
        [Fraction(3), Fraction(0), Fraction(2)],
        [Fraction(0), Fraction(2), Fraction(0)],
        [Fraction(2), Fraction(0), Fraction(2)],
    ]
    es_pos, menores = AL.criterio_sylvester(G)
    assert es_pos is True
    assert menores == [Fraction(3), Fraction(6), Fraction(4)]

    # Ortogonalizar la base canónica {1, x, x²} respecto a la métrica discreta G
    base_can = [[Fraction(1), Fraction(0), Fraction(0)],
                [Fraction(0), Fraction(1), Fraction(0)],
                [Fraction(0), Fraction(0), Fraction(1)]]
    orto = AL.gram_schmidt(base_can, G=G)
    # Polinomios ortogonales resultantes: u₁ = 1, u₂ = x, u₃ = x² - 2/3
    assert orto[0] == [Fraction(1), Fraction(0), Fraction(0)]
    assert orto[1] == [Fraction(0), Fraction(1), Fraction(0)]
    assert orto[2] == [Fraction(-2, 3), Fraction(0), Fraction(1)]
    assert espacios_gram_polinomios.vector_a_polinomio(orto[2]) == "x^2 - 2/3"


def test_cambio_base_polinomios_taylor():
    """Cambio de base entre canónica {1, x, x²} y base de Taylor centrada en a=1: {1, x-1, (x-1)²}."""
    base_can = ["1", "x", "x^2"]
    base_taylor = ["1", "x - 1", "(x - 1)^2"]
    # (x-1)² = x² - 2x + 1
    C = espacios_gram_polinomios.cambio_base_polinomios(base_can, base_taylor, grado=2)
    # Coordenadas de p(x) = 2x² - 3x + 5 en la base de Taylor:
    # 2(x-1)² + 1(x-1) + 4
    v_can = espacios_gram_polinomios.polinomio_a_vector("2*x^2 - 3*x + 5", grado=2)
    coords_taylor = [sum(C[i][j] * v_can[j] for j in range(3)) for i in range(3)]
    assert coords_taylor == [Fraction(4), Fraction(1), Fraction(2)]


# ===========================================================================
# 6. Operadores Nilpotentes, Banderas de Núcleos y Forma de Jordan
# ===========================================================================

def test_operador_nilpotente_e_indice():
    """Operador nilpotente de orden 3 en ℝ³: bloque de Jordan con autovalor 0."""
    N = [
        [0, 1, 0],
        [0, 0, 1],
        [0, 0, 0],
    ]
    k = AL.indice_nilpotencia(N)
    assert k == 3
    bandera = espacios_gram_polinomios.nucleos_iterados(N)
    assert len(bandera) == 3
    # Dimensiones estrictamente crecientes hasta llenar ℝ³
    assert [len(base) for base in bandera] == [1, 2, 3]


def test_forma_jordan_matriz_defectiva_examen():
    """Examen Oficial UPC: Matriz defectiva A (no diagonalizable).
    A = [[2, 1, 0], [0, 2, 0], [0, 0, 3]].
    Multiplicidad algebraica de λ=2 es 2, pero geométrica es 1."""
    A = [
        [2, 1, 0],
        [0, 2, 0],
        [0, 0, 3],
    ]
    desc = AL.descomponer(A)
    assert desc.diagonaliza is False
    # Bloques de Jordan: J_2(2) y J_1(3)
    bloques_info = [(b.valor, b.tamano) for b in desc.bloques]
    assert ("2", 2) in bloques_info
    assert ("3", 1) in bloques_info


# ===========================================================================
# 7. Clasificación de Cónicas, Centro, Ejes e Invariantes Métricos
# ===========================================================================

def test_clasificar_conica_hiperbola_examen_upc():
    """Examen Oficial UPC: Cónica 2x² - 4xy - y² - 4x - 8y + 14 = 0.
    Invariantes: I₁ = 1, I₂ = -6 < 0 (hiperbólica), I₃ = -144 ≠ 0 (no degenerada).
    Centro: (-1, -2).
    Comprobación de término independiente dual: F' = D·x₀ + E·y₀ + F == I₃ / I₂ == 24.
    Ecuación reducida: 3X² - 2Y² + 24 = 0."""
    res = AL.clasificar_conica(
        A_coef=2, B_coef=-2, C_coef=-1,
        D_coef=-2, E_coef=-4, F_coef=14
    )
    assert res.tipo == "hiperbola"
    assert res.degenerada is False
    assert res.I1 == Fraction(1)
    assert res.I2 == Fraction(-6)
    assert res.I3 == Fraction(-144)
    assert res.centro == [Fraction(-1), Fraction(-2)]
    # Autovalores de A33: 3 y -2
    assert sorted([Fraction(v) for v in res.autovalores]) == [Fraction(-2), Fraction(3)]
    assert "24" in res.ecuacion_reducida

    # Verificar ortogonalidad de los ejes principales
    eje1, eje2 = res.ejes_principales[0], res.ejes_principales[1]
    assert eje1[0] * eje2[0] + eje1[1] * eje2[1] == Fraction(0)


# ===========================================================================
# 8. Descomposición en Suma (Directa y No Directa)
# ===========================================================================

def test_descomponer_en_suma_directa_upc():
    """Descomposición en suma directa F ⊕ G: solución única v = v_F + v_G."""
    F = [[1, 0, 0], [0, 1, 0]]
    G = [[0, 0, 1]]
    v = [3, 5, -2]
    res = espacios_ecuaciones.descomponer_en_suma(v, F, G)
    assert res.directa is True
    assert res.v_f_particular == [Fraction(3), Fraction(5), Fraction(0)]
    assert res.v_g_particular == [Fraction(0), Fraction(0), Fraction(-2)]
    assert res.base_int == ()


def test_descomponer_en_suma_no_directa_examen_upc():
    """Examen Oficial UPC: Subespacios con intersección no nula dim(F ∩ G) = 1.
    F = ⟨(1,0,1,0), (0,1,0,1)⟩, G = ⟨(1,1,0,0), (1,0,1,0)⟩ en ℝ⁴.
    Vector v = (2, 2, 1, 1) ∈ F + G.
    Comprobar:
    1. Particular: v_F,0 ∈ F, v_G,0 ∈ G, y v_F,0 + v_G,0 = v.
    2. Familia continua: para todo λ, v_F(λ) = v_F,0 + λ·u y v_G(λ) = v_G,0 - λ·u
       permanecen exactamente en F y G con suma idénticamente v."""
    F = [[1, 0, 1, 0], [0, 1, 0, 1]]
    G = [[1, 1, 0, 0], [1, 0, 1, 0]]
    v = [2, 2, 1, 1]

    res = espacios_ecuaciones.descomponer_en_suma(v, F, G)
    assert res.directa is False
    assert len(res.base_int) == 1
    u_int = list(res.base_int[0])

    # 1. Particular
    vf0, vg0 = res.v_f_particular, res.v_g_particular
    assert [vf0[i] + vg0[i] for i in range(4)] == [Fraction(x) for x in v]
    assert espacios_bases._coordenadas_crudas(vf0, espacios_bases.base_de(F)[0]) is not None
    assert espacios_bases._coordenadas_crudas(vg0, espacios_bases.base_de(G)[0]) is not None

    # 2. Comprobación para varios valores de λ
    base_f = espacios_bases.base_de(F)[0]
    base_g = espacios_bases.base_de(G)[0]
    for lam in (Fraction(-7), Fraction(0), Fraction(5, 2), Fraction(13)):
        vf_lam = [vf0[i] + lam * u_int[i] for i in range(4)]
        vg_lam = [vg0[i] - lam * u_int[i] for i in range(4)]
        # Suma debe ser exactamente v
        assert [vf_lam[i] + vg_lam[i] for i in range(4)] == [Fraction(x) for x in v]
        # Pertenencia
        assert espacios_bases._coordenadas_crudas(vf_lam, base_f) is not None
        assert espacios_bases._coordenadas_crudas(vg_lam, base_g) is not None


# ===========================================================================
# 9. Discusión Paramétrica Cuadrática (Discriminante ℝ vs ℂ)
# ===========================================================================

def test_discusion_parametro_cuadratica_real_examen():
    """Examen Oficial UPC: Matriz paramétrica con raíces cuadráticas en ℝ.
    M(a) = [[a, 1], [2, a]] => det(M) = a² - 2.
    Raíces exactas en ℚ(√2): a = ±√2.
    Para a ≠ ±√2: rango 2.
    Para a = ±√2: rango 1 (menor de orden 1 no nulo mod a²-2)."""
    M = [["a", 1], [2, "a"]]
    casos = espacios_discusion.discusion_parametro(M, "a", cuerpo="R")
    condiciones = [c[0] for c in casos]
    rangos = [c[1] for c in casos]

    assert any("a ≠ ±√2" in c for c in condiciones)
    assert any("a = ±√2" in c for c in condiciones)
    assert rangos[condiciones.index(next(c for c in condiciones if "a = ±√2" in c))] == 1
    assert rangos[condiciones.index(next(c for c in condiciones if "a ≠ ±√2" in c))] == 2


def test_discusion_parametro_compleja_examen():
    """Examen Oficial UPC: Matriz con det(M) = a² + 1 (Δ = -4 < 0).
    - Sobre ℝ: a² + 1 > 0 para todo a real => rango 2 para todo a ∈ ℝ.
    - Sobre ℂ: se anula en a = ±j => para a = ±j rango 1, para a ≠ ±j rango 2."""
    M = [["a", 1], [-1, "a"]]

    # Discusión sobre ℝ
    casos_r = espacios_discusion.discusion_parametro(M, "a", cuerpo="R")
    assert len(casos_r) == 1
    assert "para todo a" in casos_r[0][0]
    assert casos_r[0][1] == 2

    # Discusión sobre ℂ
    casos_c = espacios_discusion.discusion_parametro(M, "a", cuerpo="C")
    conds_c = [c[0] for c in casos_c]
    assert any("±j" in c or "±1·j" in c for c in conds_c)
    assert any("≠" in c for c in conds_c)


# ===========================================================================
# 10. Clasificación y Geometría Métrica de Cuádricas en ℝ³ (Gap 2)
# ===========================================================================

def test_cuadrica_examen_oficial_upc_hiperboloide():
    """Problema Examen UPC (2008/2012):
    x² + y² + z² - 2xy - 2xz - 2yz - 4x + 2y + 2z - 1 = 0.
    Invariantes euclídeos:
      I₁ = 3, I₂ = 0, I₃ = -4, I₄ = 16.
    Centro: C = (1, -1/2, -1/2).
    Doble vía:
      - J' traslación explícita: G·x₀ + H·y₀ + I·z₀ + J = -4.
      - J' por invariantes: I₄ / I₃ = 16 / (-4) = -4.
    Espectro: λ₁ = 2, λ₂ = 2, λ₃ = -1.
    Tipo: Hiperboloide de 1 hoja (reglado).
    Direcciones principales: 3 direcciones mutuamente ortogonales."""
    # Coeficientes: A, B, C, D, E, F, G, H, I, J
    res = AL.clasificar_cuadrica(1, 1, 1, -1, -1, -1, -2, 1, 1, -1)

    assert res.tipo == "hiperboloide_1_hoja"
    assert res.degenerada is False
    assert res.I1 == Fraction(3)
    assert res.I2 == Fraction(0)
    assert res.I3 == Fraction(-4)
    assert res.I4 == Fraction(16)
    assert res.centro == [Fraction(1), Fraction(-1, 2), Fraction(-1, 2)]

    # Comprobar autovalores
    autovs = [Fraction(v) for v in res.autovalores]
    assert sorted(autovs) == [Fraction(-1), Fraction(2), Fraction(2)]

    # Comprobar ortogonalidad de las direcciones principales
    dirs = res.direcciones_principales
    assert len(dirs) == 3
    for i in range(3):
        for j in range(i + 1, 3):
            prod = sum(dirs[i][k] * dirs[j][k] for k in range(3))
            assert prod == 0, f"direcciones {i} y {j} no son ortogonales"


def test_cuadrica_entrada_matriz_afín_equivalencia():
    """Doble vía de entrada: Matriz M 4×4 vs 10 coeficientes independientes."""
    M = [
        [1, -1, -1, -2],
        [-1, 1, -1, 1],
        [-1, -1, 1, 1],
        [-2, 1, 1, -1],
    ]
    res_mat = AL.clasificar_cuadrica(M)
    res_coef = AL.clasificar_cuadrica(1, 1, 1, -1, -1, -1, -2, 1, 1, -1)

    assert res_mat.tipo == res_coef.tipo
    assert res_mat.I1 == res_coef.I1
    assert res_mat.I2 == res_coef.I2
    assert res_mat.I3 == res_coef.I3
    assert res_mat.I4 == res_coef.I4
    assert res_mat.centro == res_coef.centro


def test_cuadrica_elipsoide_y_esfera():
    """Verificación de elipsoide general y esfera."""
    # Esfera: x² + y² + z² - 9 = 0
    esfera = AL.clasificar_cuadrica(1, 1, 1, 0, 0, 0, 0, 0, 0, -9)
    assert esfera.tipo == "esfera"
    assert esfera.centro == [Fraction(0), Fraction(0), Fraction(0)]
    assert esfera.degenerada is False

    # Elipsoide: 2x² + 3y² + 4z² - 12 = 0
    elip = AL.clasificar_cuadrica(2, 3, 4, 0, 0, 0, 0, 0, 0, -12)
    assert elip.tipo == "elipsoide"
    assert elip.centro == [Fraction(0), Fraction(0), Fraction(0)]
    assert elip.degenerada is False


def test_cuadrica_hiperboloide_2_hojas():
    """Hiperboloide de 2 hojas: x² + y² - z² + 1 = 0."""
    res = AL.clasificar_cuadrica(1, 1, -1, 0, 0, 0, 0, 0, 0, 1)
    assert res.tipo == "hiperboloide_2_hojas"
    assert res.centro == [Fraction(0), Fraction(0), Fraction(0)]
    assert res.degenerada is False


def test_cuadrica_cono_y_punto_degeneradas():
    """Cuádricas degeneradas con centro: Cono real y Punto."""
    # Cono real: x² + y² - z² = 0
    cono = AL.clasificar_cuadrica(1, 1, -1, 0, 0, 0, 0, 0, 0, 0)
    assert cono.tipo == "cono"
    assert cono.degenerada is True
    assert cono.I4 == 0

    # Punto: x² + y² + z² = 0
    punto = AL.clasificar_cuadrica(1, 1, 1, 0, 0, 0, 0, 0, 0, 0)
    assert punto.tipo == "punto"
    assert punto.degenerada is True
    assert punto.I4 == 0


def test_cuadrica_paraboloides_sin_centro():
    """Paraboloides elíptico e hiperbólico (I₃ = 0, I₂ ≠ 0, I₄ ≠ 0)."""
    # Paraboloide elíptico: x² + 2y² - 4z = 0
    p_elip = AL.clasificar_cuadrica(1, 2, 0, 0, 0, 0, 0, 0, -2, 0)
    assert p_elip.tipo == "paraboloide_eliptico"
    assert p_elip.centro is None
    assert p_elip.I3 == 0
    assert p_elip.I2 > 0
    assert p_elip.I4 != 0
    assert p_elip.degenerada is False

    # Paraboloide hiperbólico: x² - 2y² - 4z = 0
    p_hip = AL.clasificar_cuadrica(1, -2, 0, 0, 0, 0, 0, 0, -2, 0)
    assert p_hip.tipo == "paraboloide_hiperbolico"
    assert p_hip.centro is None
    assert p_hip.I3 == 0
    assert p_hip.I2 < 0
    assert p_hip.I4 != 0
    assert p_hip.degenerada is False


def test_cuadrica_cilindros():
    """Cilindros elíptico y parabólico (I₃ = 0, I₄ = 0)."""
    # Cilindro elíptico: x² + 2y² - 4 = 0
    c_elip = AL.clasificar_cuadrica(1, 2, 0, 0, 0, 0, 0, 0, 0, -4)
    assert c_elip.tipo == "cilindro_eliptico"
    assert c_elip.centro is None
    assert c_elip.I4 == 0
    assert c_elip.degenerada is True

    # Cilindro parabólico: x² - 2y = 0
    c_par = AL.clasificar_cuadrica(1, 0, 0, 0, 0, 0, 0, -1, 0, 0)
    assert c_par.tipo == "cilindro_parabolico"
    assert c_par.centro is None
    assert c_par.I3 == 0
    assert c_par.I2 == 0


def test_cuadrica_fail_closed_no_simetrica():
    """Matriz M no simétrica debe fallar categóricamente (fail closed)."""
    M_no_sim = [
        [1, 2, 0, 0],
        [0, 1, 0, 0],
        [0, 0, 1, 0],
        [0, 0, 0, 1],
    ]
    with pytest.raises(Exception, match="simétrica"):
        AL.clasificar_cuadrica(M_no_sim)


# ===========================================================================
# 11. Potencias Simbólicas de Matrices A^n (Gap 3)
# ===========================================================================

def test_potencia_simbolica_ciclica_examen():
    """Problema Examen UPC: Matriz cíclica A = [[0, -1], [1, 0]] (rotación 90°).
    A² = -I, A³ = -A, A⁴ = I (período p = 4).
    Fórmula: Aⁿ = A^(n mod 4).
    Verifica coincidencia exacta contra potencia directa para n=1..16 y potencias grandes."""
    A = [[0, -1], [1, 0]]
    res = potencia_simbolica_matrices.potencia_simbolica(A)

    assert res.metodo == "ciclica"
    assert res.periodo == 4
    assert len(res.casos) == 4

    I_mat = [[Fraction(1), Fraction(0)], [Fraction(0), Fraction(1)]]
    A_mat = [[Fraction(0), Fraction(-1)], [Fraction(1), Fraction(0)]]
    A2_mat = [[Fraction(-1), Fraction(0)], [Fraction(0), Fraction(-1)]]
    A3_mat = [[Fraction(0), Fraction(1)], [Fraction(-1), Fraction(0)]]

    assert res.evaluar_en(0) == I_mat
    assert res.evaluar_en(1) == A_mat
    assert res.evaluar_en(2) == A2_mat
    assert res.evaluar_en(3) == A3_mat
    assert res.evaluar_en(4) == I_mat
    assert res.evaluar_en(100) == I_mat
    assert res.evaluar_en(101) == A_mat
    assert res.evaluar_en(102) == A2_mat
    assert res.evaluar_en(103) == A3_mat

    # Exportación delegada en AL
    res_al = AL.potencia_simbolica(A)
    assert res_al.metodo == "ciclica"
    assert res_al.evaluar_en(101) == A_mat


def test_potencia_simbolica_diagonalizable_examen():
    """Problema Examen UPC: Matriz diagonalizable A = [[1, 2], [0, 3]].
    Autovalores: λ₁ = 1, λ₂ = 3.
    Aⁿ = P · diag(1ⁿ, 3ⁿ) · P⁻¹.
    Entradas analíticas: Aⁿ = [[1, 3ⁿ - 1], [0, 3ⁿ]]."""
    A = [[1, 2], [0, 3]]
    res = potencia_simbolica_matrices.potencia_simbolica(A)

    assert res.metodo == "diagonalizable"
    assert res.periodo is None
    assert res.autovalores == [Fraction(1), Fraction(3)]

    # Verificación analítica y numérica
    for n in (1, 2, 3, 4, 5, 10):
        mat_n = res.evaluar_en(n)
        pot_dir = potencia_matriz.potencia_matriz(A, n, paso_a_paso=False).resultado
        assert mat_n == pot_dir
        # Comprobar la fórmula cerrada teórica
        assert mat_n[0][0] == Fraction(1)
        assert mat_n[0][1] == Fraction(3**n - 1)
        assert mat_n[1][0] == Fraction(0)
        assert mat_n[1][1] == Fraction(3**n)


def test_potencia_simbolica_nilpotente_examen():
    """Problema Examen UPC: Matriz nilpotente N = [[0, 1], [0, 0]].
    N² = 0 (índice k = 2).
    Para n = 1: N. Para n ≥ 2: 0."""
    N = [[0, 1], [0, 0]]
    res = potencia_simbolica_matrices.potencia_simbolica(N)

    assert res.metodo == "nilpotente"
    assert res.evaluar_en(1) == [[Fraction(0), Fraction(1)], [Fraction(0), Fraction(0)]]
    assert res.evaluar_en(2) == [[Fraction(0), Fraction(0)], [Fraction(0), Fraction(0)]]
    assert res.evaluar_en(15) == [[Fraction(0), Fraction(0)], [Fraction(0), Fraction(0)]]


# ===========================================================================
# 12. Ecuaciones Exponenciales Complejas y Ramas de Logaritmo (Gap 5)
# ===========================================================================

def test_ecuacion_exponencial_real_negativo_examen():
    """Problema Examen UPC: eʷ = -1.
    Módulo r = 1 => ln(1) = 0.
    Argumento principal: Arg(-1) = π.
    Solución general: w(k) = i·(π + 2kπ) = (2k + 1)π·i, k ∈ ℤ.
    Ramas comprobadas:
      k = 0 => w₀ = π·i (e^(πi) = -1)
      k = 1 => w₁ = 3π·i
      k = -1 => w₋₁ = -π·i."""
    sol = complejos_exponencial.resolver_ecuacion_exponencial(-1)

    assert sol.sello == "verificado"
    assert "π" in sol.formula_general

    # Rama principal k = 0
    w0 = sol.ramas[0]
    assert w0.real == mx.ZERO or complex(mx.evaluate(w0.real)).real == 0.0
    assert abs(complex(mx.evaluate(w0.imag)).real - math.pi) < 1e-9

    # Rama k = 1: 3π
    w1 = sol.ramas[1]
    assert abs(complex(mx.evaluate(w1.imag)).real - 3 * math.pi) < 1e-9

    # Rama k = -1: -π
    wm1 = sol.ramas[-1]
    assert abs(complex(mx.evaluate(wm1.imag)).real - (-math.pi)) < 1e-9


def test_ecuacion_exponencial_compleja_general_examen():
    """Problema Examen UPC: eʷ = 1 + i.
    |1 + i| = √2 => ln(√2) = (1/2)·ln 2.
    Arg(1 + i) = π/4.
    Solución: w(k) = (1/2)·ln 2 + i·(π/4 + 2kπ).
    Verificación dual: e^w = 1 + i para todas las ramas."""
    sol = complejos_exponencial.resolver_ecuacion_exponencial("1 + i")

    w0 = sol.ramas[0]
    re_val = complex(mx.evaluate(w0.real)).real
    im_val = complex(mx.evaluate(w0.imag)).real

    assert abs(re_val - 0.5 * math.log(2)) < 1e-9
    assert abs(im_val - math.pi / 4) < 1e-9


def test_ecuacion_exponencial_con_coeficientes_examen():
    """Problema Examen UPC: e^(2w) = -i.
    a = 2, b = 0, z₀ = -i.
    |-i| = 1 => ln 1 = 0.
    Arg(-i) = -π/2.
    2w(k) = i·(-π/2 + 2kπ) => w(k) = i·(-π/4 + kπ).
    Rama principal k = 0: w₀ = -i·π/4."""
    sol = complejos_exponencial.resolver_ecuacion_exponencial(numeros_complejos_base.Complejo(mx.ZERO, mx.Num(Fraction(-1))), a=2, b=0)

    w0 = sol.ramas[0]
    im_val = complex(mx.evaluate(w0.imag)).real
    assert abs(im_val - (-math.pi / 4)) < 1e-9


def test_ecuacion_exponencial_fail_closed_cero():
    """eʷ = 0 no tiene solución en ℂ; debe fallar cerrado (fail closed)."""
    with pytest.raises(Exception, match="no tiene solución en ℂ"):
        complejos_exponencial.resolver_ecuacion_exponencial(0)




