# SPDX-License-Identifier: MIT
"""CI-6: cargas de union del JFET (CGS/CGD) en el transitorio.

Oráculos: ngspice real (`external`) en transitorio a nivel de motor y el
motor rápido en flotante frente al exacto (BE, 5 ns, flancos de 100 ns).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna import rapido as R
from academic_core.domain.circuits.mna.analysis import LAMBDA_DIM, _unit1
from academic_core.domain.circuits.mna.transient import (
    TransientConfig,
    solve_transient,
)
from academic_core.domain.circuits.units import Quantity
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external


def _jfet_cargas():
    c = Circuit("jfet")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("-1 V"),
                              "td": D("1e-6"), "tr": D("100e-9"), "tf": D("100e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("V2", "V", q("10 V"), {"+": "dd", "-": "0"}))
    c.add(Component("R2", "R", q("100 kohm"), {"1": "in", "2": "g"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "dd", "2": "d"}))
    c.add(Component("C1", "C", q("10 pF"), {"1": "d", "2": "0"}))
    c.add(Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"},
                    {"polarity": "NCHAN", "Idss": q("10 mA"), "Vp": q("2 V"),
                     "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM)),
                     "Cgs": q("5 pF"), "Cgd": q("2 pF"), "Pb": q("1 V")}))
    return c


@pytest.mark.skipif(shutil.which("ngspice") is None and shutil.which("ngspice_con") is None,
                    reason="ngspice no está instalado")
def test_tran_jfet_cargas_contra_ngspice():
    import bisect

    c = _jfet_cargas()
    cfg = TransientConfig("BE", D("20e-6"), D("5e-9"), D("5e-9"), D("5e-9"),
                          D("1e-6"), D("1e-12"), False)
    r = solve_transient(c, cfg)
    assert str(r.status) == "TransientStatus.COMPLETED"
    ts = [float(t) for t in r.times]
    ys = [float(v) for v in r.node_trajectories["d"]]
    net = ("t\nV2 dd 0 10\nR2 in g 100k\nR3 dd d 1k\nC1 d 0 10p\nJ1 d g 0 JM\n"
           ".model JM NJF(BETA=2.5m VTO=-2 LAMBDA=0.01 CGS=5p CGD=2p PB=1)\n"
           "V1 in 0 PULSE(0 -1 1e-06 100e-09 100e-09 5e-06 1e-05)\n"
           ".tran 5n 20u 0 5n\n")
    with tempfile.TemporaryDirectory() as td:
        ruta = Path(td) / "c.cir"
        datos = Path(td) / "out.txt"
        ruta.write_text(net + f".control\nrun\nwrdata {datos} v(d)\n.endc\n.end\n",
                        encoding="utf-8")
        exe = shutil.which("ngspice_con") or shutil.which("ngspice")
        subprocess.run([exe, "-b", str(ruta)], capture_output=True, timeout=300)
        filas = []
        for ln in datos.read_text(encoding="utf-8").splitlines():
            trozos = ln.split()
            if len(trozos) >= 2:
                try:
                    filas.append((float(trozos[0]), float(trozos[1])))
                except ValueError:
                    pass
    assert len(filas) > 100
    peor = 0.0
    for t_ng, v_ng in filas:
        i = bisect.bisect_left(ts, t_ng)
        if i == 0:
            v_ex = ys[0]
        elif i >= len(ts):
            v_ex = ys[-1]
        else:
            t0, t1 = ts[i - 1], ts[i]
            v_ex = ys[i - 1] + (ys[i] - ys[i - 1]) * (t_ng - t0) / (t1 - t0) if t1 > t0 else ys[i]
        peor = max(peor, abs(v_ex - v_ng))
    assert peor <= 0.03, f"difieren hasta {peor} V"


def test_tran_jfet_cargas_rapido_contra_exacto():
    c = _jfet_cargas()
    sis = R.ensambla(c)
    ini = R.estado_inicial(sis, "dc", t0=0.0)
    tr = R.transitorio(sis, 5e-9, 4000, "BE", ini, 0.0)
    cfg = TransientConfig("BE", D("20e-6"), D("5e-9"), D("5e-9"), D("5e-9"),
                          D("1e-6"), D("1e-12"), False)
    ex = solve_transient(c, cfg)
    assert str(ex.status) == "TransientStatus.COMPLETED"
    yr = tr.nudo("d")
    ye = [float(v) for v in ex.node_trajectories["d"]]
    assert len(yr) == len(ye)
    peor = max(abs(a - b) for a, b in zip(yr, ye))
    assert peor <= 1e-3, f"difieren hasta {peor} V"


def test_ac_jfet_cargas_rapido_contra_exacto():
    c = Circuit("jfetac")
    c.add(Component("V1", "V", q("-1 V"), {"+": "g", "-": "0"}, {"ac": q("1 V")}))
    c.add(Component("V2", "V", q("10 V"), {"+": "dd", "-": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "dd", "2": "d"}))
    c.add(Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"},
                    {"polarity": "NCHAN", "Idss": q("10 mA"), "Vp": q("2 V"),
                     "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM)),
                     "Cgs": q("5 pF"), "Cgd": q("2 pF"), "Pb": q("1 V")}))
    params = {"f1": "1e3", "f2": "1e9", "n": 10, "fuente": "V1",
              "entrada": "g", "salida": "d"}
    rap = corre(c, Analisis("AC", dict(params, motor="rapido")))
    ex = corre(c, Analisis("AC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (fr, mr), (_fe, me) in zip(rap.puntos, ex.puntos):
        assert abs(float(mr) - float(me)) <= 0.05, (
            f"a {fr} Hz: rápido {mr} dB frente a exacto {me} dB")


def test_importa_cargas_jfet():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.mna.jfet import extract_jfet_params

    net = ("t\nVd d 0 10\nVg g 0 -1\nJ1 d g 0 JM AREA=2\n"
           ".model JM NJF(BETA=2.5m VTO=-2 CGS=5p CGD=2p PB=1 FC=0.3)\n.op\n.end\n")
    circ, _ = parse_spice(net)
    j1 = [c for c in circ.components if c.type == "J"][0]
    jp = extract_jfet_params(j1)
    assert jp.Cgs == D("1e-11") and jp.Cgd == D("4e-12")
    assert jp.Pb == D("1") and jp.Fc == D("0.3")