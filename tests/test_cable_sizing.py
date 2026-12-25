# SPDX-License-Identifier: MIT
"""La sección de un cable. Los ejemplos resueltos son de la guía oficial del Reglamento: GUÍA-BT-ANEXO 2, «Cálculo de las caídas de
tensión», edición sep. 2003, revisión 1, apartado 5 (leída el 2026-12-25 en una copia de plcmadrid.es). Aquí solo se copian el
enunciado y la respuesta; ni la fórmula ni las conductividades. El ejemplo 1 no sale igual: ver más abajo."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.application import cable_sizing as C
from academic_core.domain.circuits.circuits import linea as L
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

DI = {"limit": "di_contadores_concentrados", "cover": "PVC", "metal": "cu", "system": "monofasica"}
#: los amperios que la guía copia de la ITC-BT-19 (modo B, dos conductores cargados)
TABLE = "4: 27; 6: 36; 10: 50; 16: 66; 35: 104"
OFFICIAL = [("ejemplo 2", DI | {"load": "25 A", "long": "10"}, "4,52", "6 mm²"), ("ejemplo 3, derivación", DI | {"load": "25 A", "long": "22"}, "9,96", "10 mm²"),
            ("ejemplo 3, enchufes", DI | {"limit": "interior_vivienda", "load": "16 A", "long": "30"}, "2,9", "4 mm²"), ("ejemplo 4", DI | {"load": "25 A", "long": "35"}, "15,85", "16 mm²"),
            ("ejemplo 5, 10 m", DI | {"load": "40 A", "long": "10"}, "7,2", "10 mm²"), ("ejemplo 5, 22 m", DI | {"load": "40 A", "long": "22"}, "15,9", "16 mm²"), ("ejemplo 5, 35 m", DI | {"load": "40 A", "long": "35"}, "25,3", "35 mm²")]


@pytest.mark.parametrize(("which", "given", "computed", "section"), OFFICIAL, ids=[x[0] for x in OFFICIAL])
def test_the_official_guide(which, given, computed, section):
    """La sección normalizada, exacta. La calculada, con las cifras que da la guía (que redondea o corta: una unidad de la última)."""
    b = C.study(given | {"table": TABLE})
    assert not b.error and b.section == section
    said = Decimal(b.asked[0]["value"].strip("≥ mm²").replace(",", "."))
    want = Decimal(computed.replace(",", "."))
    assert abs(said - want) <= Decimal(1).scaleb(want.as_tuple().exponent), (said, want)


def test_example_1_of_the_guide_does_not_match():
    """Línea general de 145 kW, 40 m, cos φ 0,9, 0,5 %. La guía elige 240 mm² con su tabla 5 de caídas por amperio y kilómetro. Con la
    reactancia que la propia guía aconseja a falta de datos (0,1 Ω/km) salen 300. Queda como discrepancia, por el lado seguro."""
    b = C.study({"system": "trifasica", "cover": "XLPE", "limit": "lga_contadores_centralizados", "load": "145 kW", "cos": "0.9", "long": "40"})
    assert b.section == "300 mm²" and b.kpi[1]["value"] == "232,5 A"


def test_the_temperature_of_the_guide():
    """Ejemplo 1, segunda vuelta: 185 mm², que admite 384 A, se queda a 49 ºC. (Al sustituir, la guía escribe 440 A, los de 240 mm², pero
    con esos saldrían 43 ºC: es una errata; el 49 corresponde a los 384 del párrafo anterior.)"""
    assert round(L.temperatura_conductor(25, 90, "232.5", 384)) == 49
    assert L.temperatura_conductor(40, 90, 0, 100) == 40 and L.temperatura_conductor(40, 90, 100, 100) == 90
    with pytest.raises(EntradaInvalida):
        L.temperatura_conductor(90, 90, 1, 2)


def test_the_new_pieces_of_the_engine():
    for system in ("monofasica", "trifasica"):
        p = L.potencia(system, 400, 37, F(4, 5))
        assert abs(L.intensidad(system, 400, p, F(4, 5)) - 37) < Decimal("1e-25")
    assert float(L.potencia("trifasica", 400, 10, F(4, 5))) == pytest.approx(math.sqrt(3) * 400 * 10 * 0.8)
    for metal, resistivity in (("cobre", {70: 0.021, 90: 0.023}), ("aluminio", {70: 0.033, 90: 0.036})):    # tabla 2 de la misma guía
        for hot, rho in resistivity.items():
            assert float(1 / L.conductividad(metal, hot)) == pytest.approx(rho, abs=0.0006)
    for wrong in (("oro", 70), ("cu", 80)):
        with pytest.raises(EntradaInvalida):
            L.conductividad(*wrong)
    with pytest.raises(EntradaInvalida):
        L.potencia("monofasica", 230, 1, 2)


def _value(text: str) -> float:
    return float(text.split()[0].replace(",", "."))


def test_the_chosen_section_is_the_first_that_meets_everything():
    """Rehecho con números corrientes y las casillas del BOE leídas aparte (tablas 4, 6 y 8 de la ITC-BT-07 y 16)."""
    b = C.study(C.EXAMPLES[2][2])                                   # 100 kW, 400 V, cos 0,9, 180 m, Al XLPE unipolar enterrado, 30 ºC, 2 ternas juntas
    i = 100e3 / (math.sqrt(3) * 400 * 0.9)
    table = {50: 180, 70: 220, 95: 260, 120: 295, 150: 330}

    def drop(s):
        return (180 / (28 * s) + 0.1 * 0.18 * math.tan(math.acos(0.9))) * 100e3 / 400 / 400 * 100
    fits = [s for s in table if table[s] * 0.96 * 0.80 >= i and drop(s) <= 5 and s >= 12e3 * math.sqrt(0.2) / 93]
    assert b.section == f"{fits[0]} mm²"
    for row in b.rows:
        s = int(row[0].split()[0])
        assert _value(row[1]) == pytest.approx(drop(s), rel=0.005)
        if s in table:
            assert _value(row[2]) == pytest.approx(table[s] * 0.96 * 0.80, rel=0.001) and (row[3] in ("Elegida", "Vale")) == (s in fits)


def test_each_rule_can_be_the_one_that_decides():
    base = {"system": "trifasica", "cover": "XLPE", "place": "enterrada", "limit": "interior_otros_usos", "load": "100 A", "long": "10"}
    assert C.study(base | {"long": "400"}).why == "La fija la caída de tensión."
    assert C.study(base | {"load": "300 A"}).why == "La fija el calentamiento."
    assert C.study(base | {"icc": "20k", "t": "1"}).why == "La fija el cortocircuito."
    for worse in ({"ground": "40"}, {"earth": "2.5"}, {"count": "4"}, {"deep": "1.2"}, {"cover": "PVC"}, {"metal": "al"}):
        a, b = (C.study(base | {"load": "300 A"} | extra) for extra in ({}, worse))
        assert float(b.section.split()[0].replace(",", ".")) >= float(a.section.split()[0].replace(",", ".")), worse
    assert C.study(base | {"load": "300 A", "count": "4"}).section != C.study(base | {"load": "300 A"}).section


def test_what_is_missing_is_said():
    free = C.study({})
    assert not free.error and "Falta comprobar" in free.notes[0]
    assert "no llega" in C.study({"table": "1.5: 15; 2.5: 21; 4: 27; 6: 36", "load": "16 A", "long": "80"}).notes[0]
    gallery = C.study(C.EXAMPLES[3][2] | {"load": "120 kW"})        # cerca de la fila que en el BOE no cuadra
    assert any("70 mm²" in n and "BOE" in n for n in gallery.notes) and gallery.section != "70 mm²"
    assert not C.study(C.EXAMPLES[3][2]).notes
    assert "monofásica" in C.study({"place": "enterrada", "load": "30 A"}).notes[0]
    assert C.study({"load": "16 A", "long": "5", "table": "1.5: 10 A; 2.5 mm²: 16; 4 → 27"}).section == "2,5 mm²"


@pytest.mark.parametrize("given", [{"load": "x"}, {"load": "5 kVA"}, {"load": "-5"}, {"load": "0 A"}, {"table": "6-36"}, {"table": "7: 36"}, {"table": "6: 36; 6: 40"}, {"table": "6: 36; 10: 30"}, {"long": "0"}, {"long": "1e6"}, {"cos": "1.2"}, {"cos": "0"},
                                   {"u": "0"}, {"load": "3000 A", "place": "enterrada"}, {"icc": "900k", "t": "3"}, {"icc": "1k", "t": "9"}, {"icc": "x"}, {"load": "1e400"}, {"gamma": "0"}, {"x": "-1"}, {"x": "100", "cos": ".5"}, {"limit": "other", "drop": "100"}, {"limit": "other", "drop": "0"}])
def test_what_cannot_be_is_explained(given):
    b = C.study(given)
    assert b.error and not b.plots and "Fraction" not in b.error and "None" not in b.error, b.error


def test_choices_that_do_not_exist_go_back_to_the_usual():
    assert C.usable({"metal": "oro", "ground": "26", "place": "luna", "nada": "1"}) == C.USUAL


def test_what_is_drawn_is_what_is_said():
    for _k, _t, given in C.EXAMPLES:
        b = C.study(given)
        assert not b.error
        x, y, _text = b.marks["length"]
        line = next(c for c in b.plots["length"] if c.role == "chosen")
        assert float(y) == pytest.approx(float(line.y[-1]) * float(x) / float(line.x[-1])) and _value(b.kpi[2]["value"]) == pytest.approx(float(y), rel=0.005)
        assert _value(b.checked.split("(")[1]) <= _value(b.kpi[2]["value"])                                # la fórmula de siempre se queda por encima
