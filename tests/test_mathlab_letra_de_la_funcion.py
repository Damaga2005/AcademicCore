# SPDX-License-Identifier: MIT
"""La variable puede llamarse como sea: ``t² > 4`` decía «∅» y ``Σ 1/k²``, «diverge», con el sello verde."""

from __future__ import annotations

import pytest

from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import letra_de_la_funcion as L
from academic_core.errors import AcademicCoreError


def _textos(op: str, entrada: object) -> list[str]:
    s = M.solve(op, entrada)
    assert s.seal["id"] == "ok", (op, entrada, s.seal)
    return [f["text"] for f in s.rows]


@pytest.mark.parametrize("op, clave, plantilla, suya, otra", [
    ("resolver_inequidad", None, "{v}^2 > 4", "x", "t"),
    ("resolver_inequidad", None, "sin({v}) > 1/2", "x", "w"),
    ("resolver", None, "{v}^2 - 3*{v} + 2 = 0", "x", "t"),
    ("soluciones", "f", "{v}^2 - 4*{v}", "x", "t"),
    ("taylor", "expr", "exp({v})", "x", "t"),
    ("estudio", "expr", "{v}^3 - 3*{v}", "x", "t"),
    ("caracteristicas", "f", "sin(2*{v})", "x", "t"),
    ("serie", "termino", "1/{v}^2", "n", "k"),
    ("serie", "termino", "(-1)^{v}/{v}", "n", "m"),
    ("laplace", None, "{v}*e^(-2*{v})", "t", "x"),
    ("transformada_z", None, "{v}*(1/2)^{v}", "n", "k"),
])
def test_otra_letra_da_lo_mismo(op, clave, plantilla, suya, otra):
    def pide(v):
        texto = plantilla.format(v=v)
        return _textos(op, texto if clave is None else {clave: texto})

    con_otra = [L.cambia(t, otra, suya) for t in pide(otra)]
    con_suya = pide(suya)
    # los rótulos fijos («f(−x) = −f(x)», «Σ n⁻²») se comparan ya cambiados
    assert con_otra == [L.cambia(t, otra, suya) for t in con_suya]


def test_valores_conocidos():
    assert _textos("resolver_inequidad", "t^2>4") == ["(−∞, -2) ∪ (2, +∞)"]
    assert _textos("serie", {"termino": "1/k^2"})[0].startswith("converge absolutamente")
    assert _textos("serie", {"calculo": "suma", "termino": "1/2^k"}) == ["1"]
    assert _textos("extremos_absolutos", {"f": "t^2-t", "a": "0", "b": "2"}) == ["máximo absoluto 2 en t = 2", "mínimo absoluto -1/4 en t = 1/2"]
    assert _textos("laplace", "e^(a*x)")[0] == "1/(s - a)"                                    # la x es la variable; la a, una constante


def test_la_letra_que_se_cambia_se_dice():
    s = M.solve("laplace", {"calculo": "inversa", "F": "(p+3)/(p^2+3*p+2)"})
    assert s.rows[0]["text"] == "-exp(-2·t) + 2·exp(-t)" and "La letra p se ha cambiado por s" in s.notes
    s = M.solve("serie", {"termino": "1/i^2"})                                                 # aquí la i no es √−1
    assert s.rows[0]["text"].startswith("converge") and "El índice i se ha cambiado por n" in s.notes


@pytest.mark.parametrize("op, entrada", [
    ("resolver_inequidad", "a > b"),                                                           # a*x > 1 decía «∅»; ahora sale por casos
    ("caracteristicas", {"f": "a*sin(x)"}),                                                    # decía «amplitud 1 (exacta)»
    ("numericos", {"calculo": "raices", "expr": "a*x^2-1", "a": -2, "b": 2}),                  # decía «ninguna raíz»
    ("edp", {"tipo": "laplace", "a": 1.0, "b": 1.0, "f_arriba": "sin(pi*w)"}),                 # decía «u(x, y) = 0»
    ("discreta", {"calculo": "complejidad", "funciones": ["n^a", "n^2"]}),                     # decía «n^a ~ n^2»
])
def test_una_letra_sin_valor_se_rechaza_en_vez_de_contestar_mal(op, entrada):
    with pytest.raises(AcademicCoreError, match="sin valor"):
        M.solve(op, entrada)


def test_lo_que_ya_dice_su_variable_no_se_toca():
    dada = {"termino": "x^k/k", "var": "k"}
    assert L.prepara("serie", dada) == (dada, "")
    assert L.prepara("derivar", {"expr": "t^2"}) == ({"expr": "t^2"}, "")
    assert L.prepara("resolver", "a*x = 4") == ("a*x = 4", "")


@pytest.mark.parametrize("texto, leida", [
    ("dy/dx = x*y", ("y' = x*y", "x", "y")),
    ("d^2y/dx^2 + y = 0", ("y'' + y = 0", "x", "y")),
    ("d²y/dt² = -g", ("y'' = -g", "t", "y")),
    ("dv/dt = -2*v", ("v' = -2*v", "t", "v")),
    ("x'' + 4*x = 0", ("x'' + 4*x = 0", "t", "x")),
    ("y'' + w^2*y = 0", ("y'' + w^2*y = 0", "", "y")),
])
def test_la_ecuacion_diferencial_dice_su_funcion_y_su_variable(texto, leida):
    assert L.ecuacion_diferencial(texto) == leida


@pytest.mark.parametrize("ecuacion, solucion", [
    ("dy/dx = x*y", "y = exp(1/2*x^2)*C"),
    ("dv/dt = -2*v", "v = C1·exp(-2*t)"),
    ("di/dt + 2*i = 1", "i = C1·exp(-2*t) + 1/2"),
    ("y' + 2*x*y = x", "y = exp(-x^2)*C + 1/2"),                                               # ponía 1/2*exp(0)
    ("y' = k*y", "y = exp(k*t)*C"),
    ("y'' = -g", "y = C1 + C2·t - g*t^2/2"),
    ("y'' + w^2*y = 0", "y = C1·cos(t*w) + C2·sin(t*w) (w > 0)"),
    ("m*x'' + k*x = 0", "x = C1·cos(sqrt(k/m)*t) + C2·sin(sqrt(k/m)*t) (k > 0, m > 0)"),
    ("y'' - k^2*y = 0", "y = C1·exp(k*t) + C2·exp(-k*t) (k > 0)"),
])
def test_ecuaciones_diferenciales_con_letras(ecuacion, solucion):
    assert _textos("edo", ecuacion) == [solucion]


@pytest.mark.parametrize("ecuacion, iniciales, solucion", [
    ("y'' = -g", ["h", "0"], "y(t) = -g·t²/2 + h (t ≥ 0)"),
    ("x'' + w^2*x = 0", ["A", "0"], "x(t) = cos(t*w)*A (w > 0)"),
    ("dv/dt = -2*v", ["3"], "v(t) = 3·exp(-2·t) (t ≥ 0)"),
    ("y'' + 4*y = x", ["0", "1"], "y(x) = 3/8·sen(2·x) + 1/4·x (x ≥ 0)"),
])
def test_con_valores_iniciales(ecuacion, iniciales, solucion):
    assert _textos("edo", {"calculo": "pvi", "ecuacion": ecuacion, "iniciales": iniciales}) == [solucion]


def test_el_amortiguado_con_letras_sale_por_casos_porque_depende_del_signo():
    s = M.solve("edo", "m*x'' + c*x' + k*x = 0")
    assert len(s.rows) == 3 and s.seal["id"] == "ok" and all(r["text"].startswith("x = ") for r in s.rows)
    con_datos = M.solve("edo", {"calculo": "pvi", "ecuacion": "m*x'' + c*x' + k*x = 0", "iniciales": "x(0)=1, x'(0)=0"})
    assert [r["label"] for r in con_datos.rows] == ["Si 4·k·m - c² > 0", "Si 4·k·m - c² = 0", "Si c² - 4·k·m > 0"] and con_datos.seal["id"] == "ok"
    # el caso crítico, a mano: m = 1, c = 2, k = 1 da e^(−t)·(1 + t)
    assert con_datos.rows[1]["text"] == "x = e^(-c/(2·m)·t)·(c·t + 2·m)/(2·m)"


@pytest.mark.parametrize("f", ["x^4*cos(x)", "3-x^4*cos(x)", "x^6*cos(3*x)", "x^4*sin(x)+1", "x^2*exp(x)*sin(x)", "x*exp(x)*cos(x)", "x^8*exp(-x)"])
def test_integrales_de_potencia_por_seno_o_exponencial(f):
    s = M.solve("integrar", {"integrando": f, "var": "x"})
    assert s.seal["id"] == "ok" and s.rows[0]["text"] != "No se puede calcular"
    _misma_derivada(s.send, f)


def _misma_derivada(F: str, f: str) -> None:
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real

    G, g, h = mx.parse(F), mx.parse(f), 1e-4
    for x in (0.4, 1.3, 2.1):
        d = (valor_real(G, {"x": x + h}) - valor_real(G, {"x": x - h})) / (2 * h)
        assert d == pytest.approx(valor_real(g, {"x": x}), rel=1e-4, abs=1e-4)


def test_logaritmo_de_un_seno_no_discrepa():
    s = M.solve("caracteristicas", {"f": "ln(sin(x))"})                                        # el muestreo caía en 8π, donde el redondeo decide
    assert s.seal["id"] == "ok"
