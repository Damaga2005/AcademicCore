# SPDX-License-Identifier: MIT
"""UI-20: la base QML carga sin avisos en claro y oscuro y la galería usa todos los componentes."""

from __future__ import annotations

import re

import pytest
from PySide6.QtCore import QMetaObject, QObject, Qt, qInstallMessageHandler
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: F401  (tipa la ventana)
from PySide6.QtTest import QTest

from academic_core.ui import qml_base, theme

GALLERY = qml_base.QML_DIR / "Gallery.qml"


@pytest.fixture
def gallery(qapp):
    messages: list[str] = []
    previous = qInstallMessageHandler(lambda _t, _c, m: messages.append(m))
    engine = QQmlApplicationEngine()
    qml_base.install(engine)
    engine.warnings.connect(lambda ws: messages.extend(w.toString() for w in ws))
    engine.load(str(GALLERY))
    assert engine.rootObjects(), messages
    window = engine.rootObjects()[0]
    window.show()
    yield window, messages
    window.close()
    engine.deleteLater()
    qInstallMessageHandler(previous)


def _problems(messages):
    return [m for m in messages if ".qml" in m]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_loads_without_warnings_and_follows_theme(gallery, mode):
    window, messages = gallery
    qml_base.apply_theme(mode)
    QTest.qWait(50)
    expected = theme.QML_DARK if mode == "dark" else theme.QML_LIGHT
    assert window.property("color").name().upper() == expected.ground
    assert not _problems(messages), _problems(messages)


@pytest.mark.parametrize("name", ["toast", "menu", "confirm", "viewer"])
def test_popups_open_without_warnings(gallery, name):
    window, messages = gallery
    popup = window.findChild(QObject, name)
    QMetaObject.invokeMethod(popup, "open", Qt.DirectConnection)
    QTest.qWait(300)
    assert popup.property("visible"), name
    assert not _problems(messages), _problems(messages)


def test_gallery_uses_every_component():
    text = GALLERY.read_text(encoding="utf-8")
    components = {p.stem for p in qml_base.QML_DIR.glob("Ac*.qml")}
    missing = sorted(c for c in components if not re.search(rf"\b{c}\b\s*{{", text))
    assert not missing


@pytest.mark.parametrize("variant", theme.VARIANTES, ids=lambda t: f"{t.mode}-{t.contrast}-{t.vision}")
def test_all_eight_variants(gallery, variant):
    _, messages = gallery
    tokens = qml_base.apply_theme(variant.mode, variant.contrast, variant.vision)
    QTest.qWait(20)
    assert tokens.value("contrast") == variant.contrast
    assert list(tokens.value("series")) == list(variant.series)
    if variant.contrast == "high":
        assert tokens.value("ink") == variant.ink
    assert not _problems(messages), _problems(messages)


def _items(item):
    """Árbol visual: lo que crea un Repeater no es hijo QObject de la ventana."""
    for child in item.childItems():
        yield child
        yield from _items(child)


def _by_text(window, text):
    return next(i for i in _items(window.contentItem())
                if i.property("text") == text and i.metaObject().indexOfSignal("clicked()") >= 0)


@pytest.mark.parametrize("key", [Qt.Key_Space, Qt.Key_Return])
def test_keyboard_activates_controls(gallery, key):
    window, _ = gallery
    window.requestActivate()
    for text in ("Mes", "Notas"):
        control = _by_text(window, text)
        control.forceActiveFocus(Qt.TabFocusReason)
        QTest.keyClick(window, key)
        assert control.parentItem().parentItem().property("currentIndex") > 0, text


def test_tab_moves_focus_and_space_toggles_checkbox(gallery):
    window, _ = gallery
    window.requestActivate()
    box = _by_text(window, "Casilla sin marcar")
    box.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(window, Qt.Key_Space)
    assert box.property("checked")
    QTest.keyClick(window, Qt.Key_Tab)
    assert window.activeFocusItem() is not box


@pytest.mark.parametrize("name", ["confirm", "viewer", "menu"])
def test_escape_closes_popups(gallery, name):
    window, _ = gallery
    window.requestActivate()
    popup = window.findChild(QObject, name)
    QMetaObject.invokeMethod(popup, "open", Qt.DirectConnection)
    QTest.qWait(300)
    QTest.keyClick(window, Qt.Key_Escape)
    QTest.qWait(300)
    assert not popup.property("visible")


def _ratio(a, b):
    def lum(colour):
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b_ = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    low, high = sorted((lum(a), lum(b)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("variant", theme.VARIANTES, ids=lambda t: f"{t.mode}-{t.contrast}-{t.vision}")
def test_qml_contrast_is_aa(variant):
    """Los pares que pintan los componentes: texto >= 4,5:1, borde de control >= 3:1."""
    t = theme.tokens_qml(variant.mode, variant.contrast, variant.vision)
    text = [(fg, bg) for fg in (t.ink, t.secondary, t.tertiary) for bg in (t.ground, t.card)]
    text += [(t.tertiary, t.card_header), (t.accent_ink, t.accent), (t.accent_ink, t.accent_hover),
             (t.success_ink, t.success_bg), (t.warning_ink, t.warning_bg), (t.error_ink, t.error_bg),
             (t.accent_text, t.accent_soft), (t.idle_ink, t.idle_bg)]
    bad = [(fg, bg, round(_ratio(fg, bg), 2)) for fg, bg in text if _ratio(fg, bg) < 4.5]
    bad += [(t.border_control, bg) for bg in (t.ground, t.card) if _ratio(t.border_control, bg) < 3]
    assert not bad, bad


def test_bundled_inter_loads(qapp):
    assert qml_base.apply_theme().value("font") == "Inter Variable"
