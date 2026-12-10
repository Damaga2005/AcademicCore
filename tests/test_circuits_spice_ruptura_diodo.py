# SPDX-License-Identifier: MIT
"""Ruptura del diodo importado de SPICE: BV, IBV, NBV → variante ZENER del motor (2026-12-10).

Antes `BV` solo se avisaba («cambia el punto de trabajo») y el diodo no rompía. Ahora la ruptura
se traduce a la variante ZENER del motor con el `xbv` que ajusta ngspice (`diotemp.c`), de modo
que por la ruptura pasan IBV en −BV.

Oráculo: ngspice 42 real sobre el netlist original. Hallazgo medido: ngspice no escala IBV con
`AREA`, y el motor tampoco. Valida estos circuitos, no todo diodo.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

CASOS = [  # (modelo, V1, extra de instancia, extra de netlist)
    ("BV=5.1 IBV=1m", "-10", "", ""),
    ("BV=5.1 IBV=1m", "-5.2", "", ""),          # en la rodilla
    ("BV=12 IBV=5m NBV=2 N=1.5", "-20", "", ""),
    ("BV=6.2", "-12", " AREA=3", ""),           # IBV por defecto (1 mA) y sin escalar con AREA
    ("BV=5.1 IBV=1m", "-10", "", ".temp 100"),
    ("BV=3 IBV=1e-20", "-5", "", ""),           # IBV < IS·BV/Vt: ruptura en BV
    ("BV=5.1 IBV=1m RS=5", "-10", "", ""),
    ("BV=5.1 IBV=1m", "5", "", ""),             # directa: la ruptura no estorba
    ("BV=5 IBV=3e-12", "-6", "", ""),           # IBV/IS ≈ xbv/Vt: el término − xbv/Vt cuenta
]


def _net(mod, vs, inst, extra):
    return f"z\nV1 1 0 DC {vs}\nR1 1 2 1k\nD1 2 0 DZ{inst}\n.model DZ D(IS=1e-14 {mod})\n{extra}\n.end\n"


_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


@_ng
@pytest.mark.external
@pytest.mark.parametrize("mod, vs, inst, extra", CASOS)
def test_ruptura_coincide_con_ngspice(mod, vs, inst, extra):
    net = _net(mod, vs, inst, extra)
    v, inf = _lab(net)
    assert not any("BV" in a and "cambia el punto" in a for a in inf.avisos)
    ng = _ngspice(net, ["2"])
    assert abs(v["2"] - ng["2"]) < 1e-5, (mod, vs, v["2"], ng)


@_ng
@pytest.mark.external
def test_sin_bv_el_resultado_es_otro():
    con = _ngspice(_net("BV=5.1 IBV=1m", "-10", "", ""), ["2"])["2"]
    sin = _ngspice(_net("", "-10", "", ""), ["2"])["2"]
    assert abs(con - sin) > 4


def test_variante_zener_y_rechazos():
    c, _ = SP.parse_spice(_net("BV=5.1 IBV=1m", "-10", "", ""))
    d = next(x for x in c.components if x.type == "D").parameters
    # xbv = BV − NBV·Vt·ln(IBV/IS + 1 − xbv/Vt) ≈ 5,1 − 0,66 V: la ruptura «empieza» antes de BV
    assert d["kind"] == "ZENER" and 4.4 < d["Vz"].to_base() < 4.5
    for malo in ("BV=0", "BV=-3", "BV=5 IBV=0", "BV=5 NBV=-1"):
        c, inf = SP.parse_spice(_net(malo, "-10", "", ""))
        assert next(x for x in c.components if x.type == "D").parameters == {}, malo


# ------------------------------- exportación del zéner hecho en el editor (sin tarjeta) ----

def _zener_editor(vs, iz, nz, vz="5.1", kind="ZENER"):
    from decimal import Decimal as D

    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
    from academic_core.domain.circuits.units import Quantity, parse_unit
    q = lambda v, u: Quantity(D(v), parse_unit(u))  # noqa: E731
    c = Circuit("z")
    c.add(Component("V1", "V", q(vs, "V"), {"+": "1", "-": "0"}))
    c.add(Component("R1", "R", q("1000", "ohm"), {"1": "1", "2": "2"}))
    pr = {"kind": kind, "Is": q("1e-14", "A"), "n": q("1", "1"), "Vt": Quantity(VT_TNOM, parse_unit("V"))}
    if kind == "ZENER":
        pr.update({"Vz": q(vz, "V"), "nz": q(nz, "1"), "Iz": q(iz, "A")})
    else:
        pr["Iph"] = q("1e-6", "A")
    c.add(Component("D1", "D", None, {"A": "2", "K": "0"}, pr))
    return c


@_ng
@pytest.mark.external
@pytest.mark.parametrize("vs, iz, nz", [("-10", "1e-3", "1"), ("-10", "1e-14", "1.5"), ("-5.3", "5e-3", "2"),
                                        ("3", "1e-3", "1")])
def test_zener_del_editor_exportado_simula_igual_en_ngspice(vs, iz, nz):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    c = _zener_editor(vs, iz, nz)
    v = {nv.node: float(nv.voltage.to_base()) for nv in solve_nonlinear_dc(c).node_voltages}
    texto, _av = SP.genera_spice_informe(c, "ngspice")
    assert " BV=" in texto           # antes la ruptura se perdía en silencio
    assert abs(v["2"] - _ngspice(texto, ["2"])["2"]) < 1e-5


def test_exportacion_sin_equivalente_y_fotodiodo_avisan():
    texto, av = SP.genera_spice_informe(_zener_editor("-10", "1e3", "1", vz="0.1"), "ngspice")
    assert " BV=" not in texto and any("no rompe" in a for a in av)
    texto, av = SP.genera_spice_informe(_zener_editor("-1", None, None, kind="PHOTO"), "ngspice")
    assert any("Iph" in a for a in av)
