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
        out = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True,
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


# ------------------------------------------------- .MODEL → motor (D, Q, M, J) ----

def _no_lineal(c):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    return {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}


MODELOS = {
    "diodo_rs_area": ("diodo\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM AREA=2\n"
                      ".model DM D(IS=2e-14 N=1.5 RS=10)\n.end\n", ["2"]),
    "diodo_defectos": ("diodo\nV1 1 0 DC 3\nR1 1 2 2k\nD1 2 0 DX\n"
                       ".model DX D\n.end\n", ["2"]),
    "bjt_ec_rb_re": ("bjt\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\n"
                     "Q1 c b e QN\nRE e 0 1k\n"
                     ".model QN NPN(IS=1e-15 BF=150 BR=2 NF=1 NR=1 RB=50 RE=2 RC=5)\n.end\n",
                     ["b", "c", "e"]),
    "bjt_pnp": ("pnp\nVEE vee 0 DC 10\nRE vee e 1k\nQ1 c b e QP\nRB b 0 100k\n"
                "RC c 0 2k\n.model QP PNP(IS=5e-15 BF=80)\n.end\n", ["b", "c", "e"]),
    "nmos_w_l": ("nmos\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\n"
                 "M1 d g s s NM W=20u L=2u\nRS s 0 1k\n"
                 ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02)\n.end\n", ["d", "s"]),
    "pmos_cuerpo": ("pmos\nVDD vdd 0 DC 5\nM1 d g vdd vdd PM W=10u L=1u\nVG g 0 DC 2\n"
                    "RD d 0 10k\n.model PM PMOS(KP=20u VTO=-0.8 GAMMA=0.4 PHI=0.65)\n.end\n",
                    ["d"]),
    "jfet_n": ("jfet\nVDD vdd 0 DC 15\nRD vdd d 2k\nJ1 d 0 s JN\nRS s 0 500\n"
               ".model JN NJF(BETA=1m VTO=-2.5 LAMBDA=0.01)\n.end\n", ["d", "s"]),
}


@pytest.mark.parametrize("caso", sorted(MODELOS))
def test_model_importado_da_el_punto_de_trabajo_de_ngspice(caso):
    net, nudos = MODELOS[caso]
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    v = _no_lineal(c)
    # ngspice con tolerancias estrictas: con las de serie (RELTOL = 1e-3) el BJT
    # difería 4·10⁻⁴ V, y con estas baja a < 10⁻⁶ V (lo que queda: GMIN = 1e-12 S
    # en cada unión y las constantes físicas de ngspice)
    estricto = net.replace(".end", ".options reltol=1e-9 vntol=1e-12 abstol=1e-18\n.end")
    ng = _ngspice(estricto, "op", [f"v({n})" for n in nudos])
    for n in nudos:
        assert abs(v[n] - ng[f"v({n})"].real) < 1e-5, (n, v[n], ng)


def test_lo_exportado_de_un_model_simula_igual_en_ngspice():
    net, nudos = MODELOS["bjt_ec_rb_re"]
    c, _inf = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert texto.count("R94") == 0      # las parásitas no se duplican
    a = _ngspice(net, "op", [f"v({n})" for n in nudos])
    b = _ngspice(texto, "op", [f"v({n})" for n in nudos])
    for n in nudos:
        assert abs(a[f"v({n})"].real - b[f"v({n})"].real) < 1e-9


def test_circuito2_de_cce_ngspice_coincide_con_pspice():
    """Tercer simulador: el `.cir` real de CCE en ngspice frente a la `.out` de PSpice."""
    import pathlib
    datos = pathlib.Path(__file__).parent / "fixtures" / "cce_pspice"
    from test_circuits_spice import _lee_out_pspice
    nudos, _f, _c = _lee_out_pspice((datos / "Circuito 2.out").read_text(encoding="utf-8"))
    net = (datos / "Circuito 2.cir").read_text(encoding="utf-8").replace(".OPTIONS Numdgt=8\n", "")
    ng = _ngspice(net, "op", [f"v({n})" for n in nudos if n != "10"])
    for n in nudos:
        if n != "10":
            assert abs(ng[f"v({n})"].real - nudos[n]) < 1e-7, (n, ng[f"v({n})"], nudos[n])
