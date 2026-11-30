# SPDX-License-Identifier: MIT
"""CI-14 (2026-11-28): «predice y corrige» y «encuentra el error» fuera de DC lineal (transitorio,
régimen sinusoidal y calculadoras). Antes solo había preguntas sobre resultados en V y A de un
``InformeDC``.

Oráculos a mano: RC con R = 1 kΩ, C = 1 µF → τ = RC = 1 ms; carga de 2 V a 10 V. RL serie a
159,155 Hz con X_L = 10 Ω y R = 10 Ω, 10 V de pico → |V_L| = 10/√2 = 7,071 V. Divisor de base del
BJT (R1 = R2 = 10 kΩ, 12 V... ``_bjt_q``): V_B se lee del propio Thévenin de base con la caída
en R_B por I_B, así que se compara con la cifra del motor solo en la prueba de la unidad.
"""

from __future__ import annotations

import pytest

from academic_core.application import circuits_tutor_cobertura as CO
from academic_core.application.circuits_tutor import CircuitTutorService
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.tutor import modos as MO

RL = parse_spice("t\nV1 a 0 10\nR1 a b 10\nL1 b 0 10m\n.end\n")[0]


@pytest.fixture()
def svc():
    return CircuitTutorService()


def _sesion(svc, fuente):
    return svc.sesion_estudio(svc.explicable(fuente), MO.MAX_PREGUNTAS)


def _responde_a(ses, enunciado_contiene, respuesta):
    while ses.actual is not None:
        q = ses.enunciado_actual()
        if enunciado_contiene in q["enunciado"]:
            return ses.responde(respuesta)
        ses.responde("0")
    raise AssertionError(f"no hay pregunta con {enunciado_contiene!r}")


def test_transitorio_tau_y_valores_iniciales_y_finales(svc):
    e = CO._transitorio()
    assert _responde_a(_sesion(svc, e), "τ", "1 ms").ok
    assert _responde_a(_sesion(svc, e), "x(0+)", "2 V").ok
    assert _responde_a(_sesion(svc, e), "x(∞)", "10 V").ok
    mal = _responde_a(_sesion(svc, e), "τ", "0.5 ms")
    assert not mal.ok and mal.error_tipico == "mitad"
    assert _responde_a(_sesion(svc, e), "τ", "1 V").estado == "dimension"


def test_fasorial_modulo_de_la_tension_en_la_bobina(svc):
    f = solve_fasorial(RL, "159.155 Hz")
    assert _responde_a(_sesion(svc, f), "|V(b)|", "7.071 V").ok
    mal = _responde_a(_sesion(svc, f), "|V(b)|", "5 V")             # el eficaz en vez del pico
    assert not mal.ok and mal.error_tipico == "eficaz-pico" and "√2" in mal.explicacion


def test_calculadora_sin_unidad_declarada_pide_el_numero(svc):
    ses = _sesion(svc, CO._bjt_q())
    q = ses.enunciado_actual()
    assert "no declara su unidad" in q["enunciado"] and q["unidad"] == ""
    assert ses.responde(ses.actual.correcta).ok
    ses2 = _sesion(svc, CO._bjt_q())
    assert ses2.responde(ses2.actual.correcta + " V").estado == "dimension"


@pytest.mark.parametrize("fuente", ["transitorio", "fasorial", "pll"])
def test_encuentra_el_error_fuera_de_dc(svc, fuente):
    prod = {"transitorio": CO._transitorio, "fasorial": lambda: solve_fasorial(RL, "159.155 Hz"),
            "pll": dict((i, p) for i, _f, p in CO.EXTRA)["pll"]}[fuente]
    e = svc.explicable(prod())
    vistos = set()
    for semilla in range(40):
        try:
            d = svc.desafio_error(e, semilla)
        except Exception:  # noqa: BLE001 - un error que no cambia el valor se rehúsa (ModoInvalido)
            continue
        assert 0 <= d.indice < len(d.lineas)
        assert MO.evalua_error(d, d.indice).ok and not MO.evalua_error(d, (d.indice + 1) % len(d.lineas)).ok
        vistos.add(d.error_id)
    assert len(vistos) >= 3


def test_metodos_y_asistido_siguen_siendo_de_dc(svc):
    """Comparar métodos y «aplica tú el paso» son de métodos DC: con un circuito con L se rehúsa."""
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError, match="DC lineal"):
        svc.sesion_asistida("t\nV1 a 0 10\nR1 a b 10\nL1 b 0 10m\n.end\n")
