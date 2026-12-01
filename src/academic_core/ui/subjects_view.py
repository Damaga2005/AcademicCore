# SPDX-License-Identifier: MIT
"""Asignaturas por curso: tarjetas Qt con el sistema visual de Academic Core."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from academic_core.ui.workspace import EmptyState

DONE_STATUS = {"submitted", "graded", "archived", "hecha", "cancelada", "done", "cancelled"}
STATE_BADGE = {"cursando": "RUNNING", "superada": "SUCCESS", "no_superada": "ERROR",
               "pendiente": "IDLE", "no_elegida": "IDLE"}


@dataclass(frozen=True)
class SubjectInfo:
    stable_id: str
    name: str
    acronym: str
    credits: float
    course: int
    term_label: str
    kind: str
    state: str
    final_grade: str | None
    progress: float | None  # 0..1, None cuando no hay actividades
    next_deadline: str | None


def _done(item) -> bool:
    value = getattr(item, "status", None) or getattr(item, "state", "") or ""
    return str(value).lower() in DONE_STATUS


def collect_subjects(queries, today: date | None = None) -> list[SubjectInfo]:
    today = today or date.today()
    next_by_id: dict[str, str] = {}
    for d in queries.upcoming_deadlines(today, limit=1000):
        next_by_id.setdefault(d.subject_id, f"{d.title} — {d.due[:10]}")
    out: list[SubjectInfo] = []
    for uni in queries.tree():
        for deg in uni["degrees"]:
            for year_pos, yr in enumerate(deg["years"], start=1):
                for tm in yr["terms"]:
                    term_label = tm["term"].label or tm["term"].kind
                    for s in tm["subjects"]:
                        acts = queries.activities_by_subject(s.stable_id)
                        groups = [acts.get(k, []) for k in
                                  ("assignments", "tasks", "exams", "projects", "labs")]
                        total = sum(len(g) for g in groups)
                        done = sum(1 for g in groups for a in g if _done(a))
                        grade = s.final_grade.replace(".", ",") if s.final_grade else None
                        out.append(SubjectInfo(
                            stable_id=s.stable_id, name=s.name, acronym=s.acronym,
                            credits=s.credits, course=s.course or year_pos,
                            term_label=term_label, kind=s.kind, state=s.state,
                            final_grade=grade,
                            progress=done / total if total else None,
                            next_deadline=next_by_id.get(s.stable_id)))
    return out


class SubjectCard(QFrame):
    """Caja de asignatura: cabecera, insignias, meta, nota, progreso y entrega."""

    open_subject = Signal(str)

    def __init__(self, info: SubjectInfo, parent=None):
        super().__init__(parent)
        self.info = info
        self.setObjectName("SubjectCard")
        title = f"{info.acronym} — {info.name}".strip(" —")
        self.setAccessibleName(title)
        self.setToolTip(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        head = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setProperty("role", "card-title")
        title_label.setWordWrap(True)
        head.addWidget(title_label, 1)
        head.addWidget(self._badge(info.state, STATE_BADGE.get(info.state, "IDLE")))
        head.addWidget(self._badge("Optativa" if info.kind == "optativa" else "Obligatoria", "IDLE"))
        lay.addLayout(head)
        self.meta = QLabel(f"{info.credits:g} créditos · {info.course}º curso · {info.term_label}")
        self.meta.setProperty("role", "card-meta")
        lay.addWidget(self.meta)
        self.grade_label = QLabel()
        self.grade_label.setProperty("role", "card-meta")
        if info.final_grade:
            self.grade_label.setText(f"Nota: {info.final_grade}")
        else:
            self.grade_label.hide()
        lay.addWidget(self.grade_label)
        if info.progress is not None:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(round(info.progress * 100))
            bar.setAccessibleName("Progreso de la asignatura")
            lay.addWidget(bar)
        if info.next_deadline:
            due = QLabel(f"Próxima entrega: {info.next_deadline}")
            due.setProperty("role", "card-meta")
            lay.addWidget(due)

    @staticmethod
    def _badge(text: str, state: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "subject-badge")
        label.setProperty("state", str(state).upper())
        # Dynamic properties must be re-polished for the QSS selectors to bind.
        label.style().unpolish(label)
        label.style().polish(label)
        return label

    def mousePressEvent(self, event):  # noqa: N802 - Qt override
        self.open_subject.emit(self.info.stable_id)
        if event is not None:  # tests may call the handler directly
            super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):  # noqa: N802 - Qt override
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.open_subject.emit(self.info.stable_id)
            event.accept()
            return
        super().keyPressEvent(event)


class SubjectsView(QScrollArea):
    """Página «Asignaturas»: rejilla de cajas agrupadas por curso."""

    open_subject = Signal(str)

    def __init__(self, queries, parent=None):
        super().__init__(parent)
        self.setObjectName("SubjectsView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.queries = queries
        self._infos: list[SubjectInfo] = []
        root = QWidget()
        self.setWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(12)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar asignaturas…")
        self.search.setAccessibleName("Buscar asignaturas")
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 1)
        self.course_box = QComboBox()
        self.course_box.setAccessibleName("Filtrar por curso")
        self.course_box.addItem("Todos los cursos", 0)
        bar.addWidget(self.course_box)
        outer.addLayout(bar)

        chips = QHBoxLayout()
        self.state_chips = {
            "todas": QPushButton("Todas", checkable=True),
            "cursando": QPushButton("Cursando", checkable=True),
            "superada": QPushButton("Superadas", checkable=True),
            "pendiente": QPushButton("Pendientes", checkable=True),
        }
        self.type_chips = {
            "todos": QPushButton("Todas", checkable=True),
            "obligatoria": QPushButton("Obligatorias", checkable=True),
            "optativa": QPushButton("Optativas", checkable=True),
        }
        for group in (self.state_chips, self.type_chips):
            for chip in group.values():
                chip.setProperty("role", "section")
                chips.addWidget(chip)
        self.state_chips["todas"].setChecked(True)
        self.type_chips["todos"].setChecked(True)
        outer.addLayout(chips)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        outer.addLayout(self.grid, 1)
        self.empty = EmptyState("Sin asignaturas",
                                "Crea una asignatura o cambia los filtros.", icon="search")
        outer.addWidget(self.empty, 1)
        self.empty.hide()

        self.search.textChanged.connect(lambda _t: self.refresh())
        self.course_box.currentIndexChanged.connect(lambda _i: self.refresh())
        for group in (self.state_chips, self.type_chips):
            for chip in group.values():
                chip.clicked.connect(lambda _c=False, g=group, b=chip: self._pick(g, b))
        self.refresh()

    def _pick(self, group, button):
        for chip in group.values():
            chip.setChecked(chip is button)
        self.refresh()

    def refresh(self) -> None:
        self._infos = collect_subjects(self.queries)
        courses = sorted({i.course for i in self._infos})
        current = self.course_box.currentData()
        self.course_box.blockSignals(True)
        self.course_box.clear()
        self.course_box.addItem("Todos los cursos", 0)
        for c in courses:
            self.course_box.addItem(f"{c}º curso", c)
        idx = self.course_box.findData(current if current in courses else 0)
        self.course_box.setCurrentIndex(max(idx, 0))
        self.course_box.blockSignals(False)

        state = "todas" if self.state_chips["todas"].isChecked() else next(
            k for k, b in self.state_chips.items() if b.isChecked())
        kind = "todos" if self.type_chips["todos"].isChecked() else next(
            k for k, b in self.type_chips.items() if b.isChecked())
        course = self.course_box.currentData()
        term = self.search.text().strip().casefold()
        shown = [i for i in self._infos
                 if (not course or i.course == course)
                 and (state == "todas" or i.state == state)
                 and (kind == "todos" or i.kind == kind)
                 and (not term or term in i.name.casefold() or term in i.acronym.casefold())]

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        width = max(self.viewport().width(), 640)
        columns = max(1, min(4, width // 320))
        for n, info in enumerate(shown):
            card = SubjectCard(info)
            self.grid.addWidget(card, n // columns, n % columns)
            card.open_subject.connect(self.open_subject.emit)
        self.empty.setVisible(not shown)

    def cards(self) -> list[SubjectCard]:
        return [self.grid.itemAt(i).widget() for i in range(self.grid.count())]
