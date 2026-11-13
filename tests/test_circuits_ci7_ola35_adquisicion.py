# SPDX-License-Identifier: MIT
"""CI-7 ola 35 (§8.10): adquisición del osciloscopio (resolución vertical,
ruido y promedio) y cuatro canales.

Oráculos (no son el código probado):

* Cuantización: para cada muestra, el nivel elegido se busca aquí por
  **fuerza bruta** entre todos los niveles ``k·q`` del conversor (``Fraction``),
  y el error es ≤ q/2 dentro de la pantalla.
* Ruido y promedio: estadística muestral (media y σ) contra σ y σ/√n.
* Cuantización sin ruido: promediar no la cambia (las adquisiciones son
  idénticas); con ruido de σ ≈ q, el promedio se acerca al valor real
  (*dither*): error medio < q/4.
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.adquisicion import (
    Adquisicion, adquiere, cuantiza, paso,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

D = Decimal


@pytest.mark.parametrize("bits", [3, 8])
def test_cuantizacion_contra_fuerza_bruta(bits):
    vdiv = D("0.5")
    q = Fraction(8) * Fraction(vdiv) / 2 ** bits
    niveles = [k * q for k in range(-(2 ** (bits - 1)), 2 ** (bits - 1))]
    valores = [D(k) / 997 * 3 - D("1.4") for k in range(1000)] + [D(5), D(-5)]
    for v, c in zip(valores, cuantiza(valores, vdiv, bits)):
        mejor = min(abs(n - Fraction(v)) for n in niveles)
        assert Fraction(c) in niveles                    # es un nivel del conversor
        assert abs(Fraction(c) - Fraction(v)) == mejor   # y el más próximo (empates valen)
        if niveles[0] <= Fraction(v) <= niveles[-1]:
            assert abs(Fraction(c) - Fraction(v)) <= q / 2
    sat = cuantiza([D(5), D(-5)], vdiv, bits)
    assert Fraction(sat[0]) == niveles[-1] and Fraction(sat[1]) == niveles[0]


def test_ruido_y_promedio():
    valores = [D(0)] * 4000
    s1 = adquiere(valores, D(1), Adquisicion(bits=None, sigma=D("0.01"), promedios=1, semilla=3))
    s16 = adquiere(valores, D(1), Adquisicion(bits=None, sigma=D("0.01"), promedios=16, semilla=3))
    def sd(xs):
        m = sum(xs) / len(xs)
        return (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)).sqrt(), m
    sd1, m1 = sd(s1)
    sd16, _ = sd(s16)
    assert abs(sd1 / D("0.01") - 1) < D("0.06") and abs(m1) < D("0.001")
    assert abs(sd16 / (D("0.01") / 4) - 1) < D("0.06")
    # reproducible
    assert adquiere(valores[:5], D(1), Adquisicion(bits=None, sigma=D("0.01"), semilla=3)) == s1[:5]


def test_promediar_no_quita_la_cuantizacion_y_el_ruido_hace_de_dither():
    vdiv, bits = D(1), 6
    q = paso(vdiv, bits)
    v = q * D("0.3")                                     # entre dos niveles
    sin_ruido = adquiere([v] * 50, vdiv, Adquisicion(bits=bits, promedios=64))
    assert set(sin_ruido) == {D(0)}                      # siempre el nivel 0
    con_ruido = adquiere([v] * 50, vdiv, Adquisicion(bits=bits, sigma=q, promedios=256))
    media = sum(con_ruido) / len(con_ruido)
    assert abs(media - v) < q / 4


def test_offset_centra_la_pantalla():
    vdiv, bits = D("0.1"), 8
    v = [D("10.0123")] * 3                               # fuera de ±0,4 V sin offset
    sin = adquiere(v, vdiv, Adquisicion(bits=bits))
    con = adquiere(v, vdiv, Adquisicion(bits=bits), offset=D("-10"))
    assert sin[0] < D("0.5")                             # saturado
    assert abs(con[0] - v[0]) <= paso(vdiv, bits) / 2


@pytest.mark.parametrize("malo", [
    dict(bits=0), dict(bits=30), dict(sigma=D(-1)), dict(promedios=0),
    dict(sigma=0.1),
])
def test_configuracion_invalida(malo):
    with pytest.raises(EntradaInvalida):
        Adquisicion(**malo)


# -- la vista ----------------------------------------------------------------------

def _scope(n_canales=4):
    from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
    ts = tuple(D(k) / 1000 for k in range(100))
    canales = []
    for i in range(n_canales):
        vs = tuple(D(k % 20) / 20 + i for k in range(100))
        ydiv = tuple(v / D("0.5") for v in vs)            # 0,5 V/div, offset 0
        canales.append(ScopeChannelData(f"c{i + 1}", ts, vs, vs, ydiv, (False,) * 100, "V"))
    return ScopeData(tuple(canales), (ts[0], ts[-1]))


@pytest.fixture
def osc(qtbot):
    from academic_core.ui.scope import ScopePlot
    v = ScopePlot()
    qtbot.addWidget(v)
    v.fijar(_scope())
    return v


def test_cuatro_canales(osc):
    nombres = [c.nombre for c in osc.grafica.curvas]
    assert nombres == ["c1", "c2", "c3", "c4"]
    assert len({c.estilo for c in osc.grafica.curvas}) >= 2


def test_vista_ideal_por_defecto_y_cuantizada(osc):
    ideal = [y for _x, y in osc.grafica.curvas[1].puntos]
    assert ideal == [D(k % 20) / 20 + 1 for k in range(100)]
    osc.bits.setCurrentIndex(1)                           # 8 bits
    q = paso(D("0.5"), 8)
    vistos = [y for _x, y in osc.grafica.curvas[1].puntos]
    assert vistos != ideal
    assert all(abs(a - b) <= q / 2 for a, b in zip(vistos, ideal))
    assert "8 bits" in osc.etiqueta_adquisicion.text()


def test_vista_ruido_y_promedio(osc):
    osc.ruido.setValue(10.0)                              # 10 mV
    osc._repinta()
    ruidosa = [y for _x, y in osc.grafica.curvas[0].puntos]
    osc.promedios.setCurrentIndex(3)                      # 64
    promediada = [y for _x, y in osc.grafica.curvas[0].puntos]
    ideal = [D(k % 20) / 20 for k in range(100)]
    err1 = sum(abs(a - b) for a, b in zip(ruidosa, ideal)) / 100
    err64 = sum(abs(a - b) for a, b in zip(promediada, ideal)) / 100
    assert err64 < err1 / 4
    # 10 mV de σ: desviación absoluta media ≈ σ·√(2/π) ≈ 8 mV
    assert D("0.004") < err1 < D("0.015")


def test_vista_canal_con_offset(qtbot):
    from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
    from academic_core.ui.scope import ScopePlot
    ts = tuple(D(k) / 1000 for k in range(40))
    vs = tuple(D(10) + D(k) / 400 for k in range(40))      # 10 V + rampa de 0,1 V
    ydiv = tuple((v - 10) / D("0.05") for v in vs)          # offset −10 V, 0,05 V/div
    c = ScopeChannelData("c1", ts, vs, vs, ydiv, (False,) * 40, "V")
    v = ScopePlot()
    qtbot.addWidget(v)
    v.fijar(ScopeData((c,), (ts[0], ts[-1])))
    v.bits.setCurrentIndex(1)
    q = paso(D("0.05"), 8)
    vistos = [y for _x, y in v.grafica.curvas[0].puntos]
    assert all(abs(a - b) <= q / 2 for a, b in zip(vistos, vs))   # sin saturar
