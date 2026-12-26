# SPDX-License-Identifier: MIT
"""UI-26: captura una ruta QML y la de la maqueta al mismo tamaño y las deja juntas.

    python tools/ui_compara.py labs eng --out capturas [--chrome RUTA]

Izquierda la maqueta, derecha la app. No decide si son iguales: es para mirarlas. Usa una carpeta
de datos temporal con el plan de la maqueta y una asignatura rellena; no toca los datos del usuario.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
SIZES = ((1440, 900), (800, 900))
RECENT = ("engineering/circuits", "engineering/signals", "learn/math")


def find_chrome() -> str | None:
    names = ("chrome", "google-chrome", "chromium", "msedge")
    places = [Path(os.environ.get(v, "")) / p for v in ("PROGRAMFILES", "PROGRAMFILES(X86)")
              for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    return next((w for n in names if (w := shutil.which(n))), None) or next(
        (str(p) for p in places if p.is_file()), None)


def shoot_mockup(chrome: str, route: str, width: int, height: int, out: Path, profile: str, searching: str = "") -> None:
    root = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    url = (ROOT / "docs/ux/maqueta/proto.html").as_uri() + f"#{route}"
    if searching:  # la maqueta la abre con una función; se hace en una copia
        page = profile + "-paleta.html"
        Path(page).write_text((ROOT / "docs/ux/maqueta/proto.html").read_text(encoding="utf-8")
                              + f"<script>setTimeout(()=>{{nxPalOpen();const i=document.getElementById('nxpq');i.value={json.dumps(searching.strip())};i.oninput()}},300)</script>", encoding="utf-8")
        url = Path(page).as_uri() + f"#{route}"
    subprocess.run([chrome, "--headless", *root, "--hide-scrollbars", f"--user-data-dir={profile}",
                    f"--window-size={width},{height}", *(["--virtual-time-budget=2000"] if searching else []), f"--screenshot={out}", url],
                   check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mockup_plan() -> tuple[list, dict]:
    """El plan y las notas de ejemplo de la maqueta, leídos de ella."""
    text = (ROOT / "docs/ux/maqueta/proto.html").read_text(encoding="utf-8")
    block = text[text.index("const PLAN=["):]
    plan = re.findall(r"\['(\w+)',[\"'](.+?)[\"'],(\d+),([\d.]+),'(ob|op|tfg)'\]", block[:block.index("];")])
    states = dict((code, (state, grade)) for code, state, grade in
                  re.findall(r"'(\d+)':\['(sup|cur)'(?:,([\d.]+))?", text[text.index("const EXP={"):][:900]))
    return plan, states


def sample_app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import state_store
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    svc = app.svc
    degree = svc.create_degree(svc.create_university("ETSETB").stable_id, "GREELEC")
    year = svc.create_year(degree.stable_id, "2026-27")
    terms = [svc.create_term(year.stable_id, f"Q{i}", "cuatrimestre", i).stable_id for i in (1, 2)]
    plan, states = mockup_plan()
    for code, name, quarter, ects, kind in plan:
        quarter = int(quarter)
        subject = svc.create_subject(name, terms[(quarter + 1) % 2], code=code, credits=float(ects),
                                     course=(quarter + 1) // 2,
                                     kind={"ob": "obligatoria", "op": "optativa", "tfg": "tfg"}[kind])
        state, grade = states.get(code, ("pen", ""))
        subject.state = {"sup": "superada", "cur": "cursando", "pen": "pendiente"}[state]
        subject.final_grade = grade or None
        svc.update_subject(subject)
    app.plans.set_degree_plan("240")
    sample_subject(app)
    sample_calendar(app)
    sample_projects(app)
    sample_errors(app)
    sample_library(app)
    sample_practice(app)
    for days, route in reversed(list(enumerate(RECENT, 1))):
        at = datetime.now(timezone.utc) - timedelta(days=days, minutes=5)
        state_store.push_recent_route(route, route, at.isoformat())
    sample_home(app)
    return app


def sample_home(app) -> None:
    """Lo que se habría abierto hoy: el nombre, una asignatura, un archivo y un proyecto."""
    from academic_core.application import home
    now = datetime.now(timezone.utc)
    home.set_name(app, "Dani")
    app.search_history.record_recent("asignatura", "subject:senyals-i-sistemes", "Senyals i Sistemes",
                                     "learn/subject/summary", (now - timedelta(hours=1)).isoformat())
    if files := app.library.files("subject:senyals-i-sistemes"):
        app.material.record_reading(files[0].resource_id, page=3, when=(now - timedelta(minutes=12)).isoformat())
    if projects := app.projects.all():
        home.project_opened(app, projects[0].stable_id, now - timedelta(hours=3))


def sample_calendar(app) -> None:
    """La semana de la maqueta (7–13 dic 2026) puesta en la semana de hoy."""
    monday = date.today() - timedelta(days=date.today().weekday())
    ids = {"ca": "subject:calcul", "ci": "subject:dispositius-electronics", "fi": "subject:disseny-digital",
           "se": "subject:senyals-i-sistemes"}
    kinds = {"T": "teoria", "P": "problemas", "L": "laboratorio"}
    for day, start, end, who, kind, room, only in (
            (1, 8, 10, "ca", "T", "A1-101", ""), (1, 10, 12, "ci", "T", "A1-203", ""),
            (3, 10, 12, "ci", "T", "A1-203", ""), (4, 15, 17, "ci", "L", "C4-S102", "B"),
            (4, 15, 17, "fi", "L", "C3-Lab", "A"), (4, 8, 10, "ca", "P", "A1-101", ""),
            (5, 10, 12, "ca", "T", "A1-101", ""), (2, 10, 12, "fi", "T", "A2-102", ""),
            (3, 12, 14, "fi", "P", "A2-102", ""), (5, 8, 10, "fi", "T", "A2-102", ""),
            (2, 12, 14, "se", "T", "A1-105", ""), (5, 15, 17, "se", "L", "C5-L2", "A")):
        app.calendar.add_series(ids[who], kinds[kind], day, f"{start:02d}:00", f"{end:02d}:00",
                                monday - timedelta(weeks=12), monday + timedelta(weeks=2), room=room, day_type=only)
    for term in app.academic.all_terms():
        first = monday + timedelta(weeks=-12 if term.index == 1 else 10)
        app.academic.add_term(replace(term, start=first, end=first + timedelta(weeks=14, days=2)))
    app.school_calendar.add_period("no_lectivo", "No lectivo", monday, monday)
    app.school_calendar.add_period("festivo", "Inmaculada", monday + timedelta(days=1), monday + timedelta(days=1))
    for week in range(-3, 2):
        for n, kind in enumerate("ABAAB"):
            app.school_calendar.set_day_type(monday + timedelta(days=7 * week + n), kind)
    for title, n, who, kind, start, end, room in (
            ("Tutoría", 2, "ci", "tutoria", "11:00", "12:00", "D4-208"),
            ("Laboratorio 3 · Óptica", 2, "fi", "entrega", "15:00", "17:00", "C3-Lab"),
            ("Entrega P3 · Teoremas de red", 0, "ci", "entrega", "", "", ""),
            ("Cuestionario 3", 3, "se", "tarea_general", "", "", ""),
            ("Cuestionario 4 · Fasores", 4, "ci", "tarea_general", "", "", "")):
        app.calendar.create_task(title, monday + timedelta(days=n), subject_id=ids[who], kind=kind,
                                 start=start, end=end, room=room)


#: conceptos de la guía docente, como en la maqueta (SST_BLK)
CONCEPTS = (
    ("Caracterització de senyals en temps continu i discret", "Sistemes lineals i invariants", "Convolució"),
    ("Transformada de Fourier i transformada Z", "Resposta freqüencial i funció de transferència (zeros i pols)", "Resposta en règim permanent",
     "Modulació", "Enfinestrament", "Filtratge"),
    ("Caracterització en sèrie de Fourier de senyals periòdics", "Transformada de senyals periòdics", "Potència mitjana", "Mostratge",
     "Teorema de mostratge", "Mostratge ideal", "Mostratge real", "Conversors AD i DA"),
    ("Transformada discreta de Fourier", "Relació amb la transformada de senyals analògics mostrejats", "Aplicacions", "Anàlisi espectral i correlació"))


def sample_subject(app) -> str:
    """Senyals i Sistemes con lo que enseña la ficha de la maqueta."""
    from academic_core.domain.entities import SubjectStaff
    sid = "subject:senyals-i-sistemes"
    today = date.today()
    for title, kind, days, start, end, room in (
            ("Problemas bloque 3", "tarea_general", 8, "", "", ""),
            ("Lab 4 · DFT i espectre", "entrega", 12, "15:00", "17:00", "C5-L2"),
            ("Examen final", "examen_final", 32, "", "", "")):
        app.calendar.create_task(title, today + timedelta(days=days), subject_id=sid, kind=kind,
                                 start=start, end=end, room=room)
    for i, (title, state) in enumerate((
            ("Senyals i sistemes en el domini del temps", "dominado"),
            ("Senyals i sistemes en el domini transformat", "flojo"),
            ("Senyals periòdics i mostratge", "no_visto"),
            ("Transformada discreta de Fourier, correlació i espectre", "no_visto")), 1):
        app.svc.create_topic(sid, f"{i:02d}", title, " · ".join(CONCEPTS[i - 1]))
        app.plans.rate_topic(sid, title, state, today)
    scheme = app.evaluation.save_parts(sid, [
        {"name": "Control a mig curs", "weight": "30"}, {"name": "Laboratorio", "weight": "10", "count": "4"},
        {"name": "Examen final", "weight": "60"}])
    marks = [c.stable_id for c in scheme.all_components()]
    app.evaluation.set_score(marks[0], "6.4")
    for block in scheme.blocks:
        for component, mark in zip(block.members(), ("8.5", "7.5")):
            app.evaluation.set_score(component.stable_id, mark)
    for name, role, groups in (("Francesc Molina Oliveras", "tu grupo", "G12"),
                               ("Francisco Vallverdú Bayés", "responsable", "G11–13")):
        person = app.svc.create_professor(name)
        app.academic.attach_staff(SubjectStaff(sid, person.stable_id, role, groups))
    for name, url in (("Atenea", "https://atenea.upc.edu/"), ("Wuolah", "https://wuolah.com/")):
        app.material.add_external_resource(sid, name, url)
    return sid


def sample_projects(app) -> None:
    """Los proyectos de la maqueta (NXP), con circuitos de verdad guardados versión a versión."""
    from academic_core.domain.circuits.circuit import Circuit
    subjects = {s.code: s.stable_id for s in app.academic.all_subjects()}
    today, s = date.today(), app.projects
    rcpa = "V1 in 0 1V\nC1 in out {}\nR1 out 0 10kohm"
    noinv = "V1 in 0 1V\nR1 n 0 1kohm\nR2 n out {}\nR3 out 0 10kohm"
    bjt = "V1 vcc 0 12V\nR1 vcc b 47kohm\nR2 b 0 10kohm\nR3 vcc c 2.2kohm\nR4 e 0 {}"
    wheat = "V1 a 0 10V\nR1 a b 1kohm\nR2 b 0 2kohm\nR3 a c 1.5kohm\nR4 c 0 2.5kohm\nR5 b c 500ohm"
    report = "# Informe práctica 2 (borrador)\n\nEtapa paso alto RC: f_c = 159 Hz.\n"
    exercise = json.dumps({"digest": "d", "correccion_digest": "c", "plantilla": "diodo", "nivel": 1,
                           "veredicto": "mal", "puntos": "0", "total": "1", "errores": ["modelo"],
                           "pasos_fallados": ["Ecuación del diodo"]})
    plans = (
        ("Práctica 2 · Filtro paso alto y amplificador", "Práctica 2 · filtro", "230920", "active", "15", "", 7,
         "Etapa RC paso alto seguida de un amplificador no inversor ×10: diseñar, simular, montar y medir. El informe se entrega en Atenea.",
         (("Diseño y cálculo", 1), ("Simulación", 1), ("Montaje y medidas", 0), ("Informe", 0)), "🔌", 0,
         (("Etapa paso alto RC", (("primer diseño", rcpa.format("47nF")), ("f_c ≈ 160 Hz", rcpa.format("100nF")))),
          ("Amplificador no inversor ×10", (("ganancia ×5", noinv.format("4kohm")), ("ganancia ×10", noinv.format("9kohm"))))),
         (("informe", report, "Informe práctica 2 · borrador"),)),
        ("Polarización del BJT y recta de carga del diodo", "BJT y diodo", "230910", "active", "10", "", 11,
         "Punto de trabajo de un BJT polarizado por divisor y de un diodo con modelo exponencial; comparar con la aproximación de 0,7 V.",
         (("Punto Q del diodo", 1), ("Punto Q del BJT", 0), ("Ganancia a 1 kHz", 0)), "💡", 1,
         (("Polarización por divisor", (("RE = 470 Ω", bjt.format("470ohm")), ("RE = 1 kΩ", bjt.format("1kohm")))),),
         (("ejercicio", exercise, "Ejercicio corregido · punto Q del diodo"),)),
        ("Puente de Wheatstone con galga extensométrica", "Puente de Wheatstone", "230920", "planned", "15", "", None,
         "Medir la deformación con una galga en un puente de Wheatstone: sensibilidad, Thévenin entre b y c y no linealidad.",
         (("Cálculo del puente", 0), ("Simulación", 0), ("Medidas", 0), ("Informe", 0)), "📐", 2,
         (("Puente de Wheatstone", (("primer diseño", wheat),)),), ()),
        ("Práctica 3 SiS · reverberador", "P3 SiS", "230913", "graded", "2.5", "8.5", None,
         "Sistema y[n] = x[n] + 0,8·y[n−50]: polos, respuesta al impulso, respuesta en frecuencia y cancelador.",
         (("Polos y ceros", 1), ("h[n]", 1), ("H(f)", 1), ("Cancelador", 1)), "🔊", 3, (),
         (("informe", report.replace("2", "3"), "Informe P3 (entregado)"),)))
    with tempfile.TemporaryDirectory() as tmp:
        for title, short, code, state, weight, score, days, text, steps, icon, color, circuits, items in plans:
            pid = s.create(title, subjects[code], state).stable_id
            due = (today + timedelta(days=days)).isoformat() if days else ""
            s.update(pid, title=title, subject_id=subjects[code], state=state, short=short, description=text, due=due,
                     weight=weight, score=score, today=today)
            s.set_details(pid, icon=icon, color=color, members=("Daniel", "Miquel"))
            for step, done in steps:
                s.add_milestone(pid, step)
                s.finish_milestone(pid, step, bool(done))
            if circuits:
                app.engineering.create_project(short, subjects[code])
                s.link_lab(pid, "circuits", short)
            for name, versions in circuits:
                for label, netlist in versions:
                    app.engineering.save_circuit(short, Circuit.from_netlist(netlist, name))
                    app.engineering.snapshot_circuit(short, name, label)
            for kind, content, name in items:
                (Path(tmp) / "x.md").write_text(content, encoding="utf-8")
                s.attach(pid, kind, Path(tmp) / "x.md", name)
            if code != "230920" or state != "active":
                continue
            s.set_notes(pid, "C1 real medido con el LCR: 98 nF.")
            s.add_link(pid, "https://atenea.upc.edu/")
            for task, state_, priority, day, who in (
                    ("Calcular fc teórica y ganancia del no inversor", "done", "alta", 0, "Daniel"),
                    ("Medir el Bode (20 Hz – 20 kHz)", "done", "alta", 3, "Miquel"),
                    ("Pasar las medidas a dB y superponer con la teoría", "doing", "media", 5, "Daniel"),
                    ("Redactar la comparación teoría–medida", "todo", "alta", 6, "Daniel"),
                    ("Repetir la medida a 5 kHz (salió ruidosa)", "todo", "baja", None, "Miquel")):
                when = (today + timedelta(days=day)).isoformat() if day is not None else ""
                s.change_task(s.add_task(pid, task, priority, when, who, today), state=state_)
            s.apply_template(pid)
            for n in range(3):
                s.edit_check(pid, n, done=True)
            for name, content, caption in sample_files():
                (Path(tmp) / name).write_bytes(content)
                n = s.add_file(pid, Path(tmp) / name)
                s.edit_file(pid, n, caption=caption, tags=("medida",))


def sample_errors(app) -> None:
    """Los fallos de la maqueta (NXE) que la app puede tener, contestados mal en Practicar y en Circuitos."""
    from decimal import Decimal

    from academic_core.domain import question_bank as QB
    from academic_core.domain.planning import StudyConcept
    sis, ana = "senyals-i-sistemes", next(s.stable_id for s in app.academic.all_subjects() if s.code == "230905").split(":")[1]
    questions = (
        (sis, "Respuesta en frecuencia", "Reverberador y[n] = x[n] + 0,8·y[n−50]. ¿Cuánto vale H(0)?", "numeric", {"value": "5", "tolerance": "0.025"}, {"value": "1.8"}),
        (sis, "Sistema inverso", "Cancelador del eco: y[n] = x[n] + B·x[n−n₀]. ¿Cuánto vale B?", "numeric", {"value": "-0.8", "tolerance": "0.001"}, {"value": "0.8"}),
        (sis, "Potencia y Parseval", "X(f) = 4δ(f − f₀) + 4δ(f + f₀). ¿Potencia de x(t)?", "numeric", {"value": "32", "tolerance": "0.16"}, {"value": "16"}),
        (sis, "Autocorrelación", "¿Cuántas muestras tiene el soporte de r_y[n]?", "numeric", {"value": "29"}, {"value": "28"}),
        (sis, "Estabilidad", "El reverberador, ¿es estable?", "multiple_choice", {"options": ["estable", "inestable"], "correct": [0]}, {"selected": [1]}),
        (ana, "Equivalente de Thévenin", "Tensión de Thévenin vista desde los terminales a–b.", "numeric", {"value": "4.545", "unit": "V", "tolerance": "0.022"}, {"value": "4.545", "unit": "mV"}))
    for slug, title in ((sis, "Final SiS · 9-1-2025"), (ana, "Circuitos I · T2")):
        mine = [q for q in questions if q[0] == slug]
        for n, q in enumerate(mine, 1):
            app.personal.add_concept(StudyConcept(f"concept:{slug}:c:{n + 500:05d}", f"subject:{slug}", q[1]))
        app.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id=f"bank:{slug}", title=title, content_version=1, questions=tuple(
            QB.Question(question_id=f"question:{slug}:q:{n:05d}", statement=q[2], qtype=q[3], answer_spec=q[4], owner_slug=slug,
                        concepts=[f"concept:{slug}:c:{n + 500:05d}"]) for n, q in enumerate(mine, 1)))))
        attempt = app.practice.start_attempt([f"question:{slug}:q:{n:05d}" for n in range(1, len(mine) + 1)], f"subject:{slug}")
        app.practice.submit(attempt, {f"question:{slug}:q:{n:05d}": q[5] for n, q in enumerate(mine, 1)})
    raw = app.circuit_exercises.siguiente("alumno", "diodo-estados")["ejercicio"]
    right = {s["id"]: s["esperado"] for s in app.circuit_exercises.corrige(raw, {})["por_paso"]}
    value, unit = right["i"].split()
    app.circuit_exercises.corrige_auto("alumno", raw, {"estados": right["estados"], "i": f"{Decimal(value) * 2} {unit}"})


def sample_library(app) -> None:
    """Archivos con los nombres de la maqueta (LIB): PDF pequeños de verdad, importados y clasificados por la app."""
    from decimal import Decimal

    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QFont, QPainter, QPdfWriter

    from academic_core.application import subject_overview as so
    from academic_core.domain import library as L

    lib, sis = app.library, "subject:senyals-i-sistemes"
    ask = ("1) Reverberador y[n] = x[n] + 0,8·y[n−50]. Calcula H(0).", "2) Señal periódica con X(f) = 4δ(f−f₀) + 4δ(f+f₀).",
           "3) Muestreo a 16 kHz: frecuencia de Nyquist.", "4) DFT de N = 1000 muestras: resolución.")
    files = (("SiS_final_gen2026", ask), ("SiS_final_gen2026_sol", ("1) 5", "2) 32 W")), ("SiS_final_gen2025", ask),
             ("SiS_final_gen2025_sol", ("1) 5",)), ("SiS_final_gen2024", ask), ("SiS_control_nov2025", ask[:2]),
             ("SiS_apunts_tema2 Fourier i Z", ("Apunts: transformada de Fourier.",)), ("SiS_apunts_tema1 Resumen convolucion", ("Apunts: convolució.",)),
             ("SiS_problemes_tema1", ("Problemes",)), ("SiS_problemes_tema3", ("Problemes",)), ("SiS_practica4 DFT", ("Pràctica 4",)),
             ("Disseny_Digital_final_gen2026", ("Examen final",)), ("Calcul_problemes_tema2", ("Problemes",)))
    with tempfile.TemporaryDirectory() as tmp:
        for name, lines in files:
            writer = QPdfWriter(str(Path(tmp) / f"{name}.pdf"))
            writer.setPageMargins(QMarginsF(20, 20, 20, 20))
            page = QPainter(writer)
            page.setFont(QFont("DejaVu Sans", 11))
            for row, line in enumerate((name.replace("_", " "), *lines)):
                page.drawText(0, 300 + 400 * row, line)
            page.end()
        lib.take(lib.propose(lib.files_in(tmp)))
    topics = [t["id"] for t in so.topics(app, sis)]
    official = ("5", "32 W", "16 kHz", "")
    for f in lib.files(sis):
        if f.tab == L.EXAMS and f.meta.exam and not f.meta.answers:
            lib.set_questions(sis, f.resource_id, [
                replace(q, points=Decimal("2.5"), topic=topics[n % len(topics)], official=official[n % 4], tool="signals")
                for n, q in enumerate(lib.read_questions(f.resource_id))])
            lib.change(sis, f.resource_id, source="Atenea", favourite=f.meta.year == "2024-25")
            if f.meta.year == "2024-25":
                lib.grade(sis, f.resource_id, {q.number: Decimal(2) for q in lib.file(sis, f.resource_id).questions}, 110, False)


def sample_practice(app) -> None:
    """Una colección como la de la maqueta (EXS), con respuesta de verdad, y unos cuantos ejercicios ya hechos."""
    from academic_core.application import exercise_catalogue as X
    from academic_core.domain import question_bank as QB
    from academic_core.domain.planning import StudyConcept
    sid, slug, owner = "subject:senyals-i-sistemes", "senyals-i-sistemes", "sis-coleccion"
    topics = app.catalogue.topics(sid)

    def number(value, tolerance="0", unit=""):
        return "numeric", {"value": value, "tolerance": tolerance, **({"unit": unit} if unit else {})}

    def test(right, *options):
        return "multiple_choice", {"options": list(options), "correct": [right]}
    rows = (  # tema, concepto, enunciado, dificultad, min, respuesta, hecho (True bien, False mal)
        (0, 0, "Periode de x[n] = cos(πn/4), en mostres", "easy", 10, number("8"), True),
        (0, 0, "Simetria de x[n] = n²", "easy", 5, test(0, "parell", "senar"), None),
        (0, 1, "Lineal, invariant i causal: y[n] = x[n] − x[n−1]", "easy", 8, test(0, "les tres", "només lineal", "només causal"), False),
        (0, 2, "Siendo x[n] = u[n] − u[n−4] y h[n] = (0,5)ⁿ u[n], calcula (x∗h)[2]", "medium", 15, number("1.75", "0.00875"), None),
        (0, 2, "Llargada de la convolució de dues seqüències de 4 i 6 mostres", "medium", 12, number("9"), True),
        (1, 0, "Transformada Z de u[n] avaluada a z = 2", "medium", 15, number("2"), False),
        (1, 1, "|H(e^jω)| a ω = 0 de y[n] = x[n] + 0,9·y[n−1]", "hard", 20, number("10", "0.05"), None),
        (1, 4, "Finestra de Hamming vs rectangular: qui té el lòbul principal més ample?", "medium", 8, test(0, "Hamming", "rectangular"), None),
        (2, 2, "Potència mitjana de 2·cos(2πf₀t)", "easy", 8, number("2"), None),
        (2, 4, "Aliasing: a quina freqüència surt un to de 5 kHz mostrejat a 8 kHz?", "easy", 6, number("3", "0.015", "kHz"), False),
        (2, 7, "Graó de quantificació d'un ADC de 8 bits i 2,56 V", "medium", 10, number("10", "0.05", "mV"), True),
        (3, 0, "DFT de 8 punts de x[n] = {1,1,1,1,0,0,0,0}: X[0]", "medium", 15, number("4"), None))
    for n, name in enumerate(dict.fromkeys(CONCEPTS[t][c] for t, c, *_rest in rows)):
        app.personal.add_concept(StudyConcept(f"concept:{slug}:c:{700 + n:05d}", sid, name))
    ids = {c.name: c.stable_id for c in app.personal.concepts(sid)}
    app.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id=f"bank:{owner}", title="Col·lecció de problemes", content_version=1, questions=tuple(
        QB.Question(question_id=f"question:{owner}:q:{n:05d}", statement=ask, qtype=kind, answer_spec=spec, difficulty=level, estimated_time_s=60 * minutes,
                    unit=spec.get("unit", ""), concepts=[ids[CONCEPTS[t][c]]], knowledge_refs=[{"kind": "topic", "ref": topics[t].id}], owner_slug=owner)
        for n, (t, c, ask, level, minutes, (kind, spec), _done) in enumerate(rows, 1)))))
    found = {e.key: e for e in app.catalogue.all(sid)}
    for n, (*_rest, (kind, spec), done) in enumerate(rows, 1):
        if done is not None:
            e = found[f"practice|question:{owner}:q:{n:05d}"]
            app.catalogue.check(e, {"selected": [0 if done else 1]} if kind == "multiple_choice" else
                                {"value": f"{spec['value'] if done else 77} {spec.get('unit', '')}".strip()})
    app.catalogue.review(next(e for e in app.catalogue.all(sid) if e.title.startswith("Llargada")), True)
    for topic_ids, share in (([topics[0].id, topics[1].id], "0.55"), ([topics[2].id], "0.4")):
        items = app.mock_exams.build(sid, topic_ids, 3)
        app.mock_exams.save(sid, app.mock_exams.title(topics, [e for e, _p in items]), 62,
                            [(e, p, {}, X.Outcome(None, ""), p * Decimal(share)) for e, p in items])


def sample_files() -> list[tuple[str, bytes, str]]:
    from PySide6.QtCore import QBuffer, QIODevice, QPoint, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPdfWriter, QPen

    def bytes_of(write) -> bytes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        write(buffer)
        return bytes(buffer.data())

    image = QImage(800, 480, QImage.Format.Format_RGB32)
    image.fill(QColor(20, 40, 60))
    painter = QPainter(image)
    painter.setPen(QPen(Qt.GlobalColor.yellow, 4))
    painter.drawPolyline([QPoint(x, 240 + int(150 * math.sin(x / 40))) for x in range(0, 800, 4)])
    painter.end()

    def pdf(buffer) -> None:
        writer = QPdfWriter(buffer)
        page = QPainter(writer)
        page.drawText(1000, 1500, "Guion de la práctica 2")
        writer.newPage()
        page.drawText(1000, 1500, "Página 2")
        page.end()
    return [("guion-p2.pdf", bytes_of(pdf), "Enunciado"),
            ("barrido.csv", b"f_Hz,H_dB\n" + b"".join(b"%d,%.2f\n" % (f, -10 / f) for f in range(20, 400, 20)), "Barrido de |H|"),
            ("bode.py", b"import numpy as np\n\nf = np.logspace(1, 4, 200)\nH = 1 / (1 + 159 / (1j * f))\n", ""),
            ("osciloscopio.png", bytes_of(lambda b: image.save(b, "PNG")), "Salida a 1 kHz")]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("route", help="ruta de la app, p. ej. labs")
    parser.add_argument("mockup", help="ruta de la maqueta, p. ej. eng")
    parser.add_argument("--out", type=Path, default=Path("capturas"))
    parser.add_argument("--chrome", default=find_chrome())
    parser.add_argument("--buscar", default="", help="abre la búsqueda (Ctrl+K) con este texto; « » para dejarla vacía")
    args = parser.parse_args()
    if not args.chrome:
        parser.error("no encuentro Chrome ni Edge; indica --chrome")
    args.out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ["ACORE_DATA_DIR"] = str(Path(tmp) / "db")
        from PySide6.QtCore import QThreadPool
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from academic_core.ui import qml_nav, routes
        qapp = QApplication([])
        if routes.rail_route(args.route) is None:
            parser.error(f"la app no tiene la ruta {args.route}")
        core = sample_app()
        for width, height in SIZES:
            name = f"{args.route.replace('/', '-')}{'_buscar' if args.buscar else ''}_{width}"
            mock_file = args.out.resolve() / f"{name}_maqueta.png"
            shoot_mockup(args.chrome, args.mockup, width, height, mock_file, str(Path(tmp) / "chrome"), args.buscar)
            nav = qml_nav.Nav(core=core)
            widget = qml_nav.create_shell(nav)
            widget.resize(width, height)
            widget.show()
            if args.route.startswith("learn/subject/"):
                nav.openSubject("subject:senyals-i-sistemes")
            if args.route.startswith(("projects/", "reports")):
                nav.openProject(next(p.stable_id for p in core.projects.all() if p.title.startswith("Práctica 2")))
            if args.route == "practice/exercise":
                nav.practice_subject = "subject:senyals-i-sistemes"
                nav.go("exercise:practice|question:sis-coleccion:q:00004")
            nav.practice_subject = "subject:senyals-i-sistemes"
            nav.go("library:subject:senyals-i-sistemes" if args.route == "library/subject" else args.route)
            QTest.qWait(200)
            if args.buscar:
                nav.searchRequested.emit()
                QTest.qWait(300)
                QTest.keyClicks(widget, args.buscar.strip())
            QThreadPool.globalInstance().waitForDone(30000)
            QTest.qWait(300)
            app_image = widget.grab().toImage()
            widget.close()
            both = QImage(width * 2 + 20, height, QImage.Format.Format_RGB32)
            both.fill(0)
            painter = QPainter(both)
            painter.drawImage(0, 0, QImage(str(mock_file)))
            painter.drawImage(width + 20, 0, app_image.scaledToWidth(width))
            painter.end()
            mock_file.unlink()
            target = args.out / f"{name}.png"
            if not both.save(str(target)):
                print(f"no se pudo guardar {target}", file=sys.stderr)
                return 1
            print(target)
        core = None
        qapp.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
