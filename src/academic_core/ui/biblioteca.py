# SPDX-License-Identifier: MIT
"""Biblioteca de hojas del circuito (CI-4 §7.7): el catálogo del editor.

El diálogo no tiene lógica de dominio ni de E/S: recibe las **filas ya hechas**
por el panel (nombre, pines y usos) y solo anota qué hacer, como el de
versiones. Con «Renombrar…» pide el nombre nuevo y con «Borrar» confirma; al
cerrar, el panel —que tiene el servicio— aplica el cambio. Se prueba solo.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QPushButton

from academic_core.ui.dialogs import DialogFrame, confirm, prompt_form


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def resumen(fila: dict) -> str:
    """Una línea por hoja: nombre, tamaño de la interfaz y cuánto se usa."""
    usos = int(fila.get("usos", 0))
    uso = "sin usar" if usos == 0 else _plural(usos, "uso", "usos")
    return f"{fila['nombre']} · {_plural(int(fila['pines']), 'pin', 'pines')} · {uso}"


class BibliotecaDialog(DialogFrame):
    """Las hojas del circuito, para renombrar o borrar las que no se usan.

    Al cerrar, ``action`` es ``"rename"`` (con ``selected_name`` y
    ``nuevo_nombre``), ``"delete"`` (con ``selected_name``) o ``""``.
    """

    def __init__(self, parent, filas: list[dict]):
        super().__init__(
            parent, "Biblioteca de hojas",
            context="Las hojas de este circuito: renombra o borra las que no se usan.",
            primary="Cerrar", secondary=None)
        self.selected_name: str | None = None
        self.nuevo_nombre = ""
        self.action = ""

        self.list = QListWidget()
        self.list.setAccessibleName("Hojas")
        self.list.setMinimumHeight(180)
        for fila in filas:
            item = QListWidgetItem(resumen(fila))
            item.setData(Qt.ItemDataRole.UserRole, fila["nombre"])
            if fila.get("donde"):
                item.setToolTip("La usan: " + ", ".join(fila["donde"]))
            self.list.addItem(item)
        self.body.addWidget(self.list)

        row = QHBoxLayout()
        self.btn_rename = QPushButton("Renombrar…")
        self.btn_rename.setProperty("class", "subtle")
        self.btn_rename.setToolTip("Cambiar el nombre de la hoja y de todos sus usos")
        self.btn_delete = QPushButton("Borrar")
        self.btn_delete.setProperty("class", "subtle")
        self.btn_delete.setToolTip("Quitar de la biblioteca una hoja que no use nadie")
        self.btn_rename.clicked.connect(self._renombrar)
        self.btn_delete.clicked.connect(self._borrar)
        row.addWidget(self.btn_rename)
        row.addWidget(self.btn_delete)
        row.addStretch(1)
        self.body.addLayout(row)

        self.list.currentRowChanged.connect(lambda _i: self._sync())
        if self.list.count():
            self.list.setCurrentRow(0)
        self._sync()

    # -- helpers -----------------------------------------------------------------
    def _nombre(self) -> str | None:
        item = self.list.currentItem()
        return None if item is None else str(item.data(Qt.ItemDataRole.UserRole))

    def _sync(self) -> None:
        hay = self._nombre() is not None
        self.btn_rename.setEnabled(hay)
        self.btn_delete.setEnabled(hay)

    # -- actions -----------------------------------------------------------------
    def _renombrar(self) -> None:
        nombre = self._nombre()
        if nombre is None:
            return
        v = prompt_form(self, "Renombrar hoja", [("name", "Nuevo nombre", nombre, "text")],
                        context="Se cambia la hoja y todos los bloques que la usan.",
                        primary="Renombrar")
        if not v:
            return
        nuevo = str(v["name"]).strip()
        if not nuevo or nuevo == nombre:
            return
        self.selected_name, self.nuevo_nombre, self.action = nombre, nuevo, "rename"
        self.accept()

    def _borrar(self) -> None:
        nombre = self._nombre()
        if nombre is None:
            return
        if not confirm(self, f"Se borrará la hoja «{nombre}» de la biblioteca.",
                       title="Borrar hoja", confirm_text="Borrar", destructive=True,
                       context="Solo se puede borrar una hoja que no use nadie."):
            return
        self.selected_name, self.action = nombre, "delete"
        self.accept()
