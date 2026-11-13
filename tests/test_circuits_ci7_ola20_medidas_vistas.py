# SPDX-License-Identifier: MIT
"""CI-7 ola 20 (§8.10): medidas reales también en el osciloscopio y el barrido.

La comparación y el diagnóstico ya tienen sus oráculos (ola 18); aquí se
comprueba el enganche en las vistas: conversión de unidades (ms → s, mV → V)
con valores exactos, rechazos de base, comparación contra el canal **tal como
se ve** (con su ancho de banda) y que la regla que salta es la de la
perturbación conocida (offset de 0,1 V; ×10/11 en el barrido).
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.ancho_banda import filtra_canal
from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
from academic_core.ui.medidas_import import ImportadorMedidas, _factor

D = Decimal


def _scope(n=50):
    ts = tuple(D(k) / 1000 for k in range(n))                # 0 … 49 ms
    vs = tuple(D(k % 10) / 10 for k in range(n))              # diente de sierra
    canal = ScopeChannelData("vout", ts, vs, vs, vs, (False,) * n, "V")
    return ScopeData((canal,), (ts[0], ts[-1]))


@pytest.fixture
def scope(qtbot):
    from academic_core.ui.scope import ScopePlot
    v = ScopePlot()
    qtbot.addWidget(v)
    return v


@pytest.fixture
def barrido(qtbot):
    from academic_core.ui.sweep import SweepPlot
    v = SweepPlot()
    qtbot.addWidget(v)
    return v


def _csv(cab, puntos):
    return cab + "\n" + "\n".join(f"{x},{y}" for x, y in puntos) + "\n"


def test_factores_de_unidad():
    assert _factor("ms", "s") == D("0.001")
    assert _factor("µs", "s") == D("0.000001")
    assert _factor("mV", "V") == D("0.001")
    assert _factor("", "V") == 1 and _factor("V", "V") == 1
    assert _factor("Hz", "s") is None                     # otra base
    assert _factor("parsecs", "s") is None                # no se entiende


def test_el_osciloscopio_convierte_ms_y_mv_y_ve_el_offset(scope):
    scope.fijar(_scope())
    puntos = [(k, (k % 10) * 100 + 100) for k in range(0, 49, 3)]   # ms, mV (+0,1 V)
    assert scope.medidas.importar_texto(_csv("t[ms];v[mV]".replace(";", ","), puntos))
    m = scope.medidas.medida
    assert (m.x_unidad, m.y_unidad) == ("s", "V")
    assert m.puntos[1] == (D("0.003"), D("0.400"))
    assert "medida" in [c.nombre for c in scope.grafica.curvas]
    assert scope.medidas.diagnostico[0].regla == "offset"
    assert Fraction(str(scope.medidas.diagnostico[0].datos["media"])) == Fraction(1, 10)


def test_el_osciloscopio_compara_con_el_canal_filtrado(scope):
    scope.fijar(_scope())
    scope.ancho_banda.setCurrentIndex(
        [scope.ancho_banda.itemData(k) for k in range(scope.ancho_banda.count())].index(D(1000)))
    canal = _scope().channels[0]
    vistos = filtra_canal(canal.times, canal.coupled, D(1000))
    puntos = [(canal.times[k], vistos[k]) for k in range(0, 49, 2)]
    assert scope.medidas.importar_texto(_csv("t[s],v[V]", puntos))
    # medida = lo que se ve: concuerda exactamente
    assert all(f.absoluta == 0 for f in scope.medidas.comparacion.filas)
    assert scope.medidas.diagnostico[0].regla == "concuerda"


@pytest.mark.parametrize("cab, mensaje", [
    ("f[Hz],v[V]", "eje x"),
    ("t[s],i[A]", "eje y"),
    ("t[s],v[V],w", "2 columnas"),
])
def test_el_osciloscopio_rehusa_otras_bases(scope, cab, mensaje):
    scope.fijar(_scope())
    assert not scope.medidas.importar_texto(_csv(cab, [(1, 2)]))
    assert "medidas no importadas" in scope.medidas.etiqueta.text()
    assert mensaje in scope.medidas.etiqueta.text()
    assert "medida" not in [c.nombre for c in scope.grafica.curvas]


def test_medida_antes_de_la_simulacion_en_el_osciloscopio(scope):
    assert scope.medidas.importar_texto(_csv("t[s],v[V]", [(0, 1), (1, 2)]))
    assert "medida" in [c.nombre for c in scope.grafica.curvas]
    assert "no hay simulación" in scope.medidas.etiqueta.text()


def _sweep(unidad="V"):
    return NS(axis=tuple(D(x) for x in range(1, 11)),
              values=tuple(D(5) if x != 4 else None for x in range(1, 11)),
              axis_label="R (Ω)", unit_label=unidad)


def test_el_barrido_compara_y_ve_la_carga(barrido):
    barrido.fijar(_sweep())
    puntos = [(x, Fraction(50, 11)) for x in range(1, 11)]
    texto = _csv("R[ohm],v[V]", [(x, f"{D(y.numerator) / D(y.denominator)}") for x, y in puntos])
    assert barrido.medidas.importar_texto(texto)
    comp = barrido.medidas.comparacion
    assert len(comp.filas) == 10                     # interpola sobre el hueco del punto fallido
    (s,) = barrido.medidas.diagnostico
    assert s.regla == "ganancia"
    assert abs(Fraction(str(s.datos["media"])) + Fraction(1, 11)) < Fraction(1, 10**25)
    assert "medida" in [c.nombre for c in barrido.grafica.curvas]
    assert "10 medidas comparadas" in barrido.medidas.etiqueta.text()


def test_el_barrido_rehusa_unidad_distinta(barrido):
    barrido.fijar(_sweep("V"))
    assert barrido.medidas.importar_texto(_csv("R[ohm],i[mA]", [(1, 2), (2, 3)]))
    assert "no se comparan" in barrido.medidas.etiqueta.text()
    assert barrido.medidas.comparacion is None
    assert "medida" in [c.nombre for c in barrido.grafica.curvas]   # se ve, no se compara


def test_el_barrido_sin_simulacion(barrido):
    assert barrido.medidas.importar_texto(_csv("x,y", [(1, 2), (2, 3)]))
    assert "no hay simulación" in barrido.medidas.etiqueta.text()


def test_el_importador_suelto_reemite_al_cambiar(qtbot):
    imp = ImportadorMedidas(base_x="s")
    avisos = []
    imp.cambiado.connect(lambda: avisos.append(1))
    imp.importar_texto("t[s],v[V]\n0,1\n")
    imp.importar_texto("t[Hz],v[V]\n0,1\n")
    assert len(avisos) == 2 and imp.medida is None


# defecto encontrado en esta ola: la conversión de unidad redondeaba a 28 cifras

def test_la_conversion_de_unidad_es_exacta(scope, qtbot):
    largo = "1.2345678901234567890123456789012345"           # 35 cifras
    assert scope.medidas.importar_texto(f"t[ms],v[mV]\n{largo},{largo}\n")
    (x, y), = scope.medidas.medida.puntos
    assert x == y == D("0.0012345678901234567890123456789012345")
    assert str(x) == "0.0012345678901234567890123456789012345"
    from academic_core.ui.bode import BodePlot
    b = BodePlot()
    qtbot.addWidget(b)
    assert b.importar_texto(f"f[kHz],H[dB]\n{largo},-1\n")
    assert b.medida.puntos[0][0] == D("1234.5678901234567890123456789012345")
