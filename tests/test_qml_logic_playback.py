# SPDX-License-Identifier: MIT
"""Las ondas del cronograma sobre el logigrama (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402

CSV = "t_ns,A,B,Y,ruido\n0,0,0,0,1\n10,1,0,0,1\n12,1,0,1,0\n20,1,1,1,0\n22,1,1,0,1\n30,0,1,0,1\n32,0,1,1,1\n40,0,1,1,1\n"


def _open(screen, w=1440, h=2400, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("waves")
    nav.go(ROUTE)
    waves, draw, play = (context.contextProperty(x) for x in ("logicwaves", "logicdraw", "logicplay"))
    QTest.qWait(100)
    _wait(waves)
    QTest.qWait(100)
    return widget, waves, draw, play


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def _settle(draw):
    QTest.qWait(150)
    _wait(draw)
    QTest.qWait(100)


def test_step_by_step(screen):  # noqa: F811
    widget, waves, draw, play = _open(screen)
    waves.example(6)                                        # el contador síncrono
    _wait(waves)
    draw.write("Y = A·B")
    draw.add("NOT")                                         # un dibujo hecho a mano, que no se pierde
    _press(widget, "waveToPlay")
    _settle(draw)
    assert _all(widget, "logicPlayback") and draw.board.live and draw.ask["previous"]
    for _ in range(3):
        _press(widget, "playNext")
    _settle(draw)
    assert play.view["at"] == 3 and play.view["where"] == "tramo 4 de 16"
    assert [str(draw.board._live_values[q]) for q in ("Q0", "Q1", "Q2")] == ["0", "1", "0"]    # dos flancos
    assert any(s["text"].startswith("CLK: 0 → 1") for s in draw.view["steps"])          # y se cuenta cómo ha llegado
    _press(widget, "playBack")
    assert play.view["at"] == 2 and str(draw.board._live_values["Q1"]) == "0"
    draw.give("CLK", "")                                    # a mano
    _settle(draw)
    assert play.view["where"].startswith("Has cambiado") and play.view["picked"]["c0"] == -1
    wave = _all(widget, "playWave")[0]
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, wave.mapToScene(QPoint(int(wave.width() - 20), int(wave.height() - 10))).toPoint())
    _settle(draw)
    assert play.view["at"] == 15 and not play.view["where"].startswith("Has")
    _press(widget, "playClose")
    assert not play.view["on"] and not _all(widget, "logicPlayback")


def test_it_plays_alone(screen):  # noqa: F811
    widget, waves, draw, play = _open(screen)
    waves.size(8)
    _wait(waves)
    play.fromWaves()
    play.pace(2)
    _settle(draw)
    _press(widget, "playRun")
    assert play.view["moving"]
    for _ in range(60):
        QTest.qWait(80)
        if not play.view["moving"]:
            break
    assert play.view["at"] == 7 and not play.view["moving"]
    play.play()                                             # otra vez desde el principio
    assert play.view["at"] == 0 and play.view["moving"]
    context = widget.rootContext()
    context.contextProperty("logic").go("waves")            # al irse, se para
    QTest.qWait(150)
    assert not play.view["moving"] and play.view["on"]
    _wait(draw)


def test_my_drawing_stays(screen):  # noqa: F811
    """Si el dibujo ya es ese circuito, no se vuelve a dibujar."""
    _widget, waves, draw, play = _open(screen)
    draw.write("Y = A·B + C'")
    before = draw.board.design.to_json()
    draw.toWaves()
    _wait(waves)
    play.fromWaves()
    assert play.view["on"] and draw.board.design.to_json() == before
    draw.live(False)
    assert not play.view["on"]                              # al volver a dibujar se quitan
    play.fromWaves()
    draw.example(1)
    assert not play.view["on"]
    _wait(draw)


def test_a_capture(screen, tmp_path):  # noqa: F811
    widget, waves, draw, play = _open(screen)
    path = tmp_path / "captura.csv"
    path.write_text(CSV, encoding="utf-8")
    draw.write("Y = A ⊕ C")
    waves.open(str(path))
    _wait(waves)
    _press(widget, "waveToPlay")
    assert not play.view["on"] and "le falta C" in waves.ask["error"]
    draw.write("Y = A + B")
    _press(widget, "waveToPlay")
    _settle(draw)
    assert play.view["said"] == "La captura no da lo que el dibujo en 1 paso de 4. El primero, Y en 20 ns." and "ruido" in play.view["left"]
    _press(widget, "playWrong")
    _settle(draw)
    assert play.view["at"] == 2 and play.view["where"] == "20 ns, paso 3 de 4" and draw.board.live_inputs == {"A": 1, "B": 1}
    draw.write("Y = A ⊕ B")
    play.fromWaves()
    assert play.view["said"] == "La captura da lo mismo que el dibujo: Y." and play.view["good"]
    _wait(draw)


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, tmp_path, w, mode):  # noqa: F811
    widget, waves, draw, play = _open(screen, w, 3200, mode=mode)
    path = tmp_path / "captura.csv"
    path.write_text(CSV, encoding="utf-8")
    draw.write("Y = A + B")
    waves.open(str(path))
    _wait(waves)
    play.fromWaves()
    _settle(draw)
    slides = [i.property("text") for n in ("logicScreen", "logicPlace", "drawTruth", "drawSteps") for box in _all(widget, n) for i in _items(box)] if w < 800 else []
    assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []


def test_it_can_be_taken_away(screen, tmp_path):  # noqa: F811
    from PySide6.QtGui import QImage, QImageReader
    from academic_core.ui import theme
    widget, waves, draw, play = _open(screen, 390, 1600, mode="dark")
    waves.example(6)
    _wait(waves)
    _press(widget, "waveToPlay")
    _settle(draw)
    said = []
    play.said.connect(said.append)
    now = play.view["at"], dict(draw.board._live_values)
    play.saveTo(str(tmp_path / "ondas.gif"), "gif")
    assert said == ["Guardado «ondas.gif»"] and QImageReader(str(tmp_path / "ondas.gif")).imageCount() == 16
    play.saveTo(str(tmp_path / "ondas.png"), "png")
    assert "16 imágenes" in said[1] and (play.view["at"], dict(draw.board._live_values)) == now       # lo de la pantalla no se mueve
    first = QImage(str(tmp_path / "ondas_01.png"))
    assert first.pixelColor(2, 2).name() == theme.LIGHT.card.lower() and first != QImage(str(tmp_path / "ondas_02.png"))      # en claro, aunque la app esté en oscuro
    play.saveTo(str(tmp_path / "ondas.png"), "png")
    QTest.qWait(50)
    assert play.view["wrong"].startswith("Ya hay imágenes") and _all(widget, "playFailed")[0].property("visible")
    assert _overflowing(_page(widget)) == []


def test_the_drawing_on_paper_is_light(screen):  # noqa: F811
    from academic_core.ui import digital_geometria as G, theme
    _widget, _waves, draw, _play = _open(screen, mode="dark")
    draw.write("Q = T(1, CLK)")
    _settle(draw)
    assert draw.board.findings                          # en pantalla lleva un punto de aviso; en el papel, no
    image, warning = draw.picture(), theme.LIGHT.info_ink.lower()
    assert image.pixelColor(1, 1).name() == theme.LIGHT.card.lower()
    dot = [f.elemento for f in draw.board.findings if f.elemento in draw.board.design.elements][0]
    paper = draw.paper()
    box = G.caja(paper.design.elements[dot])
    at = paper._px(box.x1, box.y0)
    assert image.pixelColor(round(2 * at.x()), round(2 * at.y())).name() != warning, dot
