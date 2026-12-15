"""Auditoría 2026-10-17: lo que MATH_LAB.md pedía y faltaba, y lo que estaba a medias.

Proyector y simetría, endomorfismos nilpotentes, splines cúbicos, función
generatriz, Gantt de tiempo real, cotas de Singleton y Hamming y microagregación;
además el alias de autovalores en «lineal», ``orden_max`` en el límite por Taylor
y ``con_evidencia`` en el corrector.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import ejercicios as E
from academic_core.domain.circuits.mathlab import limites_e_lhopital_taylor
from academic_core.domain.circuits.mathlab import mvexpr as mx


def _calc(op, entrada):
    return C.calcular(C.Peticion(op, entrada))


# -- álgebra lineal -------------------------------------------------------------


def test_proyector_sobre_una_recta():
    r = _calc("algebra", {"calculo": "proyector", "matriz": [[1, 1, 0]]})
    assert r.exacto.startswith("P = [1/2, 1/2, 0; 1/2, 1/2, 0; 0, 0, 0]")
    assert "dim W = 1" in r.exacto


def test_simetria_respecto_de_un_plano():
    r = _calc("algebra", {"calculo": "simetria", "matriz": [[1, 0, 0], [0, 1, 0]]})
    assert r.exacto.startswith("S = 2P − I = [1, 0, 0; 0, 1, 0; 0, 0, -1]")


def test_proyector_con_generadores_dependientes():
    # dos generadores de la misma recta: P sigue siendo el de la recta (rango 1)
    r = _calc("algebra", {"calculo": "proyector", "matriz": [[1, 2], [2, 4]]})
    assert r.exacto.startswith("P = [1/5, 2/5; 2/5, 4/5]")


@pytest.mark.parametrize("matriz, esperado", [
    ([[1, 0], [0, 0]], "proyector ortogonal; no es simetría; rango = traza = 1"),
    ([[1, 1], [0, 0]], "proyector (oblicuo); no es simetría; rango = traza = 1"),
    ([[0, 1], [1, 0]], "no es proyector; simetría ortogonal"),
    ([[2, 0], [0, 1]], "no es proyector; no es simetría"),
])
def test_analizar_proyector(matriz, esperado):
    assert _calc("algebra", {"calculo": "analizar_proyector", "matriz": matriz}).exacto == esperado


@pytest.mark.parametrize("matriz, esperado", [
    ([[0, 1, 0], [0, 0, 1], [0, 0, 0]], "nilpotente de índice 3"),
    ([[0, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 0]], "2 bloque(s) de tamaño 2"),
    ([[2, -4], [1, -2]], "nilpotente de índice 2"),
    ([[1, 1], [0, 1]], "no es nilpotente"),
])
def test_nilpotente(matriz, esperado):
    assert esperado in _calc("algebra", {"calculo": "nilpotente", "matriz": matriz}).exacto


def test_lineal_reenvia_autovalores_a_algebra():
    # antes: «cálculo desconocido «autovalores»»
    assert _calc("lineal", {"calculo": "autovalores", "matriz": [[2, 1], [1, 2]]}).exacto == "λ = 1, 3"


# -- métodos numéricos ----------------------------------------------------------


def test_spline_natural_coincide_con_scipy():
    scipy = pytest.importorskip("scipy.interpolate")
    pts = [[0, 0], [1, 1], [2, 0], [3, 2]]
    r = _calc("numericos", {"calculo": "spline", "puntos": pts})
    assert r.exacto.startswith("S(x) (natural) =")
    ref = scipy.CubicSpline([p[0] for p in pts], [p[1] for p in pts], bc_type="natural")
    # el primer tramo, evaluado a mano desde los coeficientes devueltos
    from academic_core.domain.circuits.mathlab import numericos_interpolacion
    s = numericos_interpolacion.spline_cubico(pts)
    for x in (0.25, 1.5, 2.75):
        i = min(int(x), 2)
        val = sum(float(c) * x ** k for k, c in enumerate(s.tramos[i]))
        assert val == pytest.approx(float(ref(x)), abs=1e-12)


def test_spline_sujeto_reproduce_una_cubica():
    # x³ con S'(0) = 0 y S'(2) = 12 es su propio spline sujeto
    r = _calc("numericos", {"calculo": "spline", "puntos": [[0, 0], [1, 1], [2, 8]],
                            "tipo": "sujeto", "d0": 0, "dn": 12})
    assert r.exacto == "S(x) (sujeto) = [0, 1]: x³; [1, 2]: x³"


def test_spline_sujeto_sin_derivadas_se_rechaza():
    with pytest.raises(Exception, match="d0"):
        _calc("numericos", {"calculo": "spline", "puntos": [[0, 0], [1, 1]], "tipo": "sujeto"})


# -- probabilidad ---------------------------------------------------------------


@pytest.mark.parametrize("entrada, media, varianza", [
    ({"pmf": {"0": "1/4", "1": "1/2", "2": "1/4"}}, "1", "1/2"),
    ({"ley": "poisson", "parametros": {"lambda": 3}}, "3", "3"),
    ({"ley": "binomial", "parametros": {"n": 10, "p": "1/3"}}, "10/3", "20/9"),
    ({"ley": "geometrica", "parametros": {"p": "1/4"}}, "4", "12"),
    ({"ley": "geometrica", "parametros": {"p": "1/4", "desde": 0}}, "3", "12"),
])
def test_funcion_generatriz(entrada, media, varianza):
    r = _calc("probabilidad", {"calculo": "generatriz", **entrada})
    assert r.exacto["E[X]"] == media and r.exacto["Var X"] == varianza
    assert "exp(t)" in r.exacto["M(t)"]


def test_generatriz_rechaza_una_pmf_que_no_suma_uno():
    with pytest.raises(Exception, match="suman 1"):
        _calc("probabilidad", {"calculo": "generatriz", "pmf": {"0": "1/2", "1": "1/3"}})


# -- tiempo real, códigos y privacidad ------------------------------------------


def test_tiempo_real_dibuja_el_gantt():
    r = _calc("discreta", {"calculo": "tiempo_real",
                           "tareas": [{"C": 1, "T": 4}, {"C": 2, "T": 6}, {"C": 3, "T": 12}]})
    assert ("Gantt: τ1 [0, 1), τ2 [1, 3), τ3 [3, 4), τ1 [4, 5), τ3 [5, 6), "
            "τ2 [6, 8), τ1 [8, 9), τ3 [9, 10)") in r.exacto
    nombres = {s.name for s in r.grafica.series}
    assert nombres == {"τ1", "τ2", "τ3"}


def test_hamming_7_4_es_perfecto_y_cumple_singleton():
    G = [[1, 0, 0, 0, 1, 1, 0], [0, 1, 0, 0, 1, 0, 1], [0, 0, 1, 0, 0, 1, 1], [0, 0, 0, 1, 1, 1, 1]]
    r = _calc("codigos", {"calculo": "codigo", "G": G})
    assert "Singleton d ≤ 4" in r.exacto and "perfecto" in r.exacto


def test_cotas_repeticion_es_mds_y_perfecto():
    assert _calc("codigos", {"calculo": "cotas", "n": 5, "k": 1, "d": 5}).exacto == \
        "Singleton d ≤ 5 (MDS); Hamming perfecto"


def test_cotas_rechazan_un_codigo_imposible():
    with pytest.raises(Exception, match="no existe"):
        _calc("codigos", {"calculo": "cotas", "n": 7, "k": 4, "d": 5})


def test_microagregacion_mdav():
    r = _calc("codigos", {"calculo": "microagregacion", "registros": [1, 2, 3, 10, 11, 12, 30],
                          "k": 3})
    assert r.exacto == "2 grupos [[4, 5, 6], [0, 1, 2, 3]]; pérdida SSE/SST = 1463/3144"


def test_microagregacion_pide_k_registros():
    with pytest.raises(Exception, match="k ≥ 2"):
        _calc("codigos", {"calculo": "microagregacion", "registros": [1, 2], "k": 3})


# -- lo que estaba a medias -----------------------------------------------------


def test_limite_por_taylor_respeta_orden_max():
    e = mx.parse("(x - sin(x))/x^3")
    for orden in (5, 7):
        r = limites_e_lhopital_taylor.resolver_taylor(e, "x", "0", 1, orden_max=orden)
        assert f"o(x^{orden})" in r.pasos[1].despues and r.valor == "1/6"
    assert "x^7" in limites_e_lhopital_taylor.resolver_taylor(e, "x", "0", 1, orden_max=7).pasos[1].despues


def test_limite_por_taylor_no_confunde_asin_con_sin():
    r = limites_e_lhopital_taylor.resolver_taylor(mx.parse("(asin(x) - x)/x^3"), "x", "0", 1)
    assert r is not None
    assert not any(d.startswith("sin(") for d in r.pasos[1].despues.split("; "))


def test_corrector_con_evidencia():
    ex = E.Ejercicio("a", "t", "s", "expresion", "e", solucion="(x^2-1)/(x-1)")
    v = E.corrige(ex, "x+1", con_evidencia=True)
    assert v.correcto and "forma canónica" in v.evidencia
    assert E.corrige(ex, "x+1").evidencia == ""
