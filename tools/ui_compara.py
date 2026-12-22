# SPDX-License-Identifier: MIT
"""UI-26: captura una ruta QML y la de la maqueta al mismo tamaño y las deja juntas.

    python tools/ui_compara.py labs eng --out capturas [--chrome RUTA]

Izquierda la maqueta, derecha la app. No decide si son iguales: es para mirarlas. Usa una carpeta
de datos temporal con el plan de la maqueta y una asignatura rellena; no toca los datos del usuario.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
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


def shoot_mockup(chrome: str, route: str, width: int, height: int, out: Path, profile: str) -> None:
    root = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    url = (ROOT / "docs/ux/maqueta/proto.html").as_uri() + f"#{route}"
    subprocess.run([chrome, "--headless", *root, "--hide-scrollbars", f"--user-data-dir={profile}",
                    f"--window-size={width},{height}", f"--screenshot={out}", url],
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
    for days, route in reversed(list(enumerate(RECENT, 1))):
        at = datetime.now(timezone.utc) - timedelta(days=days, minutes=5)
        state_store.push_recent_route(route, route, at.isoformat())
    return app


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
        app.svc.create_topic(sid, f"{i:02d}", title, "Convolució · Mostratge · Filtratge")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("route", help="ruta de la app, p. ej. labs")
    parser.add_argument("mockup", help="ruta de la maqueta, p. ej. eng")
    parser.add_argument("--out", type=Path, default=Path("capturas"))
    parser.add_argument("--chrome", default=find_chrome())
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
            name = f"{args.route.replace('/', '-')}_{width}"
            mock_file = args.out.resolve() / f"{name}_maqueta.png"
            shoot_mockup(args.chrome, args.mockup, width, height, mock_file, str(Path(tmp) / "chrome"))
            nav = qml_nav.Nav(core=core)
            widget = qml_nav.create_shell(nav)
            widget.resize(width, height)
            widget.show()
            if args.route.startswith("learn/subject/"):
                nav.openSubject("subject:senyals-i-sistemes")
            nav.go(args.route)
            QTest.qWait(200)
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
