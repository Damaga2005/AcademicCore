# SPDX-License-Identifier: MIT
"""Efecto Early (`Vaf`) y Gummel-Poon de continua opcionales del BJT del MNA (`mna/bjt.py`, 2026-12-10).

Evidencia, de más a menos independiente:

* **ngspice real** (Gummel-Poon con `VAF` y el resto por defecto: `VAR`,
  `IKF`, `IKR` infinitos, `ISE = ISC = 0`): el netlist original lo simula
  ngspice y el laboratorio lo importa (`VAF` → `Vaf`) y lo resuelve con su
  Newton; se comparan las tensiones de nudo. Valida estos circuitos, no todo
  punto de trabajo.
* **Jacobiano contra diferencias finitas** de las corrientes (NPN y PNP, en
  activa, saturación y corte): el analítico no se valida consigo mismo.
* **Identidades**: KCL (IC + IB + IE = 0); sin `Vaf` el resultado es el de
  antes bit a bit; `Vaf` muy grande tiende a Ebers-Moll.
* Rechazos (fallo cerrado): `Vaf ≤ 0`, dimensión errónea, `VAF < 0` en la
  tarjeta, alias `VA`/`VAF` contradictorios, sensibilidades con `Vaf`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice_modelos import aplica
from academic_core.domain.circuits.mna.bjt import (
    BJTParams,
    bjt_jacobian,
    bjt_terminal_currents,
    extract_bjt_params,
)
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.units import Quantity, parse_unit

D = Decimal


def _p(pol="NPN", vaf=None):
    return BJTParams(pol, D("1e-14"), D(100), D(2), D(1), D(1), D("0.025"),
                     D(100) / 101, D(2) / 3, vaf)


def _comp(**extra):
    q = lambda v, u: Quantity(D(v), parse_unit(u))  # noqa: E731
    params = {"polarity": "NPN", "Is": q("1e-14", "A"), "Bf": q("100", "1"),
              "Br": q("1", "1"), "Nf": q("1", "1"), "Nr": q("1", "1"),
              "Vt": q("0.025", "V")}
    params.update(extra)
    return Component(ref="Q1", type="Q", value=None, pins={"C": "c", "B": "b", "E": "e"},
                     parameters=params)


# ------------------------------------------------------------ identidades ----

PUNTOS = [  # (VC, VB, VE) por polaridad: activa, saturación, corte
    ("NPN", (D(5), D("0.65"), D(0))),
    ("NPN", (D("0.1"), D("0.7"), D(0))),
    ("NPN", (D(5), D("-1"), D(0))),
    ("PNP", (D(-5), D("-0.65"), D(0))),
    ("PNP", (D("-0.1"), D("-0.7"), D(0))),
]


@pytest.mark.parametrize("pol,v", PUNTOS)
def test_sin_vaf_es_ebers_moll_de_antes(pol, v):
    ctx = make_context()
    con = bjt_terminal_currents(*v, _p(pol, None), ctx)
    # IC = IF - IR/alphaR escrito a mano (NPN), negado en el PNP
    p = _p(pol)
    vc, vb, ve = v
    vf, vr = (vb - ve, vb - vc) if pol == "NPN" else (ve - vb, vc - vb)
    i_f = p.Is * ((vf / p.Vt).exp() - 1)
    i_r = p.Is * ((vr / p.Vt).exp() - 1)
    s = 1 if pol == "NPN" else -1
    assert abs(con[0] - s * (i_f - i_r / p.alphaR)) <= abs(con[0]) * D("1e-20") + D("1e-40")


@pytest.mark.parametrize("pol,v", PUNTOS)
def test_kcl_y_jacobiano_contra_diferencias_finitas(pol, v):
    p = _p(pol, D(40))
    with localcontext() as c:
        c.prec = 60
        ctx = make_context()
        i0 = bjt_terminal_currents(*v, p, ctx)
        assert abs(sum(i0)) < D("1e-40")
        jac = bjt_jacobian(*v, p, ctx)
        h = D("1e-15")
        for m in range(3):
            vp = list(v)
            vm = list(v)
            vp[m] += h
            vm[m] -= h
            ip = bjt_terminal_currents(*vp, p, ctx)
            im = bjt_terminal_currents(*vm, p, ctx)
            for k in range(3):
                fd = (ip[k] - im[k]) / (2 * h)
                escala = max(abs(x) for x in jac[k]) + D("1e-30")
                assert abs(jac[k][m] - fd) / escala < D("1e-12"), (k, m, jac[k][m], fd)


def test_early_aumenta_ic_en_activa_y_tiende_a_ebers_moll():
    ctx = make_context()
    v = (D(10), D("0.65"), D(0))
    ic0 = bjt_terminal_currents(*v, _p(), ctx)[0]
    ic = bjt_terminal_currents(*v, _p(vaf=D(50)), ctx)[0]
    # VBC = -9.35 V: el transporte crece en (1 + 9.35/50) (IR ≈ -Is despreciable)
    assert abs(ic / ic0 - (1 + D("9.35") / 50)) < D("1e-9")
    ic_inf = bjt_terminal_currents(*v, _p(vaf=D("1e30")), ctx)[0]
    assert abs(ic_inf / ic0 - 1) < D("1e-25")
    # IB no depende de Vaf (las corrientes de base no llevan qb)
    assert bjt_terminal_currents(*v, _p(vaf=D(50)), ctx)[1] == \
        bjt_terminal_currents(*v, _p(), ctx)[1]


def test_conductancia_de_salida_es_ic_sobre_va_mas_vce_aprox():
    ctx = make_context()
    v = (D(5), D("0.65"), D(0))
    p = _p(vaf=D(100))
    ic = bjt_terminal_currents(*v, p, ctx)[0]
    go = bjt_jacobian(*v, p, ctx)[0][0]  # dIC/dVC
    # ro = (Vaf + VCB)/IC_transporte, con VCB = 4.35 V (IR/Br despreciable)
    assert abs(go * (100 + D("4.35")) / ic - 1) < D("1e-9")


# ---------------------------------------------------------------- rechazos ----

def test_extraccion_admite_vaf_y_rechaza_los_malos():
    q = lambda v, u: Quantity(D(v), parse_unit(u))  # noqa: E731
    assert extract_bjt_params(_comp()).Vaf is None
    assert extract_bjt_params(_comp(Vaf=q("75", "V"))).Vaf == 75
    for malo in (q("0", "V"), q("-5", "V"), q("5", "A")):
        with pytest.raises(InvalidCircuitError):
            extract_bjt_params(_comp(Vaf=malo))
    with pytest.raises(InvalidCircuitError):
        extract_bjt_params(_comp(Rbm=q("5", "ohm")))


def test_tarjeta_vaf_alias_y_rechazos():
    base = {"IS": "1e-14", "BF": "100"}
    p, _s, av = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "VAF": "60"}}, {})
    assert p["Vaf"].to_base() == 60 and not any("VAF" in a for a in av)
    p, *_ = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "VA": "60"}}, {})
    assert p["Vaf"].to_base() == 60
    p, *_ = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "VAF": "0"}}, {})
    assert "Vaf" not in p                       # 0 = infinito en ngspice
    with pytest.raises(EntradaInvalida):
        aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "VAF": "-3"}}, {})
    with pytest.raises(EntradaInvalida):
        aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "VAF": "60", "VA": "70"}}, {})
    # RBM (base modulada) sigue sin modelarse: se avisa
    _p2, _s, av = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "RBM": "10"}}, {})
    assert any("RBM" in a for a in av)


def test_sensibilidad_con_vaf_falla_cerrado():
    from academic_core.domain.circuits.mna import sensitivity as S
    with pytest.raises(S._Undefined):
        S._bjt_partial("Is", D(5), D("0.65"), D(0), _p(vaf=D(50)), make_context())


# --------------------------------------------------------------- ngspice ----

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
                             capture_output=True, text=True, timeout=60, cwd=d,
                             check=False).stdout
    res = {}
    for n in nudos:
        m = re.search(re.escape(f"v({n})") + r"\s*=\s*([-+0-9.eE]+)", out, re.IGNORECASE)
        assert m, f"ngspice no imprimió v({n}):\n{out}"
        res[n] = float(m.group(1))
    return res


EARLY = {
    "npn_ec": ("npn\nV1 vcc 0 DC 10\nRC vcc c 2k\nRB vcc b 500k\nQ1 c b 0 QN\n"
               ".model QN NPN(IS=1e-14 BF=100 VAF=50)\n.end\n", ["b", "c"]),
    "npn_re_br": ("npn\nV1 vcc 0 DC 15\nRC vcc c 3.3k\nRB vcc b 1meg\nQ1 c b e QN\n"
                  "RE e 0 470\n.model QN NPN(IS=2e-15 BF=200 BR=3 NF=1.02 VA=30)\n.end\n",
                  ["b", "c", "e"]),
    "npn_saturado": ("sat\nV1 vcc 0 DC 5\nRC vcc c 10k\nRB vcc b 47k\nQ1 c b 0 QN\n"
                     ".model QN NPN(IS=1e-14 BF=100 BR=2 VAF=40)\n.end\n", ["b", "c"]),
    "pnp": ("pnp\nVEE vee 0 DC 10\nRE vee e 1k\nQ1 c b e QP\nRB b 0 100k\n"
            "RC c 0 2k\n.model QP PNP(IS=5e-15 BF=80 VAF=25)\n.end\n", ["b", "c", "e"]),
}

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(EARLY))
def test_punto_de_trabajo_con_vaf_coincide_con_ngspice(caso):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    net, nudos = EARLY[caso]
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    assert any("Vaf" in (x.parameters or {}) for x in c.components)
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    v = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    ng = _ngspice(net, nudos)
    # < 1e-5 V. Residuo medido (2026-12-10) ≤ 1,4e-6 V, en el colector: el GMIN = 1e-12 S de
    # ngspice en la unión BC (en inversa ~5 V) cambia IB en ~4,5e-12 A y β lo amplifica
    # (comprobado: con las tensiones de ngspice, IB solo cuadra sumando GMIN·VBE + GMIN·VBC).
    # Otros ~2e-7 V venían del Vt; desde el cambio a las constantes de ngspice ya no
    for n in nudos:
        assert abs(v[n] - ng[n]) < 1e-5, (n, v[n], ng)
    # y el Early se nota: sin VAF el colector cambia más que la tolerancia
    sin = re.sub(r"\s(VAF|VA)=\S+?(?=\))", "", net)
    c0, _ = SP.parse_spice(sin)
    v0 = {nv.node: float(nv.voltage.to_base()) for nv in solve_nonlinear_dc(c0).node_voltages}
    assert abs(v0["c"] - v["c"]) > 1e-3 or caso == "npn_saturado"


@_ng
@pytest.mark.external
def test_lo_exportado_con_vaf_simula_igual_en_ngspice():
    net, nudos = EARLY["npn_ec"]
    c, _ = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "VAF=50" in texto
    a = _ngspice(net, nudos)
    b = _ngspice(texto, nudos)
    for n in nudos:
        assert abs(a[n] - b[n]) < 1e-6, (n, a, b)


def test_informe_de_dispositivos_con_vaf_da_ro_finita_y_gm():
    from academic_core.domain.circuits.circuits.sim_op import dispositivos
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    net, _n = EARLY["npn_ec"]
    c, _ = SP.parse_spice(net)
    sol = solve_nonlinear_dc(c)
    v = {nv.node: nv.voltage.to_base() for nv in sol.node_voltages}
    q = dispositivos(c, v)["Q1"]
    vt = extract_bjt_params(c.components[[x.ref for x in c.components].index("Q1")]).Vt
    vcb = v["c"] - v["b"]
    # ro = (Vaf + VCB)/IC (IR despreciable en activa). gm = ∂IC/∂VBE con VCE fija: subir VBE sube
    # también VBC y el factor de Early baja, así que gm = IC/Vt − IC/(Vaf + VCB), no IC/Vt
    # (la diferencia, Vt/(Vaf + VCB) ≈ 5·10⁻⁴, es mayor que la tolerancia)
    assert abs(q["ro"] * q["Ic"] / (50 + vcb) - 1) < D("1e-9")
    assert abs(q["gm"] / (q["Ic"] / vt - q["Ic"] / (50 + vcb)) - 1) < D("1e-9")
    assert "Early" in q["ro_nota"]
    # sin Vaf, ro sigue siendo infinita (None)
    c0, _ = SP.parse_spice(net.replace(" VAF=50", ""))
    sol0 = solve_nonlinear_dc(c0)
    v0 = {nv.node: nv.voltage.to_base() for nv in sol0.node_voltages}
    assert dispositivos(c0, v0)["Q1"]["ro"] is None


# ------------------------------------------- Gummel-Poon de continua completo ----

def _gp(pol="NPN", **kw):
    base = dict(Vaf=D(40), Var=D(15), Ikf=D("0.01"), Ikr=D("0.002"), Ise=D("1e-13"), Ne=D("1.5"),
                Isc=D("5e-13"), Nc=D(2))
    base.update(kw)
    return BJTParams(pol, D("1e-14"), D(100), D(2), D(1), D("1.05"), D("0.025"), D(100) / 101, D(2) / 3,
                     **base)


@pytest.mark.parametrize("pol,v", PUNTOS + [("NPN", (D(5), D("0.8"), D(0))), ("PNP", (D(-5), D("-0.8"), D(0)))])
def test_gp_jacobiano_contra_diferencias_finitas_y_kcl(pol, v):
    p = _gp(pol)
    with localcontext() as c:
        c.prec = 60
        ctx = make_context()
        i0 = bjt_terminal_currents(*v, p, ctx)
        assert abs(sum(i0)) < D("1e-40")
        jac = bjt_jacobian(*v, p, ctx)
        h = D("1e-15")
        for m in range(3):
            vp, vm = list(v), list(v)
            vp[m] += h
            vm[m] -= h
            ip, im = bjt_terminal_currents(*vp, p, ctx), bjt_terminal_currents(*vm, p, ctx)
            for k in range(3):
                fd = (ip[k] - im[k]) / (2 * h)
                escala = max(abs(x) for x in jac[k]) + D("1e-30")
                assert abs(jac[k][m] - fd) / escala < D("1e-12"), (k, m, jac[k][m], fd)


def test_gp_limites_de_alta_inyeccion_y_fugas():
    ctx = make_context()
    # muy por encima de IKF, IC crece como sqrt(IKF·IS)·exp(VBE/(2Vt)): al subir VBE 2Vt·ln10, IC ×10
    p = _gp(Var=None, Vaf=None, Ise=None, Ne=None, Isc=None, Nc=None, Ikr=None, Ikf=D("1e-4"))
    a = bjt_terminal_currents(D(5), D("0.9"), D(0), p, ctx)[0]
    b = bjt_terminal_currents(D(5), D("0.9") + 2 * p.Vt * D(10).ln(), D(0), p, ctx)[0]
    assert abs(b / a - 10) < D("0.02")  # asintótico: la corrección es ~1/sqrt(q2) ≈ 1e-3
    # con VBE baja la fuga ISE domina IB: pendiente Ne·Vt por década
    # (Bf = 1e9 para que la componente ideal IF/Bf no cuente)
    p = BJTParams("NPN", D("1e-14"), D(10) ** 9, D(2), D(1), D(1), D("0.025"), D(1), D(2) / 3,
                  Ise=D("1e-12"), Ne=D(2))
    ib1 = bjt_terminal_currents(D(5), D("0.4"), D(0), p, ctx)[1]
    ib2 = bjt_terminal_currents(D(5), D("0.4") + 2 * p.Vt * D(10).ln(), D(0), p, ctx)[1]
    assert abs(ib2 / ib1 - 10) < D("0.01")  # el −1 de la exponencial: ~3e-4 relativo


def test_gp_parejas_y_tarjeta():
    q = lambda v, u: Quantity(D(v), parse_unit(u))  # noqa: E731
    with pytest.raises(InvalidCircuitError):
        extract_bjt_params(_comp(Ise=q("1e-13", "A")))          # sin Ne
    with pytest.raises(InvalidCircuitError):
        extract_bjt_params(_comp(Nc=q("2", "1")))               # sin Isc
    p = extract_bjt_params(_comp(Ikf=q("10", "mA"), Ise=q("1e-13", "A"), Ne=q("1.5", "1")))
    assert p.gummel_poon and p.Ikf == D("0.01")
    base = {"IS": "1e-14", "BF": "100"}
    pr, _s, av = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "IKF": "10m", "ISE": "1e-13",
                                                               "VB": "20", "ISC": "1e-12"}}, {"AREA": "2"})
    assert pr["Ikf"].to_base() == D("0.02") and pr["Ise"].to_base() == D("2e-13")
    assert pr["Ne"].to_base() == D("1.5") and pr["Nc"].to_base() == 2     # defectos de ngspice
    assert pr["Var"].to_base() == 20 and not any("cambia el punto" in a for a in av)
    pr, *_ = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "IKF": "0", "ISE": "0"}}, {})
    assert "Ikf" not in pr and "Ise" not in pr and "Ne" not in pr        # 0 = infinito / sin fuga
    _p, _s, av = aplica("Q", "Q1", {"tipo": "NPN", "params": {**base, "RBM": "10", "IRB": "1m"}}, {})
    assert any("RBM" in a or "IRB" in a for a in av)                       # sigue sin modelarse


GP = {
    "npn_gp_completo": ("gp\nV1 vcc 0 DC 12\nRC vcc c 1k\nRB vcc b 100k\nQ1 c b e QN\nRE e 0 100\n"
                        ".model QN NPN(IS=1e-14 BF=150 BR=3 NF=1 NR=1.05 VAF=60 VAR=12 IKF=5m IKR=1m "
                        "ISE=2e-13 NE=1.6 ISC=1e-13 NC=2)\n.end\n", ["b", "c", "e"]),
    "npn_alta_inyeccion_area": ("gpa\nV1 vcc 0 DC 5\nRC vcc c 100\nRB vcc b 4.7k\nQ1 c b 0 QN AREA=2\n"
                                ".model QN NPN(IS=1e-15 BF=200 IKF=2m ISE=1e-14)\n.end\n", ["b", "c"]),
    "npn_saturado_isc": ("gps\nV1 vcc 0 DC 5\nRC vcc c 4.7k\nRB vcc b 22k\nQ1 c b 0 QN\n"
                         ".model QN NPN(IS=1e-14 BF=100 BR=1 VAF=50 IKR=0.5m ISC=1e-12 NC=1.8)\n.end\n",
                         ["b", "c"]),
    "pnp_gp": ("gpp\nVEE vee 0 DC 10\nRE vee e 470\nQ1 c b e QP\nRB b 0 47k\nRC c 0 1k\n"
               ".model QP PNP(IS=5e-15 BF=80 VA=35 IK=8m ISE=5e-14 NE=1.4 VB=10)\n.end\n", ["b", "c", "e"]),
}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(GP))
def test_gp_punto_de_trabajo_coincide_con_ngspice(caso):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    net, nudos = GP[caso]
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    v = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    ng = _ngspice(net, nudos)
    for n in nudos:
        assert abs(v[n] - ng[n]) < 1e-5, (n, v[n], ng)
    # lo exportado por el laboratorio simula igual en ngspice
    b = _ngspice(SP.genera_spice(c), nudos)
    for n in nudos:
        assert abs(ng[n] - b[n]) < 1e-5, (n, ng, b)


CE_AC = """ce
VCC vcc 0 DC 12
VS in 0 DC 0 AC 1
C1 in b 10u
RB1 vcc b 100k
RB2 b 0 22k
RC vcc c 4.7k
RL c 0 10k
Q1 c b e QN
RE e 0 1k
CE e 0 1m
.model QN NPN(IS=1e-15 BF=150 VAF=40 IKF=10m ISE=1e-14)
.end
"""


def _ngspice_ac(netlist: str, nudo: str, f: str) -> complex:
    cuerpo = netlist.strip()[: -len(".end")].rstrip()
    control = "\n".join([".options reltol=1e-9 vntol=1e-12 abstol=1e-18", ".control",
                         "set filetype=ascii", "set numdgt=15", f"ac lin 1 {f} {f}",
                         f"print v({nudo})", "quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        out = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)],
                             capture_output=True, text=True, timeout=60, cwd=d, check=False).stdout
    m = re.search(re.escape(f"v({nudo})") + r"\s*=\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)", out, re.IGNORECASE)
    assert m, out
    return complex(float(m.group(1)), float(m.group(2)))


@_ng
@pytest.mark.external
@pytest.mark.parametrize("f", ["100", "1k", "100k"])
def test_ac_pequena_senal_con_gp_coincide_con_ngspice(f):
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    c, inf = SP.parse_spice(CE_AC)
    assert not inf.ignoradas
    r = solve_small_signal_ac(c, f"{f}Hz")
    assert r.status.name == "SOLVED", r.diagnostics
    z = r.voltage_of("c")
    lab = complex(float(z.re), float(z.im))
    ng = _ngspice_ac(CE_AC, "c", f)
    assert abs(lab - ng) / abs(ng) < 1e-5, (lab, ng)
    # sin Early la ganancia es otra (más de un 1 %): el ro del jacobiano cuenta
    c0, _ = SP.parse_spice(CE_AC.replace(" VAF=40", ""))
    z0 = solve_small_signal_ac(c0, f"{f}Hz").voltage_of("c")
    assert abs(complex(float(z0.re), float(z0.im)) - lab) / abs(lab) > 0.01
    # los campos descriptivos son los del jacobiano, no los de Ebers-Moll
    bp = r.bjt_parameters[0]
    assert bp.g_m == bp.jacobian[0][1] and abs(bp.r_pi * bp.jacobian[1][1] - 1) < D("1e-25")
