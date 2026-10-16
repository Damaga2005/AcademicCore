"""Circuit version history (CI-4 §7.12): list the stored versions, see what changed
and go back to one.

The dialog owns no domain logic: ``comparar(version) -> tuple[str, ...]`` compares a
version with the current circuit and ``comparar_dos(a, b) -> tuple[str, ...]`` compares
two stored versions; the panel, which owns the service, injects both. That keeps this a
view — testable on its own — and keeps the panel the only place that talks to the
application layer.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QListWidget, QListWidgetItem, QPushButton, QTextEdit,
)

from academic_core.ui.dialogs import DialogFrame


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def resumen(fila: dict) -> str:
    """One line per version: number, optional label, size of the snapshot."""
    etiqueta = f" — {fila['label']}" if fila.get("label") else ""
    piezas = _plural(fila.get("componentes", 0), "componente", "componentes")
    hojas = f" · {_plural(fila['hojas'], 'hoja', 'hojas')}" if fila.get("hojas") else ""
    return f"v{fila['version']}{etiqueta} · {piezas}{hojas}"


def _corto(fila: dict) -> str:
    etiqueta = f" — {fila['label']}" if fila.get("label") else ""
    return f"v{fila['version']}{etiqueta}"


class VersionsDialog(DialogFrame):
    """A stored version can be compared with the current circuit or with another
    stored version, and made current again.

    On close, ``action`` is ``"restore"`` (with ``selected_version`` set) when the
    person chose to go back, ``"compare"`` after looking at a diff, or ``""``.
    """

    def __init__(self, parent, rows: list[dict], comparar=None, comparar_dos=None):
        super().__init__(parent, "Versiones del circuito",
                         context="Guarda copias del circuito y vuelve a una de ellas.",
                         primary="Restaurar", secondary="Cerrar")
        self.comparar = comparar
        self.comparar_dos = comparar_dos
        self.selected_version: int | None = None
        self.action = ""

        self.list = QListWidget()
        self.list.setAccessibleName("Versiones")
        self.list.setMinimumHeight(160)
        for fila in rows:
            item = QListWidgetItem(resumen(fila))
            item.setData(Qt.ItemDataRole.UserRole, int(fila["version"]))
            self.list.addItem(item)
        self.body.addWidget(self.list)

        # compare the selected version with the current circuit (default) or with
        # another stored version
        self.con = QComboBox()
        self.con.setAccessibleName("Comparar con")
        self.con.addItem("la actual", None)
        for fila in rows:
            self.con.addItem(_corto(fila), int(fila["version"]))
        self.body.addWidget(self.con)

        self.btn_compare = QPushButton("Comparar")
        self.btn_compare.clicked.connect(self._compara)
        self.body.addWidget(self.btn_compare)

        self.output = QTextEdit(readOnly=True)
        self.output.setObjectName("Output")
        self.output.setProperty("role", "mono")
        self.output.setAccessibleName("Diferencias")
        self.output.setMinimumHeight(120)
        self.output.setVisible(False)
        self.body.addWidget(self.output)

        self.list.currentRowChanged.connect(lambda _i: self._sync())
        self.con.currentIndexChanged.connect(lambda _i: self._sync())
        # The frame's primary button accepts; here it means "restore this version".
        self.btn_primary.clicked.disconnect()
        self.btn_primary.clicked.connect(self._restaura)
        if self.list.count():
            self.list.setCurrentRow(0)
        self._sync()

    # -- helpers -----------------------------------------------------------------
    def _version(self) -> int | None:
        item = self.list.currentItem()
        return None if item is None else int(item.data(Qt.ItemDataRole.UserRole))

    def _otra(self) -> int | None:
        """The other stored version to compare with, or ``None`` for the current circuit."""
        return self.con.currentData()

    def _diferencias(self, version: int, otra: int | None) -> str:
        if otra is None:
            if self.comparar is None:
                return ""
            lineas = self.comparar(version)
            vacio = "Sin diferencias con el circuito actual."
        else:
            if self.comparar_dos is None:
                return ""
            lineas = self.comparar_dos(version, otra)
            vacio = f"Sin diferencias entre v{version} y v{otra}."
        return "\n".join(lineas) if lineas else vacio

    def _sync(self) -> None:
        hay = self._version() is not None
        self.btn_primary.setEnabled(hay)
        otra = self._otra()
        disponible = (self.comparar is not None if otra is None
                      else self.comparar_dos is not None)
        self.btn_compare.setEnabled(hay and disponible)
        if self.output.isVisible() and hay:
            self.output.setPlainText(self._diferencias(self._version(), otra))

    # -- actions -----------------------------------------------------------------
    def _compara(self) -> None:
        v = self._version()
        if v is None:
            return
        self.output.setVisible(True)
        self.output.setPlainText(self._diferencias(v, self._otra()))
        self.action = "compare"

    def _restaura(self) -> None:
        v = self._version()
        if v is None:
            return
        self.selected_version = v
        self.action = "restore"
        self.accept()
