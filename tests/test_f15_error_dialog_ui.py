# SPDX-License-Identifier: MIT
"""End-to-end UI evidence: borrar un proyecto con contenido muestra AC-ACD-003.

Comprueba el diálogo REAL que ve el usuario (message_label/action_label), no
sólo la conversión `to_ui_error`, que ya está cubierta en test_f15_app.py.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402


def test_borrar_proyecto_con_contenido_muestra_mensaje_de_borrado(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.ui import dialogs
    from academic_core.ui.main_window import AcademicMainWindow

    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", Circuit("div"))  # fila en `circuits` -> guard

    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    win.navigate_to("engineering/circuits")

    panel = win.engineering_panel
    panel.refresh_projects()
    panel.projects.setCurrentRow(panel._pnames.index("P"))

    vistos: list = []
    monkeypatch.setattr(dialogs.DialogFrame, "exec", lambda self: vistos.append(self) or 0)

    qtbot.mouseClick(panel.btn_del_proj, Qt.MouseButton.LeftButton)

    assert len(vistos) == 1
    dlg = vistos[0]
    assert dlg.message_label.text() == (
        "No se puede eliminar: el elemento todavía tiene contenido dependiente."
    )
    assert dlg.action_label.text() == (
        "Elimina primero ese contenido o usa un borrado recuperable."
    )
    assert dlg.level_label.property("state") == "WARNING"
