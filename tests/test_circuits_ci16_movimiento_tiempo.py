# SPDX-License-Identifier: MIT
"""CI-16 A13 (movimiento reducido y pausa) y A15 (nada depende del tiempo de reacción).

A13. **Defecto corregido**: la página de transformaciones solo miraba su propia variable
`ACORE_REDUCED_MOTION`; ignoraba el ajuste del sistema que lee `ui.motion.reduced_motion()`
(«animaciones desactivadas» de Windows o `ACORE_REDUCE_MOTION=1`), el mismo que usa el resto de
la aplicación. Con el código anterior fallan las dos pruebas de ajuste del sistema. La pausa de la
reproducción ya la prueba `test_circuits_ci3_ui.py`; aquí se comprueba con el botón accesible.

A15. Las páginas de Circuitos no tienen mensajes que desaparezcan solos ni cuentas atrás que
cierren algo: los dos cronómetros avisan sin bloquear (la entrega fuera de tiempo se acepta y se
marca), y el de la página Transformar se pausa y se amplía.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

RAIZ = Path(__file__).resolve().parents[1] / "src" / "academic_core"


def _rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    return c


def _pasos():
    from academic_core.domain.circuits.circuits import dibujo
    return dibujo.pasos(_rc(), "continua")


def _pagina(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    w.set_pasos(_pasos())
    return w


@pytest.fixture(autouse=True)
def _sin_variables(monkeypatch):
    monkeypatch.delenv("ACORE_REDUCED_MOTION", raising=False)
    monkeypatch.delenv("ACORE_REDUCE_MOTION", raising=False)


def test_a13_la_variable_de_la_aplicacion_reduce_el_movimiento(qtbot, monkeypatch):
    monkeypatch.setenv("ACORE_REDUCE_MOTION", "1")
    w = _pagina(qtbot)
    assert w.reduced_motion and not w.btn_play.isEnabled() and w.btn_next.isEnabled()


def test_a13_el_ajuste_del_sistema_reduce_el_movimiento(qtbot, monkeypatch):
    from academic_core.ui import motion
    monkeypatch.setattr(motion, "reduced_motion", lambda: True)   # «animaciones desactivadas»
    w = _pagina(qtbot)
    assert w.reduced_motion and not w.btn_play.isEnabled()
    assert "Movimiento reducido" in w.btn_play.toolTip()


def test_a13_sin_reduccion_se_reproduce_y_se_pausa_con_el_mismo_boton(qtbot, monkeypatch):
    from academic_core.ui import motion
    monkeypatch.setattr(motion, "reduced_motion", lambda: False)
    w = _pagina(qtbot)
    assert not w.reduced_motion and w.btn_play.isEnabled()
    assert w.btn_play.text() == "Reproducir"
    w.btn_play.click()
    assert w._timer.isActive() and w.btn_play.text() == "Pausa"
    w.btn_play.click()
    assert not w._timer.isActive() and w.btn_play.text() == "Reproducir"


def _ficheros_ui_de_circuitos():
    ui = RAIZ / "ui"
    nombres = ["circuits*.py", "schematic.py", "simulation.py", "virtual_lab.py", "lab_view.py",
               "plot.py", "calculo_en_hilo.py", "simulacion_cola.py"]
    return sorted({p for patron in nombres for p in ui.glob(patron)})


def test_a15_ningun_mensaje_ni_ventana_desaparece_sola():
    """`showMessage(texto, ms)`, `QTimer.singleShot(ms, …close/hide…)` o un `QTimer` que cierre
    una ventana: nada de eso en las páginas de Circuitos."""
    malos = []
    for f in _ficheros_ui_de_circuitos():
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Call) or not isinstance(nodo.func, ast.Attribute):
                continue
            nombre = nodo.func.attr
            if nombre == "showMessage" and len(nodo.args) >= 2:
                malos.append(f"{f.name}:{nodo.lineno} showMessage con plazo")
            if nombre == "singleShot" and nodo.args:
                destino = ast.unparse(nodo.args[-1])
                if any(p in destino for p in ("close", "hide", "reject", "accept", "clear")):
                    malos.append(f"{f.name}:{nodo.lineno} singleShot → {destino}")
    assert len(_ficheros_ui_de_circuitos()) >= 8
    assert not malos, malos


def test_a15_el_buscador_ve_un_mensaje_que_desaparece(tmp_path):
    """El análisis no es ciego: un fragmento sembrado se detecta."""
    sembrado = "def f(self):\n    self.bar.showMessage('hecho', 3000)\n"
    arbol = ast.parse(sembrado)
    llamadas = [n for n in ast.walk(arbol) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and n.func.attr == "showMessage"
                and len(n.args) >= 2]
    assert llamadas


def test_a15_el_cronometro_del_ejercicio_avisa_sin_bloquear():
    from academic_core.domain.circuits.exercises.restricciones import Sesion
    ahora = [0.0]
    s = Sesion({"cronometro_s": 60}, modo="examen", reloj=lambda: ahora[0])
    s.inicia()
    ahora[0] = 600.0                                       # diez veces el límite
    assert s.cronometro.agotado
    entrega = s.entrega()                                  # se acepta igual
    assert entrega["fuera_de_tiempo"] is True and s.entregada


def test_a15_el_cronometro_de_transformar_se_pausa_y_se_amplia():
    from decimal import Decimal

    from academic_core.domain.circuits.circuits.cronometro import Cronometro
    ahora = [0.0]
    c = Cronometro(60, reloj=lambda: ahora[0])
    c.arranca()
    ahora[0] = 30.0
    c.pausa()
    ahora[0] = 1000.0                                      # en pausa no cuenta
    assert c.restante() == Decimal(30)
    c.arranca()
    c.amplia(porcentaje=25)
    assert c.restante() == Decimal(45)
