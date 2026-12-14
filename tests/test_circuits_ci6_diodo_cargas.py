# SPDX-License-Identifier: MIT
"""CI-6: cargas del diodo (TT + deplexion CJO) en el transitorio.

Oráculos: ngspice real (`external`, deck manual con `wrdata`) y el motor
rápido en flotante frente al exacto, ambos a nivel de motor
(`solve_transient` / `mna.rapido.transitorio`): por `corre` el sello
TR/BE contra paso/2 a h=2 ns en el flanco de 1 ns queda 2,2-7,2 veces la
tolerancia (10^-3 relativo + 10^-6 por pico) por truncación genuina en el
quiebre, con los dos motores coincidiendo entre sí a 3e-6 V a igual paso.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna import rapido as R
from academic_core.domain.circuits.mna.transient import (
    TransientConfig,
    solve_transient,
)
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external


def _diode_cargas():
    c = Circuit("dcarg")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("5 V"),
                              "td": D("1e-6"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "out"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV"),
                     "Tt": q("10 ns"), "Cjo": q("10 pF"), "Vj": q("0.75 V"),
                     "M": q("0.5")}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.skipif(shutil.which("ngspice") is None and shutil.which("ngspice_con") is None,
                    reason="ngspice no está instalado")
def test_tran_diodo_cargas_contra_ngspice():
    from academic_core.application.oracle import to_spice
    c = _diode_cargas()
    deck, _info = to_spice(c)
    lineas = [ln for ln in deck.splitlines()
              if ln.strip().lower() not in (".op", ".end")
              and not ln.upper().startswith("V1 ")]
    lineas.append("V1 in 0 PULSE(0 5 1e-06 1e-09 1e-09 5e-06 1e-05)")
    lineas.append(".tran 10n 20u 0 10n")
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        datos = Path(d) / "out.txt"
        ruta.write_text("\n".join(lineas) + "\n.control\nrun\n"
                        f"wrdata {datos} v(out)\n.endc\n.end\n", encoding="utf-8")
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
    cfg = TransientConfig("TR", D("20e-6"), D("10e-9"), D("10e-9"), D("10e-9"),
                          D("1e-6"), D("1e-12"), False)
    r = solve_transient(c, cfg)
    assert str(r.status) == "TransientStatus.COMPLETED"
    ts = [float(t) for t in r.times]
    ys = [float(v) for v in r.node_trajectories["out"]]
    import bisect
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
    # TR a 10 ns en flancos de 1 ns: la truncación genuina es ~0,01-0,03 V
    assert peor <= 0.03, f"difieren hasta {peor} V"


def test_tran_diodo_cargas_rapido_contra_exacto():
    c = _diode_cargas()
    sis = R.ensambla(c)
    ini = R.estado_inicial(sis, "dc", t0=0.0)
    tr = R.transitorio(sis, 2e-9, 10000, "BE", ini, 0.0)
    cfg = TransientConfig("BE", D("20e-6"), D("2e-9"), D("2e-9"), D("2e-9"),
                          D("1e-6"), D("1e-12"), False)
    ex = solve_transient(c, cfg)
    assert str(ex.status) == "TransientStatus.COMPLETED"
    yr = tr.nudo("out")
    ye = [float(v) for v in ex.node_trajectories["out"]]
    assert len(yr) == len(ye)
    peor = max(abs(a - b) for a, b in zip(yr, ye))
    assert peor <= 1e-3, f"difieren hasta {peor} V"