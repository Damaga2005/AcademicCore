# SPDX-License-Identifier: MIT
"""Salir con una vista de fórmulas abierta no debe tumbar el proceso."""

import os
import subprocess
import sys
from pathlib import Path

PROGRAMA = """
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from academic_core.ui.latex_view import LatexStepsView
vista = LatexStepsView()
vista.show()
QTimer.singleShot(800, app.quit)
sys.exit(app.exec())
"""


def test_salir_no_termina_en_violacion_de_segmento():
    entorno = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                   PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    entorno.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
    hecho = subprocess.run([sys.executable, "-c", PROGRAMA], env=entorno, capture_output=True, timeout=120)
    assert hecho.returncode == 0, hecho.stderr.decode(errors="replace")[-2000:]
