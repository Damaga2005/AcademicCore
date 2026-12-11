# SPDX-License-Identifier: MIT
"""`.temp` en la importación SPICE (2026-12-10): escalado con la temperatura de D y Q.

Oráculo: **ngspice real**. Simula el netlist original con su `.temp`; el laboratorio lo importa,
escala Is, β, Vt y las fugas, y lo resuelve con su Newton. Se comparan las tensiones de nudo de
estos circuitos a −40, 0, 85 y 150 °C, con EG/XTI/XTB/TNOM por defecto y explícitos. No prueba
todo SPICE: valida estos casos.

MOS de nivel 1 (KP, PHI y VTO con Eg(T), como `mos1temp.c`): coincide sin la fuga de las uniones de
sustrato (`IS=1e-30`); con la de defecto difiere ~2e-5 V a 150 °C, porque el motor no la modela.

También fallos cerrados: JFET con VTOTC,
varias temperaturas (barrido), y `.temp` = TNOM sin cambio alguno.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP


def _ngspice(netlist: str, nudos: list[str]) -> dict[str, float]:
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([".options reltol=1e-9 vntol=1e-12 abstol=1e-18", ".control",
                         "set filetype=ascii", "set numdgt=15", "op"]
                        + [f"print v({n})" for n in nudos] + ["quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        out = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)],
                             capture_output=True, text=True, timeout=60, cwd=d, check=False).stdout
    res = {}
    for n in nudos:
        m = re.search(re.escape(f"v({n})") + r"\s*=\s*([-+0-9.eE]+)", out, re.IGNORECASE)
        assert m, f"ngspice no imprimió v({n}):\n{out}"
        res[n] = float(m.group(1))
    return res


def _lab(net):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    return {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}, inf


CIRCUITOS = {
    "diodo": ("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM\n.model DM D(IS=1e-14 N=1.2)\n", ["2"]),
    "diodo_eg_xti_tnom": ("d\nV1 1 0 DC 3\nR1 1 2 2k\nD1 2 0 DS AREA=2\n"
                          ".model DS D(IS=5e-9 N=1.05 EG=0.69 XTI=2 TNOM=25)\n", ["2"]),
    "npn": ("q\nV1 vcc 0 DC 10\nRC vcc c 2k\nRB vcc b 470k\nQ1 c b e QN\nRE e 0 200\n"
            ".model QN NPN(IS=1e-15 BF=150 BR=2)\n", ["b", "c", "e"]),
    "npn_xtb_ise_vaf": ("q\nV1 vcc 0 DC 10\nRC vcc c 2k\nRB vcc b 470k\nQ1 c b e QN\nRE e 0 200\n"
                        ".model QN NPN(IS=1e-15 BF=150 BR=2 XTB=1.5 XTI=3.5 EG=1.12 ISE=1e-13 NE=1.5 "
                        "VAF=80 IKF=20m)\n", ["b", "c", "e"]),
    "pnp": ("p\nVEE vee 0 DC 10\nRE vee e 1k\nQ1 c b e QP\nRB b 0 100k\nRC c 0 2k\n"
            ".model QP PNP(IS=5e-15 BF=80 XTB=1)\n", ["b", "c", "e"]),
}

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


@_ng
@pytest.mark.external
@pytest.mark.parametrize("temp", ["-40", "0", "85", "150"])
@pytest.mark.parametrize("caso", sorted(CIRCUITOS))
def test_temp_coincide_con_ngspice(caso, temp):
    base, nudos = CIRCUITOS[caso]
    net = base + f".temp {temp}\n.end\n"
    v, inf = _lab(net)
    assert inf.temperatura is not None and any("escalado a" in a for a in inf.avisos)
    ng = _ngspice(net, nudos)
    for n in nudos:
        assert abs(v[n] - ng[n]) < 1e-5, (caso, temp, n, v[n], ng)


@_ng
@pytest.mark.external
def test_la_temperatura_se_nota():
    # a 150 °C la tensión del diodo baja >100 mV respecto a 27 °C: lo que se compara no es trivial
    base, _ = CIRCUITOS["diodo"]
    v27, _ = _lab(base + ".end\n")
    v150, _ = _lab(base + ".temp 150\n.end\n")
    assert v27["2"] - v150["2"] > 0.1


def test_temp_igual_a_tnom_no_cambia_nada():
    base, _ = CIRCUITOS["npn"]
    c0, _ = SP.parse_spice(base + ".end\n")
    c1, inf = SP.parse_spice(base + ".temp 27\n.end\n")
    q = lambda c: next(x for x in c.components if x.type == "Q").parameters  # noqa: E731
    assert q(c0) == q(c1) and not any("escalado" in a for a in inf.avisos)


MOS = {  # IS=1e-30: sin la fuga de las uniones de sustrato, que el motor no modela
    "nmos": ("m\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\nM1 d g s s NM W=20u L=2u\nRS s 0 1k\n"
             ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02 IS=1e-30)\n", ["d", "s"]),
    "nmos_cuerpo": ("m\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\nM1 d g s 0 NM W=20u L=2u\nRS s 0 1k\n"
                    ".model NM NMOS(LEVEL=1 KP=50u VTO=0.8 GAMMA=0.5 PHI=0.7 IS=1e-30 TNOM=30)\n", ["d", "s"]),
    "pmos_cuerpo": ("p\nVDD vdd 0 DC 5\nM1 d g vdd vdd PM W=10u L=1u\nVG g 0 DC 2\nRD d 0 10k\n"
                    ".model PM PMOS(KP=20u VTO=-0.8 GAMMA=0.4 PHI=0.65 IS=1e-30)\n", ["d"]),
}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("temp", ["-40", "85", "150"])
@pytest.mark.parametrize("caso", sorted(MOS))
def test_mos_nivel1_con_temp_coincide_con_ngspice(caso, temp):
    base, nudos = MOS[caso]
    net = base + f".temp {temp}\n.end\n"
    v, inf = _lab(net)
    assert any("sustrato" in a for a in inf.avisos)
    ng = _ngspice(net, nudos)
    for n in nudos:
        assert abs(v[n] - ng[n]) < 1e-5, (caso, temp, n, v[n], ng)


@_ng
@pytest.mark.external
def test_mos_con_uniones_de_sustrato_por_defecto_difiere_lo_documentado():
    # con IS = 1e-14 (defecto) ngspice fuga ~5 nA por la unión drenador-sustrato a 150 °C:
    # el motor no la modela y difiere ~2e-5 V (se avisa); a 85 °C sigue por debajo de 1e-6 V
    base = MOS["nmos"][0].replace(" IS=1e-30", "")
    for temp, cota in (("85", 1e-6), ("150", 1e-4)):
        net = base + f".temp {temp}\n.end\n"
        v, _ = _lab(net)
        ng = _ngspice(net, ["d"])
        assert abs(v["d"] - ng["d"]) < cota, (temp, v["d"], ng)


def test_fallos_cerrados():
    jfet = ("j\nVDD vdd 0 DC 15\nRD vdd d 2k\nJ1 d 0 0 JN\n.model JN NJF(BETA=1m VTO=-2 VTOTC=-2m)\n"
            ".temp 85\n.end\n")
    # desde 2026-12-11 VTOTC con .temp ya se importa: VTO(85 °C) = −2 − 2e-3·(358,15 − 300,15)
    c, inf = SP.parse_spice(jfet)
    pj = next(x for x in c.components if x.type == "J").parameters
    assert abs(float(pj["Vp"].to_base()) - 2.116) < 1e-12
    vtopos = jfet.replace("VTOTC=-2m", "VTOTC=50m")             # VTO(85 °C) > 0: sigue fallando cerrado
    c, inf = SP.parse_spice(vtopos)
    assert next(x for x in c.components if x.type == "J").parameters == {}
    jfet0 = jfet.replace(" VTOTC=-2m", "")
    c, inf = SP.parse_spice(jfet0)
    assert next(x for x in c.components if x.type == "J").parameters      # sin coeficientes: igual
    barrido = CIRCUITOS["diodo"][0] + ".temp 0 50\n.end\n"
    c, inf = SP.parse_spice(barrido)
    assert inf.temperatura is None and any(".temp" in l for l, _m in inf.ignoradas)
    dos = CIRCUITOS["diodo"][0] + ".temp 0\n.temp 50\n.end\n"
    _c, inf = SP.parse_spice(dos)
    assert inf.temperatura is None and len(inf.ignoradas) == 2
