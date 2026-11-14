# SPDX-License-Identifier: MIT
"""Ola 53: ``Quantity.format(figures=N)`` redondea a N cifras significativas.

Defecto previo (anotado en la ola 52): el parámetro existía, con 6 por defecto,
y se ignoraba. Todas las llamadas usan el valor por defecto y esperan el valor
exacto, así que el defecto pasa a ``None`` (exacto) y ``figures`` funciona.

Oráculo: aritmética entera propia (escalar, redondear a la mitad hacia arriba
con enteros), no ``decimal``.
"""

from __future__ import annotations

import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.units import parse_quantity as q


@pytest.mark.parametrize(("txt", "n", "esperado"), [
    ("503.14282243357523 ohm", 4, "503.1 ohm"),
    ("503.15 ohm", 4, "503.2 ohm"),
    ("503.149999 ohm", 4, "503.1 ohm"),
    ("999.96 V", 4, "1000 V"),
    ("-2.55 V", 2, "-2.6 V"),
    ("0 V", 3, "0 V"),
    ("1200 V", 2, "1200 V"),
    ("0.000123456 A", 3, "0.000123 A"),
    ("12 V", 6, "12 V"),
])
def test_casos(txt, n, esperado):
    s = q(txt).format(n)
    num, uni = s.split(" ", 1)
    e_num, e_uni = esperado.split(" ", 1)
    assert D(num) == D(e_num) and uni.replace("Ω", "ohm") == e_uni.replace("Ω", "ohm")


def test_por_defecto_sigue_exacto():
    v = q("503.142822433575232349 ohm")
    assert v.format().split()[0] == "503.142822433575232349"
    assert v.format(None) == v.format()


def test_por_defecto_igual_que_antes_de_la_ola_53():
    """Lo de antes: ``normalize`` con la precisión del contexto (28 cifras).

    Con más de 28 cifras guardadas, ``format()`` ya recortaba a 28: es solo la
    vista, y se deja así (no lo cambia esta ola)."""
    rnd = random.Random(7)
    for _ in range(500):
        v = D(rnd.randint(1, 10 ** 30)).scaleb(-rnd.randint(0, 30))
        cant = q(f"{v} V")
        s = format(cant.value.normalize(), "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        assert cant.format() == f"{s} {cant.unit.display}"


def _redondea_entero(v: D, n: int) -> D:
    """Oráculo con enteros: mantisa entera, corte y media unidad hacia arriba."""
    signo, digitos, exp = v.as_tuple()
    m = int("".join(map(str, digitos)))
    sobran = len(str(m)) - n
    if sobran <= 0:
        return v
    base = 10 ** sobran
    r = (m + base // 2) // base
    return D((-1) ** signo * r).scaleb(exp + sobran)


def test_propiedad_contra_enteros():
    rnd = random.Random(53)
    for _ in range(4000):
        cif = rnd.randint(1, 12)
        v = D(rnd.randint(1, 10 ** cif - 1)).scaleb(rnd.randint(-15, 6)) * rnd.choice((1, -1))
        n = rnd.randint(1, 9)
        got = D(q(f"{v} V").format(n).split()[0])
        assert got == _redondea_entero(v, n), (v, n, got)


@pytest.mark.parametrize("malo", [0, -1, 2.5])
@pytest.mark.parametrize("valor", ["1 V", "0 V"])
def test_cifras_invalidas(malo, valor):
    with pytest.raises(ValueError):
        q(valor).format(malo)


def test_el_valor_interno_no_cambia():
    v = q("1.23456789 V")
    v.format(2)
    assert v.value == D("1.23456789")
