# SPDX-License-Identifier: MIT
"""La ventana del programa con la interfaz nueva (`python -m academic_core --qml`).

Pone el marco de :mod:`qml_nav` en una ventana normal: icono, título, tamaño que se recuerda y lo que haya sin guardar,
guardado al cerrar. Mientras dure la migración, la ventana de siempre sigue siendo la que se abre sin la opción."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject

from academic_core.ui import windows
from academic_core.ui.state_store import shell_settings

GEOMETRY_KEY = "qml/geometry"


class WindowError(RuntimeError):
    """La interfaz nueva no se puede abrir en este equipo."""


class _Keeper(QObject):
    """Al cerrar guarda el tamaño y lo que un informe o un documento tuviera a medio escribir."""

    def eventFilter(self, window, event) -> bool:  # noqa: N802 — Qt
        if event.type() == QEvent.Type.Close:
            settings = shell_settings()
            settings.setValue(GEOMETRY_KEY, window.saveGeometry())
            settings.sync()
            for name in ("report", "desk"):
                bridge = window.rootContext().contextProperty(name)
                if bridge is not None:
                    bridge.flush()
            link = window.rootContext().contextProperty("link")
            if link is not None:
                link.maps.stop()      # si no, el programa espera a la descarga
        return False


def open_window(core):
    """La ventana lista para enseñar, o :class:`WindowError` con el motivo."""
    try:
        from academic_core.ui import qml_nav
    except ImportError as exc:
        raise WindowError(f"Falta un componente: {exc.name or exc}") from exc
    nav = qml_nav.Nav(core=core)
    window = qml_nav.create_view(nav, mode="saved")
    if window.errors():
        reasons = "\n".join(e.toString() for e in window.errors()[:3])
        window.deleteLater()
        raise WindowError(reasons)

    def entitle() -> None:
        window.setWindowTitle(f"{nav.title} — AcademicCore")

    nav.changed.connect(entitle)
    entitle()
    window.setWindowIcon(windows.app_icon())
    windows.fit_to_screen(window, 1440, 900, 390, 480)
    geometry = shell_settings().value(GEOMETRY_KEY)
    if geometry is not None:
        window.restoreGeometry(geometry)
    keeper = _Keeper(window)
    window.installEventFilter(keeper)
    return window
