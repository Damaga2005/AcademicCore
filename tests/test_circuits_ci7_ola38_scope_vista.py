# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): el osciloscopio con sobreimpulso Mp, línea de
especificación y el zoom que lleva al espectro (vista y página).

Oráculos: respuesta al escalón de 2.º orden en forma cerrada (Mp = e^(−πζ/√(1−ζ²)),
tp = π/ωd); la señal de dos mitades 200/600 Hz de ``test_..._zoom_espectro``.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
from academic_core.ui.scope import ScopePlot


def _escalon(zeta=0.3, wn=100.0, n=2001):
    tf = 12 / (zeta * wn)
    wd = wn * math.sqrt(1 - zeta ** 2)
    t = tuple(D(repr(tf * k / (n - 1))) for k in range(n))
    v = tuple(D(repr(2.5 * (1 - math.exp(-zeta * wn * float(x)) *
                            (math.cos(wd * float(x)) + zeta / math.sqrt(1 - zeta ** 2) * math.sin(wd * float(x))))))
              for x in t)
    ch = ScopeChannelData("vout", t, v, v, v, tuple(False for _ in t), "V")
    return ScopeData((ch,), (t[0], t[-1]))


@pytest.fixture
def w(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    p.fijar(_escalon())
    return p


def test_mp_de_un_escalon_de_2o_orden(w):
    w.sobreimpulso.setChecked(True)
    zeta, wn = 0.3, 100.0
    assert float(w.mp.mp_pct) == pytest.approx(100 * math.exp(-math.pi * zeta / math.sqrt(1 - zeta ** 2)), abs=0.02)
    assert float(w.mp.t_pico) == pytest.approx(math.pi / (wn * math.sqrt(1 - zeta ** 2)), abs=2e-4)
    assert float(w.mp.y_final) == pytest.approx(2.5, abs=1e-4)
    assert any(m.etiqueta.startswith("Mp 37") or m.etiqueta.startswith("Mp 3") for m in w.grafica.marcadores)
    assert "Mp = " in w.etiqueta_carriles.text() and "%" in w.etiqueta_carriles.text()
    assert f"Mp = {float(w.mp.mp_pct):.4g} %" in w.etiqueta_carriles.text()
    w.sobreimpulso.setChecked(False)
    assert w.mp is None and not any(m.etiqueta.startswith("Mp") for m in w.grafica.marcadores)
    assert w.etiqueta_carriles.text() == ""


def test_mp_si_la_traza_no_es_un_escalon_lo_dice(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    t = tuple(D(k) / 100 for k in range(50))
    v = tuple(D(1) for _ in t)
    p.fijar(ScopeData((ScopeChannelData("c", t, v, v, v, (False,) * 50, "V"),), (t[0], t[-1])))
    p.sobreimpulso.setChecked(True)
    assert p.mp is None and "no es un escalón" in p.etiqueta_carriles.text()


def test_especificacion_en_el_osciloscopio(w):
    sp = w.especificacion
    # el escalón llega a 2,5 V y se pasa (pico ≈ 3,25 V): «≤ 3 V» no cumple, «≤ 4 V» sí
    sp.tipo.setCurrentIndex(sp.tipo.findData("max"))
    sp.nivel.setText("3")
    sp.nivel.editingFinished.emit()
    assert not sp.ultimo.cumple
    assert float(sp.ultimo.peor_y) == pytest.approx(2.5 * (1 + math.exp(-math.pi * 0.3 / math.sqrt(0.91))), abs=0.01)
    assert any(c.nombre.startswith("especificación ≤ 3") for c in w.grafica.curvas)
    assert any(m.etiqueta == "peor punto" for m in w.grafica.marcadores)
    sp.nivel.setText("4")
    sp.nivel.editingFinished.emit()
    assert sp.ultimo.cumple and "CUMPLE" in sp.resultado.text()
    sp.nivel.setText("")
    sp.nivel.editingFinished.emit()
    assert not any(c.nombre.startswith("especificación") for c in w.grafica.curvas)


def test_en_apilado_la_especificacion_va_al_carril_del_canal_de_los_cursores(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    e = _escalon()
    p.fijar(ScopeData(e.channels + (ScopeChannelData("vin", e.channels[0].times,
                                                     e.channels[0].raw, e.channels[0].coupled,
                                                     e.channels[0].y_div, e.channels[0].clipped, "V"),),
                      e.window))
    p.disposicion.setCurrentIndex(p.disposicion.findData("apilado"))
    p.canal_cursores.setCurrentIndex(1)
    p.especificacion.nivel.setText("2")
    p.especificacion.nivel.editingFinished.emit()
    assert [len(c.curvas) for c in p._carriles] == [1, 2]
    assert p._carriles[1].curvas[1].nombre.startswith("especificación")


def test_el_clic_en_una_traza_se_re_emite_con_su_nombre(w, qtbot):
    nombres = []
    w.curva_elegida.connect(nombres.append)
    w.grafica.curva_elegida.emit(0, "vout")
    assert nombres == ["vout"]
    w.disposicion.setCurrentIndex(w.disposicion.findData("apilado"))
    w._carriles[0].curva_elegida.emit(0, "vout")
    assert nombres == ["vout", "vout"]


# -- la página: el zoom de v(t) lleva al espectro de ese tramo -----------------------------
def _panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel.resize(1200, 900)
    return panel


def test_zoom_en_v_t_recalcula_el_espectro_del_tramo(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    esp = panel.espectro
    assert esp.isVisibleTo(panel) and esp.etiqueta_tramo.text() == ""
    n_completo = len(esp._onda[0])
    panel.scope.grafica.rueda(1)                       # zoom 1,2×
    panel.scope.grafica.rueda(1)
    panel.scope.grafica.rueda(1)                       # 1,2³ ≈ 1,73×
    assert "tramo visible" in esp.etiqueta_tramo.text()
    vista = panel.scope.grafica.vista_x()
    ts = [float(t) for t in esp._onda[0]]
    visibles = sum(1 for t in ts if vista[0] <= t <= vista[1])
    assert f"({visibles} de {n_completo} muestras)" in esp.etiqueta_tramo.text()
    assert 0 < visibles < n_completo
    # reiniciar la vista vuelve al espectro completo
    panel.scope.grafica.reiniciar_vista()
    assert esp.etiqueta_tramo.text() == ""
    # con «seguir el zoom» desmarcado, el zoom no lo toca
    esp.sigue_zoom.setChecked(False)
    panel.scope.grafica.rueda(1)
    assert esp.etiqueta_tramo.text() == ""
