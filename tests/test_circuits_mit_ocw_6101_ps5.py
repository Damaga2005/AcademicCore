# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.101 (primavera 2007) PS5: solucion oficial ``st07_ps5solution.pdf`` (CC BY-NC-SA 4.0).

PDF no versionado: ver docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (SHA-256 y descarga).

Alcance y limites (AGENTS.md):
- El zip de OCW solo trae la SOLUCION de PS5, no el enunciado ni las figuras. P1 (inversor con carga): el circuito se deduce sin
  ambiguedad de las ecuaciones impresas.
- Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la version anterior elegia valores de v1, R1,
  R2 y RL (la respuesta impresa es simbolica) y calculaba i3 por KCL en la prueba. Ahora el MNA simbolico da vo e i3 (la corriente
  que entra en la salida del op-amp) y se comparan con las expresiones impresas en 6 juegos de valores (comparacion, no solucion).
  P2-P4 (sin figura: solo ecuaciones y aritmetica impresas) son PARCIALES en ``test_circuits_mit_ocw_6003_6101_formulas_motor.py``.
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "P1(a)": ("vo/v1 = -R2/R1 (la carga no lo cambia)", "motor: solucion_mna simbolico"),
    "P1(b)": ("i3 = (v1/R1)(1 + R2/RL)", "motor: solucion_mna simbolico (corriente de salida del op-amp)"),
    "P2-P4": ("ecuaciones y aritmetica impresas", "EN OTRO FICHERO: test_circuits_mit_ocw_6003_6101_formulas_motor.py (PARCIAL)"),
}


def _solucion():
    c = Circuit("ps5p1")
    for ref, t, x, pins in (
            ("V1", "V", "1 V", {"+": "i", "-": "0"}), ("R1", "R", "1 kohm", {"1": "i", "2": "n"}),
            ("R2", "R", "1 kohm", {"1": "n", "2": "o"}), ("R3", "R", "1 kohm", {"1": "o", "2": "0"}),
            ("O1", "O", None, {"+": "0", "-": "n", "o": "o"})):
        c.add(Component(ref, t, q(x) if x is not None else None, pins))
    s = MS.solucion_mna(c, {"V1": "v_1", "R1": "R1", "R2": "R2", "R3": "R_L"})
    assert s is not None and s.estado == "SOLVED", s
    return s


def _igual(texto_motor, oficial):
    e, rnd = mx.parse(texto_motor), random.Random(7)
    for _ in range(6):
        env = {k: rnd.uniform(0.5, 9.0) for k in ("v_1", "R1", "R2", "R_L")}
        assert mx.valor_real(e, env) == pytest.approx(oficial(**env), rel=1e-9), env


def test_p1a_tension_de_salida():
    _igual(_solucion().tensiones["o"].texto, lambda v_1, R1, R2, R_L: -R2 / R1 * v_1)            # oficial: vo = -(R2/R1) v1


def test_p1b_corriente_de_salida_del_op_amp():
    _igual(_solucion().corrientes["O1"].texto, lambda v_1, R1, R2, R_L: v_1 / R1 * (1 + R2 / R_L))   # oficial: i3 = (v1/R1)(1 + R2/RL)


def test_catalogo_cuenta_honestamente():
    assert sum(v[1].startswith("motor") for v in CATALOGO.values()) == 2 and len(CATALOGO) == 3
