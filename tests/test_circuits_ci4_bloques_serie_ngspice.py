# SPDX-License-Identifier: MIT
"""CI-4 §7.2: los bloques de serie con transistores, exportados y simulados por ngspice.

El circuito con el bloque se exporta con `genera_spice_jerarquico` (la hoja
como `.subckt` con sus `params:`), ngspice lo simula y sus tensiones de nudo
se comparan con las del motor sobre el circuito aplanado.

Qué **no** cubre: el Sallen-Key, porque su op-amp ideal no tiene elemento
SPICE (el exportador lo escribe como comentario y avisa); su oráculo es la
fórmula cerrada de `test_circuits_ci4_bloques_serie.py`.
"""

from __future__ import annotations

import shutil

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import bloques_serie as BS
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

from test_circuits_ci4_parametros_ngspice import _op

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _x(ref, hoja, nets):
    return Component(ref, "X", None, dict(nets),
                     {"sheet": hoja.name, "pins": [[p, l] for p, l in hoja.pins]})


def _casos():
    ec = BS.hoja_serie("etapa_ec")
    c1 = Circuit("ec")
    c1.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c1.add(Component("V2", "V", q("0 V"), {"+": "i", "-": "0"}))
    c1.add(_x("X1", ec, {"in": "i", "vcc": "vcc", "out": "o"}))
    c1.add(_x("X2", ec, {"in": "i", "vcc": "vcc", "out": "o2"}))
    c1 = P.fija_parametros_instancia(c1, "X2", {"rb2": "12k", "rc": "3k3"}, ec)
    m = BS.hoja_serie("espejo_corriente")
    c2 = Circuit("m")
    c2.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c2.add(Component("R1", "R", q("11.3 kohm"), {"1": "vcc", "2": "r"}))
    c2.add(Component("R2", "R", q("4.7 kohm"), {"1": "vcc", "2": "o"}))
    c2.add(_x("X1", m, {"ref": "r", "out": "o"}))
    d = BS.hoja_serie("par_diferencial")
    c3 = Circuit("dp")
    c3.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c3.add(Component("V2", "V", q("12 V"), {"+": "0", "-": "vee"}))
    c3.add(Component("V3", "V", q("0.005 V"), {"+": "p", "-": "0"}))
    c3.add(_x("X1", d, {"inp": "p", "inn": "0", "vcc": "vcc", "vee": "vee",
                        "outp": "op", "outn": "on"}))
    return {"etapa_ec": (c1, ec, ["o", "o2"]), "espejo": (c2, m, ["r", "o"]),
            "par": (c3, d, ["op", "on"])}


@pytest.mark.parametrize("caso", ["etapa_ec", "espejo", "par"])
def test_bloque_de_serie_coincide_con_ngspice(caso):
    c, hoja, nudos = _casos()[caso]
    lib = {hoja.name: hoja}
    plano = B.aplanar(c, lib)
    dc = Circuit(plano.name)
    for x in plano.components:
        if x.type != "C":
            dc.add(x)
    motor = {nv.node: float(nv.voltage.to_base()) for nv in solve_nonlinear_dc(dc).node_voltages}
    texto, _avisos = SP.genera_spice_jerarquico(c, lib)
    ng = _op(texto, nudos)
    for n in nudos:
        assert abs(ng[n] - motor[n]) <= 1e-6 * max(1.0, abs(motor[n])), (caso, n, ng, motor)
