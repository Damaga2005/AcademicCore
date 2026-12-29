# SPDX-License-Identifier: MIT
"""Pruebas unitarias y guardrails fail-closed de segunda lectura local con IA para Lógica digital y Señales."""

from __future__ import annotations

from academic_core.application import statement_ai_labs as SAL


def _stub(op: str, canonical: str):
    def _choose(sys_prompt: str, prompt: str, schema: dict) -> dict:
        return {"operacion": op, "enunciado_canonico": canonical}
    return _choose


def test_digital_logic_table_agreed_and_verified():
    text = "Quiero sacar la tabla de verdad y el mapa de Karnaugh de la expresión booleana A'·B + A·C"
    got = SAL.agreed(_stub("logic_table", "A'·B + A·C"), text, "digital")
    assert got is not None
    assert got.domain == "digital"
    assert got.op == "logic_table"
    assert got.route.startswith("tell:logic|")


def test_digital_base_conversion_agreed_and_verified():
    text = "Necesito convertir el número hexadecimal 0x3F a binario"
    got = SAL.agreed(_stub("base_conv", "pasa 0x3F a binario"), text, "digital")
    assert got is not None
    assert got.domain == "digital"
    assert got.op == "base_conv"
    assert got.route.startswith("tell:")


def test_signals_discrete_system_agreed_and_verified():
    text = "Estudia si el sistema discreto dado por y[n] = 0.5*y[n-1] + x[n] es estable"
    got = SAL.agreed(_stub("discrete_system", "y[n] = 0.5*y[n-1] + x[n]"), text, "signals")
    assert got is not None
    assert got.domain == "signals"
    assert got.op == "discrete_system"
    assert got.route.startswith("tell:system|")


def test_signals_sampling_agreed_and_verified():
    text = "Tengo un tono de 7 kHz y lo muestreo a 10 kHz, qué alias sale"
    got = SAL.agreed(_stub("sampling", "una señal de 7 kHz se muestrea a 10 kHz, ¿qué alias aparece?"), text, "signals")
    assert got is not None
    assert got.domain == "signals"
    assert got.op == "sampling"
    assert got.route.startswith("tell:")


def test_rejects_invented_numbers_fail_closed():
    text = "Tengo un tono de 7 kHz y lo muestreo a 10 kHz"
    # El modelo inventa 99 kHz que no está en el enunciado -> rechazado
    got = SAL.agreed(_stub("sampling", "una señal de 7 kHz se muestrea a 99 kHz, ¿qué alias aparece?"), text, "signals")
    assert got is None


def test_rejects_disagreement_between_two_passes():
    calls = {"n": 0}

    def _flaky(sys_prompt: str, prompt: str, schema: dict) -> dict:
        calls["n"] += 1
        if calls["n"] == 1:
            return {"operacion": "logic_table", "enunciado_canonico": "A'·B + A·C"}
        return {"operacion": "ninguna", "enunciado_canonico": ""}

    got = SAL.agreed(_flaky, "Simplifica A'·B + A·C", "digital")
    assert got is None
    assert calls["n"] == 2


def test_rejects_unparseable_canonical_by_engine():
    got = SAL.agreed(_stub("discrete_system", "esto no es ningun sistema valido"), "esto no es ningun sistema valido", "signals")
    assert got is None


def test_rejects_unknown_domain():
    assert SAL.agreed(_stub("logic_table", "A + B"), "A + B", "desconocido") is None


def test_bridges_expose_second_reading(qapp):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_discrete import DiscreteBridge
    from academic_core.ui.qml_logic_table import LogicTableBridge

    nav = qml_nav.Nav(core=None)
    lt = LogicTableBridge(nav)
    assert lt.second is not None
    assert lt.second.view["other"] is False
    assert lt.second.view["text"] == ""
    lt.askAi("simplifica A'B + AC")
    assert lt.second.view["state"] == ""

    ds = DiscreteBridge(nav)
    assert ds.second is not None
    assert ds.second.view["other"] is False
    assert ds.second.view["text"] == ""
    ds.askAi("y[n] = 0.5*y[n-1] + x[n]")
    assert ds.second.view["state"] == ""
