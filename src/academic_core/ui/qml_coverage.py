# SPDX-License-Identifier: MIT
"""UI-13 «Cobertura y visibilidad». Las cuentas y los textos son de ``application/aero_coverage.py``."""

from __future__ import annotations

from academic_core.application import aero_coverage as service
from academic_core.application.aero_coverage import EXAMPLES

from .qml_orbit import REGIONAL, draw
from .qml_screen import ScreenBridge


def solve(form: dict) -> dict:
    out = service.solve(form, REGIONAL)
    return {**out, "figure": draw(out["figure"]), "track": draw(out["track"])}


class CoverageBridge(ScreenBridge):
    examples_by_name = EXAMPLES
    solver = staticmethod(solve)
