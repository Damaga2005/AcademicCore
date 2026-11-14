# SPDX-License-Identifier: MIT
"""Ola 53 (§5.2.4): «resultado con cifras coherentes (2-3 significativas por
defecto) y "forma exacta" (fracción) opcional», en el panel de cálculos.

Alcance: el panel ``CalculoPanel`` (cálculos de dispositivos y analógico,
``application/ci9_lab``). No cambia los valores de la vista (``filas`` sigue
con todas las cifras), solo lo que enseña la celda; el valor completo queda en
el tooltip.

Oráculo del redondeo: aritmética entera propia (como en
``test_circuits_quantity_format_cifras``), no ``decimal``.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal as D
from fractions import Fraction

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application import ci9_lab as L  # noqa: E402


@pytest.mark.parametrize(("texto", "n", "esperado"), [
    ("12.345678 V", 3, "≈12.3 V"),
    ("12.35", 3, "≈12.4"),
    ("12.3", 3, "12.3"),
    ("-10", 3, "-10"),
    ("0", 3, "0"),
    ("0.000123456 A", 2, "≈0.00012 A"),
    ("1.2872345e-6", 3, "≈1.29E-6"),
    ("999.6 Hz", 3, "≈1.00E3 Hz"),
    ("intrínseco", 3, "intrínseco"),
    ("1; 2.34567", 3, "1; 2.34567"),
    ("12.345678 V", None, "12.345678 V"),
])
def test_presenta(texto, n, esperado):
    got = L.presenta(texto, n)
    if esperado.startswith("≈") and "E" in esperado:
        assert got.startswith("≈") and D(got[1:].split()[0]) == D(esperado[1:].split()[0])
    else:
        assert got == esperado


def _redondea(v: D, n: int) -> D:
    signo, digitos, exp = v.as_tuple()
    m = int("".join(map(str, digitos)))
    sobran = len(str(m)) - n
    if sobran <= 0:
        return v
    base = 10 ** sobran
    return D((-1) ** signo * ((m + base // 2) // base)).scaleb(exp + sobran)


def test_propiedad_contra_enteros():
    rnd = random.Random(5324)
    for _ in range(3000):
        cif = rnd.randint(1, 10)
        v = D(rnd.randint(1, 10 ** cif - 1)).scaleb(rnd.randint(-12, 8)) * rnd.choice((1, -1))
        n = rnd.choice((2, 3))
        got = L.presenta(f"{v} V", n)
        num = got.lstrip("≈").split()[0]
        assert D(num) == _redondea(v, n), (v, n, got)
        assert got.startswith("≈") == (_redondea(v, n) != v)


@pytest.mark.parametrize("malo", [0, -2, 1.5])
def test_cifras_malas(malo):
    with pytest.raises(ValueError):
        L.presenta("1.234", malo)


def test_la_vista_guarda_la_forma_exacta_de_los_racionales():
    v = L._de_dict("t", {"a": Fraction(10, 3), "b": Fraction(4), "c": D("1.5"), "d": "x"})
    assert v.exactas == (("a", "10/3"),)
    assert dict(v.filas)["a"].startswith("3.333333")          # filas sigue completa


# --- en el panel -----------------------------------------------------------

@pytest.fixture
def panel(qtbot):
    from academic_core.ui.ci9_lab import CalculoPanel
    p = CalculoPanel()
    qtbot.addWidget(p)
    return p


def _celdas(p):
    return {p.tabla.item(i, 0).text(): p.tabla.item(i, 1).text() for i in range(p.tabla.rowCount())}


def test_tres_cifras_por_defecto_y_todas_a_mano(panel):
    vista = L._de_dict("t", {"a": Fraction(10, 3), "b": D("2.5"), "tipo": "n"})
    panel.fijar(vista)
    assert panel.cifras.currentData() == 3
    assert _celdas(panel) == {"a": "≈3.33", "b": "2.5", "tipo": "n"}
    assert panel.tabla.item(0, 1).toolTip() == dict(vista.filas)["a"]
    panel.cifras.setCurrentIndex(panel.cifras.findData(None))
    assert _celdas(panel)["a"] == dict(vista.filas)["a"]
    panel.cifras.setCurrentIndex(panel.cifras.findData(2))
    assert _celdas(panel)["a"] == "≈3.3"


def test_forma_exacta_opcional(panel):
    panel.fijar(L._de_dict("t", {"a": Fraction(10, 3), "b": D("2.5")}))
    assert panel.exacta.isEnabled() and not panel.exacta.isChecked()
    panel.exacta.setChecked(True)
    assert _celdas(panel) == {"a": "≈3.33  (= 10/3)", "b": "2.5"}
    panel.fijar(L._de_dict("t", {"b": D("2.5")}))           # sin racionales: no aplica
    assert not panel.exacta.isEnabled()
    assert _celdas(panel) == {"b": "2.5"}


def test_un_error_vacia_la_tabla(panel):
    panel.fijar(L._de_dict("t", {"a": Fraction(1, 3)}))
    panel.fijar(L.CalculoView("INVALID_INPUT", "t", motivo="mal"))
    assert panel.tabla.rowCount() == 0 and not panel.exacta.isEnabled()
    panel.cifras.setCurrentIndex(1)                          # cambiar cifras no la rellena
    assert panel.tabla.rowCount() == 0
