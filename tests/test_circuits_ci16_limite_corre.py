# SPDX-License-Identifier: MIT
"""CI-16 E11: el tope de pasos del transitorio por la simulación de la página «Circuitos»
(`simulacion.corre`) y por la cola de CI-6, no solo por `LabService`.

**Defecto corregido**: con el motor exacto, un transitorio que llegaba a `MAX_TRANSIENT_STEPS`
salía de `corre` como `InvarianteRota` con el diagnóstico en inglés («max_steps (step budget
exhausted (N))»), y la interfaz lo enseñaba como un fallo interno. Ahora es un límite
(`AC-LIM-001`) con el número y qué hacer, en español; la cola lo marca con ese código. El texto
sale de `limites_texto.texto_de_limite`, el mismo que usa `LabService` (un solo sitio).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

import academic_core.domain.circuits.mna.transient as T
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.limites_texto import texto_de_limite
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q
from academic_core.errors import to_ui_error


def _rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


TRAN = Analisis("TRAN", {"mira": "out", "tstop": "1e-3", "h": "1e-5"})


def test_corre_dice_el_tope_de_pasos_como_limite(monkeypatch):
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 3)
    with pytest.raises(Exception) as info:
        corre(_rc(), TRAN)
    ui = to_ui_error(info.value)
    assert ui.error_code == "AC-LIM-001", ui
    assert "tope de 3 pasos" in ui.safe_message and "acorta t_stop" in ui.safe_message
    assert "budget" not in ui.safe_message and "max_steps" not in ui.safe_message


def test_la_cola_lo_marca_como_limite(monkeypatch):
    from academic_core.application.simulacion_cola import ColaSimulacion
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 3)
    cola = ColaSimulacion()
    tid = cola.encola(_rc(), TRAN)
    t = cola.espera(tid, timeout=60)
    assert t.estado == "fallido" and t.codigo == "AC-LIM-001", (t.estado, t.codigo)
    assert "tope de 3 pasos" in t.mensaje and "budget" not in t.mensaje


def test_sin_tope_el_transitorio_sale_igual():
    r = corre(_rc(), TRAN)
    assert len(r.puntos) > 10


@pytest.mark.parametrize(("diagnostico", "esperado"), [
    ("step budget exhausted (1000000)", "tope de 1 000 000 pasos"),
    ("memory budget exhausted: 10 steps × 4 unknowns exceed 40 samples; shorten tstop",
     "tope de 40 muestras en memoria"),
    ("iterations 100001 > MAX_MC_ITERATIONS=100000", "hasta 100 000 iteraciones"),
    ("matrix is singular", None),
])
def test_el_texto_de_cada_limite(diagnostico, esperado):
    texto = texto_de_limite((diagnostico,))
    if esperado is None:
        assert texto is None
    else:
        assert texto.startswith("Se alcanzó un límite") and esperado in texto, texto
