# SPDX-License-Identifier: MIT
"""La interfaz nueva como ventana del programa: `python -m academic_core --qml`."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from PySide6.QtCore import QObject, qInstallMessageHandler
from PySide6.QtTest import QTest

from academic_core.ui import qml_window, routes
from academic_core.ui.state_store import shell_settings
from test_qml_subjects import SID, core  # noqa: F401


@pytest.fixture
def window(qapp, core):  # noqa: F811
    w = qml_window.open_window(core)
    w.show()
    QTest.qWait(50)
    yield w
    w.close()
    w.deleteLater()


def test_it_opens_at_home_with_the_title_of_the_screen(window):
    nav = window.rootContext().contextProperty("nav")
    assert window.isVisible() and nav.current == "home" and window.windowTitle() == "Inicio — AcademicCore"
    nav.go("labs")
    assert window.windowTitle() == "Laboratorios — AcademicCore"
    assert not window.windowIcon().isNull()


def test_closing_keeps_the_size_and_what_a_report_had_unsaved(window, monkeypatch):
    saved = []
    report = window.rootContext().contextProperty("report")
    monkeypatch.setattr(type(report), "flush", lambda self: saved.append(self))
    window.resize(700, 555)
    window.close()
    assert saved and shell_settings().value(qml_window.GEOMETRY_KEY) is not None


def test_the_size_comes_back(qapp, core):  # noqa: F811
    first = qml_window.open_window(core)
    first.resize(701, 556)
    first.show()
    first.close()
    second = qml_window.open_window(core)
    assert (second.width(), second.height()) == (701, 556)
    for w in (first, second):
        w.deleteLater()


def test_a_broken_interface_says_why(qapp, core, monkeypatch, tmp_path):  # noqa: F811
    from academic_core.ui import qml_base, qml_nav
    (tmp_path / "Shell.qml").write_text("import QtQuick\nItem { nada: 1 }")
    monkeypatch.setattr(qml_nav.qml_base, "QML_DIR", tmp_path)
    assert qml_base.QML_DIR == tmp_path
    with pytest.raises(qml_window.WindowError, match="nada"):
        qml_window.open_window(core)


def test_without_a_component_it_says_which(qapp, core, monkeypatch):  # noqa: F811
    import academic_core.ui
    monkeypatch.delattr(academic_core.ui, "qml_nav", raising=False)
    monkeypatch.setitem(sys.modules, "academic_core.ui.qml_nav", None)
    with pytest.raises(qml_window.WindowError, match="qml_nav"):
        qml_window.open_window(core)


PROGRAM = """
import sys
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from academic_core.ui import startup
startup.mark_seen(QSettings(startup.ORG, startup.APP))
def leave(*_):
    from PySide6.QtGui import QGuiApplication
    shown = [f"{type(w).__name__}:{w.windowTitle()}" for w in QApplication.topLevelWidgets() if w.isVisible()]
    shown += [f"{type(w).__name__}:{w.title()}" for w in QGuiApplication.topLevelWindows() if w.isVisible() and not hasattr(w, "windowTitle") or (w.isVisible() and type(w).__name__ == "ShellView")]
    print("|".join(sorted(set(shown))))
    QApplication.closeAllWindows()
    for w in QGuiApplication.topLevelWindows():
        w.close()
    return 0
QApplication.exec = leave
from academic_core.app import main
sys.exit(main(sys.argv[1:]))
"""


@pytest.mark.parametrize("options, shown", [
    ([], "ShellView:Inicio — AcademicCore"),
    (["--qml"], "ShellView:Inicio — AcademicCore"),
    (["--widgets"], "AcademicMainWindow:"),
])
def test_the_program_opens_the_one_asked_for(tmp_path, options, shown):
    env = {**os.environ, "ACORE_DATA_DIR": str(tmp_path / "db"), "HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "cfg"),
           "TMPDIR": str(tmp_path), "PYTHONIOENCODING": "utf-8", "QT_QPA_PLATFORM": "offscreen"}
    done = subprocess.run([sys.executable, "-c", PROGRAM, *options], env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert done.returncode == 0, done.stderr[-2000:]
    assert shown in done.stdout
    assert ".qml" not in done.stderr


def test_every_route_opens_without_errors(qapp, core):  # noqa: F811
    said: list[str] = []
    previous = qInstallMessageHandler(lambda _t, _c, m: said.append(m))
    window = qml_window.open_window(core)
    try:
        window.show()
        nav = window.rootContext().contextProperty("nav")
        nav.openSubject(SID)
        loader = window.rootObject().findChild(QObject, "screen")
        empty = []
        for route in (i for _k, _l, group in routes.RAIL for i in group):
            nav.go(route)
            QTest.qWait(30)
            if nav.current == route and loader.property("item") is None:
                empty.append(route)
        assert empty == []
        assert [m for m in said if ".qml" in m] == []
    finally:
        window.close()
        window.deleteLater()
        QTest.qWait(10)
        qInstallMessageHandler(previous)
