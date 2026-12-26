# SPDX-License-Identifier: MIT
"""Pruebas de cierre de segunda ronda en los 6 laboratorios:
- Señales (buscador): transformada inversa, serie de Fourier con palabras, Chebyshev con rizado, FIR por coeficientes, capacidad de Shannon.
- Matemáticas: series cerradas cosh(1), sinh(1), cosh(x), sinh(x).
- Física: persona + bicicleta como dos masas juntas, patinador que empuja a otro (empujarse).
- Circuitos: frases encadenadas en circuit_told.py («y todo en serie con una de 4 Ω»).
- Aeroespacial / Lógica digital: validación Regla 11 con ejemplos publicados de referencia.
"""

from __future__ import annotations

import json
import math
from decimal import Decimal

import pytest

from academic_core.application import circuit_told, logic_calcs, math_solver, physics_phrases
from academic_core.application.statement_labs import found
from academic_core.domain.circuits.satcom import link_problems as LP


def _asked(text: str):
    e = next(iter(found(text)), None)
    if e is None:
        return None
    kind, _bar, args = e.go.partition("|")
    return [kind.removeprefix("tell:"), *json.loads(args)]


@pytest.mark.parametrize("text, expected_kind", [
    ("Transformada inversa de Fourier de Π(f/4)", "fourier"),
    ("Antitransformada de Fourier de 2·sinc(2f)", "fourier"),
    ("Serie de Fourier de una onda cuadrada de periodo 2 s", "fourier_periodic"),
    ("Filtro paso bajo Chebyshev de orden 4 a 1 kHz con rizado de 1 dB", "chebyshev"),
    ("Filtro FIR paso bajo de 31 coeficientes a 1 kHz con muestreo de 8 kHz", "filter_fir"),
    ("Capacidad de Shannon de un canal de 3 kHz con SNR de 30 dB", "shannon"),
])
def test_signals_search_wave2(text, expected_kind):
    res = _asked(text)
    assert res is not None, text
    assert res[0] == expected_kind


def test_math_series_closed_form_cosh_and_sinh():
    r_cosh = math_solver.solve("serie", {"calculo": "suma", "termino": "1/(2*n)!", "var": "n", "n0": 0})
    assert r_cosh.seal["id"] == "ok"
    assert "cosh(1)" in r_cosh.rows[0]["text"]

    r_sinh = math_solver.solve("serie", {"calculo": "suma", "termino": "1/(2*n+1)!", "var": "n", "n0": 0})
    assert r_sinh.seal["id"] == "ok"
    assert "senh(1)" in r_sinh.rows[0]["text"] or "sinh(1)" in r_sinh.rows[0]["text"]

    r_pow = math_solver.solve("serie", {"calculo": "suma_potencias", "termino": "x^(2*n)/(2*n)!", "var": "n", "x": "x", "n0": 0})
    assert r_pow.seal["id"] == "ok"
    assert "cosh(x)" in r_pow.rows[0]["text"]


def test_physics_skater_push_and_rider_bicycle():
    skater = physics_phrases.by_topic("Un patinador de 60 kg empuja a otro de 40 kg en reposo; el primero sale a 2 m/s. ¿Qué velocidad adquiere el segundo?")
    assert skater is not None
    assert skater.op == "despeje_de_formulas"
    assert skater.entry["tema"] == "empujarse"
    from academic_core.domain.circuits.mathlab.trace import Trace
    from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas

    out = despejar_formulas(skater.entry, Trace())
    assert math.isclose(float(out["valores"]["velocidad_2_en_empujarse_m_s"]), 3.0, rel_tol=1e-6)

    rider = physics_phrases.by_topic("Una persona de 60 kg en una bicicleta de 15 kg va a 10 m/s. ¿Cuál es su energía cinética?")
    assert rider is not None
    assert rider.op == "despeje_de_formulas"
    assert rider.entry["tema"] == "energia"
    out_r = despejar_formulas(rider.entry, Trace())
    assert math.isclose(float(out_r["valores"]["energia_cinetica_J"]), 3750.0, rel_tol=1e-6)


def test_circuit_told_todo_en_serie():
    res = circuit_told.read("Dos resistencias de 6 Ω y 3 Ω en paralelo y todo en serie con una de 4 Ω conectadas a una pila de 12 V. ¿Qué corriente sale de la pila?")
    assert res is not None
    assert "R1" in res["text"] and "R2" in res["text"] and "R3" in res["text"]


def test_rule11_digital_mano_ciletti_and_aero_itur():
    # Mano & Ciletti, Digital Design 5th ed., Example 1.2: (41)_10 = (101001)_2
    out = logic_calcs.run("bases", {"numero": "41", "origen": "10", "destino": "2"})
    assert not out.error
    assert out.headline.replace(" ", "") == "101001"

    # ITU-R P.525 / Maral & Bousquet: FSPL at f=12 GHz, d=38000 km -> 205.62 dB
    budget = LP.statement_link_budget(
        tx_power_dbw=Decimal("20"),
        tx_gain_dbi=Decimal("34"),
        tx_feeder_loss_db=Decimal("1"),
        distance_km=Decimal("38000"),
        frequency_ghz=Decimal("12"),
        misc_loss_db=Decimal("1"),
        rx_gain_dbi=Decimal("40"),
        system_temperature_k=Decimal("150"),
        bandwidth_mhz=Decimal("27"),
        bit_rate_bps=Decimal("30000000"),
        scheme="qpsk",
        target_ber=Decimal("1e-6"),
    )
    assert math.isclose(float(budget.fspl_db), 205.62, abs_tol=0.05)
