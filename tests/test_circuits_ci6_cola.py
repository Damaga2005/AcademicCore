# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2: la cola de simulaciones en hilo aparte (`application`).

Prueba la cola, no una pantalla: ninguna UI la usa todavía (se dice en el
gate). Casos: orden y resultados, cancelar uno que corre (Monte Carlo largo)
y que el siguiente siga, cancelar uno pendiente, plazo agotado con sus
arreglos, el progreso, y que `cierra` no deja el hilo vivo.
"""

from __future__ import annotations

import time
from decimal import Decimal as D

from academic_core.application.simulacion_cola import ColaSimulacion
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q


def divisor() -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n", "2": "0"}))
    return c


# triangular: va por el MC ampliado (10⁵ muestras, un punto de control por muestra)
MC_LARGO = Analisis("MC", {"vars": {"R1": {"tipo": "triangular", "min": 900, "moda": 1000,
                                           "max": 1100}},
                           "n": 100000, "semilla": 1, "mira": ["n"]})


def _espera_estado(cola, tid, estado, limite=20.0):
    t0 = time.monotonic()
    while cola.estado(tid).estado != estado:
        if time.monotonic() - t0 > limite:
            raise AssertionError(f"{tid} no llegó a {estado}: {cola.estado(tid)}")
        time.sleep(0.01)


def test_en_orden_y_con_resultados():
    cola = ColaSimulacion()
    try:
        a = cola.encola(divisor(), Analisis("OP"))
        b = cola.encola(divisor(), Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 2,
                                                   "paso": 1, "mira": ["n"]}))
        ta, tb = cola.espera(a, 60), cola.espera(b, 60)
        assert ta.estado == tb.estado == "hecho"
        assert dict(ta.resultado.puntos)["n"] == 5
        assert [y for _x, y in tb.resultado.puntos] == [0, D("0.5"), 1]
    finally:
        assert cola.cierra()


def test_cancelar_el_que_corre_no_para_la_cola():
    eventos = []
    cola = ColaSimulacion()
    try:
        largo = cola.encola(divisor(), MC_LARGO,
                            al_progreso=lambda tid, e, h, n: eventos.append((tid, e, h)))
        siguiente = cola.encola(divisor(), Analisis("OP"))
        _espera_estado(cola, largo, "corriendo")
        while not eventos:
            time.sleep(0.01)
        assert cola.cancela(largo)
        t = cola.espera(largo, 60)
        assert t.estado == "cancelado" and t.codigo == "AC-SIM-004"
        assert t.progreso is not None and t.progreso[0].startswith("MC")
        assert cola.espera(siguiente, 60).estado == "hecho"
        assert not cola.cancela(siguiente)               # ya acabó
    finally:
        assert cola.cierra()


def test_cancelar_uno_pendiente_no_llega_a_correr():
    cola = ColaSimulacion()
    try:
        largo = cola.encola(divisor(), MC_LARGO)
        pendiente = cola.encola(divisor(), Analisis("OP"))
        assert cola.cancela(pendiente)
        assert cola.estado(pendiente).estado == "cancelado"
        assert cola.estado(pendiente).resultado is None
        cola.cancela(largo)
        cola.espera(largo, 60)
        assert cola.estado(pendiente).resultado is None
    finally:
        assert cola.cierra()


def test_plazo_agotado_con_codigo_y_arreglos():
    cola = ColaSimulacion()
    try:
        tid = cola.encola(divisor(), MC_LARGO, plazo_s=0.05)
        t = cola.espera(tid, 60)
        assert t.estado == "fallido" and t.codigo == "AC-SIM-003"
        assert {"motor": "rapido"} in t.arreglos
        assert "Traceback" not in t.mensaje
    finally:
        assert cola.cierra()


def test_un_error_del_circuito_queda_con_su_codigo():
    c = Circuit("flotante")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "a", "-": "0"}))   # lazo de fuentes V
    cola = ColaSimulacion()
    try:
        t = cola.espera(cola.encola(c, Analisis("OP")), 60)
        assert t.estado == "fallido" and t.codigo == "AC-SIM-001"
    finally:
        assert cola.cierra()


def test_cerrar_con_trabajo_en_curso_no_deja_hilos():
    cola = ColaSimulacion()
    largo = cola.encola(divisor(), MC_LARGO)
    otro = cola.encola(divisor(), Analisis("OP"))
    _espera_estado(cola, largo, "corriendo")
    assert cola.cierra(timeout=60)
    assert not cola.viva
    assert cola.estado(largo).estado == "cancelado"
    assert cola.estado(otro).estado == "cancelado"
    try:
        cola.encola(divisor(), Analisis("OP"))
        raise AssertionError("una cola cerrada no admite trabajos")
    except RuntimeError:
        pass
