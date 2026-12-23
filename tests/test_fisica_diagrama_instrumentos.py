# SPDX-License-Identifier: MIT
"""Instrumentos y sensores (§9.15.3): multimetro V/A/ohm, osciloscopio
senoidal y termopar; lecturas calculadas, validacion y panel."""

from __future__ import annotations

import math

import pytest

from academic_core.ui import physics_lab as PL


def test_instrumentos_magnitudes_validacion_y_render(qtbot):
    lienzo = PL.LienzoInstrumentos()
    qtbot.addWidget(lienzo)
    lienzo.resize(460, 300)
    lienzo.show()
    qtbot.wait(60)
    lienzo.fijar("multimetro", modo="V", tension_V=12.0, corriente_A=2.0)
    assert lienzo.magnitudes() == {"lectura_V": 12.0}
    lienzo.fijar("multimetro", modo="A")
    assert lienzo.magnitudes() == {"lectura_A": 2.0}
    lienzo.fijar("multimetro", modo="Ω")
    assert lienzo.magnitudes()["lectura_ohm"] == pytest.approx(6.0)
    lienzo.fijar("osciloscopio", amplitud_V=3.0, frecuencia_Hz=1000.0, offset_V=0.5)
    mags = lienzo.magnitudes()
    assert mags["tension_pico_V"] == pytest.approx(3.0)
    assert mags["tension_pico_pico_V"] == pytest.approx(6.0)
    assert mags["tension_rms_V"] == pytest.approx(3.0 / math.sqrt(2.0))
    assert mags["periodo_s"] == pytest.approx(0.001)
    assert mags["offset_V"] == pytest.approx(0.5)
    lienzo.fijar("termopar", seebeck_uV_K=41.0, temp_medida_C=100.0, temp_ref_C=25.0)
    mags = lienzo.magnitudes()
    assert mags["salto_temperatura_C"] == pytest.approx(75.0)
    assert mags["tension_uV"] == pytest.approx(3075.0)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.fijar("imaginario")
    with pytest.raises(ValueError):
        lienzo.fijar("multimetro", modo="W")
    with pytest.raises(ValueError):
        lienzo.fijar("multimetro", parametro_falso=1.0)
    with pytest.raises(ValueError):
        lienzo.fijar("osciloscopio", frecuencia_Hz=-1.0)
    with pytest.raises(ValueError):
        lienzo.fijar("termopar", seebeck_uV_K=0.0)
    lienzo.deleteLater()


def test_panel_instrumentos_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert panel.lienzo_instrumentos.tipo == "multimetro"
    assert "lectura_V" in panel.lbl_instrumento.text()
    panel.combo_modo_inst.setCurrentText("Ω")
    assert panel.lienzo_instrumentos.magnitudes()["lectura_ohm"] == pytest.approx(6.0)
    panel.combo_instrumento.setCurrentText("osciloscopio")
    assert "tension_pico_pico_V" in panel.lbl_instrumento.text()
    panel.spin_amplitud_inst.setValue(5.0)
    assert panel.lienzo_instrumentos.magnitudes()["tension_pico_pico_V"] == pytest.approx(10.0)
    panel.combo_instrumento.setCurrentText("termopar")
    assert panel.lienzo_instrumentos.magnitudes()["tension_uV"] == pytest.approx(3075.0)
    panel.deleteLater()