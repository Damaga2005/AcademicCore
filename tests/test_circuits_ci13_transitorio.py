# SPDX-License-Identifier: MIT
"""CI-13 ola 11: pregunta ``circuito`` también por su respuesta temporal (§15.4.3 punto 3).

Oráculos propios: v(t) = 1 − e^(−t/τ) del RC y la del RL (corriente) con `math.exp`; la
respuesta de un RLC con la fórmula cerrada de `cmath`.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import circuito as CI

RC = "R1 IN OUT 1k\nC1 OUT 0 1u"          # τ = 1 ms


def _ej(**o):
    obj = {"id": "c", "tipo": "circuito", "puntos": 4, "referencia": RC, "dc": False,
           "frecuencias": ["1 kHz"], "transitorio": {"tstop": "5 ms"}}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "T", "datos": {}, "objetivos": [obj]}


def _paso(crudo, red):
    ej = carga(crudo)
    return corrige(ej, {"c": red}).por_paso[0]


def test_la_referencia_del_rc_sigue_la_exponencial():
    # El oráculo es la forma cerrada, no el integrador.
    tstop, n, pasos, ref = carga(_ej()).objetivos[0].transitorio
    assert n == 10 and pasos == 500 and float(tstop) == 0.005
    for k, v in enumerate(ref, start=1):
        t = 0.005 * k / 10
        assert float(v) == pytest.approx(1 - math.exp(-t / 1e-3), abs=2e-5), k


def test_rc_equivalente_correcto_y_distinto_no():
    ok = _paso(_ej(), "R1 IN OUT 2k\nC1 OUT 0 0.5u")                 # mismo τ y misma H
    assert ok.estado == "correcto" and "instantes del transitorio" in " ".join(ok.notas)
    assert _paso(_ej(), "R1 IN OUT 1k\nC1 OUT 0 2u").estado == "incorrecto"       # τ = 2 ms
    # una carga de 1 GΩ cambia el transitorio por debajo de la tolerancia: sigue siendo correcto
    assert _paso(_ej(), "R1 IN OUT 1k\nC1 OUT 0 1u\nR2 OUT 0 1000meg").estado == "correcto"
    # y una de 1 kΩ lo cambia mucho (la tensión final baja a la mitad)
    assert _paso(_ej(), "R1 IN OUT 1k\nC1 OUT 0 1u\nR2 OUT 0 1k").estado == "incorrecto"


def test_mensaje_de_contraejemplo_en_el_tiempo():
    # A 1 MHz los dos RC dan |H| ≈ 1e-4 V, por debajo de tol_abs = 1 mV: la alterna no distingue
    # y lo que falla es el transitorio, con su contraejemplo temporal.
    c = _ej(frecuencias=["1 MHz"], tol_abs="1 mV")
    r = _paso(c, "R1 IN OUT 1k\nC1 OUT 0 2u")
    assert r.estado == "incorrecto"
    assert any("contraejemplo en t =" in n and "condiciones iniciales nulas" in n for n in r.notas), r.notas


def test_rl_contra_la_formula_cerrada():
    # Salida = tensión en R de un RL serie: v_R(t) = 1 − e^(−t R/L); τ = L/R = 1 ms con L = 1 H, R = 1 kΩ.
    ref = "L1 IN OUT 1\nR1 OUT 0 1k"
    c = _ej(referencia=ref, frecuencias=["1 kHz"])
    ej = carga(c)
    _t, n, _p, vals = ej.objetivos[0].transitorio
    for k, v in enumerate(vals, start=1):
        assert float(v) == pytest.approx(1 - math.exp(-0.005 * k / 10 / 1e-3), abs=5e-5)
    assert corrige(ej, {"c": "L1 IN OUT 2\nR1 OUT 0 2k"}).por_paso[0].estado == "correcto"


def test_rlc_subamortiguado_contra_la_forma_cerrada():
    # Serie RLC, salida en C: L = 10 mH, C = 1 µF, R = 20 Ω → ω0 = 10 krad/s, ζ = 0,1.
    ref = "R1 IN A 20\nL1 A OUT 10m\nC1 OUT 0 1u"
    ej = carga(_ej(referencia=ref, frecuencias=["1 kHz"], transitorio={"tstop": "2 ms", "pasos": 1000}))
    tstop, n, _p, vals = ej.objetivos[0].transitorio
    w0, z = 1e4, 0.1
    wd = w0 * math.sqrt(1 - z * z)
    for k, v in enumerate(vals, start=1):
        t = float(tstop) * k / n
        esp = 1 - math.exp(-z * w0 * t) * (math.cos(wd * t) + z / math.sqrt(1 - z * z) * math.sin(wd * t))
        assert float(v) == pytest.approx(esp, abs=2e-3), k


def test_no_lineal_queda_para_revision():
    ej = carga(_ej(referencia=RC, transitorio={"tstop": "5 ms"}))
    r = corrige(ej, {"c": "R1 IN OUT 1k\nD1 OUT 0 DM\n.MODEL DM D"}).por_paso[0]
    assert r.estado in ("ilegible", "no_verificado", "incorrecto")      # el lector ya rehúsa modelos


@pytest.mark.parametrize("t, motivo", [
    ("x", "transitorio:"),
    ({}, "transitorio:"),
    ({"tstop": "5 V"}, "tiempo positivo"),
    ({"tstop": "-5 ms"}, "tiempo positivo"),
    ({"tstop": "5 ms", "instantes": 0}, "instantes"),
    ({"tstop": "5 ms", "instantes": 51}, "instantes"),
    ({"tstop": "5 ms", "pasos": 50}, "pasos"),
    ({"tstop": "5 ms", "pasos": 3000}, "pasos"),
    ({"tstop": "5 ms", "instantes": 7, "pasos": 500}, "múltiplo"),
    ({"tstop": "5 ms", "extra": 1}, "transitorio:"),
])
def test_transitorio_invalido(t, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_ej(transitorio=t))


def test_sin_transitorio_todo_sigue_igual():
    c = _ej()
    del c["objetivos"][0]["transitorio"]
    ej = carga(c)
    assert ej.objetivos[0].transitorio is None
    assert corrige(ej, {"c": RC}).por_paso[0].estado == "correcto"


def test_esperado_menciona_el_transitorio():
    assert "transitorio: 10 instantes" in carga(_ej()).objetivos[0].corrige("", {}).esperado
