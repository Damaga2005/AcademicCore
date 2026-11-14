# SPDX-License-Identifier: MIT
"""§6.9: el valor de cada pieza en el lienzo, en notación de ingeniería.

Defecto previo (visto en la ola 51): los valores calculados de los pasos
transformados se dibujaban con ``Quantity.compact()``, la forma de netlist, con
unas 30 cifras (``503.142822433575…ohm``). Ahora ``etiqueta_valor`` usa
``prefijos_si.valor_ingenieria``: exacto con 4 cifras significativas o menos,
y redondeado a 4 y marcado ``≈`` si tiene más.

Oráculo: el analizador de cantidades (``parse_quantity``), otro camino. El texto,
devuelto a cantidad, debe dar el valor exacto (sin ``≈``) o quedar a menos de
media unidad de la cuarta cifra (con ``≈``).
"""

from __future__ import annotations

import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.prefijos_si import (
    PREFIJOS_ETIQUETA, valor_ingenieria,
)
from academic_core.domain.circuits.units import parse_quantity as q


def _de_vuelta(texto: str):
    aprox = texto.startswith("≈")
    t = texto.lstrip("≈").replace(",", ".").replace("−", "-")
    t = t.replace("Ω", "ohm").replace("µ", "u")
    return q(t), aprox


@pytest.mark.parametrize(("entrada", "esperado"), [
    ("47 kohm", "47 kΩ"), ("4.7kohm", "4,7 kΩ"), ("10 uF", "10 µF"),
    ("1 kohm", "1 kΩ"), ("12 V", "12 V"), ("0 V", "0 V"), ("0.5 fF", "0,5 fF"),
    ("503.14282243357523234969324653 ohm", "≈503,1 Ω"),
    ("0.19875072353477122419 S", "≈198,8 mS"),
    ("999.96 kohm", "≈1 MΩ"), ("999.94 kohm", "≈999,9 kΩ"),
    ("-2.5 mA", "−2,5 mA"), ("1e-14 A", "10 fA"), ("25.85 mV", "25,85 mV"),
    ("1.2345 kohm", "≈1,235 kΩ"), ("5e15 ohm", "5000 TΩ"), ("1e-18 F", "0,001 fF"),
    ("300 K", "300 K"), ("100", "100"), ("3.14159 rad", "≈3,142 rad"),
    ("1000 ohm", "1 kΩ"), ("0.001 A", "1 mA"), ("2.2 MHz", "2,2 MHz"),
])
def test_casos(entrada, esperado):
    assert valor_ingenieria(q(entrada)) == esperado


def test_propiedad_ida_y_vuelta_con_el_analizador():
    rnd = random.Random(2026)
    unidades = ("ohm", "F", "H", "V", "A", "S", "Hz", "W", "s")
    for _ in range(3000):
        cifras = rnd.randint(1, 8)
        mant = D(rnd.randint(1, 10 ** cifras - 1)).scaleb(-rnd.randint(0, cifras))
        v = mant.scaleb(rnd.randint(-15, 12)) * rnd.choice((1, -1))
        u = rnd.choice(unidades)
        cant = q(f"{v} {u}")
        texto = valor_ingenieria(cant)
        vuelta, aprox = _de_vuelta(texto)
        exacto, otro = D(cant.to_base()), D(vuelta.to_base())
        # la mantisa escrita va de 1 a 999,9 (salvo los extremos f y T)
        m = D(texto.lstrip("≈−").split()[0].replace(",", "."))
        assert m == 0 or D("0.001") <= m < 1000 or "T" in texto.split()[-1], texto
        if aprox:
            assert len(exacto.normalize().as_tuple().digits) > 4, texto
            assert abs(otro - exacto) <= abs(exacto) * D("0.0005") * (1 + D("1e-9")), texto
        else:
            assert otro == exacto, (v, u, texto)


def test_cifras_a_medida_y_minimo():
    assert valor_ingenieria(q("503.142822 ohm"), cifras=6) == "≈503,143 Ω"
    assert valor_ingenieria(q("503.142822 ohm"), cifras=9) == "503,142822 Ω"
    with pytest.raises(ValueError):
        valor_ingenieria(q("1 V"), cifras=0)


def test_prefijos_de_femto_a_tera():
    assert set(PREFIJOS_ETIQUETA) == set(range(-15, 13, 3))


def test_el_lienzo_usa_la_notacion_de_ingenieria():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.ui.schematic import etiqueta_valor
    r = Component("R9101", "R", q("503.14282243357523234969324653 ohm"), {"1": "a", "2": "b"})
    assert etiqueta_valor(r) == "≈503,1 Ω"
    c = Component("C1", "C", q("10 uF"), {"1": "a", "2": "b"})
    assert etiqueta_valor(c) == "10 µF"
