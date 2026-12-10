# SPDX-License-Identifier: MIT
"""Panel de diagrama de enlace: la vista pinta lo que el motor evalúa (sin fórmulas en la UI)."""

from __future__ import annotations

import os
import re
from decimal import Decimal as D


def _core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def test_panel_diagrama_igual_al_motor(qtbot, tmp_path):
    from academic_core.domain.circuits.satcom.link_diagram import Block, evaluate
    from academic_core.ui.aerospace import LinkDiagramPanel
    panel = LinkDiagramPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.recompute()
    assert panel.last_result is not None
    blocks = (
        Block("fuente", "source_eirp", "Fuente (PIRE)", {"eirp_dbw": D(80)}),
        Block("fs", "free_space", "Espacio libre", {"distance_km": D(35780), "frequency_ghz": D(6)}),
        Block("medio", "medium", "Medio", {"loss_db": D(2)}),
        Block("rx", "rx_antenna", "Antena RX", {"gain_dbi": D(45)}),
        Block("rxr", "receiver", "Receptor", {"system_temperature_k": D(290),
                                              "bandwidth_mhz": D(20), "threshold_cn_db": D(25)}),
    )
    expected = evaluate(blocks)
    assert panel.last_result.cn_db == expected.cn_db
    assert panel.last_result.margin_db == expected.margin_db
    assert re.findall(r'data-block-id="([^"]+)"', panel.last_svg) == [b.id for b in blocks]
    assert not panel.diagram_label.pixmap().isNull()


def test_panel_rechaza_datos_invalidos(qtbot, tmp_path):
    from academic_core.ui.aerospace import LinkDiagramPanel
    panel = LinkDiagramPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.fields["distance_km"].setText("-5")
    panel.recompute()
    assert panel.last_result is None
    assert "error" in panel.result_label.text().lower()