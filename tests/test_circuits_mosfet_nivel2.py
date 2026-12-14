# SPDX-License-Identifier: MIT
"""MOSFET nivel 2 (ngspice MOS2): puerto DC de `mna.mosfet_nivel2`.

Oráculo: **ngspice real** (external) en barridos DC de ID(VDS) a tres VGS,
con VMAX y con UEXP/UCRIT, y en polarización con efecto cuerpo; más la
importación de una tarjeta LEVEL=2 con NSUB (phi/gamma/Xd derivados como
en mos2temp.c) contra el punto de trabajo de ngspice.
"""

from __future__ import annotations

import subprocess
import tempfile
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.analysis import (
    KP_DIM,
    LAMBDA_DIM,
    _unit1,
)
from academic_core.domain.circuits.mna.mosfet import (
    FIELD_DIM,
    VELOCITY_DIM,
    extract_mosfet_params,
    mos_terminal_currents,
)
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.units import Quantity
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external

_EXE = None


def _exe():
    global _EXE
    if _EXE is None:
        import shutil
        _EXE = shutil.which("ngspice_con") or shutil.which("ngspice")
    return _EXE


def _params(extra=None):
    p = {"polarity": "NMOS", "Model": "L2",
         "Kp": Quantity(D("2e-5"), _unit1(KP_DIM)), "Vto": q("1 V"),
         "Lambda": Quantity(D("0.02"), _unit1(LAMBDA_DIM)), "Phi": q("0.6 V"),
         "Gamma": q("0.5"), "W": q("10 um"), "Le": q("1 um"), "Tox": q("100 nm")}
    if extra:
        p.update(extra)
    return extract_mosfet_params(Component("M1", "M", None,
                                           {"D": "d", "G": "g", "S": "0", "B": "bb"},
                                           p))


def _barrido_ngspice(extra_card, vb=0):
    out = {}
    for vgs in ("1.5", "2", "3"):
        deck = (f"t\nVd d 0 0\nVg g 0 {vgs}\nVb bb 0 {vb}\nM1 d g 0 bb MM W=10u L=1u\n"
                f".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 PHI=0.6 GAMMA=0.5 {extra_card}\n"
                ".dc Vd 0 5 0.25\n.control\nrun\n"
                "wrdata $d/out.txt v(d) i(Vd)\n.endc\n.end\n")
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "c.cir"
            ruta.write_text(deck.replace("$d", d), encoding="utf-8")
            subprocess.run([_exe(), "-b", str(ruta)], capture_output=True, timeout=120)
            filas = []
            for ln in (Path(d) / "out.txt").read_text(encoding="utf-8").splitlines():
                tr = ln.split()
                if len(tr) >= 4:
                    try:
                        filas.append((D(tr[0]), -D(tr[3])))
                    except Exception:
                        pass
            out[vgs] = filas
    return out


def _compara(extra_motor, extra_card, vb=D(0)):
    p = _params(extra_motor)
    ctx = make_context()
    for vgs_s, filas in _barrido_ngspice(extra_card, vb).items():
        for vds, i_ng in filas:
            if abs(i_ng) < D("1e-9"):
                continue
            idc, _ig, _is, _ib = mos_terminal_currents(vds, D(vgs_s), D(0), vb, p, ctx)
            assert idc is not None and idc.is_finite(), (vgs_s, vds)
            rel = abs(idc - i_ng) / abs(i_ng)
            assert rel <= D("1e-3"), (vgs_s, vds, idc, i_ng)


def test_mos2_base_contra_ngspice():
    _compara({}, "")


def test_mos2_vmax_contra_ngspice():
    _compara({"Vmax": Quantity(D("1e5"), _unit1(VELOCITY_DIM))}, "VMAX=1e5")


def test_mos2_uexp_ucrit_contra_ngspice():
    _compara({"Uexp": q("0.5"), "Ucrit": Quantity(D("1e6"), _unit1(FIELD_DIM))},
             "UEXP=0.5 UCRIT=1e4")


def test_mos2_efecto_cuerpo_contra_ngspice():
    _compara({}, "", vb=D("-1"))


@pytest.mark.skipif(_exe() is None, reason="ngspice no está instalado")
def test_importa_level2_con_nsub_contra_ngspice():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    net = ("t\nVd d 0 3\nVg g 0 2\nVb bb 0 -0.5\nM1 d g 0 bb MM W=10u L=1u\n"
           ".model MM NMOS LEVEL=2 KP=2e-5 NSUB=1e16 LAMBDA=0.02 TOX=1e-7 XJ=0.5u\n"
           ".op\n.end\n")
    circ, _inf = parse_spice(net)
    m1 = [c for c in circ.components if c.type == "M"][0]
    assert str(m1.parameters.get("Model", "")).upper() == "L2"
    # oraculo: el mismo deck en ngspice (helper de la suite de temperatura)
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_spice_temperatura import _ngspice
    v_ng = D(str(_ngspice(net, ["d"])["d"]))
    r = corre(circ, Analisis("OP"))
    v_lab = D(str(dict(r.puntos)["d"]))
    assert abs(v_lab - v_ng) <= D("0.01"), (v_lab, v_ng)

def test_mos2_rapido_contra_exacto():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    from academic_core.domain.circuits.mna import rapido as R

    c = Circuit("m2rap")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2.5 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Model": "L2",
                     "Kp": Quantity(D("2e-5"), _unit1(KP_DIM)), "Vto": q("1 V"),
                     "Lambda": Quantity(D("0.02"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0.5"),
                     "W": q("10 um"), "Le": q("1 um"), "Tox": q("100 nm"),
                     "Vmax": Quantity(D("1e5"), _unit1(__import__(
                         "academic_core.domain.circuits.mna.mosfet",
                         fromlist=["VELOCITY_DIM"]).VELOCITY_DIM))}))
    sis = R.ensambla(c)
    x = R.op(sis)
    ex = corre(c, Analisis("OP"))
    for red in ("d", "g"):
        esperado = float(dict(ex.puntos)[red])
        assert abs(sis.tension(x, red) - esperado) <= 1e-6 * max(1.0, abs(esperado))

def test_ac_mos2_cargas_rapido_contra_exacto():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    from academic_core.domain.circuits.mna.mosfet import AREA_DIM, CAP_PER_AREA_DIM, CAP_PER_WIDTH_DIM

    c = Circuit("m2ac")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("C1", "C", q("10 nF"), {"1": "d", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Model": "L2",
                     "Kp": Quantity(D("2e-5"), _unit1(KP_DIM)), "Vto": q("1 V"),
                     "Lambda": Quantity(D("0.02"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0.5"),
                     "W": q("10 um"), "Le": q("1 um"), "Tox": q("100 nm"),
                     "Cgso": Quantity(D("1e-7"), _unit1(CAP_PER_WIDTH_DIM)),
                     "Cgdo": Quantity(D("1e-7"), _unit1(CAP_PER_WIDTH_DIM)),
                     "Cbd": Quantity(D("1e-3"), _unit1(CAP_PER_AREA_DIM)),
                     "Ad": Quantity(D("1e-10"), _unit1(AREA_DIM)),
                     "Pb": q("0.8 V"), "Mj": q("0.5")}))
    params = {"f1": "1e3", "f2": "1e8", "n": 6, "fuente": "V2",
              "entrada": "g", "salida": "d"}
    rap = corre(c, Analisis("AC", dict(params, motor="rapido")))
    ex = corre(c, Analisis("AC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (fr, mr), (_fe, me) in zip(rap.puntos, ex.puntos):
        assert abs(float(mr) - float(me)) <= 0.05, (
            f"a {fr} Hz: rápido {mr} dB frente a exacto {me} dB")