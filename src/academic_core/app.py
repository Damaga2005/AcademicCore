"""Academic Core entry point (thin): settings -> facade -> Qt window.

No business logic, no repositories, no SQL here — only wiring.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from academic_core import startup_profile as profile
from academic_core.application import AcademicApp
from academic_core.config import Settings


def _open_window(core, new: bool):
    """La interfaz nueva (por defecto) o, con ``--widgets``, la ventana de siempre. ``None`` si la nueva no se puede abrir (ya avisado)."""
    if not new:
        from academic_core.ui.main_window import AcademicMainWindow
        return AcademicMainWindow(core)
    from academic_core.ui.qml_window import WindowError, open_window
    try:
        return open_window(core)
    except WindowError as exc:
        from PySide6.QtWidgets import QMessageBox

        from academic_core import logging_config
        logging_config.get_logger("academic_core.app").error("la interfaz nueva no se abre: %s", exc)
        QMessageBox.critical(None, "AcademicCore", "No se ha podido abrir la interfaz nueva.\n\n"
                             f"{exc}\n\nÁbrelo con «--widgets» para usar la ventana de siempre.")
        return None


def _restore(data) -> str | None:
    """Hace la recuperación que quedó pedida en Ajustes. ``None`` si no se ha podido (ya avisado): con la mitad de los datos no se abre."""
    from academic_core.application.restore import Restore
    try:
        return Restore(data).apply()
    except OSError as exc:
        from PySide6.QtWidgets import QMessageBox

        from academic_core import logging_config
        logging_config.get_logger("academic_core.app").error("no se puede recuperar la copia: %s", exc)
        QMessageBox.critical(None, "AcademicCore", "No se ha podido terminar de recuperar la copia de seguridad.\n\n"
                             "No se ha borrado nada. Cierra los programas que tengan abierta la carpeta de datos y vuelve a abrir AcademicCore.")
        return None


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
    restored = _restore(settings.storage.location)          # antes de abrir la base de datos
    if restored is None:
        splash.close()
        instance.release()
        return 1
    core = AcademicApp(settings)
    profile.mark("facade")
    win = _open_window(core, "--widgets" not in argv)
    if win is None:
        splash.close()
        instance.release()
        return 1
    profile.mark("main_window")
    instance.activated.connect(lambda: windows.bring_to_front(win))
    from PySide6.QtWidgets import QWidget
    parent_widget = win if isinstance(win, QWidget) else None
    if is_first_run(QSettings(ORG, APP)):
        FirstRunDialog(QSettings(ORG, APP), parent_widget).exec()
        profile.mark("first_run")
    win.show()
    if parent_widget is not None:
        splash.finish(parent_widget)
    else:
        splash.close()
    if restored:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(parent_widget, "AcademicCore", f"Copia recuperada. Lo que había está en la carpeta «{restored}», dentro de la carpeta de datos.")
    profile.mark("ventana_visible")
    profile.report()
    code = app.exec()
    instance.release()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
