# SPDX-License-Identifier: MIT
"""«μ» se escribe de dos maneras que se ven igual: la letra griega (U+03BC) y el signo de micro (U+00B5). Tienen que valer lo mismo.

Con la griega, «1 μC» o «10 μF» no se entendían en casi ningún lector.
"""

from decimal import Decimal

import pytest

from academic_core.application import math_detect, physics_detect
from academic_core.application.exercise_circuit import _spice
from academic_core.domain.circuits.circuits import dispositivos_ext, importa_kicad, resolutor, semiconductores, spice, spice_expr
from academic_core.domain.circuits.exercises import enunciado, graficas, respuesta
from academic_core.domain.circuits.physics.unidades import convertir
from academic_core.domain.circuits.units import parse_quantity, parse_unit
from academic_core.domain.digital.calc import varias

MICRO, GREEK = "\u00b5", "\u03bc"

READERS = {
    "unidad": lambda m: parse_unit(f"{m}F").factor, "cantidad": lambda m: parse_quantity(f"10 {m}F").value, "física": lambda m: convertir(3.0, f"{m}C", "C"),
    "netlist": lambda m: [str(c.value) for c in spice.parse_spice(f"t\nC1 a 0 10{m}F\nR1 a 0 1k\n.end\n")[0].components], "expresión": lambda m: spice_expr.evalua(f"4{m} + 2{m}7"),
    "instante": lambda m: resolutor._tiempo(f"2.5{m}s"), "KiCad": lambda m: importa_kicad.valor_kicad(f"2.2{m}F", "C"), "transconductancia": lambda m: dispositivos_ext._kfac(f"100{m}", "k"),
    "longitud": lambda m: semiconductores._leer(f"3 {m}m", "longitud", "t"), "enunciado": lambda m: [(d.nombre, d.texto) for d in enunciado.analiza(f"C = 10 {m}F y R = 1 kohm").datos],
    "respuesta": lambda m: (respuesta.lee(f"47 {m}F").valor, respuesta.lee(f"47 {m}F").unidad), "frecuencia": lambda m: graficas.lee_frecuencia(f"5{m}Hz", "Hz"),
    "reloj": lambda m: varias.magnitud(f"4 {m}s", "s"), "dibujo del ejercicio": lambda m: _spice(f"10 {m}F"),
    "matemáticas": lambda m: [(g.op, g.entry) for g in math_detect.detect(f"Pasa 5 {m}m a mm")], "problema de física": lambda m: physics_detect.detect(f"Dos cargas de 1 {m}C están separadas 10 cm. ¿Qué fuerza hay entre ellas?")[0].entry,
}


@pytest.mark.parametrize("name", READERS)
def test_both_letters_read_the_same(name):
    read = READERS[name]
    assert read(GREEK) == read(MICRO)
    assert read(MICRO)


def test_the_value_is_a_millionth():
    assert parse_unit(f"{GREEK}F").factor == Decimal("0.000001")
    assert spice_expr.evalua(f"10{MICRO}") == spice_expr.evalua(f"10{GREEK}") == spice_expr.evalua("10u") == Decimal("0.00001")      # valía 10
    assert spice._valor_spice(f"4{MICRO}7", "F") == spice._valor_spice("4u7", "F")
    assert convertir(3.0, f"{GREEK}C", "C") == pytest.approx(3e-6)
