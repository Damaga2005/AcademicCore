# SPDX-License-Identifier: MIT
"""CI-4 §7.2/§7.3 contra ngspice (oráculo independiente): `.param` en `.MODEL`,
`params:` importados y el banco de caracterización.

* Un circuito con `Is`, `Bf`, `Kp` dados por expresión se exporta; ngspice
  evalúa las llaves de la tarjeta `.MODEL` por su cuenta y su punto de
  trabajo se compara con el del motor exacto.
* Un netlist con `{expr}` en `.MODEL` y en la instancia se importa, se cambia
  un `.param` en el editor y se reexporta: ngspice simula el reexportado.
* `params:`: el mismo netlist en ngspice y en el motor tras importarlo.
* El banco: las curvas I(V) del diodo, Ic(Vce) del BJT e Id(Vds) del NMOS de
  aula contra `.dc` de ngspice (con `Vt` = kT/q a 27 °C, la de ngspice).

Qué **no** demuestra: que PSpice lea igual las llaves en `.MODEL` (no se ha
ejecutado). LTspice 26.1.1: `test_circuits_ci4_ltspice.py` (externo).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.banco_caracterizacion import caracteriza
from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    SERIE_AULA,
    componente_de,
)
from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _ngspice(netlist: str, ordenes: list[str]) -> str:
    cuerpo = re.sub(r"(?im)^\.op\s*$", "", netlist.strip())
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([".options reltol=1e-9 vntol=1e-12 abstol=1e-18", ".control",
                         "set numdgt=15", *ordenes, "quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        r = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                           timeout=60, cwd=d, check=False)
    salida = r.stdout + r.stderr
    assert "error" not in salida.lower(), salida
    return salida


def _op(netlist: str, nudos: list[str]) -> dict[str, float]:
    salida = _ngspice(netlist, ["op"] + [f"print v({n})" for n in nudos])
    out = {}
    for n in nudos:
        m = re.search(rf"v\({re.escape(n)}\)\s*=\s*([-+0-9.eE]+)", salida, re.IGNORECASE)
        assert m, salida
        out[n] = float(m.group(1))
    return out


def _v(c):
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    return {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}


def _vt_spice(comp):
    return replace(comp, parameters={**comp.parameters, "Vt": Quantity(VT_TNOM, parse_unit("V"))})


def test_editor_con_expresiones_en_model_igual_que_ngspice():
    c = Circuit("m")
    c.parametros = {"is0": "1e-14", "beta": "120", "k": "1e-4"}
    c.add(Component("V1", "V", q("5 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("2.2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("680 kohm"), {"1": "vcc", "2": "b"}))
    c.add(_vt_spice(componente_de(SERIE_AULA.item("aula.Q.npn"), "Q1", {"C": "c", "B": "b", "E": "0"})))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "vcc", "2": "a"}))
    c.add(_vt_spice(componente_de(SERIE_AULA.item("aula.D"), "D1", {"A": "a", "K": "0"})))
    c.add(Component("R4", "R", q("10 kohm"), {"1": "vcc", "2": "d"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(componente_de(SERIE_AULA.item("aula.M.n"), "M1", {"D": "d", "G": "g", "S": "0", "B": "0"}))
    c = P.fija_expresion_modelo(c, "Q1", "Bf", "{beta}")
    c = P.fija_expresion_modelo(c, "Q1", "Is", "{is0}")
    c = P.fija_expresion_modelo(c, "D1", "Is", "{is0*100}")
    c = P.fija_expresion_modelo(c, "M1", "Kp", "{k*2}")
    c = P.fija_expresion_modelo(c, "M1", "Lambda", "{0}")
    for cambio in ({}, {"beta": "60", "is0": "3e-14", "k": "4e-4"}):
        cc = P.reemplaza_parametros(c, {**c.parametros, **cambio})
        texto = SP.genera_spice(cc)
        assert "BF={beta}" in texto and "IS={is0*100}" in texto
        ng = _op(texto, ["c", "a", "d"])
        motor = _v(cc)
        for n in ("c", "a", "d"):
            assert motor[n] == pytest.approx(ng[n], rel=1e-6, abs=1e-9), (cambio, n)


def test_importado_con_llaves_cambiado_y_reexportado_igual_que_ngspice():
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
.model DX D(IS={ is0 * 10 }, N=1.5)
.model MX NMOS LEVEL=1 KP={kp0} VTO={0.5+0.3}
.end
"""
    c, _ = SP.parse_spice(net)
    c2 = P.reemplaza_parametros(c, {**c.parametros, "beta": "50", "ar": "1", "w": "40u"})
    texto = SP.genera_spice(c2)
    assert "Q1 c b 0 QX area={ar}" in texto and "W={w}" in texto
    ng = _op(texto, ["c", "d", "m"])
    motor = _v(c2)
    for n in ("c", "d", "m"):
        assert motor[n] == pytest.approx(ng[n], rel=1e-6, abs=1e-9), n
    # y el original, tal cual, en ngspice: el motor importado da lo mismo
    ng0 = _op(net, ["c", "d", "m"])
    m0 = _v(c)
    for n in ("c", "d", "m"):
        assert m0[n] == pytest.approx(ng0[n], rel=1e-6, abs=1e-9), n


def test_params_importados_igual_que_ngspice():
    net = ("t\n.param g=3\nV1 1 0 DC 1\nX1 1 n1 RR PARAMS: RV={2k*g}\nX2 n1 n2 RR\n"
           "X3 n2 0 EXT params: a=2\n"
           ".subckt RR a b PARAMS: RV=1k\n.param doble={2*RV}\nR1 a b {doble}\n.ends\n"
           ".subckt EXT p q params: a=1\nXI p q INT params: b={a*10}\n.ends\n"
           ".subckt INT p q params: b=5\nR1 p q {b*100}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    ng = _op(net, ["n1", "n2"])
    motor = _v(c)
    for n in ("n1", "n2"):
        assert motor[n] == pytest.approx(ng[n], rel=1e-9), n


def _dc(netlist: str, fuente: str, desde, hasta, paso, vector: str) -> list[float]:
    # sin GMIN (1e-12 S en paralelo con cada unión en ngspice; el motor no lo pone)
    netlist = netlist.replace("\n.end", "\n.options gmin=1e-30\n.end")
    salida = _ngspice(netlist, [f"dc {fuente} {desde} {hasta} {paso}", f"print {vector}"])
    vals = re.findall(r"^\s*\d+\s+[-+0-9.eE]+\s+([-+0-9.eE]+)\s*$", salida, re.MULTILINE)
    assert vals, salida
    return [float(v) for v in vals]


#: Vt de ngspice 42 a 27 °C: k = 1.38064852e-23 y q = 1.6021766208e-19 (CODATA 2014,
#: los de su `const.h`), no los exactos del SI de 2019 que usa el motor (`VT_TNOM`).
#: La diferencia (3,5·10⁻⁷ relativa) se multiplica por V/Vt en la corriente del
#: diodo: con la misma Vt el contraste puede ser estricto.
from decimal import Decimal as _D

VT_NGSPICE = _D("1.38064852e-23") * _D("300.15") / _D("1.6021766208e-19")


def _params_spice(item_id):
    it = SERIE_AULA.item(item_id)
    from academic_core.domain.circuits.circuit import COMPONENT_PINS
    comp = componente_de(it, f"{it.kind}1", {x: f"n{i}" for i, x in enumerate(COMPONENT_PINS[it.kind])})
    p = dict(comp.parameters)
    if "Vt" in p:
        p["Vt"] = Quantity(VT_NGSPICE, parse_unit("V"))
    return p


def test_banco_del_diodo_igual_que_ngspice():
    banco = caracteriza("D", _params_spice("aula.D"))
    ng = _dc("t\nV1 a 0 DC 0\nD1 a 0 DX\n.model DX D(IS=1e-14 N=1)\n.end\n",
             "V1", 0, 0.8, 0.05, "-i(V1)")
    pts = banco.curvas[0].puntos
    assert banco.estado == "COMPLETA" and len(pts) == len(ng)
    for (_x, y), y_ng in zip(pts, ng):
        assert float(y) == pytest.approx(y_ng, rel=1e-6, abs=1e-15)


def test_banco_del_bjt_igual_que_ngspice():
    banco = caracteriza("Q", _params_spice("aula.Q.npn"))
    curva = banco.curvas[1]                    # Ib = 20 µA
    assert curva.etiqueta.startswith("Ib = 20")
    ng = _dc("t\nI1 0 b DC 20u\nV1 c 0 DC 0\nQ1 c b 0 QX\n"
             ".model QX NPN(IS=1e-14 BF=100 BR=1 NF=1 NR=1)\n.end\n",
             "V1", 0, 5, 0.25, "-i(V1)")
    assert len(curva.puntos) == len(ng)
    for (_x, y), y_ng in zip(curva.puntos, ng):
        assert float(y) == pytest.approx(y_ng, rel=1e-6, abs=1e-12)


def test_banco_del_nmos_igual_que_ngspice():
    p = _params_spice("aula.M.n")
    banco = caracteriza("M", p)
    curva = banco.curvas[2]                    # Vgs = Vto + 1,5 V = 2,5 V
    kp, vto, lam = (float(p[k].to_base()) for k in ("Kp", "Vto", "Lambda"))
    ng = _dc(f"t\nV2 g 0 DC 2.5\nV1 d 0 DC 0\nM1 d g 0 0 MX\n"
             f".model MX NMOS(LEVEL=1 KP={kp} VTO={vto} LAMBDA={lam} PHI=0.6 GAMMA=0.5)\n.end\n",
             "V1", 0, 5, 0.25, "-i(V1)")
    for (_x, y), y_ng in zip(curva.puntos, ng):
        assert float(y) == pytest.approx(y_ng, rel=1e-6, abs=1e-12)
