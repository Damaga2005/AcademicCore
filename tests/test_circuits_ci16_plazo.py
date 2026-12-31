# SPDX-License-Identifier: MIT
"""CI-16 E10 (§19.2): «tiempo máximo de una operación: 60 s (cancelable)», `application/plazo.py`.

Se comprueba con el motor real (un transitorio de 1 000 000 de pasos, que tarda minutos) y con
funciones de prueba que imitan lo difícil:
* un bucle que se traga `except Exception` (como los barridos, que anotan el punto y siguen);
* cancelar desde otro hilo, y cancelar antes de empezar (no se llega a llamar);
* el mismo hilo, después de una detención, sigue funcionando sin excepciones tardías;
* tras detener un transitorio a mitad, la caché de `hp_solve` del hilo no queda corrompida: el
  resultado siguiente es idéntico, por representación, al de un hilo nuevo.

Qué **no** cubre: una sola operación de C muy larga (no se interrumpe hasta que vuelve) ni la
página «Circuitos», que corre en el hilo de la interfaz (matriz CI-16, E10).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import threading
import time

import pytest
from test_circuits_ci16_limites import _rc_transitorio

from academic_core.application import plazo as P
from academic_core.domain.circuits.circuits.sim_control import (
    SimulacionCancelada,
    SimulacionTiempoAgotado,
)
from academic_core.errors import to_ui_error


def test_el_tope_es_el_del_spec():
    assert P.MAX_OPERACION_S == 60


def test_sin_detener_devuelve_el_resultado_y_no_deja_nada_pendiente():
    assert P.ejecuta_con_plazo(lambda a, b=0: a + b, 2, b=3, plazo_s=5) == 5
    time.sleep(0.05)
    assert sum(range(10_000)) == 49_995_000          # ninguna excepción tardía en este hilo


def test_el_plazo_detiene_el_transitorio_real():
    from academic_core.domain.circuits.mna import transient as T
    c, cfg = _rc_transitorio(1_000_000)              # ~4 min a 0,25 ms por paso
    t0 = time.monotonic()
    with pytest.raises(SimulacionTiempoAgotado) as e:
        P.ejecuta_con_plazo(T.solve_transient, c, cfg, plazo_s=0.5)
    dt = time.monotonic() - t0
    assert 0.5 <= dt < 3.0, dt
    assert e.value.code == "AC-SIM-003" and "0.5 s" in str(e.value)


def test_un_except_exception_del_motor_no_se_traga_la_detencion():
    """Casi todo el tiempo pasa **dentro** del `try`; sale sola a los 3 s si se tragó la detención.

    Mutación comprobada el 2026-11-23: con `_Detener(Exception)` esta prueba falla («se la
    tragó»). La versión anterior, con un `try` corto, no lo detectaba: la inyección caía casi
    siempre en la cabecera del bucle, fuera del `try`.
    """
    tragadas = []

    def terco():
        fin = time.monotonic() + 3.0
        while time.monotonic() < fin:
            try:
                while time.monotonic() < fin:
                    sum(range(1000))
            except Exception:  # noqa: BLE001 — imita un barrido que anota el fallo y sigue
                tragadas.append(1)
                continue
        return "se la tragó"

    with pytest.raises(SimulacionTiempoAgotado):
        P.ejecuta_con_plazo(terco, plazo_s=0.2)
    assert tragadas == []


def test_cancelar_desde_otro_hilo():
    d = P.Detenedor()
    threading.Timer(0.2, d.cancelar).start()
    t0 = time.monotonic()
    with pytest.raises(SimulacionCancelada) as e:
        P.ejecuta_con_plazo(lambda: [None for _ in iter(int, 1)], plazo_s=30, detenedor=d)
    assert time.monotonic() - t0 < 2.0 and e.value.code == "AC-SIM-004"


def test_cancelado_antes_de_empezar_no_llama():
    d = P.Detenedor()
    d.cancelar()
    llamado = []
    with pytest.raises(SimulacionCancelada):
        P.ejecuta_con_plazo(lambda: llamado.append(1), detenedor=d)
    assert llamado == []


def test_sin_plazo_y_sin_cancelar_corre_entera():
    assert P.ejecuta_con_plazo(lambda: "ok", plazo_s=None) == "ok"
    with pytest.raises(ValueError):
        P.ejecuta_con_plazo(lambda: 1, plazo_s=0)


def test_tras_detener_el_mismo_hilo_resuelve_igual_que_uno_nuevo():
    """La caché de eliminación de `hp_solve` es por hilo: no debe quedar a medias."""
    from academic_core.domain.circuits.mna import transient as T
    c, cfg = _rc_transitorio(1_000_000)
    corto_c, corto = _rc_transitorio(200)
    out = {}

    def en_hilo(clave, detener):
        if detener:
            try:
                P.ejecuta_con_plazo(T.solve_transient, c, cfg, plazo_s=0.3)
            except SimulacionTiempoAgotado:
                out["detenido"] = True
        out[clave] = repr(T.solve_transient(corto_c, corto))

    for clave, detener in (("tras", True), ("nuevo", False)):
        h = threading.Thread(target=en_hilo, args=(clave, detener))
        h.start()
        h.join(120)
    assert out.get("detenido") and out["tras"] == out["nuevo"]


def test_los_mensajes_llegan_a_la_interfaz_con_su_codigo():
    agotado = P.error_de_detencion("plazo", 60.0)
    ui = to_ui_error(agotado)
    assert ui.error_code == "AC-SIM-003" and "60 s" in ui.safe_message and ui.user_action
    ui = to_ui_error(P.error_de_detencion("usuario", 60.0))
    assert ui.error_code == "AC-SIM-004" and "cancelada" in ui.safe_message
