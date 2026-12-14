# SPDX-License-Identifier: MIT
"""Tests para la resolución de límites paso a paso (limites_metodos.py)."""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab import limites_cero_conjugado
from academic_core.domain.circuits.mathlab import limites_clasificar
from academic_core.domain.circuits.mathlab import limites_completo
from academic_core.domain.circuits.mathlab import limites_e_lhopital_taylor
from academic_core.domain.circuits.mathlab import limites_grados_infinitesimos
from academic_core.domain.circuits.mathlab import limites_procedimiento_base


def test_data_model_paso_y_procedimiento():
    paso1 = limites_procedimiento_base.PasoResolucion(
        titulo="Identificación de la indeterminación",
        antes="lim(sin(x)/x, x->0)",
        despues="0/0",
        justificacion="Sustitución directa de x=0 da sin(0)/0 = 0/0",
        regla="indeterminacion.0_sobre_0",
    )
    paso2 = limites_procedimiento_base.PasoResolucion(
        titulo="Aplicación de infinitésimo equivalente",
        antes="sin(x)/x",
        despues="x/x = 1",
        justificacion="Cuando x -> 0, sin(x) ~ x",
        regla="infinitesimo.seno",
    )
    proc = limites_procedimiento_base.ProcedimientoLimite(
        metodo="infinitesimos",
        indeterminacion="0/0",
        pasos=(paso1, paso2),
        valor="1",
        expr=mx.Num(1),
    )
    lineas = proc.como_lineas()
    assert len(lineas) >= 2
    assert "0/0" in proc.texto()
    assert "sin(x) ~ x" in proc.texto()

    # Conversión a Trace de MathLab
    tr = Trace()
    proc.a_trace(tr)
    assert len(tr) == 3  # método + 2 pasos
    assert tr.steps[0].kind == "metodo"
    assert tr.steps[1].kind == "regla"


def test_contexto_limite_1v_y_multivariable():
    ctx_1v = limites_procedimiento_base.ContextoLimite(vars=("x",), punto={"x": "0"}, lado="+")
    assert ctx_1v.es_multivariable is False
    assert ctx_1v.punto_str("x") == "0"

    ctx_nv = limites_procedimiento_base.ContextoLimite(
        vars=("x", "y"),
        punto={"x": "0", "y": "0"},
        camino="y = m*x",
    )
    assert ctx_nv.es_multivariable is True
    assert ctx_nv.camino == "y = m*x"
    assert "y = m*x" in ctx_nv.descripcion()


@pytest.mark.parametrize("expr_str,punto,lado,tipo_esperado", [
    ("sin(x)/x", "0", 1, "0/0"),
    ("(x^2 - 1)/(x - 1)", "1", 1, "0/0"),
    ("(3*x^2 + 1)/(2*x^2 - 5)", "oo", 1, "∞/∞"),
    ("ln(x)/x", "oo", 1, "∞/∞"),
    ("x*ln(x)", "0", 1, "0·∞"),
    ("x*sin(1/x)", "0", 1, "0_acotada"),
    ("sin(x)/x", "oo", 1, "0_acotada"),
    ("(1 + 1/x)^x", "oo", 1, "1^∞"),
    ("x^x", "0", 1, "0^0"),
    ("x^(1/x)", "oo", 1, "∞^0"),
    ("1/x - 1/sin(x)", "0", 1, "∞ - ∞"),
    ("sqrt(x^2 + x) - x", "oo", 1, "∞ - ∞"),
    ("x^2 + 5", "2", 1, "determinada"),
])
def test_clasificar_indeterminaciones(expr_str, punto, lado, tipo_esperado):
    expr = mx.parse(expr_str)
    tipo, explicacion = limites_clasificar.clasificar_indeterminacion(expr, "x", punto, lado)
    assert tipo == tipo_esperado, f"Esperado {tipo_esperado}, obtenido {tipo} ({explicacion})"
    assert len(explicacion) > 0


def test_reducir_indeterminacion_numero_e():
    expr = mx.parse("(1 + 2/x)^(3*x)")
    nueva_expr, pasos = limites_clasificar.reducir_indeterminacion(expr, "x", "oo", "1^∞")
    assert len(pasos) >= 1
    assert "exp" in mx.text(nueva_expr)
    assert any("número e" in p.justificacion.lower() or "1^∞" in p.titulo for p in pasos)


def test_reducir_indeterminacion_cero_por_infinito():
    expr = mx.parse("x*ln(x)")
    nueva_expr, pasos = limites_clasificar.reducir_indeterminacion(expr, "x", "0", "0·∞")
    assert len(pasos) >= 1
    assert isinstance(nueva_expr, mx.Div)  # ln(x) / (1/x)


def test_resolver_cero_por_acotada():
    # Caso 1: x*sin(1/x) cuando x -> 0
    expr1 = mx.parse("x*sin(1/x)")
    res1 = limites_cero_conjugado.resolver_cero_por_acotada(expr1, "x", "0", 1)
    assert res1 is not None
    assert res1.metodo == "cero_por_acotada"
    assert res1.valor == "0"
    assert any("emparedado" in p.justificacion.lower() or "acotad" in p.justificacion.lower() for p in res1.pasos)
    assert any("-1 <= sin" in p.despues or "|sin" in p.despues or "[-1, 1]" in p.despues for p in res1.pasos)

    # Caso 2: sin(x)/x cuando x -> oo
    expr2 = mx.parse("sin(x)/x")
    res2 = limites_cero_conjugado.resolver_cero_por_acotada(expr2, "x", "oo", 1)
    assert res2 is not None
    assert res2.valor == "0"
    assert len(res2.pasos) >= 2


def test_resolver_factorizacion():
    # (x^3 - 8)/(x - 2) en x -> 2  (da 12)
    expr = mx.parse("(x^3 - 8)/(x - 2)")
    res = limites_cero_conjugado.resolver_factorizacion(expr, "x", "2", 1)
    assert res is not None
    assert res.metodo == "factorizacion"
    assert res.valor == "12"
    assert any("(x - 2)" in p.despues or "(x - 2)" in p.justificacion for p in res.pasos)
    assert any("simplific" in p.titulo.lower() for p in res.pasos)


def test_resolver_conjugado():
    # (sqrt(x + 1) - 1)/x en x -> 0  (da 1/2)
    expr = mx.parse("(sqrt(x + 1) - 1)/x")
    res = limites_cero_conjugado.resolver_conjugado(expr, "x", "0", 1)
    assert res is not None
    assert res.metodo == "conjugado"
    assert res.valor == "1/2"
    assert any("conjugado" in p.titulo.lower() or "conjugado" in p.justificacion.lower() for p in res.pasos)


def test_resolver_grados_infinito():
    # (3*x^2 + 1)/(2*x^2 - 5) en x -> oo (da 3/2)
    expr = mx.parse("(3*x^2 + 1)/(2*x^2 - 5)")
    res = limites_grados_infinitesimos.resolver_grados_infinito(expr, "x", "oo", 1)
    assert res is not None
    assert res.metodo == "grados_infinito"
    assert res.valor == "3/2"
    assert any("grado" in p.justificacion.lower() for p in res.pasos)


@pytest.mark.parametrize("expr_str,punto,val_esperado", [
    ("sin(x)/x", "0", "1"),
    ("(1 - cos(x))/x^2", "0", "1/2"),
    ("(exp(x) - 1)/x", "0", "1"),
    ("ln(1 + 3*x)/x", "0", "3"),
    ("tan(2*x)/sin(5*x)", "0", "2/5"),
    ("asin(x)/x", "0", "1"),
    ("atan(x)/x", "0", "1"),
])
def test_resolver_infinitesimos(expr_str, punto, val_esperado):
    expr = mx.parse(expr_str)
    res = limites_grados_infinitesimos.resolver_infinitesimos(expr, "x", punto, 1)
    assert res is not None
    assert res.metodo == "infinitesimos"
    assert res.valor == val_esperado
    assert any("infinitésimo" in p.titulo.lower() or "infinitésimo" in p.justificacion.lower() for p in res.pasos)


@pytest.mark.parametrize("expr_str,punto,val_esperado", [
    ("(1 + 1/x)^x", "oo", "e"),
    ("(1 + 2/x)^(3*x)", "oo", "exp(6)"),
    ("(1 + sin(x))^(1/x)", "0", "e"),
])
def test_resolver_numero_e(expr_str, punto, val_esperado):
    expr = mx.parse(expr_str)
    res = limites_e_lhopital_taylor.resolver_numero_e(expr, "x", punto, 1)
    assert res is not None
    assert res.metodo == "numero_e"
    assert res.indeterminacion == "1^∞"
    assert res.valor == val_esperado or ("exp" in res.valor and "6" in res.valor)
    assert any("número e" in p.titulo.lower() or "número e" in p.justificacion.lower() for p in res.pasos)


def test_resolver_lhopital_simple_y_doble():
    # L'Hôpital 1 iteración: (exp(x) - 1)/x en 0 -> 1
    expr1 = mx.parse("(exp(x) - 1)/x")
    res1 = limites_e_lhopital_taylor.resolver_lhopital(expr1, "x", "0", 1)
    assert res1 is not None
    assert res1.metodo == "lhopital"
    assert res1.valor == "1"
    assert any("L'Hôpital" in p.titulo or "derivada" in p.titulo.lower() for p in res1.pasos)

    # L'Hôpital 2 iteraciones: (exp(x) - 1 - x)/x^2 en 0 -> 1/2
    expr2 = mx.parse("(exp(x) - 1 - x)/x^2")
    res2 = limites_e_lhopital_taylor.resolver_lhopital(expr2, "x", "0", 1)
    assert res2 is not None
    assert res2.metodo == "lhopital"
    assert res2.valor == "1/2"
    assert len([p for p in res2.pasos if "iteración" in p.titulo.lower() or "derivada" in p.titulo.lower()]) >= 2


def test_resolver_taylor_cancelaciones():
    # Cancelación de orden 1: (tan(x) - sin(x))/x^3 en 0 -> 1/2
    # Aquí tan(x) ~ x y sin(x) ~ x daría (x - x)/x^3 = 0/x^3 incorrecto sin Taylor!
    expr1 = mx.parse("(tan(x) - sin(x))/x^3")
    res1 = limites_e_lhopital_taylor.resolver_taylor(expr1, "x", "0", 1)
    assert res1 is not None
    assert res1.metodo == "taylor"
    assert res1.valor == "1/2"
    assert any("taylor" in p.titulo.lower() or "maclaurin" in p.titulo.lower() for p in res1.pasos)
    assert any("o(x" in p.despues or "x^3" in p.despues for p in res1.pasos)

    # (asin(x) - x)/x^3 en 0 -> 1/6
    expr2 = mx.parse("(asin(x) - x)/x^3")
    res2 = limites_e_lhopital_taylor.resolver_taylor(expr2, "x", "0", 1)
    assert res2 is not None
    assert res2.metodo == "taylor"
    assert res2.valor == "1/6"


def test_resolver_limite_camino_multivariable():
    # f(x, y) = (x*y)/(x^2 + y^2) a lo largo de y = m*x en (0, 0)
    # Da m / (1 + m^2), dependiente de m -> no existe
    f = mx.parse("(x*y)/(x^2 + y^2)")
    # camino y = 2*x
    camino_sust = {"y": mx.parse("2*x")}
    res = limites_completo.resolver_limite_camino(
        f=f,
        vars=("x", "y"),
        punto={"x": "0", "y": "0"},
        camino_nombre="y = 2*x",
        camino_sust=camino_sust,
        var_camino="x",
    )
    assert res is not None
    assert "multivariable" in res.metodo
    assert res.valor == "2/5"
    assert any("y = 2*x" in p.titulo for p in res.pasos)
    assert res.contexto.es_multivariable is True


def test_limite_enriquece_procedimiento_en_limite_core():
    from academic_core.domain.circuits.mathlab import limites_motor

    expr = mx.parse("sin(x)/x")
    r = limites_motor.limite(expr, "x", "0")
    assert r.valor == "1"
    assert len(r.procedimiento) > 0
    assert r.metodo == "infinitesimos"
    assert any("sin(x) ~ x" in linea for linea in r.procedimiento)


def test_calculadora_mathlab_traza_pasos():
    import academic_core.domain.circuits.mathlab as ML

    peticion = ML.Peticion("limite", {"expr": "x*sin(1/x)", "punto": "0"})
    res = ML.calcular(peticion)
    assert res.exacto == "0"
    texto_traza = res.traza.render()
    assert "acotad" in texto_traza.lower() or "emparedado" in texto_traza.lower()





