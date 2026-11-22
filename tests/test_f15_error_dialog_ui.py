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


def test_delete_subject_dialog_shows_display_name_not_raw_sid(qtbot, tmp_path, monkeypatch):
    """U-05 residual: the delete confirmation names the entity, never its stable id."""
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import dialogs
    from academic_core.ui.main_window import AcademicMainWindow

    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)

    # The demo hierarchy ships a term but no subject: add one and refresh the tree.
    core.svc.create_subject("Análisis Matemático", "term:demo-c1")
    win._refresh_tree()

    # Pick the first subject node of the demo tree and select it.
    def find_subject(item):
        if win._index.get(id(item), (None, None))[0] == "subject":
            return item
        for i in range(item.childCount()):
            found = find_subject(item.child(i))
            if found is not None:
                return found
        return None

    subject_item = None
    for i in range(win.tree.topLevelItemCount()):
        subject_item = find_subject(win.tree.topLevelItem(i))
        if subject_item is not None:
            break
    assert subject_item is not None, "demo tree has no subject to delete"
    sid = win._index[id(subject_item)][1]
    display_name = subject_item.text(0)
    win.tree.setCurrentItem(subject_item)

    vistos: list = []
    monkeypatch.setattr(dialogs.DialogFrame, "exec", lambda self: vistos.append(self) or 0)

    # «Eliminar» is the trash icon on the «Árbol académico» header (visual-shell §6.5)
    qtbot.mouseClick(win.icon_del, Qt.MouseButton.LeftButton)

    assert len(vistos) == 1
    dlg = vistos[0]
    body_text = dlg.body.itemAt(0).widget().text()
    context_text = dlg.context_label.text()
    combined = " ".join((dlg.title_label.text(), context_text, body_text))
    assert sid not in combined
    assert display_name in body_text
    assert "Esta acción elimina también todo su contenido y no se puede deshacer." == context_text
    assert dlg.btn_primary.property("class") == "danger"
    assert dlg.initial_focus is dlg.btn_secondary
