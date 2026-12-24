# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Escuchar»."""

from __future__ import annotations

import base64
import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import audio_study as A  # noqa: E402
from academic_core.ui import qml_audio, qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_audio import MODES, AudioBridge  # noqa: E402

EXAMPLES = [(m, e[0]) for m, rows in (("sweep", A.SWEEPS), ("tone", A.TONES), ("keys", A.KEYS)) for e in rows]


def _ear():
    bridge = AudioBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


def _image(ear, *colors):
    text = ear.picture(*map(QColor, colors or ("#ffffff", "#0000ff", "#000000")), 0)
    return QImage.fromData(base64.b64decode(text.partition(",")[2]))


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/listen")
        QTest.qWait(50)
        ear = widget.rootContext().contextProperty("ear")
        _wait(ear)
        QTest.qWait(80)
        return widget, nav, ear
    return open_


@pytest.mark.parametrize("mode,name", EXAMPLES)
def test_every_example(qapp, mode, name):
    ear = _ear()
    ear.setMode(mode)
    ear.example(name)
    _wait(ear)
    v = ear.view
    assert v["example"] == name and v["error"] == "" and v["ready"] and v["before"] == (mode != "keys") and v["passed"] == len(v["checks"])
    for axes, curves, _marks in (ear.wave, ear.slice):
        assert axes.x_min < axes.x_max and axes.y_min < axes.y_max
        assert all(axes.y_min <= y <= axes.y_max and axes.x_min <= x <= axes.x_max for c in curves for x, y in c.puntos)


def test_the_picture(qapp):
    ear = _ear()
    image = _image(ear)
    assert (image.width(), image.height()) == (len(ear._found.map.times), 129)
    dark = min(range(129), key=lambda y: image.pixelColor(60, y).lightness())
    assert abs((128 - dark) * 31.25 - (100 + 3800 * float(ear._found.map.times[60]))) < 40 and image.pixelColor(60, 5) == QColor("#ffffff")
    ear.put("range", "100")
    side = image.pixelColor(60, dark - 4).lightness()                        # con más margen se ven los flancos
    assert 255 > side > _image(ear).pixelColor(60, dark - 4).lightness()
    ear.setMode("file")
    assert ear.picture(QColor("red"), QColor("red"), QColor("red"), 0) == ""


def test_keys(qapp):
    ear = _ear()
    ear.press("1")                                                           # solo con las teclas delante
    ear.setMode("keys")
    ear.press("7")
    ear.press("<")
    ear.press("<")
    ear.press("Z")
    ear.press("#")
    _wait(ear)
    assert ear.view["texts"]["text"] == "934 012 34#" and ear.view["kpi"][0]["value"] == "93401234#"
    for _ in range(99):
        ear.press("<")
    _wait(ear)
    assert "Escribe las teclas" in ear.view["error"]
    ear.press("5")
    _wait(ear)
    assert ear.view["kpi"][0]["value"] == "5"


def test_a_file(qapp, monkeypatch, tmp_path):
    ear = _ear()
    ear.setMode("file")
    _wait(ear)
    assert ear.view["empty"] and ear.view["error"] == "" and not ear.view["ready"]
    path = tmp_path / "grabación.wav"
    path.write_bytes(A.sound(A.keys(*A.KEYS[0][2:])))
    monkeypatch.setattr(qml_audio.QFileDialog, "getOpenFileName", lambda *a: ("", ""))
    ear.pickFile()
    assert ear.view["empty"]
    monkeypatch.setattr(qml_audio.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    ear.pickFile()
    _wait(ear)
    assert ear.view["file"] == "grabación.wav" and ear.view["kpi"][-1]["value"] == "934012345"
    ear.put("path", "/otro")                                                 # la ruta solo se elige con el diálogo
    assert ear.view["file"] == "grabación.wav"
    path.unlink()
    again = _ear()
    assert again.view["mode"] == "file" and "abrir el archivo" in again.view["error"]


def test_sound(qapp, monkeypatch, tmp_path):
    ear = _ear()
    heard = []
    monkeypatch.setattr(ear._player, "play", lambda wav: heard.append(wav) or True)
    ear.play(False)
    ear.play(True)
    assert len(heard) == 2 and heard[0] != heard[1] and ear.view["heard"] == ""
    monkeypatch.setattr(ear._player, "play", lambda wav: False)
    ear.play(False)
    assert "WAV" in ear.view["heard"]
    path = tmp_path / "a.wav"
    monkeypatch.setattr(qml_audio.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    ear.save()
    assert path.read_bytes() == heard[0] and ear.view["heard"] == ""
    monkeypatch.setattr(qml_audio.QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "no" / "a.wav"), ""))
    ear.save()
    assert "No se ha podido guardar" in ear.view["heard"]
    ear.stop()
    ear.copyCode()
    assert "np.cos" in QGuiApplication.clipboard().text()


def test_only_what_it_offers(qapp):
    ear = _ear()
    before = ear.view
    for wrong in (lambda: ear.setMode("x"), lambda: ear.example("x"), lambda: ear.put("size", "100"), lambda: ear.put("window", "x"), lambda: ear.put("range", "7"), lambda: ear.put("nada", "1")):
        wrong()
    assert ear.view["texts"] == before["texts"] and ear.view["look"] == before["look"]
    ear.look(-3)
    assert ear.view["share"] == 0.0
    ear.look(9)
    assert ear.view["share"] == 1.0 and ear.view["peaks"]


def test_it_remembers(qapp):
    ear = _ear()
    ear.put("size", "512")
    ear.put("range", "80")
    ear.setMode("tone")
    ear.put("freq", "5000")
    _wait(ear)
    again = _ear()
    assert again.view["mode"] == "tone" and again.view["kpi"][0]["value"] == "3 kHz" and again.view["look"] == {"size": "512", "window": "hann", "range": "80"}
    good = json.loads(state_store.shell_settings().value(AudioBridge.KEY))
    for spoilt in ("{", "[]", "7", '{"mode": "tone"}', json.dumps(good | {"mode": "x"}), json.dumps(good | {"look": {}}), json.dumps(good | {"look": good["look"] | {"size": "3"}}), json.dumps(good | {"texts": {}})):
        state_store.shell_settings().setValue(AudioBridge.KEY, spoilt)
        assert _ear().view["mode"] in dict(MODES) and _ear().view["ready"], spoilt


def test_the_screen(opened):
    widget, _nav, ear = opened()
    _click(widget, _named(widget, "earExample:folds")[0])
    _wait(ear)
    QTest.qWait(80)
    assert ear.view["example"] == "folds"
    _page(widget).setProperty("contentY", 300)
    QTest.qWait(60)
    area = _named(widget, "earMap")[0]
    spot = area.mapToScene(QPointF(62 + 0.25 * (area.width() - 76), 120)).toPoint()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=spot)
    QTest.qWait(80)
    assert ear.view["share"] == pytest.approx(0.25, abs=0.01)
    QTest.keyClick(widget, Qt.Key.Key_Right)
    assert ear.view["share"] == pytest.approx(0.26, abs=0.01)
    shown = _named(widget, "earImage")[0].property("source").toString()
    assert shown.startswith("data:image/png")
    ear.put("range", "80")
    QTest.qWait(80)
    assert _named(widget, "earImage")[0].property("source").toString() != shown
    ear.setMode("keys")
    _wait(ear)
    _page(widget).setProperty("contentY", 0)
    QTest.qWait(120)
    _click(widget, _named(widget, "earKey:#")[0])
    _wait(ear)
    assert ear.view["kpi"][0]["value"] == "934012345#"
    ear.setMode("file")
    _wait(ear)
    QTest.qWait(80)
    assert _named(widget, "earOpen")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "earMap"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, ear = opened(width)
    for mode, name in (*EXAMPLES, ("file", "")):
        ear.setMode(mode)
        ear.example(name)
        _wait(ear)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], (mode, name)
