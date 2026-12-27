# SPDX-License-Identifier: MIT
"""Pruebas del Bloque 2 (Pantallas de organización y estudio):
- Biblioteca: anotar sobre PDF, enviar datos de un apartado al laboratorio y elegir color de carpeta a mano.
- Calendario y Asignaturas: anular/mover una sola clase, importar calendario escolar en PDF/texto,
  registro de horas de estudio y fórmulas de nota con máx/mín.
- Proyectos: guardar resultados de laboratorios directamente en un proyecto.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from academic_core.application import AcademicApp
from academic_core.application import subject_overview as so
from academic_core.config import Settings
from academic_core.domain import evaluation as EV
from academic_core.domain.entities import DomainError, Subject
from academic_core.domain.schedule import Series


def _make_app(tmp_path, monkeypatch) -> tuple[AcademicApp, Subject]:
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    subj = Subject(
        stable_id="subject:fis1",
        code="FIS1",
        name="Física I",
        acronym="FIS1",
        credits=6.0,
        course=1,
        kind="obligatoria",
        state="cursando",
    )
    core.academic.add_subject(subj)
    return core, subj


# -- Biblioteca ----------------------------------------------------------------------------

def test_library_pdf_annotations_and_route_to_lab(tmp_path, monkeypatch):
    core, _subj = _make_app(tmp_path, monkeypatch)
    rid = "resource:test:doc:00001"
    a1 = core.library.add_annotation(rid, 2, "Revisar signo de la normal")
    a2 = core.library.add_annotation(rid, 5, "Fórmula de Snell")
    assert len(core.library.annotations(rid)) == 2
    assert len(core.library.annotations(rid, page=2)) == 1
    assert core.library.annotations(rid, page=2)[0]["text"] == "Revisar signo de la normal"
    assert core.library.delete_annotation(rid, a1["id"]) is True
    assert [x["id"] for x in core.library.annotations(rid)] == [a2["id"]]

    # Enrutado automático de apartados de examen a laboratorios
    r_phys = core.library.route_part_to_lab("Un cuerpo de 5 kg cae desde 20 m de altura. Calcula su velocidad al llegar al suelo.")
    assert r_phys["route"] == "learn/physics"
    r_math = core.library.route_part_to_lab("Deriva x^3 + 2x")
    assert r_math["route"] == "learn/math"


def test_library_bridge_manual_folder_color(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from academic_core.ui import qml_library, qml_nav

    _app = QApplication.instance() or QApplication([])
    core, subj = _make_app(tmp_path, monkeypatch)
    nav = qml_nav.Nav(core=core)
    bridge = qml_library.LibraryBridge(nav)
    assert bridge.setFolderColor(subj.stable_id, "#2563eb") is True
    assert bridge.dyes[subj.stable_id]["colors"][0].lower() == "#2563eb"
    assert bridge.dyes[subj.stable_id]["tone"] == "dark"
    assert bridge.setFolderColor(subj.stable_id, "no-es-un-color") is False


# -- Calendario y Asignaturas --------------------------------------------------------------

def test_calendar_cancel_and_move_single_class_and_pdf_import(tmp_path, monkeypatch):
    core, subj = _make_app(tmp_path, monkeypatch)
    # Serie de los lunes de octubre 2026
    core.series.add(
        stable_id="series:fis1:s:00001",
        subject_id=subj.stable_id,
        kind="teoria",
        weekday=1,
        start="10:00",
        end="12:00",
        first_day=date(2026, 10, 1),
        last_day=date(2026, 10, 31),
        interval_weeks=1,
        room="A1",
        day_type="",
    )
    sessions = core.school_calendar.sessions(date(2026, 10, 1), date(2026, 10, 31))
    assert len(sessions) == 4
    ref = sessions[0].ref

    # Anular solo el lunes 5 de octubre
    core.school_calendar.cancel_session(ref, date(2026, 10, 5), "Profesor de viaje")
    # Mover solo el lunes 19 de octubre al martes 20 de octubre 16:00-18:00 aula B2
    core.school_calendar.move_session(ref, date(2026, 10, 19), date(2026, 10, 20), "16:00", "18:00", "B2")

    after = core.school_calendar.sessions(date(2026, 10, 1), date(2026, 10, 31))
    by_day = {(x.day, x.state): x for x in after}
    assert (date(2026, 10, 5), "anulada") in by_day
    assert (date(2026, 10, 26), "si") in by_day
    assert (date(2026, 10, 19), "anulada") in by_day
    assert (date(2026, 10, 20), "si") in by_day
    assert by_day[(date(2026, 10, 20), "si")].series.room == "B2"
    assert by_day[(date(2026, 10, 20), "si")].series.start == "16:00"

    # Importar calendario escolar desde texto de PDF
    sample_pdf_text = (
        "Calendario académico 2026-2027\n"
        "Festivo local: 24 de septiembre de 2026\n"
        "Vacaciones de Navidad no lectivo del 23 de diciembre de 2026 al 7 de enero de 2027\n"
        "Periodo de exámenes finales: 11/01/2027 - 29/01/2027\n"
    )
    added = core.school_calendar.import_school_text(sample_pdf_text)
    assert len(added) == 3
    kinds = {p.kind for p in added}
    assert kinds == {"festivo", "no_lectivo", "examenes"}
    # Idempotencia: reimportar no duplica
    assert core.school_calendar.import_school_text(sample_pdf_text) == []


def test_study_hours_and_max_min_grade_formulas(tmp_path, monkeypatch):
    core, subj = _make_app(tmp_path, monkeypatch)

    # Registro de horas de estudio
    e1 = so.log_study_hours(core, subj.stable_id, "2,5", "Tema 1", date(2026, 10, 10))
    so.log_study_hours(core, subj.stable_id, "1.5", "Ejercicios", date(2026, 10, 11))
    assert so.total_study_hours(core, subj.stable_id) == Decimal("4.0")
    assert so.delete_study_log(core, subj.stable_id, e1["id"]) is True
    assert so.total_study_hours(core, subj.stable_id) == Decimal("1.5")

    # Fórmulas de nota con máx / mín (exacto en Decimal)
    so.set_grade_formula(core, subj.stable_id, "min(10, 0.3*Lab + 0.7*máx(P1, EF))")
    grade = so.compute_grade_formula(
        core,
        subj.stable_id,
        {"Lab": Decimal("9"), "P1": Decimal("4"), "EF": Decimal("8")},
    )
    assert grade == Decimal("8.30")

    # Seguridad: funciones arbitrarias se rechazan
    with pytest.raises(DomainError):
        EV.evaluate_grade_formula("__import__('os')", {})


# -- Proyectos: Guardar desde laboratorios -------------------------------------------------

def test_project_save_from_lab(tmp_path, monkeypatch):
    core, subj = _make_app(tmp_path, monkeypatch)
    proj = core.projects.create("Práctica de Óptica", subj.stable_id, "active")
    fid = core.projects.save_from_lab(
        proj.stable_id,
        "Física",
        "Dos lentes convergentes",
        "# Resultado\nTamaño imagen: 0,10 m\n",
    )
    assert fid > 0
    files = core.projects.repo.files(proj.stable_id)
    assert len(files) == 1
    assert files[0].caption == "Física: Dos lentes convergentes"
    assert "fisica" in files[0].tags
    # Idempotencia por SHA: guardar exactamente lo mismo devuelve el mismo id sin duplicar
    assert core.projects.save_from_lab(
        proj.stable_id,
        "Física",
        "Dos lentes convergentes",
        "# Resultado\nTamaño imagen: 0,10 m\n",
    ) == fid


def test_block2_qml_visual_controls_wired(tmp_path, monkeypatch):
    """Comprueba que los controles visuales QML del Bloque 2 existen en sus pantallas y los puentes responden."""
    pytest.importorskip("PySide6")
    from pathlib import Path
    from PySide6.QtWidgets import QApplication
    from academic_core.ui import qml_nav, qml_subjects, qml_projects

    _app = QApplication.instance() or QApplication([])
    core, subj = _make_app(tmp_path, monkeypatch)
    nav = qml_nav.Nav(core=core)
    nav.openSubject(subj.stable_id)
    sheet = qml_subjects.CourseBridge(nav)
    sheet.refresh()
    assert sheet.logStudyHours("2,5", "Óptica") is True
    assert sheet.totalStudyHours == "2,5"
    assert sheet.setGradeFormula("máx(0.4*P1 + 0.6*EF, EF)") is True
    assert sheet.gradeFormula == "máx(0.4*P1 + 0.6*EF, EF)"

    proj = core.projects.create("Proyecto Física", subj.stable_id, "active")
    board = qml_projects.ProjectsBridge(nav)
    assert board.saveFromLab(proj.stable_id, "physics", "Lente delgada", "f = 0,2 m") is True

    qml_dir = Path("src/academic_core/ui/qml")
    expected_objects = {
        "Library.qml": "folderColorPicker",
        "LibrarySide.qml": ("pdfAnnotations", "sendPartToLab"),
        "Calendar.qml": ("detailCancelSession", "detailMoveSession", "detailRestoreSession", "moveSessionDialog"),
        "CalendarSetup.qml": "importSchoolPdf",
        "SubjectSummary.qml": ("studyHoursCard", "logStudyHours"),
        "SubjectGrades.qml": ("gradeFormulaCard", "saveGradeFormula"),
        "SaveProjectButton.qml": "saveProjectDialog",
        "PhysResult.qml": "SaveProjectButton",
        "MathResult.qml": "SaveProjectButton",
        "BenchAnswers.qml": "SaveProjectButton",
    }
    for fname, tokens in expected_objects.items():
        src = (qml_dir / fname).read_text(encoding="utf-8")
        for tok in ((tokens,) if isinstance(tokens, str) else tokens):
            assert tok in src, f"{tok} ausente en {fname}"
