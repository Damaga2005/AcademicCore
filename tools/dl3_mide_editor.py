# SPDX-License-Identifier: MIT
"""Mide el editor digital (DL-3) en el equipo donde se ejecuta.

Uso (desde la raíz del repositorio, con pantalla real o sin ella)::

    PYTHONPATH=src python tools/dl3_mide_editor.py            # ventana real
    QT_QPA_PLATFORM=offscreen PYTHONPATH=src python tools/dl3_mide_editor.py

Imprime una tabla con la mediana de cada operación (5 repeticiones) y los datos del
equipo (sistema, Python, Qt, plataforma de Qt). Los valores que figuran en
``docs/labs/DIGITAL_DL3_MATRIX.md`` se midieron en el contenedor de desarrollo; este
script sirve para repetirlos en cualquier otro equipo y comparar.
"""

from __future__ import annotations

import platform
import statistics
import sys
import time


def _mediana(fn, veces: int = 5) -> float:
    out = []
    for _ in range(veces):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return statistics.median(out)


def main() -> int:
    from PySide6 import __version__ as pyside
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_galeria import ejemplo
    from academic_core.application.digital_service import DigitalAnalysisService
    from academic_core.ui import digital_geometria as G
    from academic_core.ui.digital_editor import DigitalEditorPage

    filas: list[tuple[str, float]] = []
    page = DigitalEditorPage(DigitalAnalysisService())
    page.resize(1400, 800)
    page.show()
    app.processEvents()
    c = page.canvas

    # galería: enrutado y pintado
    d = ejemplo("sumador4")
    filas.append(("enrutar sumador de 4 bits (48 cables)",
                  _mediana(lambda: G.enrutar(d.elements, d.wires))))
    c.set_design(d)
    c.fit()
    filas.append(("pintar sumador de 4 bits", _mediana(lambda: c.grab())))

    # diseño grande: 4 980 elementos encadenados
    grande = DigitalDesign("grande")
    prev = grande.add_input(0, 0)
    for k in range(4979):
        g = grande.add_gate("NOT", 6 * (k % 70), 3 * (k // 70))
        grande.connect(prev, g, 0)
        prev = g

    def cargar():
        c.set_design(grande)
        app.processEvents()
    filas.append(("cargar 4 980 elementos (DRC aplazado)", _mediana(cargar, 3)))
    c.flush_drc()
    filas.append(("DRC en vivo completo (4 980)", _mediana(c.flush_drc, 3)))
    c.vp.zoom, c.vp.pan_x, c.vp.pan_y = 1.0, 0.0, 0.0
    filas.append(("pintar a zoom 1 (solo lo visible)", _mediana(lambda: c.grab())))
    c.fit()
    filas.append(("pintar los 4 980", _mediana(lambda: c.grab(), 3)))
    n = [0]

    def editar():
        n[0] += 1
        c.place("AND", 450 + 6 * n[0], 500)
        app.processEvents()
    filas.append(("una edición (colocar una puerta)", _mediana(editar)))
    while c.undo():                       # vuelve al diseño limpio (sin pines sueltos)
        pass
    c.select(["not10"])
    c.vp.zoom, c.vp.pan_x, c.vp.pan_y = 1.0, 0.0, 0.0
    c._drag = {"kind": "move", "start": (0, 0), "moved": (0, 0)}

    class _Ev:
        def __init__(self, p):
            self._p = p

        def position(self):
            return self._p
    paso = [0]

    def arrastrar():
        paso[0] += 1
        c.mouseMoveEvent(_Ev(QPointF(c._px(paso[0], 0))))
    filas.append(("un paso de arrastre", _mediana(arrastrar, 10)))
    c._drag = None

    # diseño grande y ancho: 4 000 puertas al azar sobre 12 entradas (DRC semántico completo)
    import random
    rng = random.Random(1)
    ancho = DigitalDesign("ancho")
    redes = [ancho.add_input(0, 3 * k) for k in range(12)]
    for k in range(4000):
        g = ancho.add_gate(rng.choice(["AND", "OR", "XOR", "NAND"]), 6 + 6 * (k % 60), 3 * (k // 60))
        for p in range(2):
            ancho.connect(rng.choice(redes[-40:]), g, p)
        redes.append(g)
    c.set_design(ancho)
    filas.append(("DRC en vivo completo (4 012, 12 entradas)", _mediana(c.flush_drc, 3)))

    print(f"Sistema: {platform.platform()} · Python {platform.python_version()} · "
          f"PySide6 {pyside} · plataforma Qt: {app.platformName()}")
    print(f"Procesador: {platform.processor() or platform.machine()}")
    ancho = max(len(f) for f, _ in filas)
    for nombre, seg in filas:
        print(f"{nombre.ljust(ancho)}  {seg * 1000:9.1f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
