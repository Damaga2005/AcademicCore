# SPDX-License-Identifier: MIT
"""UI-17: puente y pantalla de Ajustes. El aspecto se guarda con un nombre propio de la prueba."""

from __future__ import annotations

import json
import os
import time
import uuid
import zipfile

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QSettings, Qt, QThreadPool  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _box, _click, _fill, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.application.app_settings import AppSettings  # noqa: E402
from academic_core.application import components  # noqa: E402
from academic_core.ui import motion, qml_base, qml_nav, qml_settings, theme  # noqa: E402
from academic_core.ui.qml_settings import SettingsBridge  # noqa: E402

PARTS = [{"name": "ngspice", "note": "Comprobar", "found": False, "state": "No encontrado"}]


@pytest.fixture(autouse=True)
def own_look(monkeypatch):
    monkeypatch.setattr(theme, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    monkeypatch.setattr(components, "found", lambda _core: PARTS)
    monkeypatch.setattr(motion, "_os_reduced_motion", lambda: False)
    yield
    QSettings(theme.ORG, theme.APP).clear()
    qml_base.apply_theme()


@pytest.fixture
def bridge(qapp, core):  # noqa: F811
    return SettingsBridge(qml_nav.Nav(core=core))


def _wait():
    from PySide6.QtCore import QCoreApplication
    QThreadPool.globalInstance().waitForDone(20000)
    QCoreApplication.processEvents()
    QTest.qWait(120)
    QCoreApplication.processEvents()


# -- puente ----------------------------------------------------------------------------------------
def test_look_is_saved_and_applied(bridge):
    assert bridge.look | {"swatches": []} == {"mode": "system", "modeIndex": 0, "contrast": False, "vision": False,
                                              "density": "normal", "motion": True, "swatches": []}
    bridge.setMode(2)
    assert qml_base.tokens().mode == "dark" and theme.ajustes_guardados()[0] == "dark"
    bridge.setLook("contrast", True)
    assert qml_base.tokens().contrast == "high"
    bridge.setLook("contrast", False)
    before = bridge.look["swatches"]
    bridge.setLook("vision", True)
    assert bridge.look["swatches"] == list(theme.SERIES_DALTONISMO["dark"]) != before
    bridge.setLook("density", True)
    t = qml_base.tokens()
    assert (t.density, t.row_cut) == ("compact", 4) and t.card_y < theme.LIGHT.card_y
    assert not motion.reduced_motion() or motion.os.environ.get("ACORE_REDUCE_MOTION") == "1"
    bridge.setLook("motion", False)
    assert qml_base.tokens().motion_fast == 0 and motion.reduced_motion() and motion.duration(100) == 0
    bridge.reset()
    assert bridge.look["mode"] == "system" and bridge.look["motion"] and qml_base.tokens().density == "normal"


def test_unknown_saved_look_counts_as_none(bridge):
    st = QSettings(theme.ORG, theme.APP)
    for key in (theme.APPEARANCE_KEY, theme.CONTRAST_KEY, theme.VISION_KEY, theme.DENSITY_KEY):
        st.setValue(key, "basura")
    now = bridge.look
    assert (now["mode"], now["contrast"], now["vision"], now["density"]) == ("system", False, False, "normal")
    qml_settings.save_look({"mode": "rosa", "contrast": "sí", "density": 3, "motion": "0", "otra": 1})
    assert bridge.look == now
    for save in (theme.save_density, theme.save_contrast, theme.save_vision):
        with pytest.raises(ValueError):
            save("basura")


def test_values_and_errors(bridge, core):  # noqa: F811
    assert bridge.values["gaps"] == "2" and bridge.values["practice_gaps"] == "1, 4, 14" and bridge.values["count"] == 8
    bridge.setText("gaps", "1, x")
    assert bridge.errors == {"gaps": "Escribe números de días entre 1 y 365, separados por comas"} and bridge.values["gaps"] == "2"
    bridge.setText("gaps", "1,7")
    assert bridge.errors == {} and core.error_notebook.rule.gaps == (1, 7)
    bridge.setText("template", "Uno\n\n Dos ")
    assert core.projects.template() == ["Uno", "Dos"] and bridge.values["template"] == "Uno\nDos"
    bridge.setText("partners", "[Leo, Mar")  # no se toma por JSON
    assert bridge.values["partners"] == "[Leo, Mar"
    bridge.toggleType("pdf")
    assert [t["id"] for t in bridge.types if t["on"]] == ["img", "code", "data"]
    bridge.toggleType("pdf")
    assert all(t["on"] for t in bridge.types)
    bridge.setNumber("max_mb", 50)
    assert core.projects.max_mb() == 50 and [s["id"] for s in bridge.sizes] == [5, 20, 50, 200]
    bridge.setNumber("max_mb", 7)
    assert [s["id"] for s in bridge.sizes] == [5, 7, 20, 50, 200]


def test_a_design_brings_its_language(bridge):
    assert (bridge.values["design"], bridge.values["lang"]) == ("lliurament", "ca")
    bridge.setDesign("cem")
    assert bridge.values["lang"] == "es"
    bridge.setText("lang", "ca")
    assert (bridge.values["design"], bridge.values["lang"]) == ("cem", "ca")
    bridge.setDesign("ya-no-existe")
    assert bridge.values["design"] == "lliurament"


def test_a_failing_store_shows_an_error(bridge, monkeypatch):
    def broken(*_a):
        raise RuntimeError("disco lleno")
    monkeypatch.setattr(bridge.store.personal, "set_setting", broken)
    bridge.setText("name", "Ana")
    assert bridge.errors["name"] and "disco" not in bridge.errors["name"] and bridge.values["name"] == ""


def test_settings_files(bridge, core, tmp_path, monkeypatch):  # noqa: F811
    path, said = str(tmp_path / "a.json"), []
    bridge.said.connect(said.append)
    monkeypatch.setattr(qml_settings.QFileDialog, "getSaveFileName", lambda *a: (path, ""))
    monkeypatch.setattr(qml_settings.QFileDialog, "getOpenFileName", lambda *a: (path, ""))
    bridge.setText("name", "Ana")
    bridge.setMode(2)
    bridge.exportSettings()
    bridge.setText("name", "Otra")
    bridge.setMode(1)
    bridge.importSettings()
    assert bridge.values["name"] == "Ana" and bridge.look["mode"] == "dark" and qml_base.tokens().mode == "dark"
    data = json.loads(open(path, encoding="utf-8").read())
    data["ajustes"]["hits"] = 40
    open(path, "w", encoding="utf-8").write(json.dumps(data))
    bridge.importSettings()
    assert said[-1].endswith("se quedan como estaban: Aciertos seguidos para superar")
    open(path, "w").write("no")
    bridge.importSettings()
    assert "no son" in bridge.formError or "JSON" in bridge.formError
    assert bridge.values["name"] == "Ana"


def test_backup_and_subjects(bridge, core, tmp_path, monkeypatch):  # noqa: F811
    said = []
    bridge.said.connect(said.append)
    core.blobs.put_bytes(b"un archivo del proyecto")
    path = str(tmp_path / "copia.zip")
    monkeypatch.setattr(qml_settings.QFileDialog, "getSaveFileName", lambda *a: (path, ""))
    bridge.setText("name", "Ana")
    bridge.backup()
    _wait()
    assert said == ["Copia guardada y comprobada: 1 archivo"] and bridge.errorMessage == ""
    back = core.backup.restore_zip(path, tmp_path / "nueva")
    assert back["blobs"] == 1 and "academic.db" in zipfile.ZipFile(path).namelist()
    path = str(tmp_path / "asignaturas.json")
    monkeypatch.setattr(qml_settings.QFileDialog, "getOpenFileName", lambda *a: (path, ""))
    bridge.exportSubjects()
    assert said[-1] == "Asignaturas exportadas"
    bridge.importSubjects()
    assert "importado" in said[-1]
    open(path, "w").write("{}")
    bridge.importSubjects()
    assert bridge.formError
    monkeypatch.setattr(qml_settings.QFileDialog, "getSaveFileName", lambda *a: ("", ""))  # cancelar
    count = len(said)
    for slot in (bridge.backup, bridge.exportSubjects, bridge.exportSettings):
        slot()
    assert len(said) == count and not bridge.busy


def test_components_are_looked_up_once(bridge, monkeypatch):
    calls = []
    monkeypatch.setattr(components, "found", lambda c: calls.append(c) or PARTS)
    bridge.load()
    _wait()
    assert bridge.components == PARTS
    bridge.load()
    _wait()
    assert len(calls) == 1


def test_home_does_not_remind_if_told_not_to(core, monkeypatch):  # noqa: F811
    from datetime import date
    from types import SimpleNamespace
    from academic_core.application import home
    due = SimpleNamespace(review=SimpleNamespace(is_due=lambda _d: True))
    monkeypatch.setattr(core.error_notebook, "all", lambda: [due, due])
    assert home.errors_due(core, date.today()) == 2
    AppSettings(core.personal).set("notify", False)
    assert home.errors_due(core, date.today()) == 0


# -- pantalla ---------------------------------------------------------------------------------------------
def test_ctrl_comma_opens_it_and_the_theme_changes_live(screen):  # noqa: F811
    widget, nav = screen("home")
    QTest.keyClick(widget, Qt.Key_Comma, Qt.ControlModifier)
    QTest.qWait(80)
    assert nav.current == "settings"
    page = _page(widget)
    light = widget.rootObject().property("color")
    options = [i for i in _items(_named(widget, "mode")) if i.property("text") == "Oscuro"]
    _click(widget, options[0])
    assert theme.ajustes_guardados()[0] == "dark"
    assert widget.rootObject().property("color") == QColor(theme.QML_DARK.ground) != light
    _click(widget, _named(widget, "contrast"))
    assert _named(widget, "contrast").property("on") and qml_base.tokens().contrast == "high"
    assert page.isVisible()


def test_edit_from_the_screen(screen, core):  # noqa: F811
    widget, _nav = screen("settings", height=3600)
    _fill(widget, "name", "Ana")
    _fill(widget, "partners", "Leo, Mar")
    assert core.projects.settings.members() == ("Ana", "Leo", "Mar")
    _fill(widget, "gaps", "0")
    assert _named(widget, "rowError").property("text").startswith("Escribe números")
    _fill(widget, "gaps", "3")
    assert not [i for i in _items(_page(widget)) if i.objectName() == "rowError" and i.isVisible()]
    _click(widget, _named(widget, "as_list"))  # «Tablero» apagado: en lista
    assert core.projects.settings.get("as_list") and not _named(widget, "as_list").property("on")
    _named(widget, "cover").forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Space)
    assert core.projects.settings.get("cover") is False
    _click(widget, _named(widget, "type_code"))
    assert core.projects.settings.get("types") == ["img", "pdf", "data"]
    _click(widget, _named(widget, "editTemplate"))
    _fill(widget, "template", "Uno")
    assert core.projects.template() == ["Uno"] and _named(widget, "editTemplate").property("text") == "Cerrar"
    _click(widget, _named(widget, "diagnosis"))
    assert "PySide6" in _named(widget, "diagnosisText").property("text")


def test_reset_asks_first(screen, core):  # noqa: F811
    widget, _nav = screen("settings")
    s = AppSettings(core.personal)
    s.set("name", "Ana")
    s.set("hits", 3)
    for text, left in (("Cancelar", 3), ("Restablecer", 2)):
        _click(widget, _named(widget, "reset"))
        _click(widget, [i for i in _items(_top(widget)) if i.isVisible() and i.property("text") == text
                        and "AcButton" in i.metaObject().className()][-1])
        QTest.qWait(100)
        assert s.get("hits") == left
    assert s.get("name") == "Ana"


def test_the_index_goes_to_each_block(screen):  # noqa: F811
    widget, _nav = screen("settings")
    page = _page(widget)
    jumps = [i for i in _items(page) if i.objectName() == "jump"]
    assert len(jumps) == 11
    seen = []
    for jump in jumps:
        _click(widget, jump)
        seen.append(page.property("contentY"))
        assert _box(jump)[1] >= 0 and _box(jump)[1] + _box(jump)[3] <= 900, jump.property("text")
    assert seen == sorted(seen) and seen[0] < 100 < seen[2]


@pytest.mark.parametrize("width", [1440, 1100, 800, 480, 390])
@pytest.mark.parametrize("look", [{}, {"mode": "dark"}, {"contrast": "high"}])
def test_nothing_overflows(screen, core, width, look):  # noqa: F811
    s = AppSettings(core.personal)
    for name in ("name", "school", "degree", "course", "group", "partners"):
        s.set(name, "Un_texto_larguísimo_sin_espacios_" * 5)
    widget, _nav = screen("settings", width=width, height=900, **look)
    _wait()
    for name in ("editTemplate", "diagnosis"):
        _named(widget, name).clicked.emit()
    QTest.qWait(50)
    assert _overflowing(_page(widget)) == []
    assert _named(widget, "component").isVisible()


def test_geometry_matches_the_mockup(screen):  # noqa: F811
    """±3 px: el índice, la columna de tarjetas y las filas de la maqueta a 1440."""
    widget, _nav = screen("settings")
    jump = [i for i in _items(_page(widget)) if i.objectName() == "jump"][0]
    assert _box(jump)[0] == pytest.approx(104, abs=3)
    x, _y, w, _h = _box(_named(widget, "contrast"))
    assert x + w == pytest.approx(1074, abs=3) and w == pytest.approx(36, abs=1)
    rows = [i for i in _items(_page(widget)) if "SettingsRow" in i.metaObject().className()]
    assert _box(rows[0])[0] == pytest.approx(332, abs=3) and _box(rows[0])[2] == pytest.approx(760, abs=3)
    assert _box(rows[1])[3] == pytest.approx(61, abs=3)


def test_compact_shows_more(screen):  # noqa: F811
    widget, _nav = screen("settings")
    row = [i for i in _items(_page(widget)) if "SettingsRow" in i.metaObject().className()][1]
    before = row.height()
    _click(widget, [i for i in _items(_named(widget, "density")) if i.property("text") == "Compacta"][0])
    assert row.height() == before - 8


def test_saved_look_at_start(qapp, core):  # noqa: F811
    theme.save_mode("dark")
    theme.save_density("compact")
    widget = qml_nav.create_shell(qml_nav.Nav(core=core), mode="saved")
    assert widget.rootObject().property("color") == QColor(theme.QML_DARK.ground) and qml_base.tokens().density == "compact"


def test_without_a_core(qapp):
    bridge = SettingsBridge(qml_nav.Nav())
    bridge.load()
    bridge.setText("name", "Ana")
    assert bridge.values["name"] == "Ana" and bridge.folder == "" and bridge.components == [] and not bridge.busy


# -- lo que ocupa y no usa nada --------------------------------------------------------------------
def _aged(core, sha):  # noqa: F811
    at = time.time() - 3 * 24 * 3600
    os.utime(core.blobs._path(sha), (at, at))
    return sha


def test_a_removed_file_can_be_freed(screen, core, tmp_path):  # noqa: F811
    keep, gone = tmp_path / "una.txt", tmp_path / "dos.txt"
    keep.write_text("se queda")
    gone.write_text("se quita " * 200)
    pid = core.projects.create("Amplificador", SID).stable_id
    files = [core.projects.file(pid, core.projects.add_file(pid, p)) for p in (keep, gone)]
    shas = [_aged(core, f.sha) for f in files]
    widget, _nav = screen("settings", 1440, 1000)
    b = widget.rootContext().contextProperty("settings")
    said = []
    b.said.connect(said.append)
    b.lookForSpare()
    _wait()
    assert not b.spare["any"] and "No sobra nada" in b.spare["text"]
    core.projects.delete_file(pid, files[1].id)
    b.lookForSpare()
    _wait()
    assert b.spare["text"] == "Ya no usa nada: 1 archivo, 1,8 kB"
    button = next(i for i in _items(_top(widget)) if i.objectName() == "spare")
    assert button.property("text") == "Borrarlos…"
    button.clicked.emit()                                   # primero pregunta
    QTest.qWait(80)
    dialog = widget.rootObject().findChild(QObject, "spareDialog")
    assert dialog.property("opened") and core.blobs.exists(shas[1])
    dialog.accept()
    _wait()
    assert said == ["Liberados 1,8 kB"] and not core.blobs.exists(shas[1])
    assert core.projects.content(core.projects.file(pid, files[0].id)) == b"se queda" and not b.spare["any"]


@pytest.mark.parametrize("width", [1440, 390])
def test_the_row_fits(screen, core, width):  # noqa: F811
    _aged(core, core.blobs.put_bytes(b"suelto"))
    widget, _nav = screen("settings", width, 1000, mode="light" if width > 400 else "dark")
    b = widget.rootContext().contextProperty("settings")
    b.lookForSpare()
    _wait()
    assert b.spare["any"] and _overflowing(_page(widget)) == []


# -- recuperar una copia ---------------------------------------------------------------------------
def test_restore_from_the_screen(screen, core, tmp_path, monkeypatch):  # noqa: F811
    from academic_core.application.restore import Restore
    path = tmp_path / "copia.zip"
    core.projects.create("De la copia", SID)
    core.backup.export_zip(path, core.blobs.root)
    core.projects.create("Posterior", SID)
    widget, _nav = screen("settings", 390, 1000, mode="dark")
    b = widget.rootContext().contextProperty("settings")
    root = widget.rootObject()
    pick = lambda p: monkeypatch.setattr(qml_settings.QFileDialog, "getOpenFileName", lambda *a: (str(p), ""))  # noqa: E731
    bad = tmp_path / "mala.zip"
    bad.write_text("nada")
    pick(bad)
    b.openBackup()
    _wait()
    assert "no es una copia" in b.dataErrors["backup"] and b.errorMessage == "" and not root.findChild(QObject, "restoreDialog").property("opened")
    pick(path)
    b.openBackup()
    _wait()
    dialog = root.findChild(QObject, "restoreDialog")
    assert dialog.property("opened") and "1 proyecto y" in b.restore["ask"] and b.dataErrors["backup"] == ""
    dialog.reject()
    QTest.qWait(80)
    assert not b.restore["pending"] and not core.restore.pending
    b.openBackup()
    _wait()
    dialog.accept()
    QTest.qWait(80)
    assert b.restore["pending"] and "al volver a abrir" in b.restore["text"] and _overflowing(_page(widget)) == []
    b.cancelRestore()
    assert not b.restore["pending"]
    b.openBackup()
    _wait()
    dialog.accept()
    QTest.qWait(80)
    kept = Restore(core.settings.storage.location).apply()  # como al abrir la app
    b.refresh()
    assert b.restore["before"] == [kept] and not b.restore["pending"]
    QTest.qWait(50)
    assert _overflowing(_page(widget)) == []
    undo = root.findChild(QObject, "undoDialog")
    undo.open()
    QTest.qWait(80)
    assert kept in undo.property("message")
    undo.accept()
    QTest.qWait(80)
    assert b.restore["pending"]


def test_long_jobs_have_no_time_limit(bridge, monkeypatch):
    """Una copia de muchos datos no se corta a los 60 s."""
    from academic_core.application import plazo
    monkeypatch.setattr(plazo, "MAX_OPERACION_S", 0.05)
    got = []
    bridge.run_long(got.append, lambda: time.sleep(0.2) or "copia")
    _wait()
    assert got == ["copia"]
    bridge.run(got.append, lambda: [time.sleep(0.01) for _ in range(50)])
    _wait()
    assert got == ["copia"] and bridge.errorMessage
