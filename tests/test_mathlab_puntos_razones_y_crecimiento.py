# SPDX-License-Identifier: MIT
"""Puntos y lo que se pide de ellos, razones de un ángulo, cantidades que se multiplican, área con una letra y otras frases de clase.

Los oráculos son otros: SymPy para los triángulos y los alineados, decimales (integración propia, ``math``) para áreas, razones y tiempos.
"""

from __future__ import annotations

import math
import random
import re

import pytest
import sympy as sp

from academic_core.application import math_solver
from academic_core.application.math_detect import detect
from academic_core.errors import AcademicCoreError


def _pide(texto):
    g = detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok", (texto, r.seal)
    return {f["label"]: f["text"] for f in r.rows}, [f["text"] for f in r.rows]


def _numero(t):
    t = t.split(" ≈ ")[0].replace("·", "*").replace("π", "pi").replace(",", ".")
    return float(sp.N(sp.sympify(re.sub(r"√(\d+)", r"sqrt(\1)", t))))


def _punto(t):
    return tuple(sp.Rational(c.strip()) for c in t.strip("()").split(","))


_CASOS = [tuple((random.Random(s).randint(-6, 6), random.Random(s + 50).randint(-6, 6)) for s in (k, k + 100, k + 200)) for k in range(14)]


@pytest.mark.parametrize("ps", _CASOS)
def test_centros_del_triangulo_como_sympy(ps):
    a, b, c = (sp.Point(*p) for p in ps)
    if sp.Point.is_collinear(a, b, c):
        pytest.skip("los tres puntos están en una recta")
    t, tres = sp.Triangle(a, b, c), "({}, {}), ({}, {}) y ({}, {})".format(*ps[0], *ps[1], *ps[2])
    for que, bueno in (("baricentro", t.centroid), ("circuncentro", t.circumcenter), ("ortocentro", t.orthocenter)):
        filas, todas = _pide(f"{que} del triángulo de vértices {tres}")
        assert next(iter(filas)).lower() == que and _punto(todas[0]) == tuple(bueno), que
    _f, todas = _pide(f"perímetro del triángulo de vértices {tres}")
    assert _numero(todas[0]) == pytest.approx(float(t.perimeter))
    _f, todas = _pide(f"área del triángulo de vértices {tres}")
    assert _numero(todas[0]) == pytest.approx(abs(float(t.area)))


@pytest.mark.parametrize(("texto", "primera"), [
    ("mediatriz del segmento de extremos (1,2) y (3,6)", ("Mediatriz", "x + 2·y - 10 = 0")),
    ("coordenadas del punto medio de (1,2) y (3,6)", ("Punto medio", "(2, 4)")),
    ("recta que pasa por (1,2) y (3,6)", ("Recta", "y = 2·x")),
    ("distancia entre los puntos (1,2,2) y (0,0,0)", ("Distancia", "3")),
    ("plano que pasa por (1,0,0), (0,1,0) y (0,0,1)", ("Plano", "x + y + z - 1 = 0")),
    ("circunferencia que pasa por (0,0), (4,0) y (0,3)", ("Circunferencia por los tres", "(x - 2)² + (y - 3/2)² = 25/4")),
    ("¿están alineados los puntos (1,2), (2,4) y (3,6)?", ("¿Están alineados?", "Sí")),
    ("comprueba si los puntos (1,2), (2,4) y (3,7) están alineados", ("¿Están alineados?", "No")),
    ("halla k para que los puntos (1,2), (2,4) y (3,k) estén alineados", ("Alineados con", "k = 6")),
    ("halla k para que los puntos (1,2,0), (2,4,1) y (3,k,2) estén alineados", ("Alineados con", "k = 6")),
])
def test_lo_que_se_pide_sale_lo_primero(texto, primera):
    filas, _t = _pide(texto)
    assert next(iter(filas.items())) == primera


def test_tres_puntos_alineados_no_tienen_area():
    filas, _t = _pide("perímetro del triángulo de vértices (0,0), (1,2) y (3,6)")
    assert "Perímetro" not in filas and "Los tres puntos están alineados" in filas.values()


_ANGULOS = {1: 0.7, 2: 2.2, 3: 3.9, 4: 5.6}
_F = {"sen": math.sin, "cos": math.cos, "tan": math.tan, "cotg": lambda t: 1 / math.tan(t), "sec": lambda t: 1 / math.cos(t), "cosec": lambda t: 1 / math.sin(t)}
_INV = {"sen": math.asin, "cos": math.acos, "tan": math.atan, "cotg": lambda v: math.atan(1 / v), "sec": lambda v: math.acos(1 / v), "cosec": lambda v: math.asin(1 / v)}


def _angulo(f, v, q):
    """El ángulo del cuadrante q con esa razón, buscado entre los que tienen ese valor."""
    base = _INV[f](v)
    return next(t for t in (s * base + k * math.pi for s in (1, -1) for k in range(-2, 4)) if (q - 1) * math.pi / 2 < t < q * math.pi / 2 and abs(_F[f](t) - v) < 1e-9)


@pytest.mark.parametrize("q", [1, 2, 3, 4])
@pytest.mark.parametrize("f", sorted(_F))
def test_razones_medidas_en_el_angulo(f, q):
    v = {"sen": "3/5", "cos": "1/3", "tan": "2", "cotg": "5/4", "sec": "3", "cosec": "7/2"}[f]
    signo = "" if _F[f](_ANGULOS[q]) > 0 else "-"
    r = math_solver.solve("triangulo", {"calculo": "razones", "dato": f"{f} x", "vale": signo + v, "cuadrante": q, "pide": "sen x, cos x, tan x, cotg x, sec x, cosec x, sen 2x, cos 2x, tan 2x"})
    t = _angulo(f, _numero(signo + v), q)
    filas = {x["label"]: x["text"] for x in r.rows}
    assert len(filas) == 9
    for nombre, texto in filas.items():
        g, doble = nombre.lower().split()[0], nombre.endswith("2x")
        assert _numero(texto) == pytest.approx(_F[g](2 * t if doble else t)), nombre
    otro = next(c for c, u in _ANGULOS.items() if _F[f](u) * _F[f](_ANGULOS[q]) < 0)        # un cuadrante donde esa razón tiene el otro signo
    with pytest.raises(AcademicCoreError):
        math_solver.solve("triangulo", {"calculo": "razones", "dato": f"{f} x", "vale": signo + v, "cuadrante": otro})


def test_razones_contadas_con_palabras():
    assert _pide("si sen x = 3/5 y x en el segundo cuadrante, halla cos x y tan x")[1] == ["-4/5", "-3/4"]
    assert _pide("si tan(x)=2, calcula sen(2x)")[1][0] == "4/5"
    assert _pide("si sen x = 3/5, halla cos x")[1][0] == "4/5 (cuadrante 1) o -4/5 (cuadrante 2)"
    assert _pide("si sen x = 3/5 con π/2 < x < π, calcula las demás razones trigonométricas")[0]["sec x"] == "-5/4"
    assert _pide("si tan x = 1, halla tan 2x")[1][0] == "no existe"
    assert not [g for g in detect("si sen x = 3/5 y x en el segundo cuadrante, halla cos x y el área") if g.op == "triangulo"]
    with pytest.raises(AcademicCoreError):
        math_solver.solve("triangulo", {"calculo": "razones", "dato": "sen x", "vale": "3"})


@pytest.mark.parametrize(("texto", "f", "g", "area", "cuantos"), [
    ("halla a para que el área entre y=ax² e y=x sea 6", lambda x, a: a * x * x, lambda x, a: x, 6, 2),
    ("halla a>0 para que el área entre y=x² e y=ax sea 9/2", lambda x, a: x * x, lambda x, a: a * x, 4.5, 1),
    ("halla a para que el área encerrada por a·x−x² y el eje x sea 36", lambda x, a: a * x - x * x, lambda x, a: 0, 36, 2),
    ("halla el valor positivo de a para que el área limitada por y=x² y la recta y=a sea 36", lambda x, a: x * x, lambda x, a: a, 36, 1),
    ("halla a para que el área entre y=x³ e y=a·x sea 2", lambda x, a: x**3, lambda x, a: a * x, 2, 1),
    ("halla a para que el área entre y=x³-3x e y=a·x sea 8", lambda x, a: x**3 - 3 * x, lambda x, a: a * x, 8, 1),
])
def test_el_area_medida_con_cada_valor(texto, f, g, area, cuantos):
    _f, todas = _pide(texto)
    assert len(todas) == cuantos
    for t in todas:
        a = _numero(t.split(" = ")[1])
        n, lado = 400000, 40.0
        ys = [f(-lado + 2 * lado * k / n, a) - g(-lado + 2 * lado * k / n, a) for k in range(n + 1)]
        cambios = [k for k in range(n) if ys[k] * ys[k + 1] < 0 or ys[k] == 0]
        dentro = ys[cambios[0]:cambios[-1] + 1]
        assert sum(map(abs, dentro)) * 2 * lado / n == pytest.approx(area, rel=2e-3)


def test_un_area_sin_letra_util_se_niega():
    for f, g, v in (("x^2", "x", "3"), ("a*x^2", "x", "-1"), ("a*x^2+b", "x", "3"), ("x^2+a^2+1", "0", "3")):
        with pytest.raises(AcademicCoreError):
            math_solver.solve("aplicacion_integral", {"tipo": "area_con_letra", "f": f, "g": g, "valor": v, "letra": "a"})


def test_cantidades_que_se_multiplican():
    assert _pide("una población de 1000 bacterias se duplica cada 3 horas, ¿cuántas habrá al cabo de 12 horas?")[1][0] == "16000"
    t = _pide("una población de 1000 bacterias se duplica cada 3 horas, ¿cuánto tarda en llegar a 10000?")[1][0]
    assert float(t.split("≈ ")[1].replace(",", ".")) == pytest.approx(3 * math.log2(10))
    assert _pide("hay 500 células que se triplican cada 2 días, ¿en cuántos días habrá 40500?")[1][0] == "8"
    t = _pide("¿cuánto tarda en duplicarse un capital al 5% de interés compuesto?")[1][0]
    assert 1.05 ** float(t.split("≈ ")[1].replace(",", ".")) == pytest.approx(2)
    assert _pide("un capital de 2000 € al 5% de interés compuesto durante 3 años, ¿cuál es el capital final?")[1][0] == "C = 2315,25"
    assert _pide("un precio sube un 10% y luego baja un 10%, ¿cuál es la variación total?")[1][0] == "variación total -1 %"
    for mal in ({"factor": 1, "tiempo": 2}, {"factor": 2, "tiempo": 2, "final": 5}, {"factor": 2}, {"factor": 2, "final": 1}, {"factor": -2, "tiempo": 1}):
        with pytest.raises(AcademicCoreError):
            math_solver.solve("porcentajes", {"calculo": "crecimiento", "inicial": 10, "cada": 1} | mal)


@pytest.mark.parametrize(("texto", "primera"), [
    ("halla la velocidad media de s(t)=t²+1 entre t=1 y t=3", "4"),
    ("tasa de variación media de 3t²+1 en [1,3]", "12"),
    ("tasa de variación media de sen(x) entre 0 y pi/2", "2/π"),
    ("expresa en radianes 135 grados", "3/4·π"),
    ("expresa en grados 3pi/4 radianes", "135"),
    ("simplifica 3/(2*pi/5)", "15/(2·π)"),
    ("la altura de un proyectil es h(t)=20t-5t², halla la altura máxima", "máximo relativo en (2, 20)"),
    ("valor máximo de f(x)=20x-5x²", "máximo relativo en (2, 20)"),
])
def test_otras_frases_de_clase(texto, primera):
    assert _pide(texto)[1][0] == primera


@pytest.mark.parametrize("texto", ["halla a y b para que x³+ax²+bx tenga un extremo en x=1 y otro en x=3", "halla a y b para que f(x)=x³+ax²+bx tenga extremos en x=1 y x=3"])
def test_dos_extremos_en_una_frase(texto):
    filas, _t = _pide(texto)
    assert (filas["a"], filas["b"]) == ("-6", "9")


def test_cuantas_soluciones():
    assert _pide("¿cuántas soluciones tiene x³-3x+1=0?")[1][0].startswith("3 soluciones")
