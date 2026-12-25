# SPDX-License-Identifier: MIT
"""CI-6 §8.2/§8.11/§8.14: cancelación (T8-10), plazo (AC-SIM-003), progreso
y `SimulationReport` (`sim_control`)."""

from __future__ import annotations

import threading

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def divisor():
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))
    return c


MC = {"vars": {"R1": {"tipo": "triangular", "min": 1900, "moda": 2000, "max": 2100}},
      "mira": ["n2"], "semilla": 5}


def test_t8_10_cancelar_a_mitad_sin_hilos_colgados_ni_estado_corrupto():
    antes = threading.active_count()
    control = SC.Control()
    empezo = threading.Event()
    hechos = []

    def progreso(etiqueta, hecho, total):
        hechos.append(hecho)
        if hecho == 20:
            empezo.set()
    control.progreso = progreso
    salida = {}

    def trabajo():
        try:
            corre(divisor(), Analisis("MC", {**MC, "n": 100000}), control=control)
            salida["r"] = "terminó"
        except SC.SimulacionCancelada as exc:
            salida["r"] = exc

    h = threading.Thread(target=trabajo)
    h.start()
    assert empezo.wait(30)
    control.cancelar.set()
    h.join(10)
    assert not h.is_alive()
    assert isinstance(salida["r"], SC.SimulacionCancelada) and salida["r"].code == "AC-SIM-004"
    assert threading.active_count() == antes
    assert max(hechos) < 100000
    # sin estado corrupto: la misma corrida corta da lo mismo que en un proceso limpio
    a = corre(divisor(), Analisis("MC", {**MC, "n": 30}))
    b = corre(divisor(), Analisis("MC", {**MC, "n": 30}))
    assert a.digest == b.digest


def test_plazo_agotado_da_ac_sim_003_con_que_hacer():
    with pytest.raises(SC.SimulacionTiempoAgotado) as e:
        corre(divisor(), Analisis("MC", {**MC, "n": 100000}), control=SC.Control(plazo_s=0.2))
    assert e.value.code == "AC-SIM-003" and "ngspice" in str(e.value)


def test_el_control_no_queda_activo_tras_la_corrida():
    c = SC.Control(plazo_s=0.0)
    with pytest.raises(SC.SimulacionTiempoAgotado):
        corre(divisor(), Analisis("MC", {**MC, "n": 10}), control=c)
    # sin control, la siguiente corrida no hereda el plazo agotado
    r = corre(divisor(), Analisis("MC", {**MC, "n": 10}))
    assert r.medidas["n"] == 10


def test_progreso_en_el_transitorio_y_el_parametrico():
    vistos = []
    c = SC.Control(progreso=lambda e, h, t: vistos.append(e))
    k = Circuit("rc")
    k.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    corre(k, Analisis("TRAN", {"mira": "out", "tstop": "0.002"}), control=c)
    corre(divisor(), Analisis("PARAM", {"analisis": {"tipo": "OP"},
                                        "pasos": [{"parametro": "R1", "valores": [1, 2]}]}),
          control=c)
    assert "TRAN: trozo" in vistos and "PARAM: combinación" in vistos


def test_simulation_report(monkeypatch):
    r = corre(divisor(), Analisis("MC", {**MC, "n": 20}), control=SC.Control())
    inf = r.informe
    assert isinstance(inf, SC.SimulationReport)
    assert inf.backend == "nativo" and inf.analisis == "MC" and inf.semilla == 5
    assert len(inf.circuit_hash) >= 16 and "mna_no_lineal" in inf.versiones
    assert inf.duracion_s >= 0 and inf.puntos_de_control >= 20
    assert "media" in inf.medidas
    # el digest es reproducible (excluye los tiempos)
    r2 = corre(divisor(), Analisis("MC", {**MC, "n": 20}))
    assert r2.informe.digest == inf.digest and r2.informe.iniciado != ""
    # avisos e hipótesis desde la traza
    k = Circuit("rc")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "m"}))
    k.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "out"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    # el primer método falla y se reintenta por MNA: el aviso llega al informe. (Este circuito ya sale a la primera: el fallo se provoca)
    from academic_core.domain.circuits.circuits import solver
    from academic_core.domain.circuits.mna.errors import FloatingCircuitError
    de_verdad = solver.resolver_dc

    def primero_falla(circuito, **kw):
        if kw.get("metodo") != "MNA":
            raise FloatingCircuitError("un nudo al aire")
        return de_verdad(circuito, **kw)
    monkeypatch.setattr(solver, "resolver_dc", primero_falla)
    op = corre(k, Analisis("OP"))
    assert any("equivalente en continua" in h for h in op.informe.hipotesis)
    assert any("falla" in a for a in op.informe.avisos)
