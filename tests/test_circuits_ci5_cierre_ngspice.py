# SPDX-License-Identifier: MIT
"""CI-5 cierre: lo nuevo del importador SPICE contra ngspice **real**.

ngspice lee el netlist original (con `.param`, subcircuitos anidados, `gnd`,
`K`) con su propio analizador; el laboratorio lo importa y lo resuelve con
sus motores (`resolver_dc` exacto, `solve_ac`). Coincidir es evidencia de
que la importación conserva el circuito **para estos netlists**, no para
todo SPICE. También se comprueba la dirección contraria: el netlist que
exporta el laboratorio, simulado por ngspice, da lo mismo que el motor.
"""

from __future__ import annotations

import cmath
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.solver import resolver_dc

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _ngspice(netlist: str, analisis: str, imprime: list[str]) -> dict[str, str]:
    """Ejecuta ngspice en lote e imprime las expresiones pedidas."""
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([".control", "set filetype=ascii", "set numdgt=15", analisis]
                        + [f"print {e}" for e in imprime] + ["quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        out = subprocess.run(["ngspice", "-b", str(ruta)], capture_output=True,
                             text=True, timeout=60, cwd=d, check=False).stdout
    valores = {}
    for e in imprime:
        m = re.search(re.escape(e) + r"\s*=\s*([-+0-9.eE]+)(?:\s*,\s*([-+0-9.eE]+))?",
                      out, re.IGNORECASE)
        assert m, f"ngspice no imprimió {e}:\n{out}"
        valores[e] = complex(float(m.group(1)), float(m.group(2) or 0))
    return valores


PARAM_SUBCKT = """param y subcircuitos
.param RA=1k RB={2*RA} VS={3*3}
V1 in gnd DC {VS}
X1 in mid PAR
R3 mid 0 {RA+RB}
.subckt PAR a b
X1 a m UNA
X2 m b UNA
.ends
.subckt UNA p q
R1 p q {RA/2}
.ends
.end
"""


def test_param_subckt_y_gnd_dc_coinciden_con_ngspice():
    c, inf = SP.parse_spice(PARAM_SUBCKT)
    assert not inf.ignoradas, inf.ignoradas
    res = resolver_dc(c)
    assert res.sello.ok
    ng = _ngspice(PARAM_SUBCKT, "op", ["v(mid)", "v(x1.m)"])
    assert abs(float(res.solucion.tensiones["mid"]) - ng["v(mid)"].real) < 1e-9
    assert abs(float(res.solucion.tensiones["X1_m"]) - ng["v(x1.m)"].real) < 1e-9


K_RED = """bobinas acopladas
V1 1 0 DC 0 AC 1
Rs 1 2 10
L1 2 0 1m
L2 3 0 4m
K1 L1 L2 {KK}
RL 3 0 100
.param KK=0.9
.end
"""


@pytest.mark.parametrize("k", ["0.9", "0.3", "-0.6"])
def test_k_en_ac_coincide_con_ngspice(k):
    net = K_RED.replace(".param KK=0.9", f".param KK={k}")
    ng = _ngspice(net, "ac lin 1 1k 1k", ["v(2)", "v(3)"])
    # el motor de solve_ac toma la amplitud del valor de la fuente: misma red con DC 1
    c, inf = SP.parse_spice(net.replace("DC 0 AC 1", "DC 1"))
    assert not inf.ignoradas, inf.ignoradas
    sol = solve_ac(c, "1 kHz")
    v = {p.node: complex(float(p.phasor.re), float(p.phasor.im)) for p in sol.node_voltages}
    assert cmath.isclose(v["2"], ng["v(2)"], rel_tol=1e-9, abs_tol=1e-12)
    assert cmath.isclose(v["3"], ng["v(3)"], rel_tol=1e-9, abs_tol=1e-12)


def test_lo_exportado_simula_igual_en_ngspice():
    c, _inf = SP.parse_spice(PARAM_SUBCKT)
    res = resolver_dc(c)
    texto = SP.genera_spice(c)
    ng = _ngspice(texto, "op", ["v(mid)", "v(x1_m)"])
    assert abs(float(res.solucion.tensiones["mid"]) - ng["v(mid)"].real) < 1e-9
    assert abs(float(res.solucion.tensiones["X1_m"]) - ng["v(x1_m)"].real) < 1e-9


def test_k_exportada_simula_igual_en_ngspice():
    net = K_RED.replace("DC 0 AC 1", "DC 0 AC 1")
    c, _inf = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "K1 L1 L2 0.9" in texto
    a = _ngspice(net, "ac lin 1 1k 1k", ["v(3)"])
    b = _ngspice(texto, "ac lin 1 1k 1k", ["v(3)"])
    assert cmath.isclose(a["v(3)"], b["v(3)"], rel_tol=1e-12)
