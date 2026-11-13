# SPDX-License-Identifier: MIT
"""CI-7 ola 34 (§8.10): multímetro con R, continuidad, diodo y capacidad, y la
precisión ±(% lectura + dígitos) en la tabla.

Oráculos (no son el código probado):

* R: redes serie-paralelo con la resistencia equivalente en ``Fraction``;
  las fuentes independientes apagadas (V en corto, I abierta) se reflejan en
  la fórmula; una fuente dependiente se queda.
* Diodo: Shockley con la malla del probador (3,3 V, 2,7 kΩ) resuelta por
  **bisección** en ``mpmath`` (el motor usa Newton).
* Capacidad: C pura y C con R en serie → la C exacta; C con R en paralelo →
  ``−1/(ω·Im Z)`` con Z en forma cerrada (``mpmath``).
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.lab.multimetro_pasivo import (
    UMBRAL_CONTINUIDAD, apaga_fuentes, mide_capacidad, mide_continuidad, mide_diodo,
    mide_resistencia,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


def _r(c, ref, a, b, valor):
    c.add(Component(ref, "R", q(valor), {"1": a, "2": b}, {}))


def _red():
    """V1 (5 V) – R1 1k – b; b – R2 2k – 0; b – R3 3k – d; d – I1 (2 mA) – 0; d – R4 4k – 0."""
    c = Circuit("red")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}, {}))
    _r(c, "R1", "a", "b", "1 kohm")
    _r(c, "R2", "b", "0", "2 kohm")
    _r(c, "R3", "b", "d", "3 kohm")
    c.add(Component("I1", "I", q("2 mA"), {"+": "d", "-": "0"}, {}))
    _r(c, "R4", "d", "0", "4 kohm")
    return c


def _par(*rs):
    return 1 / sum(Fraction(1, r) for r in rs)


def test_resistencia_con_fuentes_apagadas():
    c = _red()
    # V1 en corto: R1 a masa; I1 abierta
    esperado_b = _par(1000, 2000, 3000 + 4000)
    esperado_d = _par(4000, 3000 + _par(1000, 2000))
    for nudo, esperado in (("b", esperado_b), ("d", esperado_d)):
        r = mide_resistencia(c, nudo)
        assert abs(Fraction(r.valor) - esperado) < Fraction(1, 10**20), nudo
    rbd = mide_resistencia(c, "b", "d")
    esperado_bd = _par(3000, 4000 + _par(1000, 2000))
    assert abs(Fraction(rbd.valor) - esperado_bd) < Fraction(1, 10**20)
    # el original no cambia
    assert c.components[0].value.to_base() == 5


def test_apagar_solo_toca_las_independientes():
    c = _red()
    c.components[0] = Component("V1", "V", q("5 V"), {"+": "a", "-": "0"},
                                {"wave": {"type": "sine", "vo": q("0 V"), "va": q("1 V"),
                                          "freq": D(50), "td": D(0)}})
    apagado = apaga_fuentes(c)
    for x, y in zip(c.components, apagado.components):
        if x.type in ("V", "I"):
            assert y.value.to_base() == 0 and not y.parameters
        else:
            assert y == x


def test_continuidad_por_el_umbral():
    c = Circuit("cont")
    _r(c, "R1", "a", "0", "10 ohm")
    _r(c, "R2", "b", "0", "60 ohm")
    assert mide_continuidad(c, "a").pita is True
    assert mide_continuidad(c, "b").pita is False
    assert UMBRAL_CONTINUIDAD == 50


def _diodo(c, ref, a, k):
    c.add(Component(ref, "D", None, {"A": a, "K": k},
                    {"Is": q("1e-14 A"), "Vt": q("0.025852 V"), "n": q("1")}))


def test_prueba_de_diodo_contra_shockley():
    c = Circuit("d")
    _diodo(c, "D1", "a", "0")
    r = mide_diodo(c, "a")
    with mpmath.workdps(40):
        # malla del probador: (3,3 − V)/2700 = Is·(e^{V/Vt} − 1)
        f = lambda v: (mpmath.mpf("1e-14") * (mpmath.exp(v / mpmath.mpf("0.025852")) - 1)
                       - (mpmath.mpf("3.3") - v) / 2700)
        lo, hi = mpmath.mpf(0), mpmath.mpf(1)
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
        assert abs(mpmath.mpf(str(r.valor)) - lo) < mpmath.mpf("1e-9")
    inversa = mide_diodo(c, "0", "a")
    assert inversa.valor is None and "OL" in inversa.detalle


def test_capacidad():
    w = 2 * mpmath.pi * 1000
    c = Circuit("c")
    c.add(Component("C1", "C", q("100 nF"), {"1": "a", "2": "0"}, {}))
    assert abs(mpmath.mpf(str(mide_capacidad(c, "a").valor)) - mpmath.mpf("1e-7")) < mpmath.mpf("1e-25")
    s = Circuit("s")
    _r(s, "R1", "a", "m", "470 ohm")
    s.add(Component("C1", "C", q("22 nF"), {"1": "m", "2": "0"}, {}))
    assert abs(mpmath.mpf(str(mide_capacidad(s, "a").valor)) - mpmath.mpf("22e-9")) < mpmath.mpf("1e-25")
    p = Circuit("p")
    _r(p, "R1", "a", "0", "2 kohm")
    p.add(Component("C1", "C", q("100 nF"), {"1": "a", "2": "0"}, {}))
    with mpmath.workdps(40):
        z = 1 / (mpmath.mpf(1) / 2000 + 1j * w * mpmath.mpf("1e-7"))
        esperado = -1 / (w * z.imag)
        assert abs(mpmath.mpf(str(mide_capacidad(p, "a").valor)) - esperado) < mpmath.mpf("1e-20")
    r = Circuit("r")
    _r(r, "R1", "a", "0", "1 kohm")
    assert mide_capacidad(r, "a").valor is None


def test_errores_sin_reventar():
    c = _red()
    assert "no hay nudo" in mide_resistencia(c, "zz").detalle
    assert "mismo nudo" in mide_resistencia(c, "b", "b").detalle
    flotante = Circuit("f")
    _r(flotante, "R1", "a", "b", "1 kohm")
    lectura = mide_resistencia(flotante, "a", "0")
    assert lectura.valor is None and lectura.detalle


# -- la vista ----------------------------------------------------------------------

@pytest.fixture
def meter(qtbot):
    from academic_core.ui.meter import MeterPanel
    m = MeterPanel()
    qtbot.addWidget(m)
    m.fuente_circuito = _red
    return m


def test_vista_mide_resistencia(meter):
    meter.punta_roja.setText("b")
    meter.boton_medir.click()
    assert meter.ultima_pasiva.funcion == "R"
    assert meter.lectura_pasiva.text().startswith("R: 608.7 Ω")    # 1k ∥ 2k ∥ 7k = 608,70 Ω
    meter.funcion.setCurrentIndex(1)
    meter.boton_medir.click()
    assert "no pita" in meter.lectura_pasiva.text()


def test_vista_sin_circuito_o_sin_punta(qtbot):
    from academic_core.ui.meter import MeterPanel
    m = MeterPanel()
    qtbot.addWidget(m)
    m.boton_medir.click()
    assert "sin circuito" in m.lectura_pasiva.text()
    m.fuente_circuito = _red
    m.boton_medir.click()
    assert "punta roja" in m.lectura_pasiva.text()


def test_precision_en_la_tabla():
    from academic_core.ui.meter import MeterPanel
    # 2.5 V: ±(0,5 % · 2,5 + 2 · 0,001) = ±0,0145
    assert MeterPanel.texto_precision("2.5") == "±0.0145"
    # 1234 Ω: resolución 1 → ±(6,17 + 2) = ±8,17
    assert MeterPanel.texto_precision("1234") == "±8.17"
