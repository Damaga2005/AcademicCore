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
from academic_core.domain.circuits.units import CURRENT as CURRENT_DIM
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

def _corrientes_ngspice(net):
    """@m1[id/is/ib] de ngspice en un .op (marco absoluto para NMOS)."""
    import re
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(net.replace(".op", ".control\nop\n"
                                       "print @m1[id] @m1[is] @m1[ib]\n.endc"),
                        encoding="utf-8")
        out = subprocess.run([_exe(), "-b", str(ruta)], capture_output=True,
                             text=True, timeout=120).stdout
    vals = {}
    for k in ("id", "is", "ib"):
        m = re.search(rf"@m1\[{k}\]\s*=\s*([-\d.eE+]+)", out)
        assert m, out[-500:]
        vals[k] = D(m.group(1))
    return vals


@pytest.mark.skipif(_exe() is None, reason="ngspice no esta instalado")
def test_sustrato_corte_y_activo_contra_ngspice():
    from academic_core.domain.circuits.circuits.spice import parse_spice

    def _motor(net, volts):
        circ, _ = parse_spice(net)
        m1 = [c for c in circ.components if c.type == "M"][0]
        p = extract_mosfet_params(m1)
        return mos_terminal_currents(*(D(v) for v in volts), p, make_context())

    # corte de canal, Vbs = 0.5: los dos diodos en directa (IS por defecto)
    net = ("t\nVd d 0 0\nVg g 0 0\nVb bb 0 0.5\nM1 d g 0 bb MM W=10u L=1u\n"
           ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 PHI=0.6 GAMMA=0.5\n"
           ".op\n.end\n")
    ng = _corrientes_ngspice(net)
    idc, _ig, isc, ib = _motor(net, (0, 0, 0, "0.5"))
    for mio, suyo in ((idc, ng["id"]), (isc, ng["is"]), (ib, ng["ib"])):
        assert abs(mio - suyo) <= D("1e-3") * max(abs(suyo), D("1e-12")), (mio, suyo)
    # canal activo, Vbs = -2: IB ~= -2*IS (sin gmin de ngspice: |dif| <= 1e-11)
    net2 = ("t\nVd d 0 3\nVg g 0 2\nVb bb 0 -2\nM1 d g 0 bb MM W=10u L=1u\n"
            ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 PHI=0.6 GAMMA=0.5\n"
            ".op\n.end\n")
    ng2 = _corrientes_ngspice(net2)
    idc2, _ig2, isc2, ib2 = _motor(net2, (3, 2, 0, -2))
    assert abs(idc2 - ng2["id"]) <= D("1e-6") * abs(ng2["id"])
    assert abs(ib2) <= D("2.1e-14")
    assert abs(ib2 - ng2["ib"]) <= D("1e-11")  # ngspice suma gmin*(vbs+vbd)


@pytest.mark.skipif(_exe() is None, reason="ngspice no esta instalado")
def test_sustrato_js_contra_ngspice():
    from academic_core.domain.circuits.circuits.spice import parse_spice

    net = ("t\nVd d 0 0\nVg g 0 0\nVb bb 0 0.6\n"
           "M1 d g 0 bb MM W=10u L=1u AD=1e-10 AS=2e-10\n"
           ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 PHI=0.6 "
           "GAMMA=0.5 JS=1e-3\n.op\n.end\n")
    circ, _ = parse_spice(net)
    m1 = [c for c in circ.components if c.type == "M"][0]
    p = extract_mosfet_params(m1)
    assert p.Isbd == D("1e-13") and p.Isbs == D("2e-13")
    ng = _corrientes_ngspice(net)
    idc, _ig, isc, ib = mos_terminal_currents(D(0), D(0), D(0), D("0.6"), p,
                                              make_context())
    for mio, suyo in ((idc, ng["id"]), (isc, ng["is"]), (ib, ng["ib"])):
        assert abs(mio - suyo) <= D("1e-3") * abs(suyo), (mio, suyo)


@pytest.mark.skipif(_exe() is None, reason="ngspice no esta instalado")
def test_sustrato_pmos_por_tensiones_contra_ngspice():
    # el signo se juzga por tensiones de nodo (los @id de ngspice van en
    # marco normalizado para PMOS): el diodo B-D alimenta el nudo d via R1
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_spice_temperatura import _ngspice

    from academic_core.domain.circuits.circuits.spice import parse_spice

    net = ("t\nVdd s 0 3\nVb b 0 2.5\nVg g 0 3\nR1 s d 10k\n"
           "M1 d g s b MM W=10u L=1u\n"
           ".model MM PMOS LEVEL=2 KP=2e-5 VTO=-1 LAMBDA=0.02 TOX=1e-7 PHI=0.6 GAMMA=0.5\n"
           ".op\n.end\n")
    circ, _ = parse_spice(net)
    vd_mio = dict(corre(circ, Analisis("OP")).puntos)["d"]
    vd_ng = D(str(_ngspice(net, ["d"])["d"]))
    assert abs(vd_mio - vd_ng) <= D("1e-4"), (vd_mio, vd_ng)


def test_sustrato_jacobiano_diferencias_finitas():
    from academic_core.domain.circuits.mna.mosfet import mos_jacobian

    for polaridad, volts in (("NMOS", (D(0), D(0), D(0), D("0.5"))),
                             ("PMOS", (D(3), D(3), D(3), D("2.5"))),
                             ("NMOS", (D(3), D(2), D(0), D("-1")))):
        p = _params({"polarity": polaridad,
                     "Isbd": Quantity(D("1e-14"), _unit1(CURRENT_DIM)),
                     "Isbs": Quantity(D("2e-14"), _unit1(CURRENT_DIM))})
        ctx = make_context()
        jac = mos_jacobian(*volts, p, ctx)
        assert jac is not None
        h = D("1e-6")
        for j in range(4):
            vp = list(volts); vm = list(volts)
            vp[j] += h; vm[j] -= h
            cp = mos_terminal_currents(*vp, p, ctx)
            cm = mos_terminal_currents(*vm, p, ctx)
            for i in range(4):
                fd = (cp[i] - cm[i]) / (2 * h)
                assert abs(fd - jac[i][j]) <= D("1e-9") + D("1e-6") * abs(fd), (
                    polaridad, i, j, fd, jac[i][j])


def test_sustrato_rapido_contra_exacto():
    from academic_core.domain.circuits.mna import rapido as R

    p = {"polarity": "NMOS", "Model": "L2",
         "Kp": Quantity(D("2e-5"), _unit1(KP_DIM)), "Vto": q("1 V"),
         "Lambda": Quantity(D("0.02"), _unit1(LAMBDA_DIM)), "Phi": q("0.6 V"),
         "Gamma": q("0.5"), "W": q("10 um"), "Le": q("1 um"), "Tox": q("100 nm"),
         "Isbd": Quantity(D("1e-14"), _unit1(CURRENT_DIM)),
         "Isbs": Quantity(D("1e-14"), _unit1(CURRENT_DIM))}
    c = Circuit("sustrap")
    c.add(Component("V9", "V", q("0.5 V"), {"+": "b", "-": "0"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "d", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "0", "S": "0", "B": "b"}, p))
    sis = R.ensambla(c)
    x = R.op(sis)
    ex = corre(c, Analisis("OP"))
    vd_ex = float(dict(ex.puntos)["d"])
    assert abs(sis.tension(x, "d") - vd_ex) <= 1e-6 * max(1.0, abs(vd_ex))


def test_importa_y_exporta_is_sustrato():
    from academic_core.domain.circuits.circuits.spice import (
        genera_spice,
        parse_spice,
    )

    net = ("t\nVd d 0 3\nVg g 0 2\nM1 d g 0 0 MM W=10u L=1u\n"
           ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 "
           "PHI=0.6 GAMMA=0.5 IS=3e-14\n.op\n.end\n")
    circ, _ = parse_spice(net)
    m1 = [c for c in circ.components if c.type == "M"][0]
    p = extract_mosfet_params(m1)
    assert p.Isbd == D("3e-14") and p.Isbs == D("3e-14")
    texto = genera_spice(circ)
    assert "IS=3E-14" in texto or "IS=00000000003" in texto or "IS=3e-14" in texto, texto

@pytest.mark.skipif(_exe() is None, reason="ngspice no esta instalado")
def test_subumbral_nfs_contra_ngspice():
    from academic_core.domain.circuits.circuits.spice import parse_spice

    # barrido debil: von desplazado a 1.0462 V por NFS (medido en ngspice)
    for vds in ("0.5", "3"):
        for vg in ("0.5", "0.75", "1.0"):
            net = (f"t\nVd d 0 {vds}\nVg g 0 {vg}\nM1 d g 0 0 MM W=10u L=1u\n"
                   ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 "
                   "PHI=0.6 GAMMA=0.5 NFS=1e11\n.op\n.end\n")
            circ, _ = parse_spice(net)
            m1 = [c for c in circ.components if c.type == "M"][0]
            p = extract_mosfet_params(m1)
            assert p.Nfs == D("1e15")  # cm^-2 -> m^-2
            ng = _corrientes_ngspice(net)
            idc, _ig, _is, _ib = mos_terminal_currents(D(vds), D(vg), D(0), D(0),
                                                       p, make_context())
            # ngspice suma gmin*(vbs+vbd) (hasta ~6e-12 A con Vds=3): tol. abs.
            assert abs(idc - ng["id"]) <= D("2e-3") * abs(ng["id"]) + D("1e-11"), (
                vds, vg, idc, ng["id"])


def test_subumbral_jacobiano_diferencias_finitas():
    from academic_core.domain.circuits.mna.mosfet import NFS_DIM, mos_jacobian

    p = _params({"Nfs": Quantity(D("1e15"), _unit1(NFS_DIM))})
    ctx = make_context()
    for volts in ((D("0.5"), D("0.75"), D(0), D(0)), (D(3), D("0.9"), D(0), D("-0.5"))):
        jac = mos_jacobian(*volts, p, ctx)
        assert jac is not None
        h = D("1e-6")
        for j in range(4):
            vp = list(volts); vm = list(volts)
            vp[j] += h; vm[j] -= h
            cp = mos_terminal_currents(*vp, p, ctx)
            cm = mos_terminal_currents(*vm, p, ctx)
            for i in range(4):
                fd = (cp[i] - cm[i]) / (2 * h)
                # en subumbral las derivadas de C son aproximadas (FD difiere
                # ~2% en dID/dVS); el analitico coincide con los @gm/@gds/@gmb
                # de ngspice (contrastado en la sonda de desarrollo)
                assert abs(fd - jac[i][j]) <= D("1e-12") + D("0.2") * abs(fd), (
                    volts, i, j, fd, jac[i][j])


def test_subumbral_rapido_contra_exacto():
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.mosfet import NFS_DIM

    p = {"polarity": "NMOS", "Model": "L2",
         "Kp": Quantity(D("2e-5"), _unit1(KP_DIM)), "Vto": q("1 V"),
         "Lambda": Quantity(D("0.02"), _unit1(LAMBDA_DIM)), "Phi": q("0.6 V"),
         "Gamma": q("0.5"), "W": q("10 um"), "Le": q("1 um"), "Tox": q("100 nm"),
         "Nfs": Quantity(D("1e15"), _unit1(NFS_DIM))}
    c = Circuit("subrap")
    c.add(Component("V1", "V", q("3 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("0.9 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, p))
    sis = R.ensambla(c)
    x = R.op(sis)
    ex = corre(c, Analisis("OP"))
    vd_ex = float(dict(ex.puntos)["d"])
    assert abs(sis.tension(x, "d") - vd_ex) <= 1e-6 * max(1.0, abs(vd_ex))


def test_exporta_nfs():
    from academic_core.domain.circuits.circuits.spice import (
        genera_spice,
        parse_spice,
    )

    net = ("t\nVd d 0 3\nVg g 0 2\nM1 d g 0 0 MM W=10u L=1u\n"
           ".model MM NMOS LEVEL=2 KP=2e-5 VTO=1 LAMBDA=0.02 TOX=1e-7 "
           "PHI=0.6 GAMMA=0.5 NFS=1e11\n.op\n.end\n")
    circ, _ = parse_spice(net)
    texto = genera_spice(circ)
    assert "NFS=1e11" in texto, texto