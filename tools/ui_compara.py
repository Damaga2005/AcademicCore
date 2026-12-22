# SPDX-License-Identifier: MIT
"""UI-26: captura una ruta QML y la de la maqueta al mismo tamaño y las deja juntas.

    python tools/ui_compara.py labs eng --out capturas [--chrome RUTA]

Izquierda la maqueta, derecha la app. No decide si son iguales: es para mirarlas. Usa una carpeta
de datos temporal con las asignaturas que «cursa» la maqueta; no toca los datos del usuario.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
SIZES = ((1440, 900), (800, 900))
SUBJECTS = (("230903", "Càlcul"), ("230910", "Dispositius Electrònics"),
            ("230911", "Disseny Digital"), ("230914", "Probabilitat i Processos Estocàstics"),
            ("230913", "Senyals i Sistemes"),
            ("230301", "Simulació i Anàlisi de Circuits Mitjançant PSpice"),
            ("230920", "Sistemes de Mesura"))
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


def sample_app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import state_store
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.ensure_demo()
    term = app.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    for code, name in SUBJECTS:
        subject = app.svc.create_subject(name, term, code=code, acronym=f"A{code}", credits=6.0)
        subject.state = "cursando"
        app.svc.update_subject(subject)
    for days, route in reversed(list(enumerate(RECENT, 1))):
        at = datetime.now(timezone.utc) - timedelta(days=days, minutes=5)
        state_store.push_recent_route(route, route, at.isoformat())
    return app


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
