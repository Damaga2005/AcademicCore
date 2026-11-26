# SPDX-License-Identifier: MIT
"""CI-16 E10 en la página «Circuitos»: `ui/calculo_en_hilo.calcula`.

Antes, los cálculos de la página (H(s), H(jω), Barrido, Laplace, Thévenin/Norton, Mason,
parámetros S, curva I-V, punto de trabajo con ngspice, Calcular y el banco de un componente nuevo)
corrían en el hilo de la interfaz: una operación larga congelaba la ventana, sin plazo ni forma de
cancelarla. Ahora corren en un `ServiceWorker` con el plazo de 60 s, y un diálogo modal con
«Cancelar» los acompaña.

Se comprueba:
* que el resultado y las excepciones llegan igual que en una llamada normal;
* que la ventana sigue viva mientras calcula: un temporizador del hilo de la interfaz sigue
  disparando;
* «Cancelar» y el plazo, con un bucle de Python sin fin que se traga `except Exception`;
* el camino real de una acción («H(s)…»), con el motor cambiado por ese bucle y el plazo bajado.

Qué **no** cubre: los diálogos de calculadoras (Filtros, Osciladores, Conmutación, Smith, GUM…),
que tienen su prueba (`test_circuits_ci16_calculadoras_hilo.py`), ni la clasificación automática
al elegir un circuito (`analyze_circuit`), que sigue en el hilo de la interfaz (matriz CI-16, E10).
"""

from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget
from test_ux_engineering import _eng, _with_circuit

from academic_core.application import plazo as P
from academic_core.domain.circuits.circuits.sim_control import (
    SimulacionCancelada,
    SimulacionTiempoAgotado,
)
from academic_core.ui import calculo_en_hilo as H


def _sin_fin(*_a, **_k):
    while True:
        try:
            while True:
                sum(range(1000))
        except Exception:  # noqa: BLE001, S112 — como un motor que se traga los fallos y sigue
            continue


@pytest.fixture()
def padre(qtbot):
    w = QWidget()
    qtbot.addWidget(w)
    return w


def test_devuelve_el_resultado_y_relanza_la_excepcion(padre):
    assert H.calcula(padre, "suma", lambda a, b=0: a + b, 2, b=3) == 5
    with pytest.raises(ZeroDivisionError):
        H.calcula(padre, "división", lambda: 1 / 0)


def test_la_ventana_sigue_viva_mientras_calcula(padre):
    latidos = []
    reloj = QTimer()
    reloj.timeout.connect(lambda: latidos.append(1))
    reloj.start(20)
    try:
        assert H.calcula(padre, "espera", lambda: time.sleep(0.6) or "ok") == "ok"
    finally:
        reloj.stop()
    assert len(latidos) >= 5, len(latidos)       # en el hilo de la interfaz habría 0


def _pulsa_cancelar():
    """El botón real del diálogo (`QProgressDialog.cancel()` no emite `canceled`)."""
    from PySide6.QtWidgets import QPushButton
    H.calcula.ultimo_dialogo.findChild(QPushButton).click()


def test_cancelar_desde_el_dialogo(padre):
    QTimer.singleShot(300, _pulsa_cancelar)
    t0 = time.monotonic()
    with pytest.raises(SimulacionCancelada):
        H.calcula(padre, "sin fin", _sin_fin)
    assert time.monotonic() - t0 < 3.0


def test_el_dialogo_aparece_si_tarda_y_tiene_cancelar(padre):
    vistos = []
    QTimer.singleShot(H.APARECE_MS + 300, lambda: (
        vistos.append(H.calcula.ultimo_dialogo.isVisible()), _pulsa_cancelar()))
    with pytest.raises(SimulacionCancelada):
        H.calcula(padre, "sin fin", _sin_fin)
    assert vistos == [True]


def test_el_plazo_detiene_solo(padre, monkeypatch):
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.3)
    with pytest.raises(SimulacionTiempoAgotado):
        H.calcula(padre, "sin fin", _sin_fin)


def test_la_accion_hs_de_la_pagina_se_detiene_y_lo_dice(qtbot, tmp_path, monkeypatch):
    from academic_core.ui import circuits
    from academic_core.ui import dialogs as ui_dialogs
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    mostrados = []
    monkeypatch.setattr(ui_dialogs, "show_message",
                        lambda parent, level, title, body: mostrados.append(body))
    monkeypatch.setattr(circuits, "prompt_form", lambda *a, **k: {
        "entrada": "in", "salida": "out", "comun": "0"})
    monkeypatch.setattr(core.engineering, "funcion_transferencia", _sin_fin)
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.3)
    t0 = time.monotonic()
    panel._transferencia()
    assert time.monotonic() - t0 < 3.0
    assert panel.pill.text() == "ERROR"
    assert any("0.3 s" in m for m in mostrados), mostrados


@pytest.mark.parametrize("metodo, motor, formulario", [
    ("_mason", "mason", {"entrada": "in", "salida": "out"}),
    ("_parametros_s", "parametros_s", {"p1a": "in", "p1b": "0", "p2a": "out", "p2b": "0",
                                       "f_inicio": "1 kHz", "ppd": 10, "n": 3, "z0": "50 ohm"}),
    ("_equivalent", "one_port", {"pos": "out", "neg": "0"}),
])
def test_una_accion_sin_try_ya_no_deja_escapar_la_excepcion(qtbot, tmp_path, monkeypatch,
                                                            metodo, motor, formulario):
    """Mason, parámetros S, Thévenin/Norton y curva I-V no capturaban los errores del motor.

    La curva I-V no está: pide un circuito con diodos, y su `try` es el mismo patrón."""
    from academic_core.ui import circuits
    from academic_core.ui import dialogs as ui_dialogs
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    mostrados = []
    monkeypatch.setattr(ui_dialogs, "show_message",
                        lambda parent, level, title, body: mostrados.append(title))
    monkeypatch.setattr(circuits, "prompt_form", lambda *a, **k: formulario)
    monkeypatch.setattr(ui_dialogs, "prompt_form", lambda *a, **k: formulario)

    def roto(*_a, **_k):
        raise RuntimeError("fallo del motor")

    monkeypatch.setattr(core.engineering, motor, roto)
    getattr(panel, metodo)()                       # antes: RuntimeError fuera del slot
    assert mostrados
