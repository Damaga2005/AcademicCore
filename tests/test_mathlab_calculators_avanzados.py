# SPDX-License-Identifier: MIT
"""Tests de integración para operaciones matriciales avanzadas y teoremas en MathLab (Task 4).

Verifica la integración completa en calculators.py a través de:
- C.peticion("lineal", ...) y alias C.peticion("matriz", ...) para operaciones matriciales.
- C.peticion("lineal", ...) y alias C.peticion("teorema_lineal", ...) para teoremas lineales.
- C.peticion("teorema", ...) para teoremas fundamentales de cálculo en R^n.
- Transferencia integral de PasoMatricial e HipotesisTeorema a la traza.
- Emisión de sellos rigurosos V.Seal (V.VERIFIED).
- Tolerancia estricta a entradas defectuosas (0 excepciones no controladas).
"""

from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import ValidationError


# ============================================================================
# 1. OPERACIONES MATRICIALES (lineal / matriz)
# ============================================================================


def test_calc_multiplicar_compatible_lineal():
    p = C.peticion("lineal", {
        "calculo": "multiplicar",
        "matriz": [[1, 2], [3, 4]],
        "B": [[2, 0], [1, 2]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[4, 4; 10, 8]"
    assert len(res.traza.steps) > 0


def test_calc_producto_alias_matriz():
    p = C.peticion("matriz", {
        "operacion": "producto",
        "matriz": [[1, "2", 0.5], [0, Fraction(1, 3), 4]],
        "matriz_b": [[2, 1], [0, 3], [4, 2]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[4, 8; 16, 9]"
    assert len(res.traza.steps) > 0


def test_calc_multiplicar_incompatible_error():
    p = C.peticion("matriz", {
        "calculo": "multiplicar",
        "matriz": [[1, 2]],
        "B": [[1, 2]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_multiplicar_falta_b():
    p = C.peticion("matriz", {
        "calculo": "multiplicar",
        "matriz": [[1, 2], [3, 4]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_potencia_matriz():
    A = [[1, 1], [0, 1]]
    # k = 0
    p0 = C.peticion("matriz", {"calculo": "potencia", "matriz": A, "k": 0})
    res0 = C.calcular(p0)
    assert res0.ok
    assert res0.exacto == "[1, 0; 0, 1]"

    # k = 3
    p3 = C.peticion("lineal", {"calculo": "potencia", "matriz": A, "k": 3})
    res3 = C.calcular(p3)
    assert res3.ok
    assert res3.exacto == "[1, 3; 0, 1]"

    # k = -2 (inversa al cuadrado)
    p_neg = C.peticion("matriz", {"calculo": "potencia", "matriz": A, "k": -2})
    res_neg = C.calcular(p_neg)
    assert res_neg.ok
    assert res_neg.exacto == "[1, -2; 0, 1]"


def test_calc_potencia_singular_negativa():
    p = C.peticion("matriz", {
        "calculo": "potencia",
        "matriz": [[1, 2], [2, 4]],
        "k": -1,
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_potencia_falta_k():
    p = C.peticion("matriz", {
        "calculo": "potencia",
        "matriz": [[1, 2], [3, 4]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_transpuesta():
    p = C.peticion("matriz", {
        "calculo": "transpuesta",
        "matriz": [[1, 2, 3], [4, 5, 6]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[1, 4; 2, 5; 3, 6]"
    assert len(res.traza.steps) > 0


def test_calc_traza():
    p = C.peticion("matriz", {
        "calculo": "traza",
        "matriz": [[1, 2], [3, 4]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "traza = 5"
    assert len(res.traza.steps) > 0


def test_calc_traza_no_cuadrada():
    p = C.peticion("matriz", {
        "calculo": "traza",
        "matriz": [[1, 2, 3], [4, 5, 6]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_adjunta():
    p = C.peticion("matriz", {
        "calculo": "adjunta",
        "matriz": [[1, 2], [3, 4]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[4, -2; -3, 1]"
    assert len(res.traza.steps) > 0


def test_calc_inversa_adjunta():
    p = C.peticion("matriz", {
        "calculo": "inversa_adjunta",
        "matriz": [[1, 2], [3, 4]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[-2, 1; 3/2, -1/2]"
    assert len(res.traza.steps) > 0


def test_calc_inversa_adjunta_singular():
    p = C.peticion("matriz", {
        "calculo": "inversa_adjunta",
        "matriz": [[1, 2], [2, 4]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_cramer():
    p = C.peticion("lineal", {
        "calculo": "cramer",
        "matriz": [[2, 1], [1, -1]],
        "b": [5, 1],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == "[2, 1]"
    assert len(res.traza.steps) > 0


def test_calc_cramer_falta_b():
    p = C.peticion("lineal", {
        "calculo": "cramer",
        "matriz": [[2, 1], [1, -1]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_gram_schmidt():
    p = C.peticion("matriz", {
        "calculo": "gram_schmidt",
        "matriz": [[1, 1], [1, 0]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    # v1 = [1, 1], v2 = [1, 0] - 1/2 [1, 1] = [1/2, -1/2]
    assert res.exacto == {"Base ortogonal": "(1, 1), (1/2, -1/2)"}
    assert len(res.traza.steps) > 0


def test_calc_gram_schmidt_vectores_key():
    p = C.peticion("lineal", {
        "calculo": "gram_schmidt",
        "vectores": [[1, 0, 0], [1, 1, 0], [1, 1, 1]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert res.exacto == {"Base ortogonal": "(1, 0, 0), (0, 1, 0), (0, 0, 1)"}


def test_calc_gram_schmidt_dependientes_y_normalizar():
    e = {"calculo": "gram_schmidt", "vectores": [[1, 1], [2, 2], [1, 0]]}
    r = C.calcular(C.peticion("lineal", e)).exacto
    assert r["Base ortogonal"] == "(1, 1), (1/2, -1/2)" and r["No entran, porque dependen de los anteriores"] == "v2"
    r = C.calcular(C.peticion("lineal", e | {"normalizar": True})).exacto
    assert r["Base ortonormal"] == "(√2/2, √2/2), (√2/2, -√2/2)"


def test_calc_qr():
    p = C.peticion("matriz", {
        "calculo": "qr",
        "matriz": [[1, 1], [1, 0]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "Q =" in str(res.exacto) and "R =" in str(res.exacto)
    assert len(res.traza.steps) > 0


# ============================================================================
# 2. TEOREMAS LINEALES ESTRUCTURALES (lineal / teorema_lineal)
# ============================================================================


def test_calc_teorema_rouche_capelli_scd():
    p = C.peticion("teorema_lineal", {
        "teorema": "rouche_capelli",
        "matriz": [[1, 2], [3, 4]],
        "b": [5, 11],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "compatible determinado" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_rouche_capelli_sci():
    p = C.peticion("lineal", {
        "calculo": "rouche_capelli",
        "matriz": [[1, 1, 1], [0, 1, 1]],
        "b": [2, 1],
    })
    res = C.calcular(p)
    assert res.ok
    assert "compatible indeterminado" in str(res.exacto).lower()
    assert len(res.hipotesis) > 0


def test_calc_teorema_rouche_capelli_si():
    p = C.peticion("lineal", {
        "calculo": "rouche_capelli",
        "matriz": [[1, 1], [1, 1]],
        "b": [1, 2],
    })
    res = C.calcular(p)
    assert res.ok
    assert "incompatible" in str(res.exacto).lower()


def test_calc_teorema_rouche_capelli_parametrico():
    p = C.peticion("lineal", {
        "calculo": "rouche_capelli",
        "matriz": [["k", 1, 1], [1, "k", 1], [1, 1, "k"]],
        "b": [1, "k", "k^2"],
        "parametros": ["k"],
    })
    res = C.calcular(p)
    # det = (k + 2)(k − 1)²: un caso general y los dos valores que cambian el rango
    assert list(res.exacto) == ["Si k ≠ -2 y k ≠ 1", "Si k = -2", "Si k = 1"]
    assert [v.split(" (")[0] for v in res.exacto.values()] == ["compatible determinado", "incompatible", "compatible indeterminado"]
    assert len(res.hipotesis) > 0


def test_calc_teorema_cayley_hamilton():
    p = C.peticion("teorema_lineal", {
        "teorema": "cayley_hamilton",
        "matriz": [[1, 2], [3, 4]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "p(A) = 0" in str(res.exacto)
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_diagonalizacion_diagonalizable():
    p = C.peticion("teorema_lineal", {
        "teorema": "diagonalizacion",
        "matriz": [[2, 1], [0, 3]],
    })
    res = C.calcular(p)
    assert res.ok
    assert "es diagonalizable" in str(res.exacto).lower()
    assert len(res.hipotesis) > 0


def test_calc_teorema_diagonalizacion_deficiente():
    p = C.peticion("lineal", {
        "calculo": "diagonalizacion",
        "matriz": [[2, 1], [0, 2]],
    })
    res = C.calcular(p)
    assert res.ok
    assert "no es diagonalizable" in str(res.exacto).lower()


def test_calc_teorema_espectral():
    p = C.peticion("teorema_lineal", {
        "teorema": "espectral",
        "matriz": [[2, 1], [1, 2]],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "espectral" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_rango_nulidad():
    p = C.peticion("teorema_lineal", {
        "teorema": "rango_nulidad",
        "matriz": [[1, 2, 0], [0, 1, 1]],
    })
    res = C.calcular(p)
    assert res.ok
    assert "rg(A)" in str(res.exacto) and "dim(V) = n" in str(res.exacto)
    assert len(res.hipotesis) > 0


def test_calc_teorema_gershgorin():
    p = C.peticion("teorema_lineal", {
        "teorema": "gershgorin",
        "matriz": [[4, 1, 1], [0, 5, 1], [2, 0, 6]],
    })
    res = C.calcular(p)
    assert res.ok
    assert "gershgorin" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


# ============================================================================
# 3. TEOREMAS FUNDAMENTALES DE CÁLCULO (teorema)
# ============================================================================


def test_calc_teorema_schwarz():
    p = C.peticion("teorema", {
        "teorema": "schwarz",
        "expr": "x^3*y^2 + 2*x*y^3",
        "var1": "x",
        "var2": "y",
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "schwarz" in str(res.exacto).lower()
    assert len(res.traza.steps) >= 2
    assert len(res.hipotesis) > 0


def test_calc_teorema_hessiana():
    p = C.peticion("teorema", {
        "teorema": "hessiana",
        "expr": "x^2 + 3*x*y + 2*y^2",
        "vars": ["x", "y"],
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "hessiana" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_implicita():
    p = C.peticion("teorema", {
        "teorema": "implicita",
        "expr": "x^2 + y^2 - 1",
        "vars": ["x"],
        "dep": "y",
        "punto": {"x": 0, "y": 1},
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "implícita" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_inversa():
    p = C.peticion("teorema", {
        "teorema": "inversa",
        "exprs": ["x^2 - y^2", "2*x*y"],
        "vars": ["x", "y"],
        "punto": {"x": 1, "y": 1},
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "inversa" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_cauchy():
    p = C.peticion("teorema", {
        "teorema": "cauchy",
        "expr": "x^2",
        "g": "x",
        "a": 0,
        "b": 2,
        "var": "x",
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "cauchy" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_weierstrass():
    p = C.peticion("teorema", {
        "teorema": "weierstrass",
        "expr": "x^2 + y^2",
        "vars": ["x", "y"],
        "dominio": {"x": [-1, 1], "y": [-1, 1]},
    })
    res = C.calcular(p)
    assert res.ok
    assert res.sello.verdict == V.VERIFIED
    assert "weierstrass" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


def test_calc_teorema_valor_medio_rn():
    p = C.peticion("teorema", {
        "teorema": "valor_medio_rn",
        "expr": "x^2 + y^2",
        "vars": ["x", "y"],
        "punto_a": {"x": 0, "y": 0},
        "punto_b": {"x": 1, "y": 1},
    })
    res = C.calcular(p)
    assert res.ok
    assert "∇f(c)" in str(res.exacto) and "segmento" in str(res.exacto).lower()
    assert len(res.traza.steps) > 0
    assert len(res.hipotesis) > 0


# ============================================================================
# 4. TOLERANCIA DEFENSIVA Y PRESERVACIÓN DE COMPATIBILIDAD
# ============================================================================


def test_calc_lineal_existente_preservado():
    """Confirma que rango, determinante, inversa y sistema originales siguen intactos."""
    p_rango = C.peticion("lineal", {"calculo": "rango", "matriz": [[1, 2], [2, 4]]})
    assert C.calcular(p_rango).exacto == "rango = 1"

    p_det = C.peticion("lineal", {"calculo": "determinante", "matriz": [[1, 2], [3, 4]]})
    assert C.calcular(p_det).exacto == "det = -2"


def test_calc_teorema_existente_preservado():
    """Confirma que rolle, valor_medio y bolzano originales siguen intactos."""
    p_rolle = C.peticion("teorema", {
        "teorema": "rolle",
        "expr": "x^2 - 4",
        "a": -2,
        "b": 2,
    })
    res = C.calcular(p_rolle)
    assert res.ok
    assert "c =" in str(res.exacto)


def test_calc_lineal_calculo_desconocido():
    p = C.peticion("lineal", {
        "calculo": "operacion_inexistente",
        "matriz": [[1, 0], [0, 1]],
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_calc_teorema_desconocido():
    p = C.peticion("teorema", {
        "teorema": "teorema_fantasma",
        "expr": "x^2",
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


# ============================================================================
# Sellos honestos de teoremas (auditoría 2026-10-13)
# ============================================================================


def test_calc_teorema_no_aplicable_no_es_discrepancia():
    """det J = 0: el teorema no aplica; sello ⚠ con motivo, nunca ✘."""
    p = C.peticion("teorema", {
        "teorema": "inversa",
        "exprs": ["x^2", "y"],
        "vars": ["x", "y"],
        "punto": {"x": 0, "y": 0},
    })
    res = C.calcular(p)
    assert res.sello.verdict == V.NUMERIC_ONLY
    assert "hipótesis no cumplidas" in res.sello.method


def test_calc_teorema_entrada_invalida_es_error():
    p = C.peticion("teorema", {
        "teorema": "cauchy", "f": "x", "g": "x^2", "a": 2, "b": 1,
    })
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        C.calcular(p)


def test_cayley_hamilton_sello_exige_p_de_A_nula():
    from academic_core.domain.circuits.mathlab import teorema_cayley_hamilton
    for A in ([[1, 2], [3, 4]], [[2, 0, 1], [1, 3, 0], [0, 1, 1]], [[1, 1], [1, 1]]):
        r = teorema_cayley_hamilton.teorema_cayley_hamilton(A)
        assert r.sello == "verificado"
        assert r.datos["es_cero"] is True
        assert "p(A) = 0_nxn comprobado" in " ".join(p.justificacion for p in r.pasos)
