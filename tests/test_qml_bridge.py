# SPDX-License-Identifier: MIT
"""UI-22: puente Python ↔ QML (hilos, errores, modelos)."""

import threading
import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtQml import QQmlComponent, QQmlEngine  # noqa: E402

from academic_core.ui.qml_bridge import Bridge, ListModel, SubjectsBridge  # noqa: E402


def test_model_exposes_named_roles_to_qml(qapp):
    model = ListModel(("name",))
    model.set_rows([{"name": "A"}, {"name": "B"}])
    engine = QQmlEngine()
    engine.rootContext().setContextProperty("m", model)
    component = QQmlComponent(engine)
    component.setData(b"""import QtQuick
Item { property string seen: ""; property int n: m.count
  Repeater { model: m; Item { required property string name; Component.onCompleted: parent.seen += name } } }""",
                      QUrl())
    item = component.create()
    assert item is not None, component.errorString()
    assert (item.property("seen"), item.property("n")) == ("AB", 2)
    assert model.data(model.index(5, 0), 257) is None


def test_long_task_leaves_the_ui_thread_free(qtbot):
    bridge, got, ticks = Bridge(), [], []
    timer = QTimer(interval=10, timeout=lambda: ticks.append(1))
    timer.start()

    def slow():
        time.sleep(0.3)
        return threading.get_ident()

    assert bridge.run(got.append, slow) and bridge.busy
    assert not bridge.run(got.append, slow)  # una tarea a la vez
    qtbot.waitUntil(lambda: bool(got), timeout=5000)
    timer.stop()
    assert got[0] != threading.get_ident() and len(ticks) >= 1 and not bridge.busy


def test_errors_are_the_safe_ones_and_clear_on_the_next_run(qtbot):
    bridge = Bridge()

    def boom():
        raise ValueError("secreto C:/ruta")

    bridge.run(lambda _r: None, boom)
    qtbot.waitUntil(lambda: not bridge.busy, timeout=5000)
    assert bridge.errorCode == "AC-VAL-001" and "secreto" not in bridge.errorMessage
    assert bridge.errorAction
    bridge.run(lambda _r: None, int)
    assert bridge.errorMessage == ""
    qtbot.waitUntil(lambda: not bridge.busy, timeout=5000)


def test_cancel_stops_the_task(qtbot):
    bridge, got = Bridge(), []

    def forever():
        end = time.monotonic() + 20
        while time.monotonic() < end:
            time.sleep(0.01)

    bridge.run(got.append, forever)
    qtbot.wait(100)
    bridge.cancel()
    qtbot.waitUntil(lambda: not bridge.busy, timeout=5000)
    assert bridge.errorCode == "AC-SIM-004" and not got


def test_subjects_come_from_the_database_in_a_thread(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.ensure_demo()
    term = core.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    core.svc.create_subject("Circuitos I", term, code="CIR1", acronym="C1", credits=6.0)
    bridge = SubjectsBridge(core)
    assert bridge.load()
    qtbot.waitUntil(lambda: not bridge.busy, timeout=10000)
    assert bridge.errorMessage == ""
    names = [bridge.model.data(bridge.model.index(i, 0), 258) for i in range(bridge.model.count)]
    assert "Circuitos I" in names
