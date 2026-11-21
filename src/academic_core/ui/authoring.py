"""Authoring panel (Phase 5 UI): browser + outline + block editors + actions.

The service-owned AuthoringDocument is the single source of truth; this
panel reflects it (refresh functions) and sends commands back. AST<->UI is
explicit: block editing is Markdown-mediated with reparse + validation
report, equations/code/metadata have dedicated editors. No Qt state is ever
the canonical copy.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidgetItem, QPushButton, QTextEdit, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from academic_core.ui import dialogs
from academic_core.ui.errors import show_ui_error
from academic_core.ui.dialogs import prompt_form


class AuthoringPanel(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app  # AcademicApp facade
        self.sid: str | None = None
        # Opaque working document owned by AuthoringService (D1 AI-001:
        # this panel never imports domain.authoring / documents.*).
        self.state: object | None = None

        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QGridLayout, QSplitter
        from academic_core.ui.workspace import HintList, PageHeader, Panel, icon_for
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.page_header = PageHeader()  # spec §8.1; its actions are added below
        self.page_header.layout().setContentsMargins(12, 12, 12, 0)
        layout.addWidget(self.page_header)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(12)
        layout.addWidget(split, 1)

        # -- browser ----------------------------------------------------------
        docs = Panel("Documentos")
        docs.setMinimumWidth(180)
        self.browser = HintList("Aún no hay documentos. Crea uno con Nuevo.")
        self.browser.setAccessibleName("Documentos")
        docs.add(self.browser, 1)
        self.btn_new = QPushButton("Nuevo…")
        self.btn_open = QPushButton("Abrir")
        split.addWidget(docs)

        # -- outline -------------------------------------------------------------
        outline = Panel("Esquema")
        outline.setMinimumWidth(150)
        self.outline = QTreeWidget()
        self.outline.setHeaderLabel("Estructura")
        self.outline.setAccessibleName("Esquema del documento")
        outline.add(self.outline, 1)
        split.addWidget(outline)

        # -- editor -----------------------------------------------------------------
        editor = Panel("Editor de bloques")
        editor.setMinimumWidth(300)
        self.block_kind = QLabel("(sin bloque)")
        self.block_kind.setObjectName("CardStatus")
        editor.add(self.block_kind)
        self.block_edit = QTextEdit()
        self.block_edit.setAccessibleName("Texto del bloque")
        self.block_edit.setMinimumHeight(120)
        editor.add(self.block_edit, 1)
        self.eq_display = QCheckBox("Ecuación destacada")
        editor.add(self.eq_display)
        self.btn_apply = QPushButton("Aplicar bloque")
        self.btn_delete = QPushButton("Eliminar bloque")
        self.btn_insert = QPushButton("Insertar párrafo después")
        edit_grid = QGridLayout()
        edit_grid.setSpacing(6)
        edit_grid.addWidget(self.btn_apply, 0, 0)
        edit_grid.addWidget(self.btn_delete, 0, 1)
        edit_grid.addWidget(self.btn_insert, 1, 0, 1, 2)
        editor.body.addLayout(edit_grid)
        meta_row = QHBoxLayout()
        self.meta_title = QLineEdit()
        self.meta_title.setPlaceholderText("Título del documento")
        self.meta_title.setAccessibleName("Título del documento")
        self.btn_meta = QPushButton("Fijar título")
        meta_row.addWidget(self.meta_title, 1)
        meta_row.addWidget(self.btn_meta)
        editor.body.addLayout(meta_row)
        self.btn_save = QPushButton("Guardar (nueva versión)")
        self.btn_undo = QPushButton("Deshacer")
        self.btn_redo = QPushButton("Rehacer")
        self.btn_validate = QPushButton("Validar")
        self.btn_link = QPushButton("Vincular…")
        self.btn_life = QPushButton("Ciclo de vida…")
        self.btn_exp_md = QPushButton("Exportar MD")
        self.btn_exp_html = QPushButton("Exportar HTML")
        # D13: one primary in the page header, the document commands in its «…», undo and
        # redo as icons on the editor's header. The original buttons stay in a hidden row
        # inside the panel: the actions and icons click them and follow their state.
        hidden = QHBoxLayout()
        for b in (self.btn_undo, self.btn_redo, self.btn_validate, self.btn_link, self.btn_life,
                  self.btn_exp_md, self.btn_exp_html):
            hidden.addWidget(b)
        editor.body.addLayout(hidden)
        editor.actions.addWidget(icon_for(self.btn_undo, "Deshacer", "undo-2"))
        editor.actions.addWidget(icon_for(self.btn_redo, "Rehacer", "redo-2"))
        hdr = self.page_header
        hdr.set_primary(self.btn_save)
        hdr.add_secondary(self.btn_new)
        hdr.add_secondary(self.btn_open)
        for b in (self.btn_validate, self.btn_link, self.btn_life, self.btn_exp_md, self.btn_exp_html):
            hdr.add_overflow_button(b)
        self.status = QLabel("Ningún documento abierto")
        self.status.setObjectName("CardStatus")
        editor.add(self.status)
        split.addWidget(editor)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 2)
        split.setSizes([200, 220, 380])

        # -- wiring -------------------------------------------------------------------
        self.btn_new.clicked.connect(self._new)
        self.btn_open.clicked.connect(self._open_selected)
        self.browser.currentRowChanged.connect(lambda _i: self._preview())
        self.outline.currentItemChanged.connect(lambda cur, _p: self._load_block(cur))
        self.btn_apply.clicked.connect(self._apply_block)
        self.btn_delete.clicked.connect(self._delete_block)
        self.btn_insert.clicked.connect(self._insert_block)
        self.btn_meta.clicked.connect(self._set_title)
        self.btn_save.clicked.connect(self._save)
        self.btn_undo.clicked.connect(lambda: self._hist("undo"))
        self.btn_redo.clicked.connect(lambda: self._hist("redo"))
        self.btn_validate.clicked.connect(self._validate)
        self.btn_link.clicked.connect(self._link)
        self.btn_life.clicked.connect(self._lifecycle)
        self.btn_exp_md.clicked.connect(lambda: self._export("md"))
        self.btn_exp_html.clicked.connect(lambda: self._export("html"))
        self.refresh_browser()

    # -- browser ------------------------------------------------------------------------
    def refresh_browser(self) -> None:
        self.browser.clear()
        self._ids = []
        for sid in self.app.authoring_store.authored_ids():
            res = self.app.records.get(sid)
            if res is None:
                continue
            self._ids.append(sid)
            self.browser.addItem(QListWidgetItem(
                f"{res.title or sid} [{self.app.authoring_store.lifecycle_of(sid)}]"))

    def _new(self) -> None:
        names = [(n, n) for n in self.app.authoring.template_names()]
        v = prompt_form(self, "New document", [("t", "Plantilla", names, "combo")])
        if not v:
            return
        try:
            sid = self.app.authoring.create_from_template(v["t"])
        except Exception as e:
            show_ui_error(self, e, "Nuevo")
            return
        self.refresh_browser()
        self._open(sid)

    def _preview(self) -> None:
        pass  # selection shown on Open; keeps panel predictable

    def _open_selected(self) -> None:
        i = self.browser.currentRow()
        if 0 <= i < len(self._ids):
            self._open(self._ids[i])

    def _open(self, sid: str) -> None:
        try:
            self.state = self.app.authoring.open(sid)
        except Exception as e:
            show_ui_error(self, e, "Abrir")
            return
        self.sid = sid
        self.refresh_all()

    # -- outline + block editors (via AuthoringService only, D1 AI-001) ----
    @staticmethod
    def _label(node) -> str:
        return str(node)

    def refresh_all(self) -> None:
        if self.state is None or self.sid is None:
            return
        res = self.app.records.get(self.sid)
        life = self.app.authoring_store.lifecycle_of(self.sid)
        revision, dirty, _n = self.app.authoring.doc_status(self.state)
        self.status.setText(
            f"{self.sid} · v{res.current_version} · rev {revision} · "
            f"{life} · {'sin guardar' if dirty else 'guardado'}")
        self.outline.clear()
        self._paths: dict[int, tuple] = {}
        for i, label in enumerate(self.app.authoring.top_block_labels(self.state)):
            item = QTreeWidgetItem([label])
            self._paths[id(item)] = (i,)
            self.outline.addTopLevelItem(item)
        self.meta_title.setText(self.app.authoring.doc_title(self.state))

    def _current_path(self):
        items = self.outline.selectedItems()
        if not items:
            return None
        return self._paths.get(id(items[0]))

    def _load_block(self, item) -> None:
        if item is None or self.state is None:
            return
        path = self._paths.get(id(item))
        if path is None:
            return
        kind, text, display = self.app.authoring.block_editor_text(self.state, path)
        self.block_kind.setText(f"{kind} {path}")
        self.block_edit.setPlainText(text)
        self.eq_display.setChecked(display)

    def _apply_block(self) -> None:
        if self.state is None:
            return
        path = self._current_path()
        if path is None:
            dialogs.warning(self, "Bloque", "Elige un bloque en el esquema")
            return
        kind, _text, _display = self.app.authoring.block_editor_text(self.state, path)
        try:
            if kind == "equation":
                self.app.authoring.apply_equation(
                    self.state, path, self.block_edit.toPlainText(),
                    self.eq_display.isChecked())
            elif kind == "code_block":
                self.app.authoring.apply_code(
                    self.state, path, self.block_edit.toPlainText())
            else:
                self.app.authoring.apply_markdown(
                    self.state, path, self.block_edit.toPlainText())
        except Exception as e:
            show_ui_error(self, e, "Bloque")
            return
        self.refresh_all()

    def _delete_block(self) -> None:
        if self.state is None:
            return
        path = self._current_path()
        if path is None:
            return
        try:
            self.app.authoring.delete_block(self.state, path)
        except Exception as e:
            show_ui_error(self, e, "Bloque")
        self.refresh_all()

    def _insert_block(self) -> None:
        if self.state is None:
            return
        path = self._current_path()
        svc = self.app.authoring
        _rev, _dirty, n = svc.doc_status(self.state)
        anchor = path[0] + 1 if path else n
        try:
            svc.insert_paragraph(self.state, anchor)
        except Exception as e:
            show_ui_error(self, e, "Bloque")
        self.refresh_all()

    def _set_title(self) -> None:
        if self.state is None:
            return
        self.app.authoring.set_title(self.state, self.meta_title.text())
        self.refresh_all()

    # -- history / persistence ----------------------------------------------------------------------
    def _hist(self, op: str) -> None:
        if self.state is None:
            return
        ok = self.state.undo() if op == "undo" else self.state.redo()
        if not ok:
            verb = {"undo": "deshacer", "redo": "rehacer"}.get(op, op)
            dialogs.information(self, verb.capitalize(), f"Nada que {verb}")
        self.refresh_all()

    def _save(self) -> None:
        if self.state is None or self.sid is None:
            return
        try:
            rep = self.app.authoring.save(self.state, self.sid)
        except Exception as e:
            show_ui_error(self, e, "Guardar")
            return
        dialogs.information(self, "Guardar", f"{rep.outcome}: v{rep.version}")
        self.refresh_browser()
        self.refresh_all()

    def _validate(self) -> None:
        if self.state is None:
            return
        issues = self.app.authoring.validate(self.state)
        if not issues:
            dialogs.information(self, "Validar", "Sin problemas")
            return
        lines = [f"[{i.severity}] {i.path} {i.code}: {i.message}" for i in issues[:30]]
        dialogs.warning(self, "Validar", "\n".join(lines))

    def _link(self) -> None:
        if self.sid is None:
            return
        v = prompt_form(self, "Academic link",
                        [("kind", "Tipo",
                          [("Asignatura", "subject"), ("Tema", "topic"),
                           ("Entrega", "assignment"), ("Proyecto", "project"),
                           ("Laboratorio", "lab"), ("Examen", "exam")], "combo"),
                         ("id", "Id estable", "", "text")])
        if not v:
            return
        try:
            self.app.authoring.link(self.sid, v["kind"], v["id"])
        except Exception as e:
            show_ui_error(self, e, "Vincular")

    def _lifecycle(self) -> None:
        if self.sid is None:
            return
        v = prompt_form(self, "Lifecycle",
                        [("to", "Estado",
                          [("Borrador", "DRAFT"), ("Revisión", "REVIEW"),
                           ("Publicado", "PUBLISHED"), ("Archivado", "ARCHIVED")],
                          "combo")])
        if not v:
            return
        try:
            self.app.authoring.set_lifecycle(self.sid, v["to"])
        except Exception as e:
            show_ui_error(self, e, "Ciclo de vida")
            return
        self.refresh_browser()
        self.refresh_all()

    def _export(self, fmt: str) -> None:
        if self.state is None:
            return
        from PySide6.QtWidgets import QFileDialog
        from pathlib import Path as _P
        if fmt == "md":
            out, filtr = self.app.authoring.export_markdown(self.state), "Markdown (*.md)"
        else:
            out, filtr = self.app.authoring.export_html(self.state), "HTML (*.html)"
        path, _ = QFileDialog.getSaveFileName(self, f"Exportar {fmt.upper()}", "", filtr)
        if path:
            _P(path).write_text(out, encoding="utf-8")
