# SPDX-License-Identifier: MIT
"""Ola 53: cerrar la aplicación después de «Copiar al portapapeles» no la rompe.

Defecto previo (hallado buscando la violación de segmento al cerrar de las
baterías): un ``QMimeData`` creado desde Python que seguía en el portapapeles
se destruía al cerrar Qt con Python ya desmontado, salida 139. Lo provocaba
``test_portapapeles`` (ola 30) y también la aplicación al salir del bucle.

Cada caso corre en un **proceso aparte**: el fallo solo se ve al terminar el
intérprete. Probado con las plataformas ``offscreen`` y ``minimal``; no con
X11, Windows ni macOS.

No lo cubre: salir **sin** bucle de eventos (un guion, las pruebas), porque no
hay ``aboutToQuit``; ahí sigue fallando. Por eso ``test_portapapeles`` vacía el
portapapeles a mano.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]

GUION = textwrap.dedent("""
    import os, sys
    from decimal import Decimal as D
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    g.resize(320, 200)
    g.fijar(Ejes(etiqueta_x="x", etiqueta_izq="y"),
            (Curva("c", ((D(0), D(0)), (D(1), D(2)))),))
    modo = sys.argv[1]
    if modo != "sin_copiar":
        g.copiar_al_portapapeles()
    if modo == "otro_despues":
        QApplication.clipboard().setText("de otro sitio")
    if modo == "dos_copias":
        g.copiar_al_portapapeles()
    if modo != "sin_bucle":
        QTimer.singleShot(20, app.quit)
        app.exec()
        m = QApplication.clipboard().mimeData()
        if m is None:
            print("VACIO")
        else:
            print("IMAGEN" if m.hasImage() else "SIN_IMAGEN", repr(m.text()))
""")


def _corre(modo, plataforma="offscreen"):
    import os
    env = {**os.environ, "QT_QPA_PLATFORM": plataforma,
           "PYTHONPATH": str(RAIZ / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")}
    return subprocess.run([sys.executable, "-c", GUION, modo], env=env, cwd=RAIZ,
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("plataforma", ["offscreen", "minimal"])
def test_copiar_y_salir_del_bucle_no_rompe_y_deja_la_imagen(plataforma):
    r = _corre("copiar", plataforma)
    assert r.returncode == 0, (r.returncode, r.stderr[-500:])
    assert r.stdout.split()[0] == "IMAGEN"


def test_dos_copias_seguidas(qapp):
    r = _corre("dos_copias")
    assert r.returncode == 0 and r.stdout.split()[0] == "IMAGEN"


def test_si_otro_copio_despues_no_se_toca():
    r = _corre("otro_despues")
    assert r.returncode == 0
    assert r.stdout.strip() == "SIN_IMAGEN 'de otro sitio'"


def test_sin_copiar_nada_cambia():
    r = _corre("sin_copiar")
    assert r.returncode == 0, r.stderr[-300:]
    assert r.stdout.split()[0] in ("VACIO", "SIN_IMAGEN")

