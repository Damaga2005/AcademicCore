# SPDX-License-Identifier: MIT
"""Área en polares, personas con cosas o edades, claves y potencias de matrices escritas con palabras."""

from __future__ import annotations

import itertools
import math

import pytest

from academic_core.application import math_detect, math_solver


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    return {f["label"]: f["text"] for f in r.rows}, r


def _contando_cuadros(f, cuadrado=False, n=700):
    """El área sin integrar nada: de cada cuadrito del plano se mira si la curva pasa por fuera de él, en su dirección o por el lado contrario."""
    lejos = 1.05 * max(math.sqrt(abs(f(i / 50))) if cuadrado else abs(f(i / 50)) for i in range(400))
    h, dentro = 2 * lejos / n, 0
    for i, j in itertools.product(range(n), repeat=2):
        x, y = -lejos + (i + 0.5) * h, -lejos + (j + 0.5) * h
        a, d = math.atan2(y, x), math.hypot(x, y)
        u, v = f(a), f(a + math.pi)
        dentro += d * d <= max(u, v) if cuadrado else d <= max(u, -v)
    return dentro * h * h


@pytest.mark.parametrize(("f", "g", "cuadrado", "sale"), [
    ("1+cos(t)", lambda t: 1 + math.cos(t), False, "3/2·π"),
    ("2*cos(t)", lambda t: 2 * math.cos(t), False, "π"),                             # una circunferencia de radio 1: con una vuelta entera saldría el doble
    ("1+2*cos(t)", lambda t: 1 + 2 * math.cos(t), False, "2·π + 3/2·√3"),            # lazo por dentro
    ("2*sin(3*t)", lambda t: 2 * math.sin(3 * t), False, "π"),
    ("cos(2*t)", lambda t: math.cos(2 * t), False, "1/2·π"),
    ("4*cos(2*t)", lambda t: 4 * math.cos(2 * t), True, "4"),
])
def test_area_en_polares_contra_contar_cuadros(f, g, cuadrado, sale):
    r = math_solver.solve("aplicacion_integral", {"tipo": "area_polar_cuadrado" if cuadrado else "area_polar", "f": f, "var": "t"})
    assert r.rows[0]["text"] == sale and r.seal["id"] == "ok" and r.equal and r.curves
    assert float((r.approx or sale).replace(",", ".").replace("≈", "")) == pytest.approx(_contando_cuadros(g, cuadrado), rel=1e-2)


@pytest.mark.parametrize(("f", "dice"), [("t", "no se cierra"), ("a+b*cos(t)", "cambia la forma"), ("1+3*cos(t)", "fracción de π"), ("1/(2+cos(t))", "no me sale exacta")])
def test_area_en_polares_que_no_se_da(f, dice):
    with pytest.raises(Exception, match=dice):
        math_solver.solve("aplicacion_integral", {"tipo": "area_polar", "f": f, "var": "t"})


def test_area_en_polares_escrita():
    assert _sale("área encerrada por la cardioide r = a(1+cos θ)")[0]["Área"] == "3/2·π·a²"
    assert _sale("área de la espiral r = θ entre 0 y 2π")[0]["Área"] == "4/3·π³"
    assert _sale("área de un pétalo de r = 2 sen(3θ)")[0]["Área"] == "1/3·π"      # antes no se entendía; ½·∫₀^(π/3) 4·sen²3θ dθ = 2·π/6
    assert math_detect.detect("área de dos pétalos de r = 2 sen(3θ)") == []


@pytest.mark.parametrize(("expr", "sale"), [("sin(-2*pi/3)", -math.sqrt(3) / 2), ("cos(-5/6*pi)", -math.sqrt(3) / 2), ("tan(-3/4*pi)", 1.0), ("sin(-7/4*pi)", math.sqrt(2) / 2)])
def test_los_angulos_negativos_tambien_salen_exactos(expr, sale):
    """Antes sen(−2/3·π) se quedaba sin hacer."""
    r = math_solver.solve("simplificar", expr)
    t = r.rows[0]["text"].replace("√", "s").replace("·", "*")
    assert "sen" not in t and "cos" not in t and "tan" not in t
    assert eval(t.replace("s3", "3**.5").replace("s2", "2**.5")) == pytest.approx(sale)  # noqa: S307
    assert math_solver.solve("integrar", {"expr": "cos(t)", "var": "t", "a": "-2*pi/3", "b": "2*pi/3"}).rows[0]["text"] == "√3"


@pytest.mark.parametrize(("texto", "cumple"), [
    ("Juan tiene 5 cromos más que Ana y entre los dos tienen 25. ¿Cuántos tiene cada uno?", lambda s: s["Juan"] == s["Ana"] + 5 and s["Juan"] + s["Ana"] == 25),
    ("Luis tiene el triple de la edad de Marta. Dentro de 10 años, Luis tendrá el doble de la edad de Marta. ¿Qué edad tiene cada uno?", lambda s: s["Luis"] == 3 * s["Marta"] and s["Luis"] + 10 == 2 * (s["Marta"] + 10)),
    ("Hace 4 años Pedro tenía el triple de la edad de Eva y ahora tiene 20 años más que Eva. Calcula la edad de cada uno", lambda s: s["Pedro"] - 4 == 3 * (s["Eva"] - 4) and s["Pedro"] == s["Eva"] + 20),
    ("Ana tiene 3 libros más que Luis, Luis tiene el doble que Eva y entre los tres tienen 28 libros. ¿Cuántos libros tiene cada uno?", lambda s: s["Ana"] == s["Luis"] + 3 and s["Luis"] == 2 * s["Eva"] and sum(s.values()) == 28),
    ("Ana tiene 10 euros más que Luis y Eva tiene la mitad que Ana. Entre los tres tienen 55 euros. ¿Cuánto dinero tiene cada uno?", lambda s: s["Ana"] == s["Luis"] + 10 and 2 * s["Eva"] == s["Ana"] and sum(s.values()) == 55),
])
def test_personas(texto, cumple):
    filas = {k: int(v) for k, v in _sale(texto)[0].items()}
    assert cumple(filas)


@pytest.mark.parametrize("texto", [
    "Juan tiene 5 cromos y 3 canicas más que Ana y entre los dos tienen 25. ¿Cuántos tiene cada uno?",
    "Juan tenía el doble de cromos que Ana y le da 5. Entre los dos tienen 30. ¿Cuántos tiene cada uno?",
    "Juan tiene 5 cromos más que Ana. ¿Cuántos tiene cada uno?",
    "Juan tiene 5 cromos más que Ana y entre los tres tienen 25. ¿Cuántos tiene cada uno?",
])
def test_personas_que_no_se_entienden_del_todo(texto):
    assert math_detect.detect(texto) == []


def test_si_no_salen_cosas_enteras_se_avisa():
    _filas, r = _sale("Juan tiene 5 cromos más que Ana y entre los dos tienen 26. ¿Cuántos tiene cada uno?")
    assert any("enter" in n for n in r.notes), r.notes


def test_claves():
    assert _sale("¿cuántas claves de 3 cifras distintas hay?")[0][""] == str(sum(len(set(c)) == 3 for c in itertools.product(range(10), repeat=3)))
    assert _sale("¿cuántas matrículas de 4 cifras y 3 letras de 20 posibles hay?")[0][""] == str(10 ** 4 * 20 ** 3)
    assert math_detect.detect("¿cuántas matrículas de 4 cifras y 3 letras hay?") == []      # no dice cuántas letras hay
    assert math_detect.detect("¿cuántas claves de 3 cifras pares hay?") == []


@pytest.mark.parametrize("texto", ["matriz [1,2;3,4] al cubo", "eleva al cubo la matriz [1,2;3,4]", "tercera potencia de [1,2;3,4]"])
def test_potencia_de_una_matriz(texto):
    assert _sale(texto)[0][""] == "[37, 54; 81, 118]"
