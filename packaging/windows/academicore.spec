# SPDX-License-Identifier: MIT
# AcademicCore Windows product spec (PyInstaller, onedir).
#
# Reproducible: version is read from src/academic_core/__init__.py
# (single source; tests/test_windows_runtime.py pins propagation).
# Migrations ship as data (importlib.resources needs real files).
# No console window. Icon + version metadata embedded.

import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

HERE = Path(SPECPATH)
ROOT = HERE.parent.parent
SRC = ROOT / "src"

text = (SRC / "academic_core" / "__init__.py").read_text(encoding="utf-8")
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1)

sys.path.insert(0, str(SRC))  # collect_submodules debe poder importar el paquete

# PDFium: a native library plus version files that pypdfium2 reads at import time.
# NOT VERIFIED on Windows: without it the app silently falls back to pypdf.
pdfium_datas, pdfium_binaries, pdfium_hidden = [], [], []
for package in ("pypdfium2", "pypdfium2_raw"):
    datas, binaries, hidden = collect_all(package)
    pdfium_datas += datas
    pdfium_binaries += binaries
    pdfium_hidden += hidden

import os as _os
_user_tessdata = Path(_os.environ.get("LOCALAPPDATA", "")) / "AcademicCore" / "tessdata"
_tessdata_entries = (
    [(str(_user_tessdata), "academic_core/resources/tessdata")]
    if (_user_tessdata / "spa.traineddata").is_file() and (_user_tessdata / "eng.traineddata").is_file()
    else []
)

a = Analysis(
    [str(SRC / "academic_core" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=pdfium_binaries,
    datas=[
        *pdfium_datas,
        *_tessdata_entries,
        (str(SRC / "academic_core" / "infrastructure" / "migrations"),
         "academic_core/infrastructure/migrations"),
        (str(SRC / "academic_core" / "resources" / "academicore.ico"),
         "academic_core/resources"),
        # Fase 2 (pasos LaTeX): KaTeX offline + script de render (ui/latex_view.py)
        (str(SRC / "academic_core" / "resources" / "katex"),
         "academic_core/resources/katex"),
        (str(SRC / "academic_core" / "resources" / "latex"),
         "academic_core/resources/latex"),
        # Ejemplos del laboratorio de Matemáticas (application/math_catalog.py)
        (str(SRC / "academic_core" / "resources" / "math_examples.json"),
         "academic_core/resources"),
        # Índice de «Más cálculos» (application/engine_run.py)
        (str(SRC / "academic_core" / "resources" / "engine_index.json"),
         "academic_core/resources"),
        # Spec visual-shell §5: iconos Lucide (ui/icons.py)
        (str(SRC / "academic_core" / "resources" / "icons"),
         "academic_core/resources/icons"),
        # Tablas AE-8/AP-8 y su licencia (domain/circuits/orbital/ap8_ae8.py)
        (str(SRC / "academic_core" / "domain" / "circuits" / "orbital" / "data" / "aep8"),
         "academic_core/domain/circuits/orbital/data/aep8"),
        # UI-20: base QML (ui/qml_base.py)
        (str(SRC / "academic_core" / "ui" / "qml"), "academic_core/ui/qml"),
        (str(SRC / "academic_core" / "resources" / "fonts"), "academic_core/resources/fonts"),
    ],
    # QtWebEngine se importa dentro de una función (carga diferida): se declara
    # para que el hook de PyInstaller copie QtWebEngineProcess.exe, resources/ y
    # translations/qtwebengine_locales. NO VERIFICADO en Windows todavía.
    # collect_submodules: textos_digital, math_lab y aero_panel importan por nombre.
    hiddenimports=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
                   "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQuickControls2",
                   "PySide6.QtQuickWidgets", "numpy",
                   *collect_submodules("academic_core"), *pdfium_hidden],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest", "pytest_qt", "tkinter", "unittest", "doctest",
        "IPython", "jupyter", "notebook", "sphinx", "docutils", "mypy", "ruff", "black",
        # no los importa la app; entran desde el Python del equipo
        "matplotlib", "pandas", "sqlalchemy", "fontTools", "contourpy",
        "kiwisolver", "greenlet", "sympy.plotting",
        # módulos pesados de PySide6 que AcademicCore no usa
        "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
        "PySide6.QtPositioning", "PySide6.QtLocation",
        "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtBluetooth", "PySide6.QtNfc",
        "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtWebSockets", "PySide6.QtWebChannel",
        "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic",
        "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
        "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs",
        "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
        "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine",
        "PySide6.QtTextToSpeech", "PySide6.QtVirtualKeyboard",
    ],
    noarchive=False,
)
_QML_ESTILOS_NO_USADOS = (
    "PySide6/qml/QtQuick/Controls/FluentWinUI3/",
    "PySide6/qml/QtQuick/Controls/Fusion/",
    "PySide6/qml/QtQuick/Controls/Imagine/",
    "PySide6/qml/QtQuick/Controls/Material/",
    "PySide6/qml/QtQuick/Controls/Universal/",
    "PySide6/qml/QtQuick/Controls/Windows/",
    "PySide6/qml/QtQuick/Controls/iOS/",
    "PySide6/qml/QtQuick/Controls/macOS/",
)
_QML_RAICES_USADAS = (
    "PySide6/qml/QtQml/",
    "PySide6/qml/QtQuick/",
    "PySide6/qml/QtQuick3D/",
)


_QT_DLLS_NO_USADAS = (
    "Qt6Multimedia", "Qt6Positioning", "Qt6Location", "Qt6Sensors", "Qt6SerialPort",
    "Qt6Bluetooth", "Qt6Nfc", "Qt6Sql", "Qt6Test", "Qt6WebSockets", "Qt63D",
    "Qt6Charts", "Qt6DataVisualization", "Qt6Graphs", "Qt6Designer", "Qt6Help",
    "Qt6Pdf", "Qt6RemoteObjects", "Qt6Scxml", "Qt6StateMachine", "Qt6TextToSpeech",
    "Qt6VirtualKeyboard", "Qt6QuickTimeline",
)


def _sobra(destino):
    """Ficheros de Qt/OpenCV/tests que la app (QML + respaldo Widgets, es/en) no usa."""
    d = destino.replace("\\", "/")
    if "/translations/" in d:
        return not re.search(r"(_es|_en)\.qm$|/(es|en-US)\.pak$", d)
    if "PySide6/qml/" in d:
        if any(s in d for s in _QML_ESTILOS_NO_USADOS):
            return True
        return not any(r in d for r in _QML_RAICES_USADAS)
    if any(dll in d for dll in _QT_DLLS_NO_USADAS):
        return True
    if "/tests/" in d and any(pkg in d for pkg in ("numpy/", "scipy/", "sympy/", "PIL/", "cv2/")):
        return True
    return ("opencv_videoio_ffmpeg" in d
            or (d.startswith("PySide6/resources/") and (".debug." in d or "devtools" in d)))


a.datas = [e for e in a.datas if not _sobra(e[0])]
a.binaries = [e for e in a.binaries if not _sobra(e[0])]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AcademicCore",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(HERE / "academicore.ico"),
    version=str(HERE / "version_info.txt"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AcademicCore",
)
