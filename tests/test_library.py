# SPDX-License-Identifier: MIT
"""UI-5: motor de la Biblioteca (clasificar, importar, apartados, intentos, buscar, preparar examen)."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QMarginsF  # noqa: E402
from PySide6.QtGui import QFont, QPainter, QPdfWriter  # noqa: E402
from test_qml_subjects import SID, core  # noqa: E402, F401 - fixture

from academic_core.application import error_notebook as EN  # noqa: E402
from academic_core.application.forms import FormError  # noqa: E402
from academic_core.application.library import DUPLICATE, NEW, PAIRED, PENDING, official_number  # noqa: E402
from academic_core.domain import library as L  # noqa: E402
from academic_core.domain.entities import DomainError  # noqa: E402

CALC = "subject:calcul"
EXAM_PAGES = ("ETSETB Senyals i Sistemes\nExamen final 9-1-2025\n1) Calcula la potència del senyal x(t).\n2) Troba la convolució de x i h.",
              "3) Freqüència de Nyquist del senyal mostrejat.")
SUBJECTS = [L.SubjectName(SID, "Senyals i Sistemes", "230913"), L.SubjectName(CALC, "Càlcul", "230903"),
            L.SubjectName("subject:dd", "Disseny Digital", "230911")]


def pdf(path, *pages):
    """Un PDF de verdad, con su texto."""
    writer = QPdfWriter(str(path))
    writer.setPageMargins(QMarginsF(20, 20, 20, 20))
    painter = QPainter(writer)
    painter.setFont(QFont("DejaVu Sans", 11))  # la de la app cambia «1)» por un signo propio
    for n, text in enumerate(pages):
        if n:
            writer.newPage()
        for row, line in enumerate(text.split("\n")):
            painter.drawText(0, 300 + 350 * row, line)
    painter.end()
    return path


@pytest.fixture
def folder(qapp, tmp_path):
    d = tmp_path / "bajadas"
    d.mkdir()
    pdf(d / "SiS_final_gen2025.pdf", *EXAM_PAGES)
    pdf(d / "SiS_final_gen2025_sol.pdf", "Solució\n1) Px = 32 W\n3) 16 kHz")
    pdf(d / "Calcul_problemes_tema2.pdf", "Problemes\n1) Deriva la funció.")
    (d / "IMG_2031.jpg").write_bytes(b"\xff\xd8\xff\x00foto")
    (d / "cosas.zip").write_bytes(b"PK\x03\x04")
    return d


@pytest.fixture
def filled(core, folder):
    lib = core.library
    lib.take(lib.propose(lib.files_in(folder)))
    return lib


def exam(lib) -> L.File:
    return next(f for f in lib.files(SID) if f.meta.exam == "final")


# -- clasificar ------------------------------------------------------------------------------------
def test_acronyms_that_contain_another_subjects():
    more = [*SUBJECTS, L.SubjectName("subject:si", "Sistemes Incrustats", "230916")]
    assert L.classify("SiS_final_gen2025.pdf", "", more).subject_id == SID
    assert L.classify("SiS2025 final.pdf", "", more).subject_id == SID
    assert L.classify("SI_final_gen2025.pdf", "", more).subject_id == "subject:si"


@pytest.mark.parametrize(("text", "expected"), [
    ("final 2024-25", ("2024-25", "")), ("Final_2024_2025_tardor", ("2024-25", "T")), ("QT24", ("2024-25", "T")),
    ("QP25", ("2024-25", "P")), ("gen2021", ("2020-21", "T")), ("juny 2021", ("2020-21", "P")),
    ("novembre de 2020", ("2020-21", "T")), ("9-1-2025", ("2024-25", "T")), ("23/12/2025", ("2025-26", "T")),
    ("control 24-25", ("2024-25", "")), ("control_2025", ("", "")), ("2024-26", ("", "")), ("99/99/2025", ("", "")),
    ("telefon 93-401-70-00", ("", "")), ("", ("", ""))])
def test_when(text, expected):
    assert L.when(text) == expected


@pytest.mark.parametrize(("name", "text", "subject", "category", "exam", "answers", "level"), [
    ("SiS_final_gen2021.pdf", "", SID, "examenes", "final", False, "media"),
    ("230913-final-QT24-sol.pdf", "", SID, "examenes", "final", True, "alta"),
    ("DD_problemes_tema2.pdf", "", "subject:dd", "problemas", "", False, "media"),
    ("control_2025.pdf", "Senyals i Sistemes", SID, "examenes", "parcial", False, "media"),
    ("Reavaluació QP25.pdf", "Càlcul", CALC, "examenes", "reav", False, "alta"),
    ("scan003.pdf", "Senyals i Sistemes. Examen final. 9-1-2025", SID, "examenes", "final", False, "media"),
    ("enunciat practica 3 Senyals i Sistemes.pdf", "", SID, "laboratorios", "", False, "alta"),
    ("guia docent 230903.pdf", "", CALC, "guia_docente", "", False, "alta"),
    ("IMG_2031.jpg", "", "", "", "", False, "baja"),
    ("Càlcul i Senyals i Sistemes.pdf", "", "", "", "", False, "baja"),
    ("consola.pdf", "", "", "", "", False, "baja")])
def test_classify(name, text, subject, category, exam, answers, level):
    g = L.classify(name, text, SUBJECTS)
    assert (g.subject_id, g.category, g.meta.exam, g.meta.answers, g.level) == (subject, category, exam, answers, level)


def test_classify_details():
    assert L.classify("DD_problemes_tema2.pdf", "", SUBJECTS).topic == 2
    assert L.classify("lab4_SiS.pdf", "", SUBJECTS).meta.practice == 4
    assert L.classify("wuolah-apuntes.pdf", "", SUBJECTS, CALC).meta.source == "Wuolah"
    assert L.classify("cualquiera.pdf", "", SUBJECTS, CALC).subject_id == CALC


@pytest.mark.parametrize("bad", [{"exam": "x"}, {"year": "2024-26"}, {"year": "24-25"}, {"term": "X"}, {"practice": -1}, {"solution_by": "yo"}])
def test_bad_meta(bad):
    with pytest.raises(DomainError):
        L.Meta(**bad)


@pytest.mark.parametrize("bad", [{"number": " "}, {"points": Decimal(-1)}, {"points": Decimal("NaN")}, {"margin": Decimal(51)}, {"page": -1}])
def test_bad_question(bad):
    with pytest.raises(DomainError):
        L.Question(**{"number": "1", **bad})


# -- importar ------------------------------------------------------------------------------------------
def test_propose_says_what_each_file_is_and_saves_nothing(core, folder):
    lib = core.library
    found = lib.propose(lib.files_in(folder))
    assert dict(zip([p.name for p in found], lib.status(found))) == {
        "Calcul_problemes_tema2.pdf": NEW, "IMG_2031.jpg": PENDING, "SiS_final_gen2025.pdf": NEW,
        "SiS_final_gen2025_sol.pdf": PAIRED, "cosas.zip": PENDING}
    assert next(p for p in found if p.name == "cosas.zip").error == ".zip dañado o no seguro"
    assert lib.files() == [] and core.records.all_ids() == []


def test_zip_files(core, tmp_path):
    """Los admite el motor: uno bueno se propone, y lo que no se admite se dice."""
    with zipfile.ZipFile(tmp_path / "Calcul_practica3.zip", "w") as z:
        z.writestr("memoria.txt", "Pràctica 3")
    (tmp_path / "programa.exe").write_bytes(b"MZ")
    good, bad = core.library.propose([tmp_path / "Calcul_practica3.zip", tmp_path / "programa.exe"])
    assert good.error == "" and good.guess.subject_id and bad.error == "tipo de archivo no admitido"


def test_take(core, filled, folder):
    f = exam(filled)
    assert (f.label, f.meta.year, f.meta.term, f.title) == ("Final 24-25", "2024-25", "T", "Final")
    assert filled.file(SID, f.meta.solution).filename == "SiS_final_gen2025_sol.pdf"
    assert len(filled.files(SID)) == 1 and len(filled.files()) == 2  # la solución no sale suelta
    again = filled.propose(filled.files_in(folder))
    assert filled.status(again).count(DUPLICATE) == 3
    assert filled.take(again).added == 0 and len(filled.repo.files()) == 3
    assert filled.content(f.resource_id) == (folder / "SiS_final_gen2025.pdf").read_bytes()


def test_the_solution_can_come_first(core, folder):
    lib = core.library
    for name in ("SiS_final_gen2025_sol.pdf", "SiS_final_gen2025.pdf"):
        lib.take(lib.propose([folder / name]))
    assert len(lib.files(SID)) == 1 and exam(lib).meta.solution


def test_same_file_twice_in_one_import(core, folder, tmp_path):
    other = tmp_path / "copia_SiS_final_gen2025.pdf"
    other.write_bytes((folder / "SiS_final_gen2025.pdf").read_bytes())
    found = core.library.propose([folder / "SiS_final_gen2025.pdf", other])
    assert core.library.status(found) == [NEW, DUPLICATE]
    assert core.library.take(found).added == 1


def test_a_changed_file_is_a_new_version_and_keeps_its_data(core, filled, folder):
    f = exam(filled)
    filled.rename(SID, f.resource_id, "Mi final")
    pdf(folder / "SiS_final_gen2025.pdf", "Senyals i Sistemes\nversió corregida")
    filled.take(filled.propose([folder / "SiS_final_gen2025.pdf"]))
    now = filled.file(SID, f.resource_id)
    assert now.title == "Mi final" and "corregida" in filled.pages(f.resource_id)[0][1] and len(filled.files(SID)) == 1


def test_missing_folder_file_and_damaged_pdf(core, tmp_path):
    bad = tmp_path / "SiS_final_gen2025.pdf"
    bad.write_bytes(b"%PDF-1.4 roto")
    found = core.library.propose([tmp_path / "no.pdf", bad])
    assert found[0].error == "no se pudo leer" and found[1].error == ""
    assert core.library.take(found).added == 1  # se guarda, aunque no se pueda leer
    assert core.library.pages(exam(core.library).resource_id) == []


# -- cambiar --------------------------------------------------------------------------------------------
def test_move_to_another_subject_takes_everything(core, filled):
    f = exam(filled)
    filled.set_questions(SID, f.resource_id, [L.Question("1", "a", Decimal(10), topic="topic:x")])
    filled.grade(SID, f.resource_id, {"1": Decimal(7)})
    with pytest.raises(FormError, match="solución"):
        filled.move(SID, f.resource_id, subject=CALC)
    filled.link_solution(SID, f.resource_id, "")
    filled.move(SID, f.resource_id, subject=CALC, tab=L.PROBLEMS)
    now = filled.file(CALC, f.resource_id)
    assert now.tab == L.PROBLEMS and now.mark == 7 and now.questions[0].topic == ""
    assert f.resource_id not in {x.resource_id for x in filled.files(SID)}


def test_place_and_remove(core, filled, tmp_path):
    for n in (1, 2, 3):
        filled.take(filled.propose([pdf(tmp_path / f"apunts {n}.pdf", str(n))], CALC))
    notes = [f.resource_id for f in filled.files(CALC) if f.tab == L.NOTES]
    filled.place(CALC, notes[2], notes[0])
    assert [f.resource_id for f in filled.files(CALC) if f.tab == L.NOTES] == [notes[2], notes[0], notes[1]]
    other = next(f for f in filled.files(CALC) if f.tab == L.PROBLEMS)
    filled.place(CALC, notes[0], other.resource_id)  # de otra pestaña: nada
    filled.remove(CALC, notes[2])
    assert notes[2] not in {f.resource_id for f in filled.files(CALC)}
    with pytest.raises(FormError):
        filled.file(CALC, notes[2])


def test_removing_the_solution_unlinks_it(core, filled):
    f = exam(filled)
    filled.remove(SID, f.meta.solution)
    assert exam(filled).meta.solution == ""
    with pytest.raises(FormError):
        filled.link_solution(SID, f.resource_id, f.resource_id)


def test_errata_and_bad_changes(core, filled):
    rid = exam(filled).resource_id
    filled.add_erratum(SID, rid, " Falta un 2 ")
    assert [e.text for e in exam(filled).errata] == ["Falta un 2"]
    filled.remove_erratum(SID, rid, 0)
    assert exam(filled).errata == ()
    for call in (lambda: filled.rename(SID, rid, " "), lambda: filled.change(SID, rid, year="25"), lambda: filled.add_erratum(SID, rid, "")):
        with pytest.raises(FormError):
            call()


# -- apartados e intentos -----------------------------------------------------------------------------------
def test_questions_are_read_from_the_pdf(core, filled):
    found = filled.read_questions(exam(filled).resource_id)
    assert [(q.number, q.page) for q in found] == [("1", 1), ("2", 1), ("3", 2)] and "convoluci" in found[1].text
    assert exam(filled).questions == ()  # solo propone


def test_questions_from_a_scan(core, tmp_path):
    core.library.take(core.library.propose([pdf(tmp_path / "SiS_final_gen2025.pdf", "")]))
    with pytest.raises(FormError, match="escaneado"):
        core.library.read_questions(exam(core.library).resource_id)


def test_grade(core, filled):
    rid = exam(filled).resource_id
    qs = [L.Question("1", points=Decimal(4)), L.Question("2", points=Decimal(6))]
    filled.set_questions(SID, rid, qs)
    assert filled.grade(SID, rid, {"1": Decimal("2.5"), "2": Decimal(4)}, 90) == Decimal("6.5")
    filled.grade(SID, rid, {"1": Decimal(4)}, seen=True)
    f = exam(filled)
    assert f.mark == 4 and [a.minutes for a in f.attempts] == [None, 90] and f.attempts[0].seen
    for bad in ({}, {"1": Decimal(5)}, {"1": Decimal(-1)}, {"9": Decimal(1)}):
        with pytest.raises(FormError):
            filled.grade(SID, rid, bad)
    with pytest.raises(FormError, match="mismo número"):
        filled.set_questions(SID, rid, [qs[0], qs[0]])
    with pytest.raises(FormError, match="desconocida"):
        filled.set_questions(SID, rid, [replace(qs[0], tool="x")])


@pytest.mark.parametrize(("text", "expected"), [("32 W", {"value": "32", "unit": "W"}), ("-0,8", {"value": "-0.8", "unit": ""}),
                                                ("LTI; causal", None), ("", None), ("h(t) = 2sinc(t)", None)])
def test_official_number(text, expected):
    assert official_number(text) == expected


def test_answers_go_to_the_notebook_with_the_official_solution(core, filled):
    rid = exam(filled).resource_id
    topic = core.academic.topics_of(SID)
    filled.set_questions(SID, rid, [L.Question("1", "Potència", official="32 W"), L.Question("2", "LTI?", official="Sí, es LTI")])
    assert filled.answer(SID, rid, "1", "16 W").ok is False
    assert filled.answer(SID, rid, "1", "16").ok is None and filled.answer(SID, rid, "1", "").ok is None  # no cuentan
    assert filled.answer(SID, rid, "2", "3").ok is None and filled.answer(SID, rid, "7", "3").ok is None
    (m,) = core.error_notebook.all()
    assert (m.origin, m.correct_from, m.given, m.type) == (EN.LIBRARY, "solución oficial", "16 W", "Factor 2")
    assert m.place == "Final 24-25 · apartado 1" and m.concept == EN.NO_CONCEPT and m.correct.startswith("32 W") and not topic
    assert core.error_notebook.check(m, {"value": "32,2 W"}).ok  # el 1 % de margen
    assert core.error_notebook.all()[0].review.hits == 1
    filled.remove(SID, rid)
    assert len(core.error_notebook.all()) == 1  # el fallo no se pierde con el archivo


def test_answers_of_a_mate_say_so(core, filled):
    f = exam(filled)
    filled.link_solution(SID, f.resource_id, f.meta.solution, L.MATE)
    filled.set_questions(SID, f.resource_id, [L.Question("1", official="0", margin=Decimal(0))])
    assert filled.answer(SID, f.resource_id, "1", "0").ok and core.error_notebook.all() == []
    filled.answer(SID, f.resource_id, "1", "1")
    assert core.error_notebook.all()[0].correct_from == "solución de un compañero"


# -- buscar y preparar -----------------------------------------------------------------------------------------
def test_search(core, filled):
    hits = filled.search("nyquist")
    assert [(h.file.subject_id, h.where, h.page) for h in hits] == [(SID, "página 2", 2)] and "»Nyquist«" in hits[0].snippet
    assert filled.search("convolucio")[0].page == 1 and filled.search("convoluc")  # sin acentos y a medias
    assert filled.search("16 khz")[0].where == "solución · página 1"
    assert filled.search("final 24")[0].where == "nombre"
    assert filled.search("nyquist", CALC) == [] and filled.search("n") == [] and filled.search('"* OR') == []


def test_search_in_what_was_imported_before(core, folder):
    rid = core.ingest.import_file(folder / "SiS_final_gen2025.pdf", subject_id=SID).stable_id
    core.material.link(SID, rid, category="examenes", filename="viejo.pdf")
    assert core.library.search("nyquist")[0].page == 2


def test_prepare(core, filled):
    today = date.today()
    assert filled.next_exam(SID, today) is None
    core.calendar.create_task("Examen final", today + timedelta(days=9), subject_id=SID, kind="examen_final")
    found = filled.next_exam(SID, today)
    assert (found.exam, [f.label for f in found.files]) == ("final", ["Final 24-25"])
    rid = exam(filled).resource_id
    filled.set_questions(SID, rid, [L.Question("1", "Potència", topic="topic:a"), L.Question("2", "potencia", topic="topic:a"),
                                    L.Question("3", "Otra", topic="topic:a"), L.Question("4", topic="topic:b")])
    exams = filled.files(SID)
    assert L.frequency(exams) == (1, {"topic:a": 1, "topic:b": 1})
    assert [(t, len(g)) for t, g in L.repeated(exams, "topic:a")] == [("Potència", 2), ("Otra", 1)]
    assert L.repeated(exams, "topic:b")[0][0] == "Ej. 4"
    filled.change(SID, rid, old=True)
    assert L.frequency(filled.files(SID)) == (0, {}) and filled.next_exam(SID, today).files == ()
