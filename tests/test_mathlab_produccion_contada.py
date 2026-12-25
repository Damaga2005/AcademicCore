# SPDX-License-Identifier: MIT
"""«Una fábrica produce dos tipos…»: el oráculo recorre todas las cantidades enteras, sin vértices ni rectas."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver

COLA = "Una fábrica hace sillas y mesas. Cada silla necesita {} de lijado y 1 kg de cola y cada mesa necesita {} de lijado y 2 kg de cola. Hay 40 horas de lijado y 30 kg de cola. {}El beneficio es de 10 euros por silla y 30 euros por mesa. Maximiza el beneficio"


@pytest.mark.parametrize(("texto", "nombres", "cumple", "gana"), [
    ("Una fábrica produce dos tipos de mesas, A y B. Cada mesa A necesita 2 horas de montaje y 1 hora de pintura, y cada mesa B necesita 1 hora de montaje y 3 horas de pintura. Se dispone de 40 horas de montaje y 45 horas de pintura. "
     "El beneficio es de 30 euros por cada mesa A y 50 euros por cada mesa B. ¿Cuántas mesas de cada tipo hay que producir para que el beneficio sea máximo?",
     ("Mesa A", "Mesa B"), lambda x, y: 2 * x + y <= 40 and x + 3 * y <= 45, lambda x, y: 30 * x + 50 * y),
    ("Un taller fabrica bicicletas de paseo y de montaña. Cada bicicleta de paseo requiere 1 kg de acero y 3 kg de aluminio, y cada bicicleta de montaña requiere 2 kg de acero y 2 kg de aluminio. Dispone de 80 kg de acero y 120 kg de aluminio. "
     "Las de paseo se venden a 200 euros y las de montaña a 150 euros. ¿Cuántas de cada tipo debe fabricar para que el ingreso sea máximo?",
     ("Bicicleta de paseo", "Bicicleta de montaña"), lambda x, y: x + 2 * y <= 80 and 3 * x + 2 * y <= 120, lambda x, y: 200 * x + 150 * y),
    ("Una empresa fabrica camisas y pantalones. Cada camisa necesita 2 m de tela y 3 horas de trabajo y cada pantalón necesita 4 m de tela y 2 horas de trabajo. Se dispone como máximo de 100 m de tela y 90 horas de trabajo. "
     "El beneficio por camisa es de 10 euros y por pantalón de 15 euros. Calcula cuántas camisas y pantalones hay que hacer para maximizar el beneficio",
     ("Camisa", "Pantalón"), lambda x, y: 2 * x + 4 * y <= 100 and 3 * x + 2 * y <= 90, lambda x, y: 10 * x + 15 * y),
    (COLA.format("30 minutos", "50 minutos", ""), ("Silla", "Mesa"), lambda x, y: 30 * x + 50 * y <= 2400 and x + 2 * y <= 30, lambda x, y: 10 * x + 30 * y),
    (COLA.format("2 horas", "5 horas", "Hay que hacer al menos 3 mesas. "), ("Silla", "Mesa"), lambda x, y: 2 * x + 5 * y <= 40 and x + 2 * y <= 30 and y >= 3, lambda x, y: 10 * x + 30 * y),
    (COLA.format("3 horas", "7 horas", ""), ("Silla", "Mesa"), lambda x, y: 3 * x + 7 * y <= 40 and x + 2 * y <= 30, lambda x, y: 10 * x + 30 * y),       # el vértice no es entero
])
def test_sale_lo_mismo_que_probando_todas_las_cantidades(texto, nombres, cumple, gana):
    g = math_detect.detect(texto)[0]
    assert g.op == "programacion_lineal" and g.entry["enteros"]
    filas = {f["label"]: f["text"] for f in math_solver.solve(g.op, g.entry).rows}
    mejor = max(gana(a, b) for a in range(101) for b in range(101) if cumple(a, b))
    todas = [(a, b) for a in range(101) for b in range(101) if cumple(a, b) and gana(a, b) == mejor]
    assert filas["Máximo"].startswith(f"{mejor}, ")
    if len(todas) == 1:
        assert tuple(int(filas[n]) for n in nombres) == todas[0]
    else:
        assert filas["Hay varias formas"] == "; ".join(f"{nombres[0]} {a} y {nombres[1]} {b}" for a, b in todas)


@pytest.mark.parametrize(("extra", "cumple"), [
    ("Se deben hacer al menos el doble de sillas que de mesas. ", lambda x, y: x >= 2 * y),
    ("No se pueden hacer más mesas que sillas. ", lambda x, y: y <= x),
    ("El número de mesas no puede superar el doble del número de sillas. ", lambda x, y: y <= 2 * x),
    ("Hay que hacer al menos tantas sillas como mesas. ", lambda x, y: x >= y),
])
def test_condiciones_entre_los_dos_productos(extra, cumple):
    g = math_detect.detect(COLA.format("2 horas", "5 horas", extra))[0]
    r = math_solver.solve(g.op, g.entry)
    filas = {f["label"]: f["text"] for f in r.rows}
    dentro = [(x, y) for x in range(31) for y in range(31) if 2 * x + 5 * y <= 40 and x + 2 * y <= 30 and cumple(x, y)]
    mejor = max(10 * x + 30 * y for x, y in dentro)
    mejores = [(x, y) for x, y in dentro if 10 * x + 30 * y == mejor]
    assert filas["Máximo"].startswith(f"{mejor}, ")
    if len(mejores) == 1:
        assert (int(filas["Silla"]), int(filas["Mesa"])) == mejores[0]
    else:
        assert filas["Hay varias formas"] == "; ".join(f"Silla {x} y Mesa {y}" for x, y in mejores)


def test_una_dieta_no_va_en_kilos_enteros():
    g = math_detect.detect("Una dieta debe tener al menos 60 mg de vitamina C y 50 mg de calcio. Un kilo del pienso A tiene 10 mg de vitamina C y 5 mg de calcio, y un kilo del pienso B tiene 5 mg de vitamina C y 10 mg de calcio. "
                           "El kilo de A cuesta 3 euros y el de B cuesta 4 euros. ¿Cuántos kilos de cada pienso hacen mínimo el coste?")[0]
    filas = {f["label"]: f["text"] for f in math_solver.solve(g.op, g.entry).rows}
    # 10x + 5y = 60 y 5x + 10y = 50, a mano
    assert filas["Kilo del pienso A"] == "14/3" and filas["Kilo del pienso B"] == "8/3" and filas["Mínimo"].startswith("74/3")


@pytest.mark.parametrize("extra", [
    "Se deben hacer al menos el doble de lámparas que de mesas. ", "Se quiere hacer aproximadamente el doble de sillas que de mesas. ", "Hay que hacer más mesas que sillas. ", "El alquiler cuesta 100 euros. ", "Hay que hacer al menos una mesa. ", "Trabajan 7 personas. ", "Hay que entregar al menos 4 lámparas. ",
])
def test_si_hay_una_condicion_que_no_se_lee_no_se_propone_nada(extra):
    assert math_detect.detect(COLA.format("2 horas", "5 horas", extra)) == []


def test_si_falta_o_no_casa_una_cantidad_tampoco():
    bien = COLA.format("2 horas", "5 horas", "")
    assert math_detect.detect(bien)
    assert math_detect.detect(bien.replace(" y 30 kg de cola. El", ". El").replace("Hay 40 horas de lijado y 30 kg de cola", "Hay 40 horas de lijado")) == []
    assert math_detect.detect(bien.replace("30 kg de cola", "30 litros de cola")) == []
    assert math_detect.detect(bien.replace("Maximiza", "Minimiza")) == []
