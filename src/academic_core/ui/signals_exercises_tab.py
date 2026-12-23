# SPDX-License-Identifier: MIT
"""Pestaña 19: Generador sembrado y corrector determinista de ejercicios (§21)."""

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


class SignalsExercisesTabMixin:
    """Pestaña 19: ejercicios sembrados con corrector independiente y pistas graduadas."""

    def _create_exercises_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Generador y Corrector de Ejercicios")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Familia de ejercicio:"))
        self.combo_ex_family = QComboBox()
        for fid, desc in self.svc.list_exercise_families():
            self.combo_ex_family.addItem(f"{fid} — {desc}", fid)
        ctrl_lay.addWidget(self.combo_ex_family)

        ctrl_lay.addWidget(QLabel("Nivel de dificultad (1–4):"))
        self.spin_ex_level = QSpinBox()
        self.spin_ex_level.setRange(1, 4)
        self.spin_ex_level.setValue(1)
        ctrl_lay.addWidget(self.spin_ex_level)

        ctrl_lay.addWidget(QLabel("Semilla reproducible:"))
        self.spin_ex_seed = QSpinBox()
        self.spin_ex_seed.setRange(1, 999999999)
        self.spin_ex_seed.setValue(20260930)
        ctrl_lay.addWidget(self.spin_ex_seed)

        btn_gen = QPushButton("Generar ejercicio")
        btn_gen.setProperty("class", "primary")
        btn_gen.clicked.connect(self._run_exercises)
        ctrl_lay.addWidget(btn_gen)

        ctrl_lay.addWidget(QLabel("Tu respuesta:"))
        self.edit_ex_answer = QLineEdit()
        self.edit_ex_answer.setPlaceholderText("Número, fracción (1/2), clase o tupla")
        ctrl_lay.addWidget(self.edit_ex_answer)

        btn_grade = QPushButton("Corregir respuesta")
        btn_grade.clicked.connect(self._grade_current_exercise)
        ctrl_lay.addWidget(btn_grade)

        btn_hint = QPushButton("Mostrar pistas y solución")
        btn_hint.clicked.connect(self._show_exercise_solution)
        ctrl_lay.addWidget(btn_hint)

        ctrl_lay.addStretch(1)

        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.txt_exercises_res = QTextBrowser()
        right_splitter.addWidget(self.txt_exercises_res)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)
        self._current_exercise = None
        return w

    def _run_exercises(self) -> None:
        fam = self.combo_ex_family.currentData() or "SS-12"
        lvl = self.spin_ex_level.value()
        seed = self.spin_ex_seed.value()
        try:
            ex = self.svc.generate_exercise(fam, seed=seed, level=lvl)
        except SignalsError as err:
            self.txt_exercises_res.setHtml(f"<p class='err'>Error generando ejercicio: {html.escape(err.message)}</p>")
            return
        self._current_exercise = ex
        conv_html = "".join(f"<li><b>{html.escape(str(k))}:</b> {html.escape(str(v))}</li>" for k, v in ex.conventions.items())
        self.txt_exercises_res.setHtml(
            f"<h3>{html.escape(ex.exercise_id)} ({html.escape(ex.family)}, nivel {ex.level})</h3>"
            f"<p>{html.escape(ex.statement)}</p>"
            f"<p class='muted'>Digest: {html.escape(ex.digest)} · Sello: {html.escape(ex.verification_seal)}</p>"
            f"<h4>Convenciones declaradas</h4><ul>{conv_html or '<li>Estándar del curso (C1–C12)</li>'}</ul>"
        )

    def _grade_current_exercise(self) -> None:
        ex = getattr(self, "_current_exercise", None)
        if ex is None:
            self._run_exercises()
            ex = self._current_exercise
        raw = self.edit_ex_answer.text().strip()
        if not raw:
            self.txt_exercises_res.setHtml("<p class='warn'>Introduce una respuesta antes de corregir.</p>")
            return
        try:
            rep = self.svc.grade_exercise(ex, raw)
        except SignalsError as err:
            self.txt_exercises_res.setHtml(f"<p class='err'>Entrada no válida: {html.escape(err.message)}</p>")
            return
        cls = "ok" if rep.passed else "err"
        diag = f"<p class='warn'>Código diagnóstico: {html.escape(rep.diagnosed_error_code)}</p>" if rep.diagnosed_error_code else ""
        self.txt_exercises_res.setHtml(
            f"<h3>Corrección — {html.escape(ex.exercise_id)}</h3>"
            f"<p class='{cls}'>{html.escape(rep.feedback)}</p>"
            f"{diag}"
        )

    def _show_exercise_solution(self) -> None:
        ex = getattr(self, "_current_exercise", None)
        if ex is None:
            self._run_exercises()
            ex = self._current_exercise
        hints_html = "".join(f"<li>{html.escape(h)}</li>" for h in ex.hints)
        steps_html = "".join(f"<li>{html.escape(s)}</li>" for s in ex.solution_steps)
        self.txt_exercises_res.setHtml(
            f"<h3>Pistas y Solución — {html.escape(ex.exercise_id)}</h3>"
            f"<h4>Pistas graduadas</h4><ol>{hints_html}</ol>"
            f"<h4>Solución paso a paso</h4><ol>{steps_html}</ol>"
            f"<p class='ok'>Respuesta esperada: {html.escape(str(ex.expected_answer))} {html.escape(ex.unit)}</p>"
        )
