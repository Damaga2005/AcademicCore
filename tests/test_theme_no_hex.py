# SPDX-License-Identifier: MIT
"""No literal colours outside ``theme.py`` (visual-shell spec §11.1).

Colours come from ``Tokens``; a literal hex, ``QColor(<int>, ...)``, ``rgb(a)(<int>, ...)`` or a named CSS colour
skips the light/dark switch. Each exception names its file and why; an exception whose
file is already clean fails too, so the list cannot go stale.
"""

from __future__ import annotations

import re
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "ui"
PATTERN = re.compile(r"#[0-9A-Fa-f]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d|color:\s*(red|white|black|blue|green)\b")

EXCEPTIONS = {
    "exporta_pasos.py": "exported PNG/PDF pages are white paper in either theme, on purpose",
}


def _hits(path: Path) -> list[str]:
    return [f"{path.name}:{n}: {line.strip()}"
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if PATTERN.search(line)]


def test_no_literal_colours_outside_theme():
    bad = [h for p in sorted([*UI.rglob("*.py"), *UI.rglob("*.qml")])
           if p.name != "theme.py" and p.name not in EXCEPTIONS for h in _hits(p)]
    assert not bad, "\n".join(bad)


def test_every_exception_is_still_needed():
    stale = [name for name in EXCEPTIONS if not _hits(UI / name)]
    assert not stale, f"remove these from EXCEPTIONS: {stale}"
