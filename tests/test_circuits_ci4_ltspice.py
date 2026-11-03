# SPDX-License-Identifier: MIT
"""CI-4 §7.2/§7.3/§7.6.3 contra **LTspice real** (oráculo independiente, externo).

Se ejecuta solo con `ACORE_LTSPICE` apuntando a un lanzador que reciba la
ruta absoluta de un netlist y deje al lado su `.raw` en ASCII (en Linux,
`tests/circuits_ltspice_wine.sh` con `LTSPICE_EXE`; ver su cabecera). Se
contrastó con **LTspice 26.1.1 para Windows bajo wine 9.0** (la versión que
escribe el `.log` sale en el informe de cada prueba si falla).

Qué se compara: las tensiones de nudo (y corrientes del banco) que da
LTspice para el netlist que exporta el laboratorio en su variante `ltspice`
contra las del motor exacto. Tolerancias: `reltol=1e-9` en LTspice, `gmin`
anulado, y la `Vt` de LTspice no se impone (las piezas con unión llevan la
`Vt` de 27 °C del motor: la diferencia de constantes k/q entre programas se
absorbe en la tolerancia relativa de 1e-5, que se dice en cada prueba).

Qué **no** demuestra: PSpice (no hay versión ejecutable sin licencia de
Cadence en el entorno), ni las versiones de LTspice anteriores a 26.
"""

from __future__ import annotations

import os
import re
from dataclasses import replace

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    SERIE_AULA,
    componente_de,
)
from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit
from academic_core.domain.circuits.units import parse_quantity as q

LANZADOR = os.environ.get("ACORE_LTSPICE", "")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(not LANZADOR, reason="sin ACORE_LTSPICE (LTspice no está en el entorno)"),
]

from circuits_ltspice import ltspice as _ltspice


def _v(c):
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    return {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}


def _compara(netlist, c, nudos, rel=1e-6, abs_=1e-9):
    cuerpo = re.sub(r"(?im)^\.(op|end)\s*$", "", netlist).rstrip()
    lt = _ltspice(cuerpo + "\n.op")
    motor = _v(c)
    for n in nudos:
        assert motor[n] == pytest.approx(lt[f"v({n.lower()})"][0], rel=rel, abs=abs_), (n, netlist)


def test_param_y_expresiones_en_valores():
    c = Circuit("p")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("I1", "I", q("1 A"), {"+": "0", "-": "out"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("1 ohm"), {"1": "out", "2": "0"}))
    c.add(Component("G1", "G", q("1 S"), {"+": "out", "-": "0"}, {"cp": "in", "cn": "0"}))
    for n, e in (("ri", "4k7"), ("rf", "{3.3*ri}"), ("vin", "{2**3/2}"), ("i0", "{vin/rf}"),
                 ("gm", "{1/(2*rf)}")):
        c = P.fija_parametro(c, n, e)
    for ref, e in (("V1", "{vin}"), ("I1", "{i0*0.7}"), ("R1", "{ri}"),
                   ("R2", "{rf+sqrt(ri*ri)}"), ("G1", "{gm}")):
        c = P.fija_expresion(c, ref, e)
    texto, _ = SP.genera_spice_informe(c, "ltspice")
    _compara(texto, c, ["in", "out"])


def _hoja_divisor():
    h = Circuit("DIVP")
    h.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    h.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    h = P.fija_parametro(h, "ra", "1k")
    h = P.fija_parametro(h, "rb", "{ra}")
    h = P.fija_expresion(h, "R1", "{ra}")
    h = P.fija_expresion(h, "R2", "{rb}")
    return B.SubSheet("DIVP", (("a", "l"), ("b", "r")), h)


def test_params_de_hoja_jerarquica():
    c = Circuit("top")
    c.add(Component("V1", "V", q("9 V"), {"+": "in", "-": "0"}))
    for ref, salida in (("X1", "m1"), ("X2", "m2")):
        c.add(Component(ref, "X", None, {"a": "in", "b": salida},
                        {"sheet": "DIVP", "pins": [["a", "l"], ["b", "r"]]}))
    c = P.fija_parametro(c, "g", "3k")
    hoja = _hoja_divisor()
    c = P.fija_parametros_instancia(c, "X1", {"ra": "{g}"}, hoja)
    c = P.fija_parametros_instancia(c, "X2", {"rb": "2k"}, hoja)
    texto, _ = SP.genera_spice_jerarquico(c, {"DIVP": hoja}, "ltspice")
    plano = B.aplanar(c, {"DIVP": hoja})
    _compara(texto, plano, ["m1", "m2"])


def _vt27(comp):
    return replace(comp, parameters={**comp.parameters, "Vt": Quantity(VT_TNOM, parse_unit("V"))})


def test_param_en_model_de_d_q_m():
    c = Circuit("m")
    c.parametros = {"is0": "1e-14", "beta": "120", "k": "1e-4"}
    c.add(Component("V1", "V", q("5 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("2.2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("680 kohm"), {"1": "vcc", "2": "b"}))
    c.add(_vt27(componente_de(SERIE_AULA.item("aula.Q.npn"), "Q1", {"C": "c", "B": "b", "E": "0"})))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "vcc", "2": "a"}))
    c.add(_vt27(componente_de(SERIE_AULA.item("aula.D"), "D1", {"A": "a", "K": "0"})))
    c.add(Component("R4", "R", q("10 kohm"), {"1": "vcc", "2": "d"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(componente_de(SERIE_AULA.item("aula.M.n"), "M1", {"D": "d", "G": "g", "S": "0", "B": "0"}))
    c = P.fija_expresion_modelo(c, "Q1", "Bf", "{beta}")
    c = P.fija_expresion_modelo(c, "Q1", "Is", "{is0}")
    c = P.fija_expresion_modelo(c, "D1", "Is", "{is0*100}")
    c = P.fija_expresion_modelo(c, "M1", "Kp", "{k*2}")
    texto, _ = SP.genera_spice_informe(c, "ltspice")
    # k/q de LTspice ≠ SI 2019: la tensión de las uniones difiere ~1e-7 relativo
    _compara(texto, c, ["c", "a", "d"], rel=1e-5)


def test_importado_con_area_y_w_por_expresion():
    net = """t
.param is0=1e-14 beta=150 k=2 ar=3 kp0=50u w=20u
V1 vcc 0 DC 5
R1 vcc c 1k
R2 vcc b 470k
Q1 c b 0 QX area={ar}
D1 vcc d DX
R3 d 0 1k
M1 m g 0 0 MX W={w} L=10u
R4 vcc m 10k
V2 g 0 DC 2
.model QX NPN(IS={is0} BF={beta*k / 2} BR=1)
.model DX D(IS={ is0 * 10 } N=1.5)
.model MX NMOS(LEVEL=1 KP={kp0} VTO={0.5+0.3})
.end
"""
    c, _ = SP.parse_spice(net)
    c2 = P.reemplaza_parametros(c, {**c.parametros, "beta": "50", "ar": "1", "w": "40u"})
    texto, _ = SP.genera_spice_informe(c2, "ltspice")
    _compara(texto, c2, ["c", "d", "m"], rel=1e-5)


def test_params_importados_igual_que_ltspice():
    net = ("t\n.param g=3\nV1 1 0 DC 1\nX1 1 n1 RR PARAMS: RV={2k*g}\nX2 n1 n2 RR\n"
           "X3 n2 0 EXT params: a=2\n"
           ".subckt RR a b PARAMS: RV=1k\n.param doble={2*RV}\nR1 a b {doble}\n.ends\n"
           ".subckt EXT p q params: a=1\nXI p q INT params: b={a*10}\n.ends\n"
           ".subckt INT p q params: b=5\nR1 p q {b*100}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas
    _compara(net, c, ["n1", "n2"], rel=1e-9)


def test_banco_del_diodo_igual_que_ltspice():
    from academic_core.domain.circuits.circuits.banco_caracterizacion import caracteriza
    d = _vt27(componente_de(SERIE_AULA.item("aula.D"), "D1", {"A": "a", "K": "0"}))
    banco = caracteriza("D", d.parameters)
    lt = _ltspice("t\nV1 a 0 DC 0\nD1 a 0 DX\n.model DX D(IS=1e-14 N=1)\n.dc V1 0 0.8 0.05")
    corrientes = [-x for x in lt["i(v1)"]]
    assert len(corrientes) == len(banco.curvas[0].puntos)
    for (_v_, i), i_lt in zip(banco.curvas[0].puntos, corrientes):
        # mismo motivo que arriba: e^{V/Vt} amplifica la diferencia de k/q
        assert float(i) == pytest.approx(i_lt, rel=5e-5, abs=1e-18)
