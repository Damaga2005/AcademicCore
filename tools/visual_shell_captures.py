# SPDX-License-Identifier: MIT
"""Screenshots of the 20 routes for the visual-shell spec §11.3 (phase 7).

Usage (from the repository root)::

    QT_QPA_PLATFORM=offscreen python tools/visual_shell_captures.py OUT_DIR [--fontdir DIR]

Writes ``<route>_<theme>.png`` for the 20 routes in light and dark at 1440×900, and
``<route>_light_989x575.png`` for Laboratorio, Análisis and Lógica digital (the size of the
mock-ups), plus ``index.txt`` with the window size, theme, platform and Qt version of each
capture. Settings and data go to a temporary directory: the user's QSettings and database
are never touched. The captures show what this renderer draws (offscreen, the fonts it
finds); they are not evidence for another platform's metrics or physical DPI.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

MOCKUP_ROUTES = ("engineering/lab", "engineering/analysis", "engineering/digital-logic")
MOCKUP_SIZE = (989, 575)
WINDOW_SIZE = (1440, 900)
SETTLE_S = 0.6


def _settle(app, seconds: float = SETTLE_S) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()


def _capture_theme(mode: str, out: Path, extra: bool) -> list[str]:
    from PySide6 import QtCore
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import routes, theme
    from academic_core.ui.main_window import AcademicMainWindow

    app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.save_mode(mode)  # apply_theme alone is not enough: ``live`` reads the saved mode
    theme.apply_saved_theme(app)
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    win.resize(*WINDOW_SIZE)
    win.show()
    _settle(app)
    lines = []
    for r in routes.ROUTES:
        win.navigate_to(r.id)
        _settle(app)
        name = f"{r.id.replace('/', '_')}_{mode}.png"
        win.grab().save(str(out / name))
        lines.append(f"{name}\t{win.width()}x{win.height()}\t{mode}\t{platform.system()}\tQt {QtCore.qVersion()}")
    if extra:
        win.resize(*MOCKUP_SIZE)
        for rid in MOCKUP_ROUTES:
            win.navigate_to(rid)
            _settle(app)
            name = f"{rid.replace('/', '_')}_{mode}_{MOCKUP_SIZE[0]}x{MOCKUP_SIZE[1]}.png"
            win.grab().save(str(out / name))
            lines.append(f"{name}\t{win.width()}x{win.height()}\t{mode}\t{platform.system()}\tQt {QtCore.qVersion()}")
    win.close()
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--fontdir", help="QT_QPA_FONTDIR (e.g. C:/Windows/Fonts)")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.fontdir:
        os.environ["QT_QPA_FONTDIR"] = args.fontdir
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    tmp = tempfile.mkdtemp(prefix="acore-captures-")
    os.environ["ACORE_DATA_DIR"] = str(Path(tmp) / "db")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from PySide6.QtCore import QSettings
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tmp)
    lines = []
    for mode in ("light", "dark"):
        lines += _capture_theme(mode, args.out, extra=(mode == "light"))
    (args.out / "index.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} captures in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
