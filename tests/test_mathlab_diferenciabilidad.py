# SPDX-License-Identifier: MIT
"""Continuidad, derivabilidad y diferenciabilidad en ℝ y ℝⁿ (calculadora «diferenciabilidad»).

Los casos son los de examen: cada uno separa una propiedad de la siguiente
(continua sin parciales, parciales sin diferenciabilidad, diferenciable sin C¹).
"""

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import estudio_diferenciabilidad as DF
from academic_core.domain.circuits.mathlab import limites_motor
from academic_core.domain.circuits.mathlab import limites_completo
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import UnsupportedError, ValidationError

P = mx.parse
O2 = {"x": 0, "y": 0}


def _punto(expr, valor=None, vars=("x", "y"), punto=None):
    return DF.estudio_punto(P(expr), list(vars), punto or {v: 0 for v in vars}, valor)


# --- derivadas parciales de orden n -----------------------------------------

def test_parcial_tercer_orden_tres_variables():
    p = DF.derivada_parcial(P("x^2*y^3*z + sin(x*z)"), ["x", "y", "z"])
    assert p.nombre() == "∂^3f/∂z∂y∂x"
    assert V.check_equivalence(p.expr, P("6*x*y^2"))[0]
    assert p.sello.verdict == V.VERIFIED


def test_todas_las_de_orden_k():
    ps = DF.derivadas_orden(P("x^3*y + y^2*z"), ["x", "y", "z"], 2)
    assert len(ps) == 6
    por_nombre = {p.orden: p.expr for p in ps}
    assert V.check_equivalence(por_nombre[("x", "x")], P("6*x*y"))[0]
    assert V.check_equivalence(por_nombre[("y", "z")], P("2*y"))[0]


def test_orden_k_invalido():
    with pytest.raises(ValidationError):
        DF.derivadas_orden(P("x"), ["x"], 0)
    with pytest.raises(UnsupportedError):
        DF.derivadas_orden(P("x"), ["a", "b", "c", "d", "e"], 5)


# --- estudio en un punto, dos variables ----------------------------------------

def test_discontinua_en_el_origen():
    r = _punto("x*y/(x^2+y^2)", 0)
    assert r.continua is False and r.diferenciable is False
    # las parciales existen (son 0) aunque no sea continua
    assert all(p.existe and DF._mismo_valor(p.valor, P("0")) for p in r.parciales.values())


def test_continua_con_parciales_pero_no_diferenciable():
    r = _punto("x^2*y/(x^2+y^2)", 0)
    assert r.continua is True
    assert r.diferenciable is False
    assert any("no es lineal" in m for m in r.motivos)


def test_diferenciable_y_c1():
    r = _punto("x^2*y^2/(x^2+y^2)", 0)
    assert (r.continua, r.diferenciable, r.c1) == (True, True, True)


def test_diferenciable_pero_no_c1():
    """(x²+y²)·sin(1/√(x²+y²)): el resto es r·sin(1/r) → 0, pero las parciales oscilan."""
    r = _punto("(x^2+y^2)*sin(1/sqrt(x^2+y^2))", 0)
    assert r.continua is True
    assert r.diferenciable is True
    assert r.c1 is False


def test_parciales_nulas_sin_diferenciabilidad_con_valor_absoluto():
    r = _punto("sqrt(abs(x*y))")
    assert r.continua is True
    assert r.diferenciable is False


def test_punto_regular():
    r = _punto("exp(x*y) + x")
    assert r.regular and (r.continua, r.diferenciable, r.c1) == (True, True, True)
    assert DF._mismo_valor(r.parciales["x"].valor, P("1"))


def test_tres_variables_regular_y_refutacion_por_rectas():
    r = _punto("x*y*z", vars=("x", "y", "z"), punto={"x": 1, "y": 2, "z": 3})
    assert r.diferenciable is True
    r = _punto("x*y*z/(x^2+y^2+z^2)", 0, vars=("x", "y", "z"))
    assert r.diferenciable is False          # D_(1,1,1) f = 1/3 ≠ ∇f·v = 0
    assert r.continua is None                 # en ℝ³ no se prueba: se dice


# --- una variable ------------------------------------------------------------

def test_valor_absoluto_no_derivable():
    r = _punto("abs(x)", vars=("x",))
    assert r.continua is True and r.diferenciable is False
    iz, de = r.laterales["x"]
    assert DF._mismo_valor(iz.valor, P("-1")) and DF._mismo_valor(de.valor, P("1"))


def test_x2_sin_1_x_derivable_no_c1():
    r = _punto("x^2*sin(1/x)", 0, vars=("x",))
    assert (r.continua, r.diferenciable, r.c1) == (True, True, False)


def test_evitable():
    r = _punto("sin(x)/x", 0, vars=("x",))
    assert r.continua is False
    assert any("evitable" in m for m in r.motivos)
    assert _punto("sin(x)/x", 1, vars=("x",)).diferenciable is True


@pytest.mark.parametrize("expr, disc, nod", [
    ("1/x", {"0": "infinita"}, {}),
    ("abs(x-1)+1/(x+2)", {"-2": "infinita"}, {"1": "anguloso"}),
    ("(x^2-1)/(x-1)", {"1": "evitable"}, {}),
    ("sqrt(x)", {}, {"0": "vertical"}),
    ("x^(2/3)", {}, {"0": "retroceso"}),
    ("abs(x^2-4)", {}, {"-2": "anguloso", "2": "anguloso"}),
    ("sin(x)/abs(x)", {"0": "salto"}, {}),
    ("x*abs(x)", {}, {}),
])
def test_estudio_global(expr, disc, nod):
    r = DF.estudio_global_1v(P(expr))

    def mapa(ps):
        return {mx.text(p.x): p.tipo for p in ps}

    d, n = mapa(r.discontinuidades), mapa(r.no_derivable)
    assert set(d) == set(disc) and set(n) == set(nod)
    for k, v in disc.items():
        assert v in d[k]
    for k, v in nod.items():
        assert v in n[k]


def test_global_periodica_se_niega_con_motivo():
    with pytest.raises(UnsupportedError):
        DF.estudio_global_1v(P("floor(x)"))


# --- la calculadora ------------------------------------------------------------

def test_calculadora_punto_verificada():
    res = C.calcular(C.peticion("diferenciabilidad", {
        "calculo": "punto", "expr": "x^2*y/(x^2+y^2)", "vars": ["x", "y"],
        "punto": O2, "valor": 0}))
    assert res.sello.verdict == V.VERIFIED
    assert "diferenciable: no" in res.exacto


def test_calculadora_no_decidido_no_se_sella_verificado():
    res = C.calcular(C.peticion("diferenciabilidad", {
        "calculo": "punto", "expr": "x*y*z/(x^2+y^2+z^2)", "vars": ["x", "y", "z"],
        "punto": {"x": 0, "y": 0, "z": 0}, "valor": 0}))
    assert res.sello.verdict == V.NUMERIC_ONLY


def test_calculadora_parcial_y_global():
    res = C.calcular(C.peticion("diferenciabilidad", {
        "calculo": "parcial", "expr": "x^2*y^3", "orden": "x, y, y"}))
    assert res.sello.verdict == V.VERIFIED
    res = C.calcular(C.peticion("diferenciabilidad", {"calculo": "global", "expr": "abs(x)"}))
    assert "anguloso" in res.exacto


def test_calculadora_entradas_malas():
    for e in ({"calculo": "punto", "expr": "x*y"},
              {"calculo": "parcial", "expr": "x"},
              {"calculo": "punto", "expr": "x*y", "punto": {"x": "a", "y": 0}},
              {"calculo": "nada", "expr": "x"}):
        with pytest.raises(ValidationError, match="BAD_INPUT"):
            C.calcular(C.peticion("diferenciabilidad", e))


# --- regresiones del motor de límites encontradas al construir esto -------------

@pytest.mark.parametrize("expr, valor", [
    ("t^2*sin(1/t)/t", "0"),            # antes daba «no existe: 1 y −1»
    ("t^3*sin(1/t)/t^2", "0"),          # antes daba +∞
    ("t*sin(1/t) + t", "0"),            # antes se negaba
    ("2*t*sin(1/t) - cos(1/t)", "no existe (oscila)"),
    ("t*(cos(1/t)/t)", "no existe (oscila)"),
])
def test_limite_acotada_por_infinitesimo(expr, valor):
    assert limites_motor.limite(P(expr), "t", "0").texto() == valor


def test_limite_derivada_de_x2_sin_1_x_oscila():
    """La derivada tal como sale del motor (x²·cos(1/x)·(−1/x²)) también oscila."""
    from academic_core.domain.circuits.mathlab import derive_mv as D

    d = D.differentiate(P("x^2*sin(1/x)"), "x")
    assert limites_motor.limite(d, "x", "0").texto() == "no existe (oscila)"


@pytest.mark.parametrize("expr", ["abs(t)/t", "t/sqrt(t^2)", "t^3/(3*t^2)^(3/2)"])
def test_metodo_pedagogico_no_impone_un_lateral(expr):
    """El orquestador de pasos ya no da el límite por la derecha como bilateral."""
    p = limites_completo.resolver_limite_completo(P(expr), "t", "0")
    assert p.valor == "no existe" and p.laterales
