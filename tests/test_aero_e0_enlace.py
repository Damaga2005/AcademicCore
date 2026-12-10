# SPDX-License-Identifier: MIT
"""E0 del presupuesto de enlace: la traza ejecuta el motor real y se verifica por segundo camino.

Contrato (como en execution.maneuvers): los INPUT son los textos del enunciado, el RESULT es
el margen del motor, hay un CHECK por un segundo camino algebraico (C/N0 vía G/T) y el
replay desde los inputs grabados reproduce la traza. Un enunciado inválido deja ERROR y
ningún RESULT (fallo cerrado).
"""

from __future__ import annotations

from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.execution.linkbudget import explain_link_budget, replay_link_budget
from academic_core.domain.execution.model import Outcome

STATEMENT = dict(tx_power_dbw="10", tx_gain_dbi="30", tx_feeder_loss_db="1", distance_km="35780",
                 frequency_ghz="4", misc_loss_db="2", rx_gain_dbi="40", system_temperature_k="290",
                 bandwidth_mhz="20", bit_rate_bps="10000000", scheme="bpsk", target_ber="1E-5")


def test_traza_resultado_es_el_del_motor():
    trace = explain_link_budget(**STATEMENT)
    assert trace.outcome is Outcome.SUCCESS
    direct = LP.statement_link_budget(
        tx_power_dbw=10, tx_gain_dbi=30, tx_feeder_loss_db=1, distance_km=35780, frequency_ghz=4,
        misc_loss_db=2, rx_gain_dbi=40, system_temperature_k=290, bandwidth_mhz=20,
        bit_rate_bps=10_000_000, scheme="bpsk", target_ber=D("1E-5"))
    results = [e for e in trace.events if e.result is not None]
    assert len(results) == 1
    assert results[0].result.number == direct.margin_db
    # Pasos con las ocho magnitudes del presupuesto, en orden.
    steps = [e.title for e in trace.events if e.kind.name == "STEP"]
    assert steps == ["eirp_dbw", "fspl_db", "received_power_dbw", "cn0_dbhz", "cn_db",
                     "ebno_db", "required_ebno_db", "margin_db"]


def test_traza_check_segundo_camino_pasa():
    trace = explain_link_budget(**STATEMENT)
    checks = trace.checks()
    assert len(checks) == 1
    assert checks[0].check.status.name == "PASS"


def test_traza_replay_equivalente():
    trace = explain_link_budget(**STATEMENT)
    replayed = replay_link_budget(trace)
    assert replayed.outcome is Outcome.SUCCESS
    r1 = [e.result.number for e in trace.events if e.result is not None]
    r2 = [e.result.number for e in replayed.events if e.result is not None]
    assert r1 == r2
    assert [e.title for e in replayed.events] == [e.title for e in trace.events]


def test_traza_error_sin_resultado():
    bad = dict(STATEMENT, distance_km="-5")
    trace = explain_link_budget(**bad)
    assert trace.outcome is Outcome.FAILED
    assert not [e for e in trace.events if e.result is not None]
    assert any(e.kind.name == "ERROR" for e in trace.events)