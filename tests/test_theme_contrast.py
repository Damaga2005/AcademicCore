# SPDX-License-Identifier: MIT
"""Annex A of the visual-shell spec as a test: 80 WCAG 2.x contrast pairs (40 per mode).

Text needs 4.5:1, non-text marks (accent fills, field borders) 3:1. The ratio comes from
the WCAG relative-luminance formula, computed here from the live ``Tokens``, so a token
change that breaks a pair fails the suite.
"""

from __future__ import annotations

import pytest

from academic_core.ui.theme import DARK, LIGHT

_SURFACES = ("ground", "card", "card_header", "control", "control_hover", "control_pressed",
             "inset", "field", "accent_soft", "hover", "badge_bg")
PAIRS = (
    [("ink", bg, 4.5) for bg in _SURFACES]
    + [("secondary", bg, 4.5) for bg in _SURFACES]
    + [("accent_text", bg, 4.5) for bg in ("card", "ground", "accent_soft", "card_header", "inset")]
    + [("accent_ink", bg, 4.5) for bg in ("accent", "accent_hover")]
    + [("accent", bg, 3.0) for bg in ("card", "ground", "card_header")]
    + [("border_control", bg, 3.0) for bg in ("card", "field", "ground")]
    + [(f"{s}_ink", f"{s}_bg", 4.5) for s in ("success", "warning", "error", "info", "idle")]
)
CASES = [(t, *p) for t in (LIGHT, DARK) for p in PAIRS]


def _luminance(hex_colour: str) -> float:
    def channel(c: int) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def ratio(fg: str, bg: str) -> float:
    a, b = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def test_annex_a_has_80_pairs():
    assert len(CASES) == 80


def test_formula_matches_known_values():
    assert ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert ratio("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize("tokens, fg, bg, threshold", CASES,
                         ids=[f"{t.mode}-{f}-on-{b}" for t, f, b, _ in CASES])
def test_pair_meets_its_threshold(tokens, fg, bg, threshold):
    r = ratio(getattr(tokens, fg), getattr(tokens, bg))
    assert r >= threshold, f"{tokens.mode}: {fg} on {bg} = {r:.2f} < {threshold}"
