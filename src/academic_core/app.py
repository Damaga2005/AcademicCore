"""Academic Core entry point (thin): settings -> facade -> Qt window.

No business logic, no repositories, no SQL here — only wiring.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from academic_core import startup_profile as profile
from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.ui.main_window import AcademicMainWindow


def main(argv: list[str] | None = None) -> int:
    profile.mark("main:inicio")
    argv = sys.argv[1:] if argv is None else argv
    config_path = next((a.split("=", 1)[1] for a in argv if a.startswith("--config=")), None)
    settings = Settings.load(config_path)
    profile.mark("settings")
    from academic_core import runtime
    if runtime.is_frozen():
        # Installed product: user data under %LOCALAPPDATA%/AcademicCore
        # (Program Files is not writable). Dev behavior unchanged.
        root = runtime.user_data_dir()
        settings = Settings.load(config_path, overrides={
            "storage.location": str(root / "data"),
            "storage.cas_dir": str(root / "data" / "cas"),
            "storage.index_dir": str(root / "data" / "index"),
            "storage.cache_dir": str(root / "data" / "cache"),
        })
    from academic_core.ui import windows
    windows.set_app_user_model_id()
    # Fase 2: QtWebEngine (vista de pasos LaTeX, cargada tarde) pide contextos GL
    # compartidos antes de crear la QApplication. No importa QtWebEngine.
    from academic_core.ui.latex_view import prepara_aplicacion
    prepara_aplicacion()
    app = QApplication(argv)
    app.setApplicationName("Academic Core")
    from academic_core import diagnostics
    from academic_core.ui.error_notice import ErrorNotice
    diagnostics.install(runtime.user_data_dir() / "logs", ErrorNotice(app))
    profile.mark("qapplication")
    instance = windows.SingleInstance()
    if not instance.claim():
        return 0  # already running: the first window was asked to come forward
    profile.mark("single_instance")
    app.setOrganizationName("Academic Core")
    from academic_core.ui.startup import APP, ORG, FirstRunDialog, is_first_run, make_splash
    from PySide6.QtCore import QSettings
    splash = make_splash(app)
    splash.show()
    app.processEvents()
    profile.mark("splash")
    settings.ensure_dirs()
    core = AcademicApp(settings)
    profile.mark("facade")
    win = AcademicMainWindow(core)
    profile.mark("main_window")
    instance.activated.connect(lambda: windows.bring_to_front(win))
    if is_first_run(QSettings(ORG, APP)):
        FirstRunDialog(QSettings(ORG, APP), win).exec()
        profile.mark("first_run")
    win.show()
    splash.finish(win)
    profile.mark("ventana_visible")
    profile.report()
    code = app.exec()
    instance.release()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
