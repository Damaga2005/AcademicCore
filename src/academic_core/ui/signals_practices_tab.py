# SPDX-License-Identifier: MIT
"""Pestaña 20: Prácticas guiadas P0–P11, verificador P0, código MATLAB, signals-lab/1 e informes."""

from __future__ import annotations

import html
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.domain.signals.errors import SignalsError


class SignalsPracticesTabMixin:
    """Pestaña 20: guiones P0–P11 (P3 y P8 reservadas), código MATLAB/Python, proyecto signals-lab/1 e informe."""

    def _create_practices_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Prácticas P0–P11 e Informes")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Práctica (P0–P11):"))
        self.combo_practice_id = QComboBox()
        for pid in self.svc.list_practices():
            guide = self.svc.get_practice_guide(pid)
            self.combo_practice_id.addItem(f"{pid} — {guide.title}", pid)
        ctrl_lay.addWidget(self.combo_practice_id)

        ctrl_lay.addWidget(QLabel("Autor/es:"))
        self.edit_prac_author = QLineEdit("Estudiante SST")
        ctrl_lay.addWidget(self.edit_prac_author)

        ctrl_lay.addWidget(QLabel("Grupo:"))
        self.edit_prac_group = QLineEdit("G12")
        ctrl_lay.addWidget(self.edit_prac_group)

        btn_load = QPushButton("Mostrar guión de práctica")
        btn_load.setProperty("class", "primary")
        btn_load.clicked.connect(self._run_practices)
        ctrl_lay.addWidget(btn_load)

        btn_matlab = QPushButton("Generar script MATLAB (.m)")
        btn_matlab.clicked.connect(self._generate_practice_matlab)
        ctrl_lay.addWidget(btn_matlab)

        btn_report = QPushButton("Generar informe de práctica")
        btn_report.clicked.connect(self._generate_practice_report)
        ctrl_lay.addWidget(btn_report)

        btn_doc = QPushButton("Exportar proyecto signals-lab/1")
        btn_doc.clicked.connect(self._export_signals_project_doc)
        ctrl_lay.addWidget(btn_doc)

        ctrl_lay.addWidget(QLabel("Verificador P0 de dimensiones (A op B):"))
        self.combo_p0_op = QComboBox()
        for op in ("*", ".*", "+", "/", "\\", "^", "'"):
            self.combo_p0_op.addItem(op, op)
        ctrl_lay.addWidget(self.combo_p0_op)

        self.spin_p0_r1 = QSpinBox()
        self.spin_p0_r1.setRange(1, 20)
        self.spin_p0_r1.setValue(1)
        self.spin_p0_c1 = QSpinBox()
        self.spin_p0_c1.setRange(1, 20)
        self.spin_p0_c1.setValue(3)
        self.spin_p0_r2 = QSpinBox()
        self.spin_p0_r2.setRange(1, 20)
        self.spin_p0_r2.setValue(3)
        self.spin_p0_c2 = QSpinBox()
        self.spin_p0_c2.setRange(1, 20)
        self.spin_p0_c2.setValue(1)
        dims_row = QHBoxLayout()
        dims_row.addWidget(self.spin_p0_r1)
        dims_row.addWidget(self.spin_p0_c1)
        dims_row.addWidget(self.spin_p0_r2)
        dims_row.addWidget(self.spin_p0_c2)
        ctrl_lay.addLayout(dims_row)

        btn_p0 = QPushButton("Verificar dimensiones P0")
        btn_p0.clicked.connect(self._run_p0_dimension_check)
        ctrl_lay.addWidget(btn_p0)

        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.txt_practices_res = QTextBrowser()
        right_splitter.addWidget(self.txt_practices_res)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        return w

    def _run_practices(self) -> None:
        pid = self.combo_practice_id.currentData() or "P9"
        try:
            guide = self.svc.get_practice_guide(pid)
        except SignalsError as err:
            self.txt_practices_res.setHtml(f"<p class='err'>Error: {html.escape(err.message)}</p>")
            return
        status_cls = "ok" if guide.status == "DISPONIBLE" else "warn"
        pre_html = "".join(f"<li>{html.escape(q)}</li>" for q in guide.prelab_questions)
        steps_html = "".join(
            f"<li><b>Apartado {html.escape(st.number)} ({html.escape(st.section)}):</b> "
            f"{html.escape(st.title)} — {html.escape(st.objective)} "
            f"<i>[Pestaña: {html.escape(st.recommended_tab)}]</i></li>"
            for st in guide.steps
        )
        self.txt_practices_res.setHtml(
            f"<h3>{html.escape(guide.practice_id)} — {html.escape(guide.title)}</h3>"
            f"<p class='{status_cls}'>Estado: {html.escape(guide.status)}</p>"
            f"<p>{html.escape(guide.summary)}</p>"
            f"<h4>Estudio previo</h4><ol>{pre_html or '<li>Sin preguntas previas registradas.</li>'}</ol>"
            f"<h4>Apartados</h4><ul>{steps_html or '<li>Sin apartados (práctica reservada D22).</li>'}</ul>"
        )

    def _generate_practice_matlab(self) -> None:
        pid = self.combo_practice_id.currentData() or "P9"
        author = self.edit_prac_author.text().strip() or "Estudiante"
        fname, code = self.svc.generate_practice_matlab_script(pid, author=author, initials="st")
        self.txt_practices_res.setHtml(
            f"<h3>Script MATLAB generado: {html.escape(fname)}</h3>"
            f"<pre>{html.escape(code)}</pre>"
        )

    def _generate_practice_report(self) -> None:
        pid = self.combo_practice_id.currentData() or "P9"
        author = self.edit_prac_author.text().strip() or "Estudiante"
        group = self.edit_prac_group.text().strip() or "G12"
        html_doc = self.svc.render_practice_report_html(pid, authors=[author], group=group, date_str="2026-12-23")
        self.txt_practices_res.setHtml(html_doc)

    def _export_signals_project_doc(self) -> None:
        pid = self.combo_practice_id.currentData() or "P9"
        author = self.edit_prac_author.text().strip() or "Estudiante"
        doc = self.svc.create_project_document(
            meta={"autor": author, "asignatura": "SST", "practica": pid, "creado": "2026-12-23", "notas": ""},
        )
        self.txt_practices_res.setHtml(
            f"<h3>Proyecto canónico signals-lab/1</h3>"
            f"<p class='ok'>Digest: {html.escape(doc.digest)}</p>"
            f"<pre>{html.escape(doc.dumps())}</pre>"
        )

    def _run_p0_dimension_check(self) -> None:
        op = self.combo_p0_op.currentData() or "*"
        s_a = (self.spin_p0_r1.value(), self.spin_p0_c1.value())
        s_b = None if op in ("'", ".'") else (self.spin_p0_r2.value(), self.spin_p0_c2.value())
        try:
            chk = self.svc.verify_matlab_dimension_op(op, s_a, s_b)
        except SignalsError as err:
            self.txt_practices_res.setHtml(f"<p class='err'>Error P0: {html.escape(err.message)}</p>")
            return
        cls = "ok" if chk.valid else "err"
        self.txt_practices_res.setHtml(
            f"<h3>Verificador P0: {html.escape(chk.expression)}</h3>"
            f"<p class='{cls}'>{html.escape(chk.reason)}</p>"
        )
