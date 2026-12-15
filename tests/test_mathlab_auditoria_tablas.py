"""Auditoría de tablas de MATH_LAB.md (2026-10-17): los 13 huecos y T-23."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import graficas_caracteristicas
from academic_core.domain.circuits.mathlab import mvexpr as mx


def _calc(op, entrada):
    return C.calcular(C.Peticion(op, entrada))


# -- [E] cálculo vectorial ------------------------------------------------------


def test_tangente_a_la_interseccion_esfera_plano():
    r = _calc("vectorial", {"calculo": "tangente_curva", "punto": {"x": 1, "y": 0, "z": 1},
                            "curva": {"F": "x^2+y^2+z^2-2", "G": "z-1"}})
    assert r.exacto == "recta tangente: (x, y, z) = (1, 0, 1) + λ·(0, -2, 0); plano normal: −2·y = 0"


def test_interseccion_no_regular_si_las_normales_son_paralelas():
    # dos esferas tangentes en (1, 0, 0): ∇F ∥ ∇G
    r = _calc("vectorial", {"calculo": "tangente_curva", "punto": {"x": 1, "y": 0, "z": 0},
                            "curva": {"F": "x^2+y^2+z^2-1", "G": "(x-2)^2+y^2+z^2-1"}})
    assert "paralelos" in r.exacto


# -- [E] probabilidad -----------------------------------------------------------


def test_competicion_de_exponenciales():
    r = _calc("probabilidad", {"calculo": "competicion_exponencial", "tasas": [1, 2, 3]})
    assert r.exacto == {"min ~ Exp": "6", "E[min]": "1/6", "P(gana 1)": "1/6",
                        "P(gana 2)": "1/3", "P(gana 3)": "1/2"}


def test_lmmse_y_ortogonalidad():
    r = _calc("probabilidad", {"calculo": "lmmse", "media_x": 1, "media_y": [0, 2],
                               "cov_xy": [1, 1], "cov_yy": [[2, 1], [1, 2]], "var_x": 2})
    assert r.exacto["h"] == "1/3, 1/3" and r.exacto["ECM"] == "4/3"


def test_esperanza_condicional_continua():
    r = _calc("probabilidad", {"calculo": "esperanza_condicional", "densidad": "x+y",
                               "desde": "0", "hasta": "1", "y": "1/2"})
    assert r.exacto["E[X|Y=1/2]"] == "7/12"
    r = _calc("probabilidad", {"calculo": "esperanza_condicional", "densidad": "2",
                               "desde": "0", "hasta": "y"})
    assert r.exacto["E[X|Y=y]"] == "1/2*y"


# -- [E] álgebra lineal ---------------------------------------------------------


def test_descomposicion_en_suma_directa_y_no_unica():
    r = _calc("espacios", {"calculo": "descomposicion", "w": [3, 1, 2],
                           "F": [[1, 0, 0], [0, 1, 0]], "G": [[1, 1, 1]]})
    assert r.exacto == "w = (1, -1, 0) + (2, 2, 2); única (F ⊕ G)"
    r = _calc("espacios", {"calculo": "descomposicion", "w": [3, 1, 2],
                           "F": [[1, 0, 0], [0, 1, 0]], "G": [[1, 0, 0], [0, 0, 1]]})
    assert "no única" in r.exacto


def test_subespacios_sobre_c():
    r = _calc("espacios", {"calculo": "suma_interseccion", "cuerpo": "C",
                           "F": [["1", "i"]], "G": [["i", "-1"]]})
    # (i, −1) = i·(1, i): la misma recta compleja
    assert "dim 1" in r.exacto and "F∩G = ⟨(i, -1)⟩" in r.exacto


def test_gram_schmidt_con_matriz_de_gram():
    r = _calc("espacios", {"calculo": "gram_schmidt_producto", "vectores": [[1, 0], [0, 1]],
                           "gram": [[2, 1], [1, 2]]})
    assert r.exacto.startswith("⟨(1, 0), (-1/2, 1)⟩")
    with pytest.raises(Exception, match="Sylvester"):
        _calc("espacios", {"calculo": "gram_schmidt_producto", "vectores": [[1, 0]],
                           "gram": [[1, 2], [2, 1]]})


@pytest.mark.parametrize("gram, valores", [
    ([["1", "a"], ["a", "4"]], "(-2, 2)"),
    ([["1", "a"], ["a", "2"]], "(-sqrt(2), sqrt(2))"),
    ([["a", "1", "0"], ["1", "a", "0"], ["0", "0", "1"]], "(1, +∞)"),
])
def test_producto_escalar_con_parametro(gram, valores):
    r = _calc("espacios", {"calculo": "producto_escalar", "gram": gram, "parametro": "a"})
    assert r.exacto.endswith(f"a ∈ {valores}")


def test_svd_exacta():
    r = _calc("algebra", {"calculo": "svd", "matriz": [[3, 0], [4, 5]]})
    assert r.exacto.startswith("Σ = diag(3*sqrt(5), sqrt(5))")
    r = _calc("algebra", {"calculo": "svd", "matriz": [[1, 1], [1, 1]]})
    assert "rango 1" in r.exacto


def test_svd_con_espectro_irracional_ya_se_resuelve():
    r = _calc("algebra", {"calculo": "svd", "matriz": [[1, 2], [3, 4]]})
    assert r.ok
    assert "Σ = diag(" in r.exacto
    assert "sqrt(" in r.exacto


# -- calculadoras elementales ---------------------------------------------------


@pytest.mark.parametrize("datos, esperado", [
    ({"a": 3, "b": 4, "c": 5}, "C = 90°; área = 6"),
    ({"a": 5, "b": 7, "C": 60}, "c = 6.245"),
    ({"A": 40, "B": 60, "c": 10}, "C = 80°"),
])
def test_triangulos(datos, esperado):
    assert esperado in _calc("triangulo", datos).exacto


def test_triangulo_caso_ambiguo_y_sin_solucion():
    r = _calc("triangulo", {"a": 6, "b": 8, "A": 40})
    assert "triángulo 1" in r.exacto and "triángulo 2" in r.exacto
    with pytest.raises(Exception, match="no existe"):
        _calc("triangulo", {"a": 1, "b": 8, "A": 40})


def test_porcentajes():
    assert _calc("porcentajes", {"calculo": "regla_tres", "a": 3, "b": 12, "c": 5}).exacto == "x = 20"
    assert _calc("porcentajes", {"calculo": "regla_tres", "a": 4, "b": 6, "c": 3,
                                 "tipo": "inversa"}).exacto == "x = 8"
    assert _calc("porcentajes", {"calculo": "variacion", "inicial": 80, "final": 100}).exacto == "25 %"
    assert _calc("porcentajes", {"calculo": "encadenadas",
                                 "porcentajes": [20, -20]}).exacto == "variación total -4 %"


def test_impuestos_por_tramos_marginales():
    r = _calc("impuestos", {"base": 30000,
                            "tramos": [[12450, 19], [20200, 24], [35200, 30], [None, 37]]})
    assert r.exacto.startswith("cuota = 14331/2 (7165.50)")
    assert "tipo marginal 30 %" in r.exacto


def test_transformacion_de_graficas():
    r = _calc("transformacion_grafica", {"f": "x^2", "a": -2, "c": 3, "d": 1})
    assert r.exacto.startswith("g(x) = -2*(x - 3)^2 + 1")
    assert {s.name for s in r.grafica.series} == {"f", "g"}


# -- redes neuronales y complejidad ---------------------------------------------


def test_capas_de_red():
    assert _calc("aprende", {"calculo": "convolucion_salida", "W": 32, "K": 5, "P": 2,
                             "S": 2}).exacto == "O = 16"
    r = _calc("aprende", {"calculo": "parametros", "capas": [
        {"tipo": "conv", "k": 3, "c_in": 3, "c_out": 16}, {"tipo": "bn", "canales": 16},
        {"tipo": "densa", "entrada": 256, "salida": 10}]})
    assert r.exacto.startswith("3050 parámetros")
    assert _calc("aprende", {"calculo": "batch_norm", "lote": [1, 2, 3, 4]}).exacto.startswith(
        "y = (-1.34164")
    assert _calc("aprende", {"calculo": "dropout", "p": "0.2"}).exacto == "escala = 1/(1 − p) = 5/4"


def test_complejidad():
    assert "Θ(n^2)" in _calc("discreta", {"calculo": "complejidad", "f": "3*n^2+n",
                                          "g": "n^2"}).exacto
    r = _calc("discreta", {"calculo": "complejidad",
                           "funciones": ["n^2", "ln(n)", "2^n", "n*ln(n)", "sqrt(n)", "5*n^2+1"]})
    assert r.exacto == "ln(n) ≺ sqrt(n) ≺ n*ln(n) ≺ n^2 ~ 5*n^2+1 ≺ 2^n"


# -- T-23: asíntotas ------------------------------------------------------------


@pytest.mark.parametrize("expr, asintotas", [
    ("(2*x+1)/(x-3)", ("x = 3", "y = 2")),       # antes faltaba x = 3
    ("(x^2+1)/x", ("x = 0", "y = x")),
    ("x/(x^2-4)", ("x = -2", "x = 2", "y = 0")),
    ("(x-1)/(x^2-1)", ("x = -1", "y = 0")),      # x = 1 es un hueco evitable
])
def test_asintotas_verticales_horizontales_y_oblicuas(expr, asintotas):
    assert graficas_caracteristicas.caracteristicas(mx.parse(expr)).asintotas == asintotas


def test_gram_schmidt_con_la_traza_en_la_posicion_de_g_da_un_error_claro():
    # La fusión de main (a4eab79) cambió la firma a gram_schmidt(vects, G=None,
    # trace=None); tres llamadas seguían pasando la traza en segunda posición.
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL
    from academic_core.domain.circuits.mathlab.trace import Trace
    from academic_core.errors import ValidationError

    with pytest.raises(ValidationError, match="la traza va por nombre"):
        AL.gram_schmidt([[1, 1], [1, 0]], Trace())
    assert AL.gram_schmidt([[1, 1], [1, 0]], trace=Trace())[0] == [1, 1]
