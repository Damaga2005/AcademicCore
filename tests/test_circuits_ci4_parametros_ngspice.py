# SPDX-License-Identifier: MIT
"""CI-4 §7.2: el `.param` exportado, contrastado con ngspice como oráculo independiente.

El netlist que escribe `genera_spice`/`genera_spice_jerarquico` con `.param`,
`{expr}` y `params:` se simula con ngspice y sus tensiones de nudo se comparan
con las del motor exacto sobre el circuito evaluado (aplanado). ngspice evalúa
las expresiones por su cuenta, así que un fallo de evaluación, de signo o de
precedencia de parámetros en cualquiera de los dos lados se vería.

Qué **no** demuestra: que PSpice lea igual `params:` (no se ha ejecutado). LTspice
26.1.1 sí, en `test_circuits_ci4_ltspice.py` (externo, con `ACORE_LTSPICE`).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _v(r):
    """Tensiones de nudo del motor en voltios (`Decimal`), por nombre."""
    return {nv.node: nv.voltage.to_base() for nv in r.node_voltages}

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _op(netlist: str, nudos: list[str]) -> dict[str, float]:
    cuerpo = netlist.strip()
    cuerpo = re.sub(r"(?im)^\.op\s*$", "", cuerpo)
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([".options reltol=1e-9 vntol=1e-12 abstol=1e-18", ".control",
                         "set numdgt=15", "op"] + [f"print v({n})" for n in nudos]
                        + ["quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        r = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                           timeout=60, cwd=d, check=False)
    salida = r.stdout + r.stderr
    assert "error" not in salida.lower(), salida
    out = {}
    for n in nudos:
        m = re.search(rf"v\({re.escape(n)}\)\s*=\s*([-+0-9.eE]+)", salida, re.IGNORECASE)
        assert m, salida
        out[n] = float(m.group(1))
    return out


def _plano():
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
    return c


def test_param_plano_coincide_con_ngspice():
    c = _plano()
    motor = _v(solve_nonlinear_dc(c))
    ng = _op(SP.genera_spice(c), ["in", "out"])
    for n in ("in", "out"):
        assert abs(ng[n] - float(motor[n])) <= 1e-9 * max(1.0, abs(float(motor[n]))), (n, ng, motor)


def test_params_de_instancia_coinciden_con_ngspice():
    h = Circuit("ETAPA")
    h.add(Component("R1", "R", q("1 ohm"), {"1": "a", "2": "b"}))
    h.add(Component("R2", "R", q("1 ohm"), {"1": "b", "2": "0"}))
    h = P.fija_parametro(h, "ra", "1k")
    h = P.fija_parametro(h, "rb", "{2*ra}")
    h = P.fija_expresion(P.fija_expresion(h, "R1", "{ra}"), "R2", "{rb}")
    hoja = B.SubSheet("ETAPA", (("a", "l"), ("b", "r")), h)
    c = Circuit("top")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    for ref, salida in (("X1", "m1"), ("X2", "m2"), ("X3", "m3")):
        c.add(Component(ref, "X", None, {"a": "in", "b": salida},
                        {"sheet": "ETAPA", "pins": [["a", "l"], ["b", "r"]]}))
    c = P.fija_parametro(c, "g", "3k3")
    # X1: ra = g = 3k3 y rb = 1k → 5·1/4.3; X2: rb = 470 → 5·0.47/1.47; X3: defectos → 5·2/3
    c = P.fija_parametros_instancia(c, "X1", {"ra": "{g}", "rb": "1k"}, hoja)
    c = P.fija_parametros_instancia(c, "X2", {"rb": "470"}, hoja)
    motor = _v(solve_nonlinear_dc(B.aplanar(c, {"ETAPA": hoja})))
    texto, _ = SP.genera_spice_jerarquico(c, {"ETAPA": hoja})
    ng = _op(texto, ["m1", "m2", "m3"])
    for n in ("m1", "m2", "m3"):
        assert abs(ng[n] - float(motor[n])) <= 1e-9 * max(1.0, abs(float(motor[n]))), (n, ng, motor)
    # y los valores son los de la fórmula del divisor, calculada aparte
    for n, v in (("m1", 5 * 1 / 4.3), ("m2", 5 * 0.47 / 1.47), ("m3", 5 * 2 / 3)):
        assert abs(ng[n] - v) < 1e-9, (n, ng[n], v)
