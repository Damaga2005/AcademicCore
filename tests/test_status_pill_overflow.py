# SPDX-License-Identifier: MIT
"""Bounded mitigation for UX audit S-01.

A long free-text status can overflow its pill. The approved S-01 vocabulary
(UX-AUDIT-2026 §8) shortens the *visible* text for RUNNING/WARNING/ERROR and
moves the caller's original text to the hover tooltip; the remaining long text
(IDLE/SUCCESS) is still bounded with the token-derived ``maximumWidth``.
The state enum itself is untouched. This module checks that text/state are
handled safely; the mapping itself is covered in test_status_vocabulary.py.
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
# accidental rewrite/normalisation of the tooltip payload would be caught.
_LONG_TEXT = "ERROR AC-ACD-003 — operación no disponible: dependencias pendientes (circuits×2)"


def test_long_error_text_shows_short_pill_and_full_tooltip(qtbot):
    lab = QLabel()
    qtbot.addWidget(lab)
    lab.setText(_LONG_TEXT)

    apply_status_style(lab, UiState.ERROR)

    # Visible text is the canonical word; the full original message (unicode
    # included) is preserved verbatim on hover, so nothing is lost or elided.
    assert lab.text() == "ERROR"
    assert lab.toolTip() == _LONG_TEXT
    # A short pill needs no cap; the token-derived layout cap is still there
    # and still applies to long text the vocabulary intentionally leaves alone.
    assert lab.maximumWidth() >= 1000  # Qt default, not capped for a short pill
    assert theme._PILL_MAX_WIDTH == theme._PILL_TOOLTIP_THRESHOLD * theme._PILL_CHAR_PX + theme._PILL_PADDING_PX
    assert theme._PILL_MAX_WIDTH >= theme._PILL_TOOLTIP_THRESHOLD * 8

    unmapped_long = QLabel(_LONG_TEXT.replace("ERROR ", "", 1))  # SUCCESS keeps long text verbatim
    qtbot.addWidget(unmapped_long)
    apply_status_style(unmapped_long, UiState.SUCCESS)
    assert unmapped_long.text() == _LONG_TEXT.replace("ERROR ", "", 1)
    assert 0 < unmapped_long.maximumWidth() <= theme._PILL_MAX_WIDTH
    assert unmapped_long.maximumWidth() < 1000


def test_short_text_is_unchanged_and_has_no_forced_tooltip(qtbot):
    short = "LISTO — sesión abierta"  # a real IDLE caller string, below the threshold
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

    assert lab.text() == "ERROR"
    assert lab.toolTip() == "A more informative, caller-provided explanation"


@pytest.mark.parametrize("state", list(UiState))
def test_state_property_still_updates(qtbot, state):
    """The enum name, never the shortened visible text, remains the QSS state."""
    lab = QLabel("LISTO")
    qtbot.addWidget(lab)

    apply_status_style(lab, state)

    assert lab.property("role") == "pill"
    assert lab.property("state") == state.value.upper()


def test_ui_state_vocabulary_unchanged():
    """S-01 must not invent states: the F15 enum set is exactly the canonical five."""
    assert set(UiState.__members__) == _EXPECTED_STATES
    assert {s.value for s in UiState} == _EXPECTED_STATES
