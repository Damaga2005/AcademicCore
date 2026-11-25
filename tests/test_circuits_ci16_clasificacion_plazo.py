# SPDX-License-Identifier: MIT
"""CI-16 E10: la clasificación automática al elegir un circuito (`analyze_circuit`) corre en el
hilo de la interfaz; ahora con un plazo (`PLAZO_CLASIFICACION_S`, 0,5 s) por el mecanismo de
`application/plazo.py`, que la detiene **dentro** del cálculo aunque se trague las excepciones.

Si no llega, la fila «Estructura» lo dice y la página sigue: no se congela esperando. El cálculo
se sustituye por un bucle sin fin (no depende de la máquina); con el código anterior la prueba
del bucle no termina (se corta con el `timeout` de la propia prueba).
"""

from __future__ import annotations

import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from test_ux_engineering import _eng, _with_circuit


def _sin_fin(*_a, **_k):
    while True:
        try:
            while True:
                sum(range(1000))
        except Exception:  # noqa: BLE001, S112 — como un cálculo que se traga los fallos
            continue


def _fila(panel, clave):
    return next((v for k, v, *_r in panel.facts.rows if k == clave), None)


def test_una_clasificacion_que_no_acaba_se_corta_y_se_dice(qtbot, tmp_path, monkeypatch):
    core, p = _eng(qtbot, tmp_path)
    from academic_core.ui import circuits as UC
    monkeypatch.setattr(UC, "PLAZO_CLASIFICACION_S", 0.3)
    monkeypatch.setattr(core.engineering, "analyze_circuit", _sin_fin)
    vigia = threading.Timer(20, lambda: os._exit(97))     # con el código anterior: no vuelve
    vigia.daemon = True
    vigia.start()
    try:
        t0 = time.perf_counter()
        _with_circuit(core, p)
        dura = time.perf_counter() - t0
    finally:
        vigia.cancel()
    estructura = _fila(p, "Estructura")
    assert estructura is not None and "tardaba más de 0,3 s" in estructura, p.facts.rows
    assert dura < 5, dura
    assert _fila(p, "Componentes") is not None                # el resto de la ficha sigue


def test_sin_plazo_agotado_la_clasificacion_sale_como_antes(qtbot, tmp_path):
    core, p = _eng(qtbot, tmp_path)
    _with_circuit(core, p)
    estructura = _fila(p, "Estructura")
    assert estructura and "no disponible" not in estructura, p.facts.rows
