# SPDX-License-Identifier: MIT
"""Aviso visible de un error no controlado (ver :mod:`academic_core.diagnostics`)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal, Slot

from academic_core.ui import dialogs


class ErrorNotice(QObject):
    """Un aviso por tipo y línea de error y sesión.

    La señal va en cola: el diálogo se abre en el hilo de la interfaz y fuera del
    manejador que ha fallado (un fallo al pintar no abre diálogos dentro del pintado).
    """

    _pedido = Signal(str)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._vistos: set[str] = set()
        self._abierto = False
        self._pedido.connect(self._muestra, Qt.ConnectionType.QueuedConnection)

    def __call__(self, firma: str, ruta_log: Path) -> None:
        if firma in self._vistos:
            return
        self._vistos.add(firma)
        self._pedido.emit(str(ruta_log))

    @Slot(str)
    def _muestra(self, ruta_log: str) -> None:
        if self._abierto:
            return
        self._abierto = True
        try:
            dialogs.show_message(
                None, "critical", "Error inesperado",
                "Algo ha fallado y la última acción puede no haberse completado.\n\n"
                f"El detalle está en:\n{ruta_log}")
        finally:
            self._abierto = False
