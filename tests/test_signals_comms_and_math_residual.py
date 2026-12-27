# SPDX-License-Identifier: MIT
"""Pruebas de cierre de Señales (Mastery, 16/32-APSK, EVM, Monte Carlo) y residual de MathLab
(mathlab_bridge conectado y reconocimiento de sólidos 3D, diagramas de Venn y áreas entre curvas).
"""

from __future__ import annotations

import pytest

from academic_core.application import digital_link_study as DL
from academic_core.application import math_solver as M
from academic_core.infrastructure.math_foto_figura import _leer_solido_venn_o_area


def test_signals_drill_records_attempt_in_mastery(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, signals_drill
    from academic_core.application.practice import STUDENT_ID
    from academic_core.config import Settings
    from academic_core.ui import qml_drill, qml_nav

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_drill.SignalsDrillBridge(nav, None)

    drill = signals_drill.make(bridge._topic, bridge._level, 1)
    bridge._found = drill
    bridge._note(drill, "respuesta", True, "")
    obs = core.mastery.repo.observations_of(STUDENT_ID)
    assert len(obs) == 1
    assert float(obs[0]["alpha_delta"]) > 0
    assert float(obs[0]["beta_delta"]) == 0
    assert obs[0]["concept_ref"] == "concept:signals:c:00001"
    assert obs[0]["subject_id"] == "subject:signals"
    assert obs[0]["engine"] == "signals_drill/1"

    # Idempotencia por semilla
    bridge._note(drill, "respuesta", True, "")
    assert len(core.mastery.repo.observations_of(STUDENT_ID)) == 1


@pytest.mark.parametrize("mod,ebn0", [("apsk16", "9"), ("apsk32", "12,5")])
def test_comms_apsk_evm_and_monte_carlo(mod, ebn0):
    st = DL.study(mod, "45000000", "0,2", ebn0, "0,0001", "")
    assert any("EVM" in str(k) for k in st.kpi)
    assert any("constelación" in f.title.lower() for f in st.figures)
    assert any("evm" in str(c).lower() and (c.get("ok") if isinstance(c, dict) else c.ok) for c in st.checks)


def test_math_foto_solido_venn_y_area_entre_curvas():
    # Sólidos 3D -> resueltos por math_solver.solve
    esf = _leer_solido_venn_o_area("Esfera de radio r = 3")
    assert esf is not None and esf.tipo == "solido_3d"
    assert "36" in str(M.solve(esf.op, esf.entry))

    cil = _leer_solido_venn_o_area("Cilindro r = 2, h = 5")
    assert cil is not None and cil.tipo == "solido_3d"
    assert "20" in str(M.solve(cil.op, cil.entry))

    # Diagrama de Venn 2 conjuntos
    venn = _leer_solido_venn_o_area("Diagrama de Venn: |A| = 12, |B| = 15, |A ∩ B| = 4")
    assert venn is not None and venn.tipo == "venn"
    assert "23" in str(M.solve(venn.op, venn.entry))

    # Área entre dos curvas
    area = _leer_solido_venn_o_area("Área entre curvas f(x) = x^2 y g(x) = x en [0, 1]")
    assert area is not None and area.tipo == "area_curvas"
    assert area.op == "integrar"
    assert area.entry["a"] == "0" and area.entry["b"] == "1"
