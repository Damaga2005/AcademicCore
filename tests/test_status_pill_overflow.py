# SPDX-License-Identifier: MIT
"""Bounded mitigation for UX audit S-01 (non-semantic part only).

Long free text in a status pill can overflow its container. ``apply_status_style``
now bounds a long pill's width and exposes the whole message on hover, while
leaving the label text byte-for-byte intact and the state vocabulary untouched.
This module does NOT cover the state-vocabulary part of S-01.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QLabel

from academic_core.ui import theme
from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style


@pytest.fixture(autouse=True)
def _no_motion(monkeypatch):
    """Keep these static checks free of in-flight animations."""
    monkeypatch.setenv("ACORE_REDUCE_MOTION", "1")


# The canonical F15 state vocabulary, fixed by src/academic_core/ui/state.py.
_EXPECTED_STATES = {"IDLE", "RUNNING", "SUCCESS", "WARNING", "ERROR"}

# A long status string well beyond the 24-char threshold, with unicode so an
# accidental rewrite/normalisation would be caught by the exact-text assertion.
_LONG_TEXT = "ERROR AC-ACD-003 — operación no disponible: dependencias pendientes (circuits×2)"


def test_long_text_keeps_exact_text_gets_full_tooltip_and_bounded_width(qtbot):
    lab = QLabel()
    qtbot.addWidget(lab)
    lab.setText(_LONG_TEXT)

    apply_status_style(lab, UiState.ERROR)

    # Text is never elided or rewritten (byte-for-byte, unicode included).
    assert lab.text() == _LONG_TEXT
    # Full message is available on hover.
    assert lab.toolTip() == _LONG_TEXT
    # Width is bounded: a finite, modest cap rather than the Qt "unbounded" default.
    assert 0 < lab.maximumWidth() <= theme._PILL_MAX_WIDTH
    assert lab.maximumWidth() < 1000
    # The cap is token-derived and roomy enough for any short status string.
    assert theme._PILL_MAX_WIDTH == theme._PILL_TOOLTIP_THRESHOLD * theme._PILL_CHAR_PX + theme._PILL_PADDING_PX
    assert theme._PILL_MAX_WIDTH >= theme._PILL_TOOLTIP_THRESHOLD * 8


def test_short_text_is_unchanged_and_has_no_forced_tooltip(qtbot):
    short = "LISTO — sesión abierta"  # a real caller string, below the threshold
    assert len(short) <= theme._PILL_TOOLTIP_THRESHOLD
    lab = QLabel(short)
    qtbot.addWidget(lab)
    default_width = lab.maximumWidth()

    apply_status_style(lab, UiState.IDLE)

    assert lab.text() == short
    assert lab.toolTip() == ""
    assert lab.maximumWidth() == default_width  # no cap imposed on short text


def test_existing_custom_tooltip_is_preserved(qtbot):
    lab = QLabel()
    qtbot.addWidget(lab)
    lab.setText(_LONG_TEXT)
    lab.setToolTip("A more informative, caller-provided explanation")

    apply_status_style(lab, UiState.ERROR)

    assert lab.text() == _LONG_TEXT
    assert lab.toolTip() == "A more informative, caller-provided explanation"


@pytest.mark.parametrize("state", list(UiState))
def test_state_property_still_updates(qtbot, state):
    lab = QLabel("LISTO")
    qtbot.addWidget(lab)

    apply_status_style(lab, state)

    assert lab.property("role") == "pill"
    assert lab.property("state") == state.value.upper()


def test_ui_state_vocabulary_unchanged():
    """Mitigation must not invent states: the F15 enum set is exactly the canonical five."""
    assert set(UiState.__members__) == _EXPECTED_STATES
    assert {s.value for s in UiState} == _EXPECTED_STATES
