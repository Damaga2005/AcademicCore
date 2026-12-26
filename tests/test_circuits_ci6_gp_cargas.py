# SPDX-License-Identifier: MIT
"""CI-6 §8.13/§9: cargas del BJT (Gummel-Poon) en el transitorio.

Oráculos independientes:

- las fórmulas de carga de deplexión contra integración numérica de C(V)
  con mpmath (la integral no usa la fórmula cerrada bajo prueba);
- el transitorio completo contra **ngspice real** (`external`, vía
  `application.simulacion_contraste`) y contra el motor rápido en flotante
  (`mna.rapido_no_lineal`), que discretiza las mismas cargas por otro camino.
"""

from __future__ import annotations

import shutil
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external


def _params_cargas():
    return {"polarity": "NPN", "Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"),
            "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV"),
            "Cje": q("10 pF"), "Vje": q("0.75 V"), "Mje": q("0.33"),
            "Cjc": q("5 pF"), "Vjc": q("0.75 V"), "Mjc": q("0.33"),
            "Tf": q("0.3 ns"), "Tr": q("10 ns")}


def _ec_cargas():
    c = Circuit("ecgp")
    c.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "bin", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("0.8 V"),
                              "td": D("1e-6"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("R1", "R", q("200 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q("50 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", q("2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    c.add(Component("R5", "R", q("10 kohm"), {"1": "bin", "2": "b"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    _params_cargas()))
    return c


def test_carga_deplexion_contra_integracion_mpmath():
    from academic_core.domain.circuits.mna.bjt import depletion_charge
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    mp.mp.dps = 40
    cjo, vj, m, fc = mp.mpf("10e-12"), mp.mpf("0.75"), mp.mpf("0.33"), mp.mpf("0.5")

    def cap(u):
        if u < fc * vj:
            return cjo * (1 - u / vj) ** (-m)
        return cjo / (1 - fc) ** (1 + m) * (1 - fc * (1 + m) + m * u / vj)

    for vs in ("-5", "-0.5", "0", "0.3", "0.6", "0.9"):
        v = D(vs)
        q_dec, c_dec = depletion_charge(v, D("10e-12"), D("0.75"), D("0.33"),
                                        D("0.5"), ctx)
        esperado = mp.quad(cap, [0, fc * vj, mp.mpf(vs)]) if mp.mpf(vs) > fc * vj else mp.quad(cap, [0, mp.mpf(vs)])
        assert abs(mp.mpf(str(q_dec)) - esperado) <= mp.mpf("1e-30") + abs(
            esperado) * mp.mpf("1e-12"), (vs, q_dec, esperado)
        c_esp = cap(mp.mpf(vs))
        assert abs(mp.mpf(str(c_dec)) - c_esp) <= abs(c_esp) * mp.mpf("1e-12"), (
            vs, c_dec, c_esp)


@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_tran_bjt_cargas_contra_ngspice():
    from academic_core.application.simulacion_contraste import simula
    r = simula(_ec_cargas(),
               Analisis("TRAN", {"mira": "c", "tstop": "20e-6", "h": "10e-9",
                                 "inicio": "op"}),
               "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle
    assert r.contraste.comparados >= 9


def test_tran_bjt_cargas_rapido_contra_exacto():
    """Desde 2026-12-26 el rápido adapta el paso por dentro. En los flancos de 1 ns, el exacto con pasos de 10 ns se
    separa del rápido hasta 8 mV; con 2,5 ns, 1,3 mV, y con 1 ns, 0,33 mV (medido). El rápido da lo mismo con todos."""
    c = _ec_cargas()
    rap, ex = (corre(c, Analisis("TRAN", {"mira": "c", "tstop": "6.2e-6", "h": "2.5e-9", "motor": motor}))
               for motor in ("rapido", "exacto"))
    assert len(rap.puntos) == len(ex.puntos)
    peor = max(abs(float(a[1]) - float(b[1])) for a, b in zip(rap.puntos, ex.puntos))
    assert peor <= 2e-3, f"difieren hasta {peor} V"
    grueso = corre(c, Analisis("TRAN", {"mira": "c", "tstop": "6.2e-6", "h": "10e-9", "motor": "rapido"}))
    fino = {round(float(t), 12): float(v) for t, v in rap.puntos}
    assert max(abs(float(v) - fino[round(float(t), 12)]) for t, v in grueso.puntos) <= 1e-4


def test_ac_bjt_cargas_rapido_contra_exacto():
    c = _ec_cargas()
    params = {"f1": "1e3", "f2": "1e8", "n": 6, "fuente": "V2",
              "entrada": "b", "salida": "c"}
    rap = corre(c, Analisis("AC", dict(params, motor="rapido")))
    ex = corre(c, Analisis("AC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (fr, mr), (_fe, me) in zip(rap.puntos, ex.puntos):
        assert abs(float(mr) - float(me)) <= 0.05, (
            f"a {fr} Hz: rápido {mr} dB frente a exacto {me} dB")


def _params_xtf():
    p = _params_cargas()
    p.update({"Is": q("1e-15 A"), "Tf": q("100 ps"), "Vaf": q("100 V"),
              "Ikf": q("10 mA"), "Xtf": q("10"), "Vtf": q("10 V"),
              "Itf": q("1 mA")})
    return p


def test_xtf_cargas_fd_contra_formulas():
    # diagonal y cruzado de bjt_charges contra diferencias finitas de Q:
    # autocoherencia entre Q(vf,vr) y sus derivadas analiticas (Cbe, Cross)
    from decimal import localcontext

    from academic_core.domain.circuits.mna.bjt import (
        bjt_charges,
        extract_bjt_params,
    )
    from academic_core.domain.circuits.math.trig import make_context

    p = extract_bjt_params(
        Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, _params_xtf()))
    ctx = make_context()
    with localcontext() as c:
        c.prec = 60
        vc, vb = D("5"), D("0.8")
        (qbe, qbc), (cbe, cbc, cross) = bjt_charges(vc, vb, D(0), p, ctx)
        h = D("1e-7")

        def Q(vc_, vb_):
            return bjt_charges(vc_, vb_, D(0), p, ctx)[0]

        fdf = (Q(vc + h, vb + h)[0] - Q(vc - h, vb - h)[0]) / (2 * h)
        fdr = (Q(vc - h, vb)[0] - Q(vc + h, vb)[0]) / (2 * h)
        fdr_bc = (Q(vc - h, vb)[1] - Q(vc + h, vb)[1]) / (2 * h)
        assert cross != 0
        for fd, an in ((fdf, cbe), (fdr, cross), (fdr_bc, cbc)):
            assert abs(fd - an) <= D("1e-9") * max(abs(an), D("1e-18")), (fd, an)


def test_xtf_transitorio_rapido_contra_exacto():
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig,
        solve_transient,
    )

    c = Circuit("xtfrap")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"),
                              "td": D("1e-6"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("V2", "V", q("5 V"), {"+": "cc", "-": "0"}))
    c.add(Component("R2", "R", q("10 kohm"), {"1": "in", "2": "b"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "cc", "2": "c"}))
    cc = _params_xtf()
    cc["Vt"] = q("25.85 mV")
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, cc))
    sis = R.ensambla(c)
    ini = R.estado_inicial(sis, "dc", t0=0.0)
    tr = R.transitorio(sis, 2e-9, 10000, "BE", ini, 0.0)
    cfg = TransientConfig("BE", D("20e-6"), D("2e-9"), D("2e-9"), D("2e-9"),
                          D("1e-6"), D("1e-12"), False)
    ex = solve_transient(c, cfg)
    assert str(ex.status) == "TransientStatus.COMPLETED"
    yr = tr.nudo("c")
    ye = [float(v) for v in ex.node_trajectories["c"]]
    assert len(yr) == len(ye)
    peor = max(abs(a - b) for a, b in zip(yr, ye))
    assert peor <= 1e-3, f"difieren hasta {peor} V"


@pytest.mark.skipif(shutil.which("ngspice") is None and shutil.which("ngspice_con") is None,
                    reason="ngspice no esta instalado")
def test_xtf_cargas_contra_ngspice():
    # nivel de carga: @q1[qbe/qbc/cqbe/cqbc] de ngspice en AC (las cargas se
    # evaluan en MODEAC) contra bjt_charges en cuatro polarizaciones. La Vt
    # nativa es la de ngspice a 27 C (k*300.15/q, constantes CODATA-2014 de
    # spice_modelos): con 25.85 mV la corriente de inyeccion difiere ~1%.
    import re
    import subprocess
    import tempfile
    from decimal import localcontext
    from pathlib import Path

    from academic_core.domain.circuits.mna.bjt import (
        bjt_charges,
        extract_bjt_params,
    )
    from academic_core.domain.circuits.math.trig import make_context

    p = _params_xtf()
    p["Vt"] = q("25.864917007157467 mV")
    pp = extract_bjt_params(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, p))
    ctx = make_context()
    exe = shutil.which("ngspice_con") or shutil.which("ngspice")
    for vb, vc in (("0.8", "5"), ("0.7", "1"), ("0.9", "0.2"), ("0.6", "3")):
        deck = (f"t\nVb b 0 {vb}\nVc c 0 {vc}\nQ1 c b 0 QMOD\n"
                ".model QMOD NPN(IS=1e-15 BF=100 BR=1 NF=1 NR=1 TF=100p TR=10n VAF=100 IKF=10m "
                "CJE=10p VJE=0.75 MJE=0.33 CJC=5p VJC=0.75 MJC=0.33 XTF=10 VTF=10 ITF=1m)\n"
                ".ac lin 1 1k 1k\n.control\nrun\nprint @q1[cqbe] @q1[cqbc] @q1[qbe] @q1[qbc]\n.endc\n.end\n")
        with tempfile.TemporaryDirectory() as td:
            ruta = Path(td) / "c.cir"
            ruta.write_text(deck, encoding="utf-8")
            out = subprocess.run([exe, "-b", str(ruta)], capture_output=True,
                                 text=True, timeout=180).stdout
        ng = {}
        for k in ("cqbe", "cqbc", "qbe", "qbc"):
            m = re.search(rf"@q1\[{k}\]\s*=\s*([-\d.eE+]+)", out)
            assert m, out[-400:]
            ng[k] = D(m.group(1))
        with localcontext() as c60:
            c60.prec = 60
            (qbe, qbc), (cbe, cbc, _x) = bjt_charges(D(vc), D(vb), D(0), pp, ctx)
        for mio, suyo in ((qbe, ng["qbe"]), (cbe, ng["cqbe"]),
                          (qbc, ng["qbc"]), (cbc, ng["cqbc"])):
            assert abs(mio - suyo) <= D("2e-3") * abs(suyo), (vb, vc, mio, suyo)


def test_xtf_ac_los_dos_motores_igual():
    """Hasta 2026-12-26 se rehusaba; contra ngspice, en `test_circuits_uniones_ngspice.py`."""
    c = Circuit("xtfac")
    c.add(Component("V1", "V", q("5 V"), {"+": "cc", "-": "0"}))
    c.add(Component("V2", "V", q("0.8 V"), {"+": "b", "-": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "cc", "2": "c"}))
    p = _params_xtf()
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, p))
    curvas = [[float(v) for _f, v in corre(c, Analisis("AC", {
        "f1": "1e3", "f2": "1e9", "n": 4, "fuente": "V2", "entrada": "b", "salida": "c", "motor": motor})).puntos]
        for motor in ("exacto", "rapido")]
    assert curvas[0] == pytest.approx(curvas[1], abs=1e-6)


def test_importa_xtf():
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.mna.bjt import extract_bjt_params

    net = ("t\nVc c 0 5\nVb b 0 0.8\nQ1 c b 0 QM AREA=2\n"
           ".model QM NPN(IS=1e-15 BF=100 BR=1 TF=100p XTF=10 VTF=10 ITF=1m)\n"
           ".op\n.end\n")
    circ, _ = parse_spice(net)
    q1 = [c for c in circ.components if c.type == "Q"][0]
    pp = extract_bjt_params(q1)
    assert pp.Xtf == D("10")
    assert pp.Vtf == D("10")
    assert pp.Itf == D("2e-3")  # ITF escala con AREA como IKF

def _circuito_ptf():
    c = Circuit("ptf")
    c.add(Component("V1", "V", q("0.8 V"), {"+": "b", "-": "0"}, {"ac": q("1 V")}))
    c.add(Component("V2", "V", q("5 V"), {"+": "cc", "-": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "cc", "2": "c"}))
    p = {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("1"),
         "Nf": q("1"), "Nr": q("1"), "Vt": q("25.864917007157467 mV"),
         "Tf": q("1 ns"), "Vaf": q("100 V"), "Ptf": q("90")}
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, p))
    return c


@pytest.mark.skipif(shutil.which("ngspice") is None and shutil.which("ngspice_con") is None,
                    reason="ngspice no esta instalado")
def test_ptf_ac_contra_ngspice():
    import subprocess
    import tempfile
    from pathlib import Path

    deck = ("t\nVb b 0 DC 0.8 AC 1\nVcc cc 0 5\nR3 cc c 1k\nQ1 c b 0 QMOD\n"
            ".model QMOD NPN(IS=1e-15 BF=100 BR=1 NF=1 NR=1 TF=1n VAF=100 PTF=90)\n"
            ".ac dec 5 1k 1G\n.control\nrun\nwrdata $d/o.txt vdb(c)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as td:
        ruta = Path(td) / "c.cir"
        datos = Path(td) / "o.txt"
        ruta.write_text(deck.replace("$d", td.replace("\\", "/")), encoding="utf-8")
        exe = shutil.which("ngspice_con") or shutil.which("ngspice")
        subprocess.run([exe, "-b", str(ruta)], capture_output=True, timeout=300)
        ng = {}
        for ln in datos.read_text(encoding="utf-8").splitlines():
            trozos = ln.split()
            if len(trozos) >= 2:
                try:
                    ng[float(trozos[0])] = float(trozos[1])
                except ValueError:
                    pass
    assert ng
    c = _circuito_ptf()
    params = {"f1": "1e3", "f2": "1e9", "n": 31, "fuente": "V1",
              "entrada": "b", "salida": "c"}
    for motor in ("exacto", "rapido"):
        r = corre(c, Analisis("AC", dict(params, motor=motor)))
        diffs = [abs(float(m) - ng[float(f)]) for f, m in r.puntos if float(f) in ng]
        assert diffs and max(diffs) <= 0.05, (motor, max(diffs) if diffs else None)


def _circuito_ptf_tran():
    c = Circuit("ptftr")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1.2 V"),
                              "td": D("5e-7"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("1e-6"), "period": D("3e-6")}}))
    c.add(Component("V2", "V", q("5 V"), {"+": "cc", "-": "0"}))
    c.add(Component("R2", "R", q("10 kohm"), {"1": "in", "2": "b"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "cc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"),
                     "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                     "Vt": q("25.864917007157467 mV"), "Tf": q("1 ns"),
                     "Vaf": q("100 V"), "Ptf": q("90")}))
    return c


def test_ptf_transitorio_rapido_contra_exacto():
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig,
        solve_transient,
    )

    c = _circuito_ptf_tran()
    cfg = TransientConfig("BE", D("3e-6"), D("1e-9"), D("1e-9"), D("1e-9"),
                          D("1e-6"), D("1e-12"), False)
    ex = solve_transient(c, cfg)
    assert str(ex.status) == "TransientStatus.COMPLETED"
    sis = R.ensampla(c) if False else R.ensambla(c)
    ini = R.estado_inicial(sis, "dc", t0=0.0)
    tr = R.transitorio(sis, 1e-9, 3000, "BE", ini, 0.0)
    yr = tr.nudo("c")
    ye = [float(v) for v in ex.node_trajectories["c"]]
    assert len(yr) == len(ye)
    peor = max(abs(a - b) for a, b in zip(yr, ye))
    assert peor <= 1e-3, f"difieren hasta {peor} V"


@pytest.mark.skipif(shutil.which("ngspice") is None and shutil.which("ngspice_con") is None,
                    reason="ngspice no esta instalado")
def test_ptf_transitorio_contra_ngspice():
    import bisect
    import subprocess
    import tempfile
    from pathlib import Path

    from academic_core.domain.circuits.mna.transient import (
        TransientConfig,
        solve_transient,
    )

    c = _circuito_ptf_tran()
    cfg = TransientConfig("BE", D("3e-6"), D("0.5e-9"), D("0.5e-9"), D("0.5e-9"),
                          D("1e-6"), D("1e-12"), False)
    r = solve_transient(c, cfg)
    assert str(r.status) == "TransientStatus.COMPLETED"
    ts = [float(t) for t in r.times]
    ys = [float(v) for v in r.node_trajectories["c"]]
    net = ("t\nV2 cc 0 5\nR2 in b 10k\nR3 cc c 1k\nQ1 c b 0 QMOD\n"
           ".model QMOD NPN(IS=1e-15 BF=100 BR=1 NF=1 NR=1 TF=1n VAF=100 PTF=90)\n"
           "V1 in 0 PULSE(0 1.2 5e-07 1e-09 1e-09 1e-06 3e-06)\n"
           ".tran 0.25n 3u 0 0.25n\n")
    exe = shutil.which("ngspice_con") or shutil.which("ngspice")
    with tempfile.TemporaryDirectory() as td:
        ruta = Path(td) / "c.cir"
        datos = Path(td) / "out.txt"
        ruta.write_text(net + f".control\nrun\nwrdata {datos} v(c)\n.endc\n.end\n",
                        encoding="utf-8")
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
    # BE a 0,5 ns en flancos de 1 ns: truncaci\u00f3n medida ~0,06 V
    assert peor <= 0.07, f"difieren hasta {peor} V"


def test_importa_y_exporta_ptf():
    from academic_core.domain.circuits.circuits.spice import (
        genera_spice,
        parse_spice,
    )
    from academic_core.domain.circuits.mna.bjt import extract_bjt_params

    net = ("t\nVc c 0 5\nVb b 0 0.8\nQ1 c b 0 QM\n"
           ".model QM NPN(IS=1e-15 BF=100 BR=1 TF=1n PTF=90)\n.op\n.end\n")
    circ, _ = parse_spice(net)
    q1 = [c for c in circ.components if c.type == "Q"][0]
    assert extract_bjt_params(q1).Ptf == D("90")
    # exportacion nativa: la tarjeta lleva TF y PTF
    c2 = Circuit("ptfx")
    c2.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                     {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"),
                      "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                      "Vt": q("25.85 mV"), "Tf": q("1 ns"), "Ptf": q("90")}))
    texto = genera_spice(c2)
    assert "PTF=90" in texto and "TF=1" in texto, texto