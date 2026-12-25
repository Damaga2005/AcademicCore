# SPDX-License-Identifier: MIT
"""Cambios de coordenadas y superficies de revolución. Lo esperado, a mano o por la fórmula del cuerpo (esfera, cono, casquete)."""

from __future__ import annotations

import math

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import cambio_de_coordenadas as K
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace


@pytest.mark.parametrize("x,y,z", [(1, 1, 1), (-1, 2, -3), (0, -2, 5), (-3, 0, 0), (-1, -1, 0), (2, -7, 4)])
def test_un_punto_va_y_vuelve(x, y, z):
    """Contra atan2 y acos, y volviendo a las cartesianas."""
    r = K.punto([x, y, z], "cartesianas", "esfericas", Trace())
    rho, t, fi = (mx.valor_real(mx.parse(v.replace("√", "sqrt").replace("·", "*")) if "√" not in v else mx.parse(v), {}) for v in r.values())
    assert rho == pytest.approx(math.sqrt(x * x + y * y + z * z)) and t == pytest.approx(math.atan2(y, x)) and fi == pytest.approx(math.acos(z / rho))


@pytest.mark.parametrize(("p", "de", "a", "sale"), [
    ([1, "sqrt(3)"], "cartesianas", "polares", ["2", "1/3·π"]), ([-1, "-sqrt(3)"], "cartesianas", "polares", ["2", "-2/3·π"]), ([-3, 4], "cartesianas", "polares", ["5", "-arctan(4/3) + π"]),
    ([2, "pi/3"], "polares", "cartesianas", ["1", "√3"]), ([2, "pi/4", "pi/6"], "esfericas", "cartesianas", ["1/2·√2", "1/2·√2", "√3"]), ([1, 1, 2], "cartesianas", "cilindricas", ["√2", "1/4·π", "2"]),
])
def test_un_punto(p, de, a, sale):
    assert list(K.punto(p, de, a, Trace()).values()) == sale


@pytest.mark.parametrize(("curva", "sale"), [
    ("x^2+y^2=4", "r = 2"), ("x^2+y^2=2x", "r = 2·cos(θ)"), ("y=x", "tan(θ) = 1"), ("y=x^2", "r = sen(θ)/cos(θ)²"), ("x=3", "r = 3/cos(θ)"), ("x^2-y^2=1", "r² = 1/cos(2·θ)"),
    ("(x^2+y^2)^2=x^2-y^2", "r² = cos(2·θ)"), ("x*y=1", "r² = 2/sen(2·θ)"), ("(x-1)^2+(y-2)^2=9", "r² - r·(2·cos(θ) + 4·sen(θ)) - 4 = 0"), ("x^2/4+y^2=1", "r² = 4/(cos(θ)² + 4·sen(θ)²)"),
])
def test_una_curva_a_polares(curva, sale):
    assert K.a_polares(curva, Trace()) == sale and K.comprueba(curva, sale) is not False


@pytest.mark.parametrize(("curva", "sale"), [
    ("r=2*cos(t)", "x² + y² - 2·x = 0"), ("r=3", "x² + y² = 9"), ("r=1+cos(t)", "x² + y² - x = √(x² + y²)"), ("t=pi/4", "y = x"), ("r=1/(1-cos(t))", "x + 1 = √(x² + y²)"),
    ("r=2/(cos(t)+sin(t))", "x + y = 2"), ("r=sin(2*t)", "2·x·y = (x² + y²)·√(x² + y²)"), ("tan(t)=2", "y - 2·x = 0"),
])
def test_una_curva_a_cartesianas(curva, sale):
    assert K.a_cartesianas(curva, Trace()) == sale and K.comprueba(sale, curva) is not False


def test_la_comprobacion_ve_una_curva_equivocada():
    assert K.comprueba("x^2+y^2=2*x", "r = 2·sen(θ)") is False


@pytest.mark.parametrize("curva", ["r=t", "r=exp(t)", "r=cos(t/2)"])
def test_lo_que_no_queda_en_sumas_y_potencias_se_rechaza(curva):
    with pytest.raises(Exception, match="UNSUPPORTED"):
        K.a_cartesianas(curva, Trace())


@pytest.mark.parametrize(("f", "a", "b", "eje", "vale"), [
    ("sqrt(4-x^2)", "-2", "2", "x", 16 * math.pi), ("sqrt(4-x^2)", "0", "1", "x", 4 * math.pi),            # esfera, y zona de altura 1: 2πRh
    ("x", "0", "1", "x", math.pi * math.sqrt(2)), ("-x", "0", "1", "x", math.pi * math.sqrt(2)), ("2", "0", "3", "x", 12 * math.pi),      # conos y cilindro
    ("x^2", "0", "1", "y", math.pi / 6 * (5 * math.sqrt(5) - 1)), ("x^3", "0", "1", "x", math.pi / 27 * (10 * math.sqrt(10) - 1)), ("sqrt(x)", "0", "2", "x", 13 * math.pi / 3),
])
def test_superficie_de_revolucion(f, a, b, eje, vale):
    r = math_solver.solve("aplicacion_integral", {"tipo": "superficie", "f": f, "a": a, "b": b, "eje": eje})
    assert r.seal["id"] == "ok" and float(r.rows[0]["text"].split("≈")[1].replace(",", ".")) == pytest.approx(vale, rel=1e-8)


def test_si_la_curva_cruza_el_eje_se_dice():
    with pytest.raises(Exception, match="cruza el eje"):
        math_solver.solve("aplicacion_integral", {"tipo": "superficie", "f": "x-1", "a": "0", "b": "2"})


@pytest.mark.parametrize(("texto", "sale"), [
    ("x^2+y^2=4 en polares", ["r = 2"]), ("escribe en cartesianas r=2cos(t)", ["x² + y² - 2·x = 0"]), ("coordenadas polares de (1,1)", ["√2", "1/4·π"]), ("pasa el punto (0,-2) a polares", ["2", "-1/2·π"]),
    ("resuelve [2 1;1 3]*X=[3;5]", ["[4/5; 7/5]"]), ("resuelve X*[2 1;1 3]=[3 5]", ["[4/5, 7/5]"]), ("para qué a es invertible [a 1;1 a]", ["rango 1", "rango 1", "rango 2"]),
    ("integral de línea de (y,x) a lo largo de y=x^2 de (0,0) a (1,1)", ["1"]), ("trabajo de F=(y^2,x) por la parábola y=x^2 desde (0,0) hasta (2,4)", ["176/15"]),
])
def test_escrito_con_palabras(texto, sale):
    g = math_detect.detect(texto)[0]
    assert [f["text"] for f in math_solver.solve(g.op, g.entry).rows] == sale


def test_si_el_punto_no_esta_en_la_curva_no_se_propone():
    assert math_detect.detect("integral de línea de (y,x) por y=x^2 de (0,0) a (1,2)") == []


def test_cilindricas_o_esfericas_se_ofrecen_las_dos():
    assert [g.entry["origen"] for g in math_detect.detect("pasa a cartesianas (2, pi/4, pi/6)")] == ["cilindricas", "esfericas"]
