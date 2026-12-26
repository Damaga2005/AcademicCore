# SPDX-License-Identifier: MIT
"""UI-8: el catálogo, los campos, lo que se detecta y el resultado de Matemáticas, sin interfaz."""

from __future__ import annotations

import pytest

from academic_core.application import math_catalog as K
from academic_core.application import math_detect as D
from academic_core.application import math_entry as E
from academic_core.application import math_solver as M
from academic_core.errors import ValidationError

ALL = [(o, i) for o in K.shown() for i in range(len(K.examples(o)))]


@pytest.mark.parametrize("op, i", ALL, ids=[f"{o}-{i}" for o, i in ALL])
def test_every_example_goes_through_its_fields_and_the_engine(op, i):
    _name, entry = K.examples(op)[i]
    texts = {f["key"]: f["value"] for f in E.fields(entry)}
    assert E.build(entry, texts) == entry
    s = M.solve(op, entry)
    assert s.rows and all(r["text"] for r in s.rows) and s.seal["id"] != "bad" and s.steps and s.copy
    assert not any("§" in p["title"] + p["why"] for p in s.steps)


def test_the_catalog_names_everything():
    assert set(K.shown()) == set(K.NAMES) and set(K.operations()) - set(K.shown()) == K._HIDDEN
    assert len({K.name(o) for o in K.shown()}) == len(K.shown())
    assert all(len({n for n, _e in K.examples(o)}) == len(K.examples(o)) for o in K.shown())
    assert all(K.examples(o)[0][1] == K.sample(o) for o in K.shown())


@pytest.mark.parametrize("text, op", [("poisson", "variable_aleatoria"), ("gráfica", "caracteristicas"), ("jordan", "algebra"), ("simpson", "metodo_numerico"), ("stokes", "vectorial"), ("DERIVAR", "derivar")])
def test_searching(text, op):
    assert op in [o for _b, o in K.search(text)]


def test_searching_the_name_goes_first_and_nonsense_finds_nothing():
    assert K.search("derivar")[0][1] == "derivar" and K.search("zzz") == [] and len(K.search("")) == len(K.shown())


@pytest.mark.parametrize("text, op, answer", [
    ("∫ x·e^x dx", "primitiva", "-exp(x) + exp(x)·x"), ("∫₀¹ x² dx", "integrar", "1/3"), (r"\int_{0}^{1} x^2 \, dx", "integrar", "1/3"), (r"\int_0^\infty e^{-x} dx", "impropia", "converge y vale 1"),
    ("integral de x^2 entre 0 y 1", "integrar", "1/3"), ("integra sen(x) de 0 a pi", "integrar", "2"), ("derivada de sen(x)", "derivar", "cos(x)"), ("segunda derivada de x^4", "derivar", "12·x²"), ("d/dx (x^3)", "derivar", "3·x²"), ("derivada de t^2*x respecto de t", "derivar", "2·t·x"),
    ("límite de sen(x)/x cuando x→0", "limite", "1"), (r"\lim_{x \to 0} \frac{\sin x}{x}", "limite", "1"), ("límite de 1/x cuando x tiende a 0 por la derecha", "limite", "+∞"), ("x^2 − 3x + 2 = 0", "resolver", "x = 1"), ("1,5*x+2 = 5", "resolver", "x = 2"),
    ("autovalores de [2 1; 1 2]", "lineal", "λ = 1, 3"), ("inversa de [1 2; 3 4]", "lineal", "[-2, 1; 3/2, -1/2]"), ("[1 2; 3 4]", "lineal", "-2"), (r"\begin{pmatrix}1&2\\3&4\end{pmatrix}", "lineal", "-2"), ("y' = y^2", "edo", "y = -1/(C + t)"), ("(1+i)^2", "complejo", "2i"),
    ("sqrt(8)+sqrt(2)", "simplificar", "3·√2"), ("1/3+1/4", "simplificar", "7/12"), ("sen(x) > 1/2", "resolver_inequidad", None), ("taylor de exp(x) en 0 de orden 4", "taylor", None), ("factoriza x^3-1", "factorizar", "(x - 1)·(x² + x + 1)"), ("serie de 1/n^2", "serie", None),
    ("media de 2, 4, 4, 5", "estadistica", "4"), ("y = x^3-3x", "estudio", None), ("A = [1 2; 3 4];\ndet(A)", "matlab", None), ("gradiente de x^2*y", "gradiente", "2·x·y"), ("transformada de laplace de t*exp(-2*t)", "laplace", None),
])
def test_what_is_typed_is_understood_and_solved(text, op, answer):
    g = D.detect(text)[0]
    assert g.op == op and g.why
    rows = M.solve(g.op, g.entry).rows
    assert rows and (answer is None or rows[0]["text"] == answer)


@pytest.mark.parametrize("text", ["", "   ", "hola qué tal", "¿?"])
def test_what_is_not_a_problem_is_not_guessed(text):
    assert D.detect(text) == []


def test_fields_that_do_not_read_say_which():
    for entry, texts, said in (({"matriz": [[1, 2], [3, 4]]}, {"matriz": "1, 2; 3"}, "Matriz A"), ({"valores": {"x": 3}}, {"valores": "x"}, "Valores"), ({"region": {"a": [1]}}, {"region": "{"}, "Región")):
        with pytest.raises(ValidationError, match=said):
            E.build(entry, texts)
    with pytest.raises(ValidationError):
        E.build("x", {"": "  "})


def test_fields_read_the_ways_people_write():
    assert E.build({"matriz": [[1, 2], [3, 4]]}, {"matriz": "5 6; 7 −8"}) == {"matriz": [[5, 6], [7, -8]]}
    assert E.build({"n": 3, "p": "1/2"}, {"n": "2,5", "p": "0,5"}) == {"n": 2.5, "p": "0,5"}
    assert E.build({"a": 1, "lado": "+"}, {"lado": ""}) == {"a": 1}


@pytest.mark.parametrize("equation, last", [("2*x-4=0", "x = \\frac{4}{2} = 2"), ("x^2-3*x+2 = 0", "x_{1} = 1,\\quad x_{2} = 2"), ("2*x^2+3*x-1=0", "x = -\\frac{3}{4} \\pm \\frac{1}{4} \\sqrt{17}"), ("x^2-2*x+1=0", "x = 1"), ("x^2-12=0", "x =  \\pm 2 \\sqrt{3}")])
def test_first_and_second_degree_show_the_formula(equation, last):
    assert last in [s["tex"] for s in M.solve("resolver", equation).steps]


def test_no_real_roots_says_why():
    s = M.solve("resolver", "x^2+x+1=0")
    assert any("negativo" in p["why"] for p in s.steps) and not any("\\pm" in p["tex"] for p in s.steps)


def test_the_summary_keeps_the_method():                     # MA-3
    s = M.solve("integrar", {"integrando": "x^2", "var": "x", "desde": "0", "hasta": "1"})
    brief, full = M.at_level(s.steps, "resumen"), M.at_level(s.steps, "detallado")
    assert 0 < len(brief) < len(full)


def test_the_area_covers_the_interval():                     # MA-1
    _name, xs, ys, _cuts = M.solve("integrar", {"integrando": "x^2", "var": "x", "desde": "0", "hasta": "1"}).curves[0]
    assert xs[0] == 0 and xs[-1] == 1 and len(xs) > 200 and all(abs(y - x * x) < 1e-12 for x, y in zip(xs, ys, strict=True))


def test_joint_entropy_of_an_uneven_table():
    # H(X) = 1, H(Y) = 0,811278; H(X,Y) = 1,5 (cuentas a mano): I = 0,311278
    s = M.solve("informacion", {"calculo": "conjunta", "tabla": [["1/4", "1/4"], ["0", "1/2"]]})
    assert "1,5" in s.copy and "0,311278" in s.copy


def test_a_number_is_not_sent_on():
    assert M.solve("simplificar", "1/3+1/4").send == "" and M.solve("derivar", {"expr": "x^3", "var": "x"}).send
