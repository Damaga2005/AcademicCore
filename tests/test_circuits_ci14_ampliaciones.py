# SPDX-License-Identifier: MIT
"""Tests de ampliaciones CI-14: capas L5/L7 ampliadas y SesionAsistida fuera de DC lineal."""

from __future__ import annotations

from academic_core.domain.circuits.circuits.calc_dc import calc_divisor
from academic_core.domain.circuits.tutor.esquema import (
    ABIERTO, CORTO, CORTO_V, DIODO_OFF, DIODO_ON, IMP_C_S, IMP_L_S, capas_de_paso,
)
from academic_core.domain.circuits.tutor.explicable import PasoE, desde_resultado
from academic_core.domain.circuits.tutor.modos import SesionAsistida


def test_capas_de_paso_reconoce_continua_tramos_pasivado_y_laplace():
    # 1. Régimen permanente DC: condensadores en circuito abierto y bobinas en cortocircuito
    p_dc = PasoE(
        1, "TRANSFORM", "continua", "", "condensadores en circuito abierto y bobinas en cortocircuito",
        "", "en DC ω=0", "", "", (),
    )
    cap_dc = capas_de_paso(p_dc, ["V1", "R1", "C1", "L1"], ["n1", "0"])
    assert cap_dc.sustituciones["C1"] == ABIERTO
    assert cap_dc.sustituciones["L1"] == CORTO
    assert cap_dc.roles["C1"] == "removed"
    assert cap_dc.roles["L1"] == "removed"

    # 2. Diodos y BJT a tramos
    p_tr = PasoE(
        2, "SOLVE", "tramos", "", "D1 ON, D2 OFF, Q1 ACTIVA, Q2 CORTE",
        "", "estados comprobados", "", "", (("D1 conduce", "CONFIRMADA"),),
    )
    cap_tr = capas_de_paso(p_tr, ["D1", "D2", "Q1", "Q2"], ["n1", "0"])
    assert cap_tr.sustituciones["D1"] == DIODO_ON
    assert cap_tr.sustituciones["D2"] == DIODO_OFF
    assert cap_tr.roles["D1"] == "focus"
    assert cap_tr.roles["D2"] == "removed"
    assert cap_tr.sustituciones["Q1"] == "→ activa"
    assert cap_tr.roles["Q2"] == "removed"

    # 3. Red pasivada + Laplace
    p_lap = PasoE(
        3, "TRANSFORM", "laplace", "", "Anular fuentes independientes; C1 → 1/(s*C1) y L1 → s*L1",
        "", "transformada", "", "", (),
    )
    cap_lap = capas_de_paso(p_lap, ["V1", "C1", "L1"], ["n1", "0"])
    assert cap_lap.sustituciones["V1"] == CORTO_V
    assert cap_lap.sustituciones["C1"] == IMP_C_S
    assert cap_lap.sustituciones["L1"] == IMP_L_S


def test_sesion_asistida_desde_explicable_no_dc():
    res = calc_divisor("10 V", "1 kohm", "1 kohm")
    exp = desde_resultado(res)
    ses = SesionAsistida.desde_explicable(exp)
    assert ses.siguiente is not None
    # Contestar con el valor correcto de la primera incógnita
    clave = ses.siguiente
    val_esperado = ses._ref[clave]
    ev = ses.paso(str(float(val_esperado)))
    assert ev.ok is True
    assert clave in ses.hechas
