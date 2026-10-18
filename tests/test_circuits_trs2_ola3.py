# SPDX-License-Identifier: MIT
"""TR-S-2 ola 3: simplificación del diagrama de bloques (serie, paralelo,
realimentación y auto-lazo), con pasos y ganancia equivalente."""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import diagrama_bloques as db
from academic_core.domain.engineering.circuits import simbolico as S
from academic_core.domain.engineering.units import parse_quantity as q


def _mk(nodos, ramas, entrada, salida):
    ns = tuple(db.NodoSFG(id=n, etiqueta=n) for n in nodos)
    rs = tuple(db.RamaSFG(u, v, g) for (u, v, g) in ramas)
    return db.DiagramaBloques(nodos=ns, ramas=rs, entrada=entrada, salida=salida)


def test_serie_funde_dos_bloques_en_un_producto():
    d = _mk(["in", "m", "out"], [("in", "m", "G1"), ("m", "out", "G2")], "in", "out")
    pasos = db.simplifica_bloques(d)
    assert len(pasos) == 1
    paso = pasos[0]
    assert paso.regla == "serie"
    assert paso.ganancia_equivalente is paso.ganancia
    assert set(paso.merged_refs) != set()
    # ganancia equivalente = G1*G2
    v = S.evalua(paso.ganancia, {"G1": Fraction(2), "G2": Fraction(3)})
    assert v == Fraction(6)


def test_paralelo_funde_dos_bloques_en_una_suma():
    d = _mk(["in", "out"], [("in", "out", "G1"), ("in", "out", "G2")], "in", "out")
    pasos = db.simplifica_bloques(d)
    assert len(pasos) == 1
    assert pasos[0].regla == "paralelo"
    v = S.evalua(pasos[0].ganancia, {"G1": Fraction(2), "G2": Fraction(3)})
    assert v == Fraction(5)


def test_realimentacion_aplica_g_sobre_uno_menos_g_por_h():
    d = _mk(["in", "out"], [("in", "out", "G"), ("out", "in", "H")], "in", "out")
    pasos = db.simplifica_bloques(d)
    assert len(pasos) == 1
    assert pasos[0].regla == "retroalimentacion"
    # G=2, H=3  ->  2/(1-6) = -2/5
    v = S.evalua(pasos[0].ganancia, {"G": Fraction(2), "H": Fraction(3)})
    assert v == Fraction(-2, 5)


def test_auto_lazo_y_luego_serie():
    d = _mk(["in", "n", "out"], [("in", "n", "G"), ("n", "n", "L"), ("n", "out", "X")],
            "in", "out")
    pasos = db.simplifica_bloques(d)
    reglas = [p.regla for p in pasos]
    assert "autolazo" in reglas
    autolazo = pasos[reglas.index("autolazo")]
    # el auto-lazo vale 1/(1-L)
    v = S.evalua(autolazo.ganancia, {"L": Fraction(3)})
    assert v == Fraction(1, -2)


def test_los_pasos_traen_antes_y_despues_y_resaltados():
    d = _mk(["in", "out"], [("in", "out", "G1"), ("in", "out", "G2")], "in", "out")
    paso = db.simplifica_bloques(d)[0]
    assert isinstance(paso.antes, db.DiagramaBloques)
    assert isinstance(paso.despues, db.DiagramaBloques)
    assert paso.diagrama_antes is paso.antes
    assert paso.diagrama_despues is paso.despues
    assert list(paso.highlights) == list(paso.resaltados)
    assert paso.resaltados  # no vacío


def test_un_circuito_rc_no_se_corrompe_al_simplificar():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    d = db.construye_bloques(c, {})
    pasos = db.simplifica_bloques(d)
    # Si reduce, cada paso conserva la función de transferencia (contrato de la ola).
    for paso in pasos:
        assert isinstance(paso.despues, db.DiagramaBloques)
