# SPDX-License-Identifier: MIT
"""CI-0 cierre: el formato `circuits/1` (Anexo B.1) conserva los parámetros.

Defecto encontrado al auditar el cierre (gate `GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md`):
`SchematicDoc.from_circuit` escribía cada parámetro con `str(v)`, que para una
`Quantity` es su `repr` de Python («Quantity(value=Decimal('1E-14'), …)»), y
`to_circuit` lo devolvía como **texto**: el diodo, el BJT, el MOSFET y el JFET
volvían del formato sin poderse resolver (`INVALID`). Además, el nombre del
modelo se metía en `parameters`, que los motores exigen exactos.

El oráculo es el propio punto de trabajo **antes** de pasar por el formato:
ida y vuelta tiene que dar exactamente las mismas tensiones.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import schematic as SCH
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _tensiones(c):
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.diagnostics
    return {n.node: n.voltage.to_base() for n in r.node_voltages}


def _ida_y_vuelta(c):
    texto = SCH.SchematicDoc.from_circuit(c).to_json()
    assert "Quantity(" not in texto
    return SCH.SchematicDoc.from_json(texto).to_circuit(), texto


def _mixto():
    from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
    from academic_core.domain.circuits.units import Quantity
    c = Circuit("mixto")
    c.add(Component("V1", "V", q("10 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "g", "-": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "s"},
                    {"polarity": "NMOS", "Kp": Quantity(Decimal("5e-4"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(Decimal("0.02"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "s", "2": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "vdd", "B": "d", "E": "e"},
                    {"polarity": "NPN", "Is": q("1e-16 A"), "Bf": q("50"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "e", "K": "k"},
                    {"Is": q("1e-14 A"), "n": q("1.5"), "Vt": q("25.85 mV")}))
    c.add(Component("R4", "R", q("10 kohm"), {"1": "k", "2": "0"}))
    c.add(Component("J1", "J", None, {"D": "vdd", "G": "0", "S": "js"},
                    {"polarity": "NCHAN", "Idss": q("10 mA"), "Vp": q("3 V"),
                     "Lambda": Quantity(Decimal("0.01"), _unit1(LAMBDA_DIM))}))
    c.add(Component("R5", "R", q("1 kohm"), {"1": "js", "2": "0"}))
    return c


def test_ida_y_vuelta_conserva_el_punto_de_trabajo_exacto():
    c = _mixto()
    antes = _tensiones(c)
    c2, texto = _ida_y_vuelta(c)
    assert _tensiones(c2) == antes
    # texto exacto y legible (B.1)
    assert '"Is": "1E-14 A"' in texto and '"Vt": "25.85 mV"' in texto
    assert '"Kp": "0.0005 @-2,-4,6,3,0,0,0"' in texto


def test_el_nombre_del_modelo_no_entra_en_los_parametros_del_motor():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    c, _inf = parse_spice("t\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM\n"
                          ".model DM D(IS=1e-14 N=1)\n.end\n")
    c2, texto = _ida_y_vuelta(c)
    assert '"modelo": "DM"' in texto
    d = next(x for x in c2.components if x.ref == "D1")
    assert "spice_model_name" not in d.parameters
    assert d.metadata["spice_model_name"] == "DM"
    assert _tensiones(c2) == _tensiones(c)


@pytest.mark.parametrize("tipo, clave, texto, base", [
    ("D", "Is", "1e-14 A", Decimal("1e-14")),
    ("D", "Vt", "25.85 mV", Decimal("0.02585")),
    ("M", "Kp", "0.0002", Decimal("0.0002")),          # número pelado → unidades base
    ("M", "Lambda", "0.02 @-1,-2,3,1,0,0,0", Decimal("0.02")),
])
def test_param_de_texto_lee_los_campos_numericos(tipo, clave, texto, base):
    v = SCH.param_de_texto(tipo, clave, texto)
    assert v.to_base() == base


@pytest.mark.parametrize("tipo, clave, texto", [
    ("Q", "polarity", "NPN"),       # categórico: se queda texto
    ("R", "nota", "1 kohm"),        # clave fuera del registro: se respeta
    ("D", "Is", "mucho"),           # no es magnitud: se respeta (el motor dirá)
])
def test_param_de_texto_no_toca_lo_que_no_es_suyo(tipo, clave, texto):
    assert SCH.param_de_texto(tipo, clave, texto) == texto
