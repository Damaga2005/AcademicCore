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

STATE_BADGE = {"cursando": "RUNNING", "superada": "SUCCESS", "no_superada": "ERROR",
               "pendiente": "IDLE", "no_elegida": "IDLE"}
STATE_LABEL = {"cursando": "Cursando", "superada": "Superada", "no_superada": "No superada",
               "pendiente": "Pendiente", "no_elegida": "No elegida"}
TYPE_LABEL = {"obligatoria": "Obligatoria", "optativa": "Optativa",
              "tfg": "TFG", "tfm": "TFM", "otra": "Otra"}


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
    progress: float | None  # 0..1, None cuando no hay dato fiable
    next_deadline: str | None
    university_name: str = ""
    degree_name: str = ""
    year_label: str = ""


def collect_subjects(queries, today: date | None = None) -> list[SubjectInfo]:
    out: list[SubjectInfo] = []
    for uni in queries.tree():
        for deg in uni["degrees"]:
            for yr in deg["years"]:
                for tm in yr["terms"]:
                    term_label = tm["term"].label or tm["term"].kind
                    for s in tm["subjects"]:
                        grade = s.final_grade.replace(".", ",") if s.final_grade else None
                        out.append(SubjectInfo(
                            stable_id=s.stable_id, name=s.name, acronym=s.acronym,
                            credits=s.credits, course=s.course,
                            term_label=term_label, kind=s.kind, state=s.state,
                            final_grade=grade,
                            # This query does not expose the evaluated-scheme percentage.
                            progress=None,
                            # The global capped deadline query cannot establish the next
                            # event for each subject and includes non-delivery events.
                            next_deadline=None,
                            university_name=uni["university"].name,
                            degree_name=deg["degree"].name,
                            year_label=yr["year"].label))
    return out


class SubjectCard(QFrame):
    """Caja de asignatura: cabecera, insignias, meta, nota, progreso y entrega."""

    open_subject = Signal(str)
    change_course = Signal(str)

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
        title_label = QLabel(title)
        title_label.setProperty("role", "card-title")
        title_label.setWordWrap(True)
        lay.addWidget(title_label)
        head = QHBoxLayout()
        head.addWidget(self._badge(STATE_LABEL.get(info.state, info.state),
                                   STATE_BADGE.get(info.state, "IDLE")))
        head.addWidget(self._badge(TYPE_LABEL.get(info.kind, info.kind), "IDLE"))
        head.addStretch(1)
        lay.addLayout(head)
        context = " · ".join(part for part in
                             (info.university_name, info.degree_name, info.year_label) if part)
        if context:
            context_label = QLabel(context)
            context_label.setProperty("role", "card-meta")
            context_label.setWordWrap(True)
            lay.addWidget(context_label)
        course_label = f"{info.course}º curso" if info.course > 0 else "Sin curso especificado"
        self.meta = QLabel(f"{info.credits:g} créditos · {course_label} · {info.term_label}")
        self.meta.setProperty("role", "card-meta")
        self.meta.setWordWrap(True)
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
        change_course = QPushButton("Cambiar curso")
        change_course.setAccessibleName(f"Cambiar curso de {info.name}")
        change_course.clicked.connect(lambda: self.change_course.emit(info.stable_id))
        lay.addWidget(change_course, 0, Qt.AlignmentFlag.AlignLeft)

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
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_subject.emit(self.info.stable_id)
            event.accept()
            return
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
    change_course = Signal(str)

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
        self.course_box.addItem("Todos los cursos", None)
        bar.addWidget(self.course_box)
        outer.addLayout(bar)

        self.sort_box = QComboBox()
        self.sort_box.setAccessibleName("Ordenar asignaturas")
        self.sort_box.addItem("Orden original", "original")
        self.sort_box.addItem("Nombre (A-Z)", "name")
        self.sort_box.addItem("Créditos (mayor a menor)", "credits")
        outer.addWidget(self.sort_box, 0, Qt.AlignmentFlag.AlignLeft)

        self.state_chips = {
            "todas": QPushButton("Todas", checkable=True),
            "cursando": QPushButton("Cursando", checkable=True),
            "superada": QPushButton("Superadas", checkable=True),
            "pendiente": QPushButton("Pendientes", checkable=True),
            "no_superada": QPushButton("No superadas", checkable=True),
            "no_elegida": QPushButton("No elegidas", checkable=True),
        }
        self.type_chips = {
            "todos": QPushButton("Todas", checkable=True),
            "obligatoria": QPushButton("Obligatorias", checkable=True),
            "optativa": QPushButton("Optativas", checkable=True),
        }
        for group in (self.state_chips, self.type_chips):
            chips = QGridLayout()
            for index, chip in enumerate(group.values()):
                chip.setProperty("role", "section")
                chips.addWidget(chip, index // 2, index % 2)
            chips.setAlignment(Qt.AlignmentFlag.AlignLeft)
            outer.addLayout(chips)
        self.state_chips["todas"].setChecked(True)
        self.type_chips["todos"].setChecked(True)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        outer.addLayout(self.grid, 1)
        self.empty = EmptyState("Sin asignaturas",
                                "Crea una asignatura o cambia los filtros.", icon="search")
        outer.addWidget(self.empty, 1)
        self.empty.hide()

        self._cards: list[SubjectCard] = []
        self._headings: dict[int, QLabel] = {}
        self._columns = 0
        self.search.textChanged.connect(lambda _t: self._apply_filters())
        self.course_box.currentIndexChanged.connect(lambda _i: self._apply_filters())
        self.sort_box.currentIndexChanged.connect(lambda _i: self._apply_filters())
        for group in (self.state_chips, self.type_chips):
            for chip in group.values():
                chip.clicked.connect(lambda _c=False, g=group, b=chip: self._pick(g, b))
        self.refresh()

    def _pick(self, group, button):
        for chip in group.values():
            chip.setChecked(chip is button)
        self._apply_filters()

    def refresh(self) -> None:
        self._infos = collect_subjects(self.queries)
        courses = sorted({i.course for i in self._infos if i.course > 0})
        has_unknown = any(i.course <= 0 for i in self._infos)
        current = self.course_box.currentData()
        self.course_box.blockSignals(True)
        self.course_box.clear()
        self.course_box.addItem("Todos los cursos", None)
        for c in courses:
            self.course_box.addItem(f"{c}.º curso", c)
        if has_unknown:
            self.course_box.addItem("Sin curso especificado", 0)
        idx = self.course_box.findData(current)
        self.course_box.setCurrentIndex(max(idx, 0))
        self.course_box.blockSignals(False)
        self._apply_filters()

    def _apply_filters(self) -> None:
        state = "todas" if self.state_chips["todas"].isChecked() else next(
            k for k, b in self.state_chips.items() if b.isChecked())
        kind = "todos" if self.type_chips["todos"].isChecked() else next(
            k for k, b in self.type_chips.items() if b.isChecked())
        course = self.course_box.currentData()
        term = self.search.text().strip().casefold()
        shown = [i for i in self._infos
                 if (course is None or (i.course if i.course > 0 else 0) == course)
                 and (state == "todas" or i.state == state)
                 and (kind == "todos" or i.kind == kind)
                 and (not term or term in i.name.casefold() or term in i.acronym.casefold())]

        for widget in [*self._cards, *self._headings.values()]:
            self.grid.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self._cards = []
        self._headings = {}
        order = self.sort_box.currentData()
        def sort_key(info):
            secondary = (info.name.casefold(),) if order == "name" else (
                (-info.credits, info.name.casefold()) if order == "credits" else ())
            return (info.course <= 0, info.course, *secondary)

        for info in sorted(shown, key=sort_key):
            key = info.course if info.course > 0 else 0
            if key not in self._headings:
                heading = QLabel(f"{key}.º curso" if key else "Sin curso especificado")
                heading.setObjectName("SubjectCourseHeading")
                heading.setProperty("role", "card-title")
                self._headings[key] = heading
            card = SubjectCard(info)
            card.open_subject.connect(self.open_subject.emit)
            card.change_course.connect(self.change_course.emit)
            self._cards.append(card)
        self._layout_cards()
        self.empty.setVisible(not shown)

    def _layout_cards(self) -> None:
        columns = self._column_count()
        self._columns = columns
        while self.grid.count():
            self.grid.takeAt(0)
        row = 0
        for key, heading in self._headings.items():
            self.grid.addWidget(heading, row, 0, 1, columns)
            row += 1
            group = [card for card in self._cards
                     if (card.info.course if card.info.course > 0 else 0) == key]
            for n, card in enumerate(group):
                self.grid.addWidget(card, row + n // columns, n % columns)
            row += (len(group) + columns - 1) // columns

    def _column_count(self) -> int:
        card_width = max([320, *(card.minimumSizeHint().width() for card in self._cards)])
        return max(1, min(4, (self.viewport().width() - 24 + 12) // (card_width + 12)))

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if hasattr(self, "_cards"):
            if self._column_count() != self._columns:
                self._layout_cards()

    def cards(self) -> list[SubjectCard]:
        return list(self._cards)
