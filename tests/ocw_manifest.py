# SPDX-License-Identifier: MIT
"""Lector del manifiesto docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (compartido por tests y tools)."""
from __future__ import annotations

import re
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md"
_B = "https://ocw.mit.edu/courses/"
MIT_ZIPS = {
    "6-003-fall-2011": _B + "6-003-signals-and-systems-fall-2011/6.003-fall-2011.zip",
    "6-012-fall-2009": _B + "6-012-microelectronic-devices-and-circuits-fall-2009/6.012-fall-2009.zip",
    "6-012-fall-2005": _B + "6-012-microelectronic-devices-and-circuits-fall-2005/6.012-fall-2005.zip",
    "6-013-spring-2009": _B + "6-013-electromagnetics-and-applications-spring-2009/6.013-spring-2009.zip",
    "6-101-spring-2007": _B + "6-101-introductory-analog-electronics-laboratory-spring-2007/6.101-spring-2007.zip",
    "6-622-spring-2023": _B + "6-622-power-electronics-spring-2023/6.622-spring-2023.zip",
}
TUDELFT_BASE = "https://ocw.tudelft.nl/wp-content/uploads/"
MANIFEST_ROWS = re.compile(r"^\| `([^`]+\.pdf)` \| (.*?) \| `([0-9a-f]{64})` \|", re.M).findall(
    MANIFEST.read_text(encoding="utf-8")
)
