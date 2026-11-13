# SPDX-License-Identifier: MIT
"""CI-7 ola 33 (§8.9.3): prefijos SI automáticos en los ejes.

Oráculo: para cada valor, el prefijo esperado se deduce aquí contando dígitos
del texto del número (``len`` de la parte entera / ceros tras la coma), no con
``Decimal.adjusted`` que usa el código; y ``marca·factor`` reconstruye el valor.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.prefijos_si import (
    con_prefijo, escala_eje, exponente_de, marca, rotulo,
)

D = Decimal


def _exponente_por_texto(v: Decimal) -> int:
    """Exponente de ingeniería contando dígitos en el texto fijo del número."""
    texto = format(abs(v), "f")
    entero, _, frac = texto.partition(".")
    if entero.lstrip("0"):
        e = len(entero.lstrip("0")) - 1
    else:
        e = -(len(frac) - len(frac.lstrip("0")) + 1)
    k = (e // 3) * 3
    return max(-12, min(12, k))


def test_exponente_contra_conteo_de_digitos():
    r = random.Random(3)
    for _ in range(2000):
        v = D(r.randint(1, 999999)) * D(10) ** r.randint(-18, 15)
        if r.random() < 0.5:
            v = -v
        assert exponente_de(v) == _exponente_por_texto(v), v


@pytest.mark.parametrize("valor,unidad,esperado", [
    ("0.0047", "F", "4.7 mF"), ("4700", "ohm", "4.7 kohm"), ("0.000120", "A", "120 µA"),
    ("25000", "Hz", "25 kHz"), ("1.5e-9", "s", "1.5 ns"), ("3.3", "V", "3.3 V"),
    ("0", "V", "0 V"), ("1e15", "Hz", "1000 THz"), ("2e-15", "F", "0.002 pF"),
    ("-0.25", "V", "-250 mV"), ("-20", "dB", "-20 dB"), ("45", "°", "45 °"),
])
def test_con_prefijo(valor, unidad, esperado):
    assert con_prefijo(D(valor), unidad) == esperado


def test_marcas_reconstruyen_el_valor():
    r = random.Random(5)
    for _ in range(500):
        lo = D(r.randint(-999, 999)) * D(10) ** r.randint(-12, 9)
        hi = lo + D(r.randint(1, 999)) * D(10) ** r.randint(-12, 9)
        factor, sufijo = escala_eje(lo, hi, "V")
        assert sufijo.endswith("V")
        for v in (lo, hi):
            leido = D(marca(v, factor)) * factor
            assert abs(leido - v) <= abs(v) * D("5e-4") + D("1e-30")


def test_rotulo_y_sin_unidad():
    assert rotulo("t", "ms") == "t (ms)"
    assert rotulo("ganancia", "") == "ganancia"
    assert escala_eje(D("0.001"), D("0.002"), "") == (D(1), "")


# -- en el núcleo de gráficas ------------------------------------------------------

def test_layout_con_unidad_usa_prefijo():
    from academic_core.ui.plot import Curva, Ejes, layout_plot
    curva = Curva("v", ((D("0"), D("0")), (D("0.005"), D("0.002"))))
    t = layout_plot(Ejes(etiqueta_x="t", etiqueta_izq="v", unidad_x="s", unidad_izq="V"),
                    (curva,))
    assert t.marcas_x[-1][1] == "5" and t.marcas_izq[-1][1] == "2"
    assert t.rotulo_x == "t (ms)" and t.rotulo_izq == "v (mV)"


def test_layout_sin_unidad_como_antes():
    from academic_core.ui.plot import Curva, Ejes, layout_plot
    curva = Curva("v", ((D("0"), D("0")), (D("0.005"), D("0.002"))))
    t = layout_plot(Ejes(etiqueta_x="t", etiqueta_izq="v"), (curva,))
    assert t.marcas_x[-1][1] == "0.005" and t.rotulo_x == "t"


def test_el_osciloscopio_rotula_con_prefijo(qtbot):
    from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
    from academic_core.ui.scope import ScopePlot
    ts = tuple(D(k) / 10**6 for k in range(50))            # 0 … 49 µs
    vs = tuple(D(k) / 1000 for k in range(50))              # 0 … 49 mV
    c = ScopeChannelData("vout", ts, vs, vs, vs, (False,) * 50, "V")
    v = ScopePlot()
    qtbot.addWidget(v)
    v.fijar(ScopeData((c,), (ts[0], ts[-1])))
    t = v.grafica.trazo()
    assert t.rotulo_x == "t (µs)" and t.rotulo_izq == "v (mV)"


def test_los_rotulos_se_pintan(qtbot):
    """Antes las etiquetas de los ejes se guardaban y no se dibujaban."""
    from PySide6.QtGui import QPainter
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(640, 360)
    textos = []
    original = QPainter.drawText
    def anota(self, *a):
        textos.append(a[-1])
        return original(self, *a)
    QPainter.drawText = anota
    try:
        g.fijar(Ejes(etiqueta_x="t", unidad_x="s", etiqueta_izq="v", unidad_izq="V",
                     etiqueta_der="i", unidad_der="A"),
                (Curva("a", ((D(0), D(0)), (D("0.002"), D(3)))),
                 Curva("b", ((D(0), D(0)), (D("0.002"), D("0.004"))), eje="der")))
        g.grab()
    finally:
        QPainter.drawText = original
    assert {"t (ms)", "v (V)", "i (mA)"} <= set(textos)


def test_casos_limite_de_prefijos():
    from academic_core.ui.plot import Curva, Ejes, layout_plot
    assert con_prefijo(D("0.02"), "dB") == "0.02 dB"          # dB nunca lleva prefijo
    assert marca(D("-0"), D(1)) == "0"
    curva = Curva("h", ((D(10), D(1)), (D(100000), D(2))))
    t = layout_plot(Ejes(etiqueta_x="f", unidad_x="Hz", x_log=True, etiqueta_izq="g"), (curva,))
    assert t.rotulo_x == "f (Hz)"                              # en log, sin prefijo
    assert t.marcas_x[0][1].startswith("1e")
    assert t.rotulo_der == ""                                  # sin curvas a la derecha
    t = layout_plot(Ejes(etiqueta_der="z", unidad_der="A"), (curva,))
    assert t.rotulo_der == ""
