# SPDX-License-Identifier: MIT
"""Enlace efectivo PhysicsLab -> CircuitsLab (§9.15.3/§9.99): el esquema
en lazo se exporta como netlist SPICE que el parser real de CircuitsLab
(parse_spice) acepta sin lineas ignoradas ni avisos, con la topologia y
las referencias esperadas; botones de exportar/copiar del panel."""

from __future__ import annotations

from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.ui import physics_lab as PL


def test_exporta_netlist_aceptado_por_circuitslab():
    texto = PL.circuito_a_netlist_spice([
        ("fuente", "V1", 9.0),
        ("resistencia", "R1", 100.0),
        ("condensador", "C1", 4.7e-6),
    ])
    circ, informe = parse_spice(texto)
    assert informe.ignoradas == []
    assert informe.avisos == []
    assert [c.ref for c in circ.components] == ["V1", "R1", "C1"]
    assert [c.type for c in circ.components] == ["V", "R", "C"]
    assert [set(c.pins.values()) for c in circ.components] == [
        {"0", "n1"}, {"n1", "n2"}, {"n2", "0"}]
    # Referencias duplicadas o con texto libre: se sanean y se hacen unicas
    texto2 = PL.circuito_a_netlist_spice([
        ("resistencia", "mi resistencia!", 10.0),
        ("resistencia", "R1", 20.0),
        ("bobina", "L1", 0.001),
    ])
    circ2, informe2 = parse_spice(texto2)
    assert informe2.ignoradas == []
    assert [c.type for c in circ2.components] == ["R", "R", "L"]
    assert len({c.ref.upper() for c in circ2.components}) == 3
    with pytest.raises(ValueError):
        PL.circuito_a_netlist_spice([])
    with pytest.raises(ValueError):
        PL.circuito_a_netlist_spice([("fuente", "V1", 9.0)])
    with pytest.raises(ValueError):
        PL.circuito_a_netlist_spice([("diodo", "D1", 0.7), ("resistencia", "R1", 100.0)])


def test_panel_exporta_y_copia_para_circuitslab(qtbot, tmp_path, monkeypatch):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    destino = str(tmp_path / "circuito.cir")
    monkeypatch.setattr(
        PL.QFileDialog, "getSaveFileName",
        staticmethod(lambda *a, **k: (destino, "")), raising=False)
    panel.btn_exportar_circuitslab.click()
    texto = Path(destino).read_text(encoding="utf-8")
    assert "V1 0 n1 DC 9" in texto
    assert "R1 n1 0 100" in texto
    circ, informe = parse_spice(texto)
    assert len(circ.components) == 2
    assert informe.ignoradas == []
    assert "CircuitsLab" in panel.lbl_circuito_enlace.text()
    panel.btn_copiar_circuitslab.click()
    assert "copiado" in panel.lbl_circuito_enlace.text()
    panel.deleteLater()