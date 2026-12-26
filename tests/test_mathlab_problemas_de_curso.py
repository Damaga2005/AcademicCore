# SPDX-License-Identifier: MIT
"""Problemas de curso contados. Lo esperado está hecho a mano, con la cuenta al lado."""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


@pytest.mark.parametrize(("texto", "sale"), [
    ("Dos trenes salen a la vez de dos ciudades separadas 360 km, uno a 80 km/h y otro a 100 km/h, en sentidos contrarios. ¿Cuándo se encuentran?", 2),       # 160 + 200 = 360
    ("Un coche sale a 80 km/h y dos horas después otro a 120 km/h. ¿Cuándo lo alcanza?", 4),                 # 80·6 = 120·4
    ("El precio de un pantalón baja un 20% y queda en 40 euros. ¿Cuánto costaba?", 50),                      # 50 − 10
    ("Un libro sube un 10% y cuesta 22 euros. ¿Cuánto costaba?", 20),                                        # 20 + 2
    ("Un depósito tiene 120 litros y pierde 4 litros cada hora. ¿Cuándo se vacía?", 30),
    ("Una escalera de 5 m se apoya en una pared con el pie a 3 m de la pared. ¿A qué altura llega?", 4),
    ("25 °C a °F", 77), ("212 °F a °C", 100), ("-40 °C a °F", -40),
    ("La media de 5 números es 8. Si se añade el 14, ¿cuál es la nueva media?", 9),                          # 54/6
    ("La media de cuatro notas es 6. ¿Qué nota hace falta en la quinta para que la media sea 7?", 11),       # 35 − 24
    ("Un artículo cuesta 100 euros más el 21% de IVA", 121),
    ("Un artículo cuesta 121 euros con el 21% de IVA incluido. ¿Cuánto cuesta sin IVA?", 100),
    ("El 30% de un número es 45. ¿Cuál es el número?", 150),
])
def test_un_numero(texto, sale):
    assert Fraction(_sale(texto)[""]) == sale


@pytest.mark.parametrize(("texto", "sale"), [
    ("En una clase de 30 alumnos hay el doble de chicas que de chicos. ¿Cuántos chicos hay?", {"Chicas": "20", "Chicos": "10"}),
    ("En una clase de 30 alumnos hay 4 chicas más que chicos. ¿Cuántas chicas y chicos hay?", {"Chicas": "17", "Chicos": "13"}),
    ("un número es 5 unidades mayor que otro y suman 25", {"El primero": "15", "El otro": "10"}),
    ("La base de un rectángulo es el doble de la altura y el perímetro es 30. Halla sus dimensiones", {"Base": "10", "Altura": "5"}),
    ("La suma de las cifras de un número de dos cifras es 9 y al invertirlas sale 27 más. ¿Qué número es?", {"Decenas": "3", "Unidades": "6"}),        # 36 y 63
    ("En un corral hay gallinas y conejos, en total 20 animales y 56 patas. ¿Cuántas gallinas hay?", {"Gallinas": "12", "Conejos": "8"}),              # 24 + 32
    ("En un corral hay 20 animales entre gallinas y conejos y 56 patas. ¿Cuántas gallinas hay?", {"Gallinas": "12", "Conejos": "8"}),
])
def test_dos_cantidades(texto, sale):
    assert _sale(texto) == sale


@pytest.mark.parametrize("texto", [
    "Un coche sale a 120 km/h y dos horas después otro a 80 km/h. ¿Cuándo lo alcanza?",                      # nunca
    "Dos trenes salen a la vez de dos ciudades separadas 360 km, uno a 80 km/h y otro a 100 km/h, en el mismo sentido. ¿Cuándo se encuentran?",
    "El precio de un pantalón baja un 20%, luego sube un 5% y queda en 40 euros. ¿Cuánto costaba?",
    "Un artículo cuesta 100 euros con el 21% de IVA incluido",                                                # no pregunta nada, y no son 121
    "Una escalera de 3 m se apoya en una pared con el pie a 5 m de la pared. ¿A qué altura llega?",
    "En una clase de 30 alumnos hay el doble de chicas que de chicos. ¿Cuántos profesores hay?",
    "En una clase de 30 alumnos hay 2 veces más chicas que chicos. ¿Cuántos chicos hay?",                    # ¿el doble o el triple?
])
def test_lo_que_no_esta_claro_no_se_propone(texto):
    assert math_detect.detect(texto) == []


def test_interes():
    assert _sale("Un capital de 1000 euros al 3% anual durante 5 años en interés simple")[""] == "C = 1150"          # 5 veces 30
    assert _sale("Un capital de 1000 euros al 10% anual durante 2 años en interés compuesto")[""] == "C = 1210"      # 1100 + 110


@pytest.mark.parametrize(("texto", "sale"), [
    ("Sea f(x)=x³. Calcula f''(2)", {"f''(2)": "12"}),
    ("Sea f(x)=sen(x). Calcula f'''(pi)", {"f'''(π)": "1"}),                       # −cos π
    ("Sea f(x)=a*x^3. Calcula f''(2)", {"f''(2)": "12·a"}),
    ("Sea s(t) = 5t³ - 2t. Halla la aceleración en t = 3", {"f''(3)": "90"}),        # 30·3
    ("Un móvil recorre s(t) = t² + 3t metros. ¿Qué velocidad lleva en t = 2?", {"Derivada en t = 2": "7"}),
    ("Si f(x)=x² y g(x)=x+1, calcula (g∘f)(2)", {"": "5"}),
    ("f(x) = 2x+1, g(x) = x². Halla f(g(x))", {"": "2·x² + 1"}),
])
def test_derivadas_en_un_punto_y_composiciones(texto, sale):
    assert sale.items() <= _sale(texto).items()


def test_velocidad_y_aceleracion_son_dos_apartados_en_el_mismo_instante():
    g = math_detect.detect("La posición de un cuerpo es s(t) = 5t² - 2t. Halla la velocidad y la aceleración en t = 3")
    assert [math_solver.solve(a.op, a.entry).rows[k]["text"] for a, k in zip(g, (1, 0), strict=True)] == ["28", "10"]      # 10·3 − 2 y 10


def test_f_de_g_y_g_de_f_no_son_lo_mismo():
    g = math_detect.detect("Sean f(x)=x² y g(x)=x+1. Calcula f∘g y g∘f")
    assert [math_solver.solve(a.op, a.entry).rows[0]["text"] for a in g] == ["(x + 1)²", "x² + 1"]


def test_la_derivada_segunda_donde_no_existe_se_rechaza():
    from academic_core.errors import AcademicCoreError

    for f, punto in (("ln(x)", "0"), ("abs(x)", "0")):
        with pytest.raises(AcademicCoreError):
            math_solver.solve("derivar", {"expr": f, "var": "x", "punto": punto, "orden": 2})


def test_la_medida_que_no_dice_nada_no_estropea_la_cuenta():
    r = math_solver.solve("derivar", {"expr": "exp(200*x)", "var": "x", "punto": "0", "orden": 4})
    assert r.rows[0]["text"] == "1600000000" and r.seal["id"] == "ok"                 # 200⁴


def test_en_una_probabilidad_lo_que_se_pide_va_primero():
    r = math_solver.solve("variable_aleatoria", math_detect.detect("P(X<=1) con X ~ B(2, 0.5)")[0].entry)
    assert (r.rows[0]["label"], r.rows[0]["text"]) == ("P(X<=1)", "3/4")


@pytest.mark.parametrize(("texto", "sale"), [
    ("resto de 100 entre 7", ("14", "2")),                    # 14·7 + 2; antes salía resto 0
    ("Divide 100 entre 7 con cociente y resto", ("14", "2")),
    ("100 entre 7", ("14", "2")),
    ("cociente y resto de -17 entre 5", ("-4", "3")),         # −20 + 3
])
def test_division_entera(texto, sale):
    r = _sale(texto)
    assert (r["Cociente"], r["Resto"]) == sale


def test_suma_de_los_primeros():
    assert _sale("¿Cuánto suman los 100 primeros números naturales?")[""] == "5050"
    assert _sale("suma de los 10 primeros naturales pares")[""] == "110"              # antes, 55: se perdía «pares»
    assert math_detect.detect("suma de los 10 primeros cuadrados pares") == []


def test_duplicarse():
    assert _sale("Una bacteria se duplica cada 20 minutos. Si hay 100, ¿cuántas habrá en 2 horas?")["Cantidad"] == "6400"      # 6 veces: 100·64
    assert _sale("Una bacteria se duplica cada mes. Si hay 100, ¿cuántas habrá en 3 meses?")["Cantidad"] == "800"
    assert _sale("La población crece un 2% anual. ¿En cuántos años se duplica?")["Tiempo"].startswith("ln(2)/ln(1,02) ≈ 35,00")
    assert _sale("La población disminuye un 50% anual. ¿En cuántos años se reduce a la mitad?")["Tiempo"] == "1"
    for raro in ("Una bacteria se duplica cada mes. Si hay 100, ¿cuántas habrá en 30 días?", "La población disminuye un 5% anual. ¿En cuántos años se duplica?"):      # un mes no son 30 días; no se duplica nunca
        assert math_detect.detect(raro) == []
