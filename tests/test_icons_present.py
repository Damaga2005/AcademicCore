# SPDX-License-Identifier: MIT
"""Lucide icons of spec visual-shell §5: every SVG is vendored unchanged and paints."""

from __future__ import annotations

import hashlib

import pytest
from PySide6.QtGui import QIcon, QImage

from academic_core.ui.icons import ICON_DIR, ICON_NAMES, icon_pixmap, make_icon


def test_table_has_32_distinct_names():
    assert len(ICON_NAMES) == len(set(ICON_NAMES)) == 32


@pytest.mark.parametrize("name", ICON_NAMES)
def test_svg_exists(name):
    assert (ICON_DIR / f"{name}.svg").is_file(), name


def test_vendored_files_match_their_sums():
    sums = dict(line.split()[::-1] for line in (ICON_DIR / "SHA256SUMS").read_text().splitlines())
    assert set(sums) == {"LICENSE", *(f"{n}.svg" for n in ICON_NAMES)}
    for f, digest in sums.items():
        assert hashlib.sha256((ICON_DIR / f).read_bytes()).hexdigest() == digest, f


@pytest.mark.parametrize("name", ICON_NAMES)
def test_make_icon_is_not_null_and_paints_the_token(qapp, name):
    assert not make_icon(name, "#3F72A7").isNull()
    img = icon_pixmap(name, "#3F72A7", 16).toImage().convertToFormat(QImage.Format.Format_ARGB32)
    assert (img.width(), img.height()) == (32, 32)  # device-pixel-ratio 2
    opaque = [img.pixelColor(x, y) for x in range(32) for y in range(32) if img.pixelColor(x, y).alpha() == 255]
    assert opaque, f"{name} painted nothing"
    # Overlapping antialiased strokes round by at most 1 per channel.
    assert all(abs(c.red() - 0x3F) <= 1 and abs(c.green() - 0x72) <= 1 and abs(c.blue() - 0xA7) <= 1
               for c in opaque), name


def test_checked_state_uses_the_active_colour(qapp):
    icon = make_icon("house", "#54585D", "#2F5A88")
    on = icon.pixmap(16, 16, QIcon.Mode.Normal, QIcon.State.On).toImage()
    opaque = [on.pixelColor(x, y) for x in range(on.width()) for y in range(on.height())
              if on.pixelColor(x, y).alpha() == 255]
    assert opaque and all(abs(c.red() - 0x2F) <= 1 and abs(c.green() - 0x5A) <= 1
                          and abs(c.blue() - 0x88) <= 1 for c in opaque)


def test_missing_icon_fails_loudly(qapp):
    with pytest.raises(FileNotFoundError):
        icon_pixmap("no-such-icon", "#000000")
