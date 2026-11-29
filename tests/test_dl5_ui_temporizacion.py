# SPDX-License-Identifier: MIT
"""DL-5: fachada (``digital_lab.riesgos``, ``simular_con_retardos``) y subpestaña
«Temporización» de la vista de comprobación (offscreen). La lógica está en el dominio."""

from __future__ import annotations

import pytest

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError
from academic_core.ui.digital_check_view import DigitalCheckView


def _riesgo():
    """F = A'B + AC construida con un inversor: riesgo estático de 1 al cambiar A con B = C = 1."""
    d = DigitalDesign()
    a, b, c = d.add_input(), d.add_input(), d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="20", states="HLH")
    d.set_stimulus(b, mode="const", initial="HIGH")
    d.set_stimulus(c, mode="const", initial="HIGH")
    n = d.add_gate("NOT")
    d.connect(a, n, 0)
    g1, g2 = d.add_gate("AND"), d.add_gate("AND")
    d.connect(n, g1, 0)
    d.connect(b, g1, 1)
    d.connect(a, g2, 0)
    d.connect(c, g2, 1)
    o = d.add_gate("OR")
    d.connect(g1, o, 0)
    d.connect(g2, o, 1)
    s = d.add_output()
    d.connect(o, s, 0)
    return d, s


def test_fachada_riesgos():
    t = digital_lab.riesgos("A'B + AC")
    assert "riesgo estático de 1 al cambiar A" in t and "BC" in t and "✔" in t
    assert "Sin riesgos estáticos de 0" in digital_lab.riesgos("(A + B)(A + C)", "pos")
    with pytest.raises(ValidationError):
        digital_lab.riesgos("  ")


def test_fachada_simulacion_ve_el_glitch_y_los_modelos():
    d, s = _riesgo()
    r = digital_lab.simular_con_retardos(d, "1", "transporte")
    assert len(r.glitches) == 1 and r.glitches[0].tipo == "estático"
    assert "⚠ glitch estático" in r.texto and "digital-trace/2" in r.texto
    # Inercial con todas las puertas a 2: el hueco dura lo que el inversor (2) y el OR
    # inercial de retardo 2 lo deja pasar (ancho igual al retardo). Con retardo 0, no hay hueco.
    assert len(digital_lab.simular_con_retardos(d, "2", "inercial").glitches) == 1
    assert digital_lab.simular_con_retardos(d, "0", "inercial").glitches == ()
    v = digital_lab.simular_con_retardos(d, "10", "ventana", "1", False)
    assert "Modelo ventana" in v.texto and "tcd 1" in v.texto
    with pytest.raises(ValidationError):
        digital_lab.simular_con_retardos(d, "10", "ventana", "")
    assert r.alias == {s: r.alias[s]}


def test_vista_temporizacion(qtbot):
    d, _ = _riesgo()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    assert [v.tabs.tabText(i) for i in range(v.tabs.count())][-1] == "Temporización"
    v.riesgo_expr.setText("A'B + AC")
    v.btn_riesgos.click()
    assert "BC" in v.tiempo_txt.toPlainText()
    v.riesgo_expr.setText("A(B + C)")
    v.btn_riesgos.click()
    assert v.tiempo_txt.toPlainText().startswith("✘")
    assert not v.tcd.isEnabled() and not v.laxa.isEnabled()
    v.modelo.setCurrentIndex(v.modelo.findData("transporte"))
    v.btn_sim.click()
    assert "glitch estático" in v.tiempo_txt.toPlainText()
    v.modelo.setCurrentIndex(v.modelo.findData("ventana"))
    assert v.tcd.isEnabled() and v.laxa.isEnabled()
    v.btn_sim.click()
    assert v.tiempo_txt.toPlainText().startswith("✘")          # falta el tcd
    v.tcd.setText("1")
    v.retardo.setText("5")
    v.btn_sim.click()
    assert "Modelo ventana" in v.tiempo_txt.toPlainText()
    sin = DigitalCheckView()
    qtbot.addWidget(sin)
    sin.btn_sim.click()
    assert sin.tiempo_txt.toPlainText().startswith("✘")
