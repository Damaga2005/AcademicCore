# SPDX-License-Identifier: MIT
"""Resistencia de base modulada del BJT (`RBM`, `IRB` de ngspice; 2026-12-11).

Antes, un `.MODEL` con `RBM`/`IRB` se importaba con la `R` de base constante (`RB`) y un aviso:
el punto de trabajo no era el de ngspice. Ahora el BJT lleva `Rbm` (y `Irb`), su pin `B` es la
base interna, y el Newton de continua sustituye el 1/RB de esa `R` por 1/rbb (`mna/bjt.py`):

* sin `IRB`: rbb = RBM + (RB − RBM)/qb (qb de Gummel-Poon; 1 en Ebers-Moll);
* con `IRB`: rbb = RBM + 3·(RB − RBM)·(tan z − z)/(z·tan²z), z de la fórmula de ngspice con
  x = max(IB/IRB, 1e-9), IB la corriente de base intrínseca.

Oráculo independiente: **ngspice 42 real** sobre el netlist original (con `gmin=1e-30`, porque
el motor no tiene GMIN). Se miden residuos ≤ 2e-12 V; la tolerancia es 1e-9 V. Que la prueba
distingue algo lo demuestra el mismo circuito con la R constante, que difiere > 1e-3 V.

Solo el punto de trabajo de continua lo modela. Transitorio, pequeña señal, sensibilidad y la
traza de Newton fallan cerrado; también una base interna con algo más que la `R` y el BJT.

No prueba todo ngspice: valida estos circuitos. No hay examen oficial con `IRB`/`RBM` (regla 11
no aplica: no es un ejercicio de asignatura); el oráculo es ngspice.
"""

from __future__ import annotations

import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.spice_modelos import aplica
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import bjt as B
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

_NPN = ("t\nVCC vcc 0 DC 5\nRC vcc c 1k\nVIN in 0 DC 1.5\nRS in b 100k\nQ1 c b 0 QN{inst}\n"
        ".model QN NPN({m})\n.options gmin=1e-30\n{t}\n.end\n")
_PNP = ("t\nVEE vee 0 DC 5\nRC c 0 1k\nRS b 0 47k\nQ1 c b vee QP{inst}\n"
        ".model QP PNP({m})\n.options gmin=1e-30\n{t}\n.end\n")

CASOS = {
    "irb_ancha": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 IRB=1e-4", "", ""),
    "irb_estrecha": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 IRB=1e-6", "", ""),
    "qb_vaf_ikf": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 VAF=50 IKF=1m", "", ""),
    "qb_var_ikr_ise": (_NPN, "IS=1e-15 BF=100 BR=3 RB=5k RBM=50 VAF=40 VAR=10 IKF=2m IKR=1m "
                             "ISE=1e-13 NE=1.6", "", ""),
    "rbm_cero_irb": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=0 IRB=1e-5", "", ""),
    "saturacion": (_NPN.replace("RS in b 100k", "RS in b 2k"),
                   "IS=1e-15 BF=100 RB=1k RBM=10 IRB=1e-4", "", ""),
    "area_2": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 IRB=1e-5 VAF=60", " 2", ""),
    "temp_85": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 IRB=1e-4", "", ".temp 85"),
    "temp_menos_40_qb": (_NPN, "IS=1e-15 BF=100 RB=10k RBM=100 VAF=50 IKF=1m ISE=1e-13",
                         "", ".temp -40"),
    "pnp_irb": (_PNP, "IS=1e-15 BF=80 RB=8k RBM=80 IRB=2e-5", "", ""),
    "pnp_qb": (_PNP, "IS=1e-15 BF=80 RB=8k RBM=80 VAF=30 IKF=500u", "", ""),
}


def _net(caso):
    plantilla, m, inst, t = CASOS[caso]
    return plantilla.format(m=m, inst=inst, t=t)


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_punto_de_trabajo_coincide_con_ngspice(caso):
    net = _net(caso)
    v, inf = _lab(net)
    assert not any("RBM" in a or "IRB" in a for a in inf.avisos), inf.avisos
    ng = _ngspice(net, ["b", "c"])
    for n in ("b", "c"):
        assert abs(v[n] - ng[n]) < 1e-9, (caso, n, v[n], ng[n])


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", ["irb_ancha", "qb_vaf_ikf", "pnp_irb"])
def test_con_la_r_constante_difiere_lo_que_la_prueba_detecta(caso):
    # el mismo circuito con la R de base constante (sin Rbm/Irb en el motor) se aleja de ngspice
    net = _net(caso)
    c, _inf = SP.parse_spice(net)
    sin = Circuit("sin")
    for comp in c.components:
        if comp.type.upper() == "Q":
            comp = Component(comp.ref, "Q", None, dict(comp.pins),
                             {k: x for k, x in comp.parameters.items() if k not in ("Rbm", "Irb")},
                             dict(comp.metadata))
        sin.add(comp)
    r = solve_nonlinear_dc(sin)
    v = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    ng = _ngspice(net, ["b", "c"])
    assert max(abs(v[n] - ng[n]) for n in ("b", "c")) > 1e-3


# ------------------------------------------------------- importación (mapeo) ---

def _modelo(params):
    return {"tipo": "NPN", "params": params}


def test_mapeo_con_area_y_casos_sin_efecto():
    base = {"IS": "1e-15", "BF": "100", "RB": "10k", "RBM": "100", "IRB": "1e-4"}
    p, s, av = aplica("Q", "Q1", _modelo(base), {"AREA": "4"}, modula_base=True)
    assert p["Rbm"].to_base() == 25 and p["Irb"].to_base() == D("4e-4") and s["B"] == 2500
    assert not any("RBM" in a or "IRB" in a for a in av)
    # IRB = 0 es «sin IRB»; sin RBM, IRB no cambia nada; con RB = 0 tampoco (medido en ngspice)
    p, _s, _av = aplica("Q", "Q1", _modelo({**base, "IRB": "0"}), {}, modula_base=True)
    assert "Rbm" in p and "Irb" not in p
    p, _s, av = aplica("Q", "Q1", _modelo({k: v for k, v in base.items() if k != "RBM"}), {},
                       modula_base=True)
    assert "Rbm" not in p and "Irb" not in p and any("IRB sin RBM" in a for a in av)
    p, s, av = aplica("Q", "Q1", _modelo({**base, "RB": "0"}), {}, modula_base=True)
    assert "Rbm" not in p and "B" not in s and any("RBM/IRB sin RB" in a for a in av)
    with pytest.raises(Exception, match="RBM"):
        aplica("Q", "Q1", _modelo({**base, "RBM": "-1"}), {}, modula_base=True)
    # la importación de .lib (sin resistencias en serie) sigue avisando y no lo pasa al motor
    p, _s, av = aplica("Q", "Q1", _modelo(base), {})
    assert "Rbm" not in p and any("RBM" in a for a in av)


@_ng
@pytest.mark.external
def test_rb_cero_con_rbm_e_irb_es_el_transistor_sin_rb():
    net = _NPN.format(m="IS=1e-15 BF=100 RB=0 RBM=100 IRB=1e-4", inst="", t="")
    v, _inf = _lab(net)
    ng = _ngspice(net, ["b", "c"])
    assert all(abs(v[n] - ng[n]) < 1e-9 for n in ("b", "c"))


# ------------------------------------------------------- motor: derivadas ---

def _p(pol="NPN", **kw):
    bf = D(100)
    return B.BJTParams(pol, D("1e-15"), bf, D(1), D(1), D(1), D("0.025864917007157467"),
                       bf / (bf + 1), D("0.5"), **kw)


@pytest.mark.parametrize("pol, kw, v", [
    ("NPN", dict(Rbm=D(100), Irb=D("1e-4")), ("4", "0.70", "0")),
    ("NPN", dict(Rbm=D(100), Irb=D("1e-6")), ("0.1", "0.75", "0")),
    ("NPN", dict(Rbm=D(0), Vaf=D(50), Ikf=D("1e-3"), Var=D(20), Ikr=D("1e-3")), ("3", "0.72", "0.01")),
    ("PNP", dict(Rbm=D(100), Irb=D("2e-5")), ("-4", "-0.70", "0")),
    ("PNP", dict(Rbm=D(100), Vaf=D(50), Ikf=D("1e-3"), Var=D(20)), ("-4", "-0.70", "0")),
])
def test_gradiente_de_rbb_contra_diferencias_finitas(pol, kw, v):
    ctx = make_context()
    p = _p(pol, **kw)
    v0 = [D(x) for x in v]
    r, g = B.bjt_rbb(*v0, p, D(10000), ctx)
    h = D("1e-12")
    for j in range(3):
        vh = list(v0)
        vh[j] += h
        fd = (B.bjt_rbb(*vh, p, D(10000), ctx)[0] - r) / h
        assert abs(fd - g[j]) <= D("1e-6") * max(abs(g[j]), D(1)), (j, fd, g[j])


def test_rbb_en_sus_limites():
    ctx = make_context()
    # corriente de base ~0 (x pinzado a 1e-9): rbb → RB; corriente grande: rbb → RBM
    p = _p(Rbm=D(100), Irb=D("1e-4"))
    r0, g0 = B.bjt_rbb(D(5), D(-1), D(0), p, D(10000), ctx)
    assert abs(r0 - 10000) < D("1e-3") and g0 == (0, 0, 0)
    r1, _g = B.bjt_rbb(D(5), D("0.95"), D(0), p, D(10000), ctx)
    r2, _g = B.bjt_rbb(D(5), D("1.15"), D(0), p, D(10000), ctx)
    assert 100 < r2 < r1 < 1000          # baja hacia RBM al crecer IB (como 1/√IB)
    # sin Vaf/Ikf (Ebers-Moll, qb = 1): rbb = RB, sin dependencia
    r3, g3 = B.bjt_rbb(D(5), D("0.7"), D(0), _p(Rbm=D(100)), D(10000), ctx)
    assert r3 == 10000 and all(x == 0 for x in g3)


def test_jacobiano_del_sistema_contra_diferencias_finitas():
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc_state
    c, _inf = SP.parse_spice(_net("qb_var_ikr_ise"))
    _r, st = solve_nonlinear_dc_state(c)
    sysm, x = st.system, list(st.x)
    x = [xi + D("0.003") * (i % 3) for i, xi in enumerate(x)]  # fuera del punto
    jac = sysm.jacobian(tuple(x))
    f0 = sysm.residual(tuple(x))
    h = D("1e-10")
    for j in range(len(x)):
        xh = list(x)
        xh[j] += h
        fh = sysm.residual(tuple(xh))
        for i in range(len(x)):
            fd = (fh[i] - f0[i]) / h
            assert abs(fd - jac[i][j]) <= D("1e-5") * max(abs(jac[i][j]), D("1e-6")), (i, j)


# ------------------------------------------------- resultados derivados ---

def test_corriente_de_la_r_de_base_y_op_de_sim_op():
    from academic_core.domain.circuits.circuits import sim_op
    from academic_core.domain.circuits.circuits.pasos import Traza
    from academic_core.domain.circuits.mna.analysis import (
        OBS_RESISTOR_CURRENT, ObservableSpec, observable_value)
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc_state
    c, _inf = SP.parse_spice(_net("irb_ancha"))
    q = next(x for x in c.components if x.type == "Q")
    rbase = next(x for x in c.components if (x.metadata or {}).get("spice_serie_de") == q.ref
                 and q.pins["B"] in x.pins.values())
    _r, st = solve_nonlinear_dc_state(c)
    i_r = observable_value(ObservableSpec(OBS_RESISTOR_CURRENT, rbase.ref), st)
    vv = {n: st.x[i] for n, i in st.problem.node_index.items()}
    ctx = make_context()
    _ic, ib, _ie = B.bjt_terminal_currents(vv["c"], vv[q.pins["B"]], D(0), st.system.bjt_models["Q1"], ctx)
    assert abs(i_r - ib) < D("1e-15")              # la R lleva la corriente de base (KCL)
    assert abs((vv["b"] - vv[q.pins["B"]]) / rbase.value.to_base() - ib) > D("1e-7")
    sols = sim_op.op_no_lineal(c, {}, Traza())       # su KCL propia y el balance pasan
    assert sols and sols[0].kcl_max <= sim_op.TOL_KCL


# --------------------------------------------------------- fallos cerrados ---

def test_lo_que_no_lo_modela_falla_cerrado():
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    from academic_core.domain.circuits.mna.analysis import ParamAddress
    from academic_core.domain.circuits.mna.sensitivity import SensitivityConfig, solve_dc_sensitivity
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    c, _inf = SP.parse_spice(_net("irb_ancha"))
    q = next(x for x in c.components if x.type == "Q")
    with pytest.raises(InvalidCircuitError, match="nonlinear DC"):
        B.extract_bjt_params(q)
    assert solve_nonlinear_dc(c, observer=object()).status.name == "UNSUPPORTED"
    assert solve_small_signal_ac(c, "1kHz").status.name == "INVALID"
    s = solve_dc_sensitivity(c, SensitivityConfig((ParamAddress("Q1", "Bf"),)))
    assert s.status.name == "UNSUPPORTED" and "base resistance" in s.diagnostics[0]
    cfg = TransientConfig(method="BE", tstop=D("1e-6"), h_init=D("1e-8"), h_min=D("1e-14"),
                          h_max=D("1e-7"), reltol=D("1e-6"), abstol=D("1e-10"))
    assert solve_transient(c, cfg).status.name == "INVALID"


def _q_ohm(v):
    return Quantity(D(v), parse_unit("ohm"))


def _circuito(extra=(), rbase=True, params=None):
    c = Circuit("t")
    c.add(Component("V1", "V", Quantity(D(5), parse_unit("V")), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", _q_ohm("1000"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", _q_ohm("100000"), {"1": "vcc", "2": "bx"}))
    if rbase:
        c.add(Component("R3", "R", _q_ohm("10000"), {"1": "bx", "2": "bi"}))
    pr = {"polarity": "NPN", "Is": Quantity(D("1e-15"), parse_unit("A")),
          "Bf": Quantity(D(100), parse_unit("1")), "Br": Quantity(D(1), parse_unit("1")),
          "Nf": Quantity(D(1), parse_unit("1")), "Nr": Quantity(D(1), parse_unit("1")),
          "Vt": Quantity(D("0.025864917007157467"), parse_unit("V")),
          "Rbm": _q_ohm("100"), "Irb": Quantity(D("1e-4"), parse_unit("A"))}
    pr.update(params or {})
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "bi" if rbase else "vcc", "E": "0"},
                    {k: v for k, v in pr.items() if v is not None}))
    for comp in extra:
        c.add(comp)
    return c


def test_circuito_del_editor_y_estructuras_invalidas():
    assert solve_nonlinear_dc(_circuito()).status.name == "CONVERGED"
    malos = {
        "base en un nudo con fuente y R": _circuito(rbase=False),
        "algo más en la base interna": _circuito(
            extra=[Component("R4", "R", _q_ohm("1e6"), {"1": "bi", "2": "0"})]),
        "Irb sin Rbm": _circuito(params={"Rbm": None}),
        "Rbm negativa": _circuito(params={"Rbm": _q_ohm("-1")}),
        "Irb en ohm": _circuito(params={"Irb": _q_ohm("1")}),
        "F controlada por la R de base": _circuito(extra=[
            Component("F1", "F", Quantity(D(2), parse_unit("1")), {"+": "c", "-": "0"},
                      {"control_ref": "R3"})]),
    }
    for motivo, c in malos.items():
        r = solve_nonlinear_dc(c)
        assert r.status.name == "INVALID", (motivo, r.status, r.diagnostics)


def test_drc_serializacion_y_exportacion():
    from academic_core.domain.circuits.circuits.drc_electrico import modelos
    from academic_core.domain.circuits.lab.serialize import canonical_circuit
    c, _inf = SP.parse_spice(_net("irb_ancha"))
    assert not modelos(c)
    assert [h for h in modelos(_circuito(extra=[
        Component("R4", "R", _q_ohm("1e6"), {"1": "bi", "2": "0"})]))]
    q = next(x for x in canonical_circuit(c)["components"] if x["type"] == "Q")
    assert {"Rbm", "Irb"} <= set(q["parameters"])
    # la importada sale con su tarjeta original (RB, RBM, IRB) y sin la R de base aparte
    texto, _av = SP.genera_spice_informe(c)
    assert "RBM=100" in texto and "IRB=1e-4" in texto
    assert not any(l.startswith("R94") for l in texto.splitlines())
    # la del editor no tiene tarjeta con RB/RBM: se avisa de que ngspice no la modulará
    _t, av = SP.genera_spice_informe(_circuito())
    assert any("Rbm/Irb" in a for a in av)
