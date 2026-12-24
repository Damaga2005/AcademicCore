# SPDX-License-Identifier: MIT
"""UI-13 «Balance de enlace». Las cuentas y los textos son de ``application/aero_link.py``."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject

from academic_core.application import aero_link as service
from academic_core.application.aero_link import EXAMPLES, cascade, with_defaults  # noqa: F401 — las usan las pruebas

from .qml_maps import MapStore
from .qml_orbit import REGIONAL
from .qml_screen import ScreenBridge


def solve(form: dict) -> dict:
    return service.solve(form, REGIONAL)


class LinkBridge(ScreenBridge):
    examples_by_name = EXAMPLES
    solver = staticmethod(solve)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._maps = MapStore(self)
        self.changed.connect(self._maps.refresh)

    @Property(QObject, constant=True)
    def maps(self) -> MapStore:
        return self._maps
