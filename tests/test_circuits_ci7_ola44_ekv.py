# SPDX-License-Identifier: MIT
"""Ola 44 (§7.4, «MOSFET … EKV simplificado (opc.)»): el modelo EKV en el motor.

Oráculos (no son el código probado):

* la fórmula EKV escrita aquí con ``mpmath`` a 60 cifras (``log1p``/``exp`` de
  mpmath) y sus derivadas con ``mpmath.diff``;
* el nivel 1 del motor (otro código) en inversión fuerte con ``N = 1``,
  ``λ = γ = 0``: la diferencia es la cola ``ln(1 + e^{−x})``, exponencialmente
  pequeña;
* la pendiente subumbral de libro ``S = N·U_T·ln 10`` por década;
* KCL en el punto de trabajo del Newton, con la corriente de mpmath.
"""

from __future__ import annotations

import random
from decimal import Decimal as D

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.mosfet import (
    KP_DIM, MOSParams, REGION_SATURATION, REGION_TRIODE, REGION_WEAK,
    extract_mosfet_params, mos_jacobian, mos_operating_point,
)
from academic_core.domain.circuits.units import DIMENSIONLESS, Quantity, Unit, parse_quantity as q

mpmath.mp.dps = 60


@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Otras pruebas de la misma sesión cambian ``mpmath.mp.dps`` (global): el
    oráculo trabaja a 60 cifras pase lo que pase antes."""
    with mpmath.workdps(60):
        yield
UT = D("0.025852")


def kp(v):
    return Quantity(D(v), Unit("A/V2", "A", "", KP_DIM, D(1)))


def dl(v):
    return Quantity(D(v), Unit("1", "1", "", DIMENSIONLESS, D(1)))


def ekv(n="1.3", kp_="1e-4", vto="0.7", pol="NMOS"):
    return MOSParams(pol, D(kp_), D(vto), D(0), D(0), D(0), model="EKV", N=D(n), Ut=UT)


def _mp(x):
    return mpmath.mpf(str(x))


def id_mp(vgs, vds, vsb, n, kp_, vto, ut=UT):
    """ID de EKV escrito aquí, con mpmath."""
    vgs, vds, vsb, n, kp_, vto, ut = map(_mp, (vgs, vds, vsb, n, kp_, vto, ut))
    vp = (vgs + vsb - vto) / n
    F = lambda x: mpmath.log1p(mpmath.exp(x)) ** 2            # noqa: E731
    i_s = 2 * n * kp_ * ut ** 2
    return i_s * (F((vp - vsb) / (2 * ut)) - F((vp - vds - vsb) / (2 * ut)))


def _op(p, vgs, vds, vsb=D(0)):
    # nodos: S = vsb, B = 0 (todo con la polaridad ya aplicada para NMOS)
    vs = vsb
    return mos_operating_point(vs + vds, vs + vgs, vs, D(0), p, make_context())


def test_corriente_y_derivadas_contra_mpmath():
    r = random.Random(44)
    for _ in range(150):
        n = D(r.choice(["1", "1.2", "1.5", "2"]))
        vgs = D(r.randint(-200, 3000)) / 1000
        vds = D(r.randint(-2000, 3000)) / 1000
        vsb = D(r.randint(0, 1500)) / 1000
        p = ekv(n=n)
        region, idm, gm, gds, gmb_n, vth, vov = _op(p, vgs, vds, vsb)
        ref = id_mp(vgs, vds, vsb, n, "1e-4", "0.7")
        assert abs(_mp(idm) - ref) <= mpmath.mpf("1e-40") * (1 + abs(ref)) + mpmath.mpf("1e-60")
        f = lambda a, b, c: id_mp(a, b, c, n, "1e-4", "0.7")    # noqa: E731
        dgm = mpmath.diff(lambda x: f(x, vds, vsb), _mp(vgs))
        dgds = mpmath.diff(lambda x: f(vgs, x, vsb), _mp(vds))
        dsb = mpmath.diff(lambda x: f(vgs, vds, x), _mp(vsb))
        tol = mpmath.mpf("1e-30")
        assert abs(_mp(gm) - dgm) <= tol * (1 + abs(dgm))
        assert abs(_mp(gds) - dgds) <= tol * (1 + abs(dgds))
        assert abs(_mp(gmb_n) - dsb) <= tol * (1 + abs(dsb))
        assert vth == D("0.7") + (n - 1) * vsb and vov == vgs - vth
        esperado = (REGION_WEAK if vov <= 0 else
                    REGION_TRIODE if vds < vov / n else REGION_SATURATION)
        assert region == esperado


def test_inversion_debil_profunda_con_precision_relativa():
    """Muy por debajo del umbral 1 + e^x se redondea a 1: hace falta la serie."""
    p = ekv(n="1.3")
    for vgs in (D("-1"), D("-2"), D("-3")):
        idm = _op(p, vgs, D(1))[1]
        ref = id_mp(vgs, 1, 0, "1.3", "1e-4", "0.7")
        assert ref < mpmath.mpf("1e-20")
        assert abs(_mp(idm) - ref) <= mpmath.mpf("1e-40") * ref


def test_tensiones_enormes_no_desbordan():
    # x = V_P/(2U_T) ≈ 3·10⁶: e^x desborda el exponente de Decimal; ln(1+e^x) = x + ln(1+e^−x) no
    r = _op(ekv(), D("2e5"), D("2e5"))
    assert r is not None and r[1] > 0


def test_tiende_al_nivel_1_en_inversion_fuerte():
    l1 = MOSParams("NMOS", D("1e-4"), D("0.7"), D(0), D(0), D(0))
    p = ekv(n="1")
    for vgs, vds in ((D("2.7"), D("3")), (D("2.7"), D("0.5")), (D("3.2"), D("1")), (D("2.0"), D("4"))):
        a, b = _op(p, vgs, vds), _op(l1, vgs, vds)
        assert a[0] == b[0]                           # misma región con N = 1
        # la diferencia son las colas ln(1 + e^{−x}) de los términos directo e
        # inverso; manda la menor |x| (en triodo, la del inverso)
        vov = vgs - D("0.7")
        x = min(vov, abs(vov - vds)) / (2 * UT)
        xf = vov / (2 * UT)
        cota = 8 * D("1e-4") * UT * UT * (xf + 1) * (-x).exp() * 10
        assert abs(a[1] - b[1]) <= cota, (vgs, vds, a[1], b[1])
        assert abs(a[2] - b[2]) / b[2] < D("1e-9")


def test_pendiente_subumbral():
    for n in ("1", "1.3", "1.8"):
        p = ekv(n=n)
        v1, v2 = D("-0.30"), D("-0.25")                 # inversión débil profunda
        i1, i2 = _op(p, v1, D(1))[1], _op(p, v2, D(1))[1]
        assert _op(p, v1, D(1))[0] == REGION_WEAK
        s = (v2 - v1) / (i2 / i1).log10()               # V por década
        libro = D(n) * UT * D(10).ln()
        # ln²(1 + e^x) = e^{2x}(1 − e^x + …): la corrección relativa es del orden de e^x
        x = (v2 - D("0.7")) / D(n) / (2 * UT)
        assert abs(s - libro) / libro < 4 * x.exp()
        # 1 − e^{−VDS/UT}: con VDS = 2 UT la corriente es (1 − e^{−2}) de la de VDS grande
        r = _op(p, v1, 2 * UT)[1] / i1
        x1 = (v1 - D("0.7")) / D(n) / (2 * UT)
        assert abs(r - (1 - D(-2).exp())) < 4 * x1.exp()


def test_simetria_drenador_fuente():
    p = ekv(n="1.4")
    for vg, vd, vs in ((D("1.6"), D("1.0"), D("0.3")), (D("0.6"), D("0.2"), D("0.5"))):
        ctx = make_context()
        a = mos_operating_point(vd, vg, vs, D(0), p, ctx)[1]
        b = mos_operating_point(vs, vg, vd, D(0), p, ctx)[1]
        assert abs(a + b) < D("1e-45")                # cambiar D y S cambia el signo


def test_pmos_es_el_espejo():
    n, pm = ekv(), ekv(pol="PMOS")
    ctx = make_context()
    a = mos_operating_point(D(2), D("1.5"), D(0), D(0), n, ctx)
    b = mos_operating_point(D(-2), D("-1.5"), D(0), D(0), pm, ctx)
    assert a[1] == b[1] and a[0] == b[0]
    j = mos_jacobian(D(-2), D("-1.5"), D(0), D(0), pm, ctx)
    from decimal import localcontext
    with localcontext() as cx:                      # sumar a 60 cifras (por defecto son 28)
        cx.prec = 60
        assert all(abs(sum(fila)) < D("1e-45") for fila in j)   # invariancia a un desplazamiento común


def _circuito(vg="1.5 V", params=None):
    c = Circuit("ekv")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q(vg), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    params or {"polarity": "NMOS", "Model": "EKV", "Kp": kp("1e-4"),
                               "Vto": q("0.7 V"), "N": dl("1.3"), "Ut": q("0.025852 V")}))
    return c


@pytest.mark.parametrize("vg", ["1.5 V", "0.5 V", "3 V"])
def test_newton_cumple_kcl_con_la_corriente_de_mpmath(vg):
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(_circuito(vg))
    assert r.status.name == "CONVERGED"
    v = {nv.node: nv.voltage.value for nv in r.node_voltages}
    i_r = (_mp(v["vdd"]) - _mp(v["d"])) / 10000
    i_m = id_mp(v["g"], v["d"], 0, "1.3", "1e-4", "0.7")
    assert abs(i_r - i_m) <= mpmath.mpf("1e-35") * (1 + abs(i_m))
    prov = r.provenance
    assert prov["model"] == "EKV-simplified"            # no se anuncia como nivel 1
    assert prov["mosfet_parameters"]["M1"]["model"] == "EKV"
    assert prov["mosfet_parameters"]["M1"]["N"] == "1.3"


def test_parametros():
    c = _circuito()
    p = extract_mosfet_params(c.components[-1])
    assert (p.model, p.N, p.Ut, p.Lambda, p.Gamma) == ("EKV", D("1.3"), D("0.025852"), 0, 0)
    base = dict(c.components[-1].parameters)
    malos = [dict(base, Model="BSIM"), dict(base, N=dl("0.9")), dict(base, Ut=q("0 V")),
             dict(base, Lambda=dl("0")), {k: v for k, v in base.items() if k != "N"},
             dict(base, Ut=dl("0.0258")), dict(base, Model=3)]
    for m in malos:
        with pytest.raises(InvalidCircuitError):
            extract_mosfet_params(Component("M2", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, m))
    # el nivel 1 no cambia: sin «Model», los mismos seis parámetros y los mismos valores por defecto
    l1 = {"polarity": "NMOS", "Kp": kp("2e-4"), "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", (-1, -2, 3, 1, 0, 0, 0), D(1))),
          "Phi": q("0.6 V"), "Gamma": dl("0")}
    p1 = extract_mosfet_params(Component("M3", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, l1))
    assert p1.model == "L1" and p1.N == 1 and p1.Ut == 0
    # y su procedencia es la de siempre: sin las claves del EKV
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    c1 = _circuito(params=l1)
    prov = solve_nonlinear_dc(c1).provenance
    assert prov["model"] == "Shichman-Hodges-L1"
    assert set(prov["mosfet_parameters"]["M1"]) == {"polarity", "Kp_A_per_V2", "Vto_V",
                                                    "Lambda_per_V", "Phi_V", "Gamma_sqrtV"}


def test_hipotesis_de_region_y_dispositivos():
    from academic_core.domain.circuits.circuits.sim_op import dispositivos, hipotesis_region
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    # con R = 15 kΩ y V_G = 3 V: V_ov/N < V_DS < V_ov: saturación en el EKV (en nivel 1 sería triodo)
    for vg, rd, esperado in (("1.5 V", "10 kohm", "saturación"), ("0.5 V", "10 kohm", "inversión débil"),
                             ("3 V", "15 kohm", "saturación"), ("5 V", "100 kohm", "óhmica (triodo)")):
        c = _circuito(vg)
        c.components[2] = Component("R1", "R", q(rd), {"1": "vdd", "2": "d"})
        r = solve_nonlinear_dc(c)
        v = {nv.node: nv.voltage.value for nv in r.node_voltages}
        v["0"] = D(0)
        disp = dispositivos(c, v)
        assert disp["M1"]["region"] in ("saturation", "weak_inversion", "triode")
        filas = hipotesis_region(c, v, disp)
        fila = next(f for f in filas if f[0] == "M1")
        assert fila[1] == esperado and "EKV" in fila[2]
        if rd == "15 kohm":                       # el caso está de verdad entre los dos bordes
            vov = v["g"] - D("0.7")
            assert vov / D("1.3") < v["d"] < vov


def test_sensibilidad_del_parametro():
    """Hasta 2026-12-26 se rechazaba; ahora sale de la propia ley del EKV. Lo esperado, volviendo a resolver."""
    from academic_core.domain.circuits.mna.analysis import OBS_NODE_VOLTAGE, ObservableSpec, ParamAddress
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    from academic_core.domain.circuits.mna.sensitivity import SensitivityConfig, solve_dc_sensitivity

    def vd(factor):
        c = _circuito()
        m = next(x for x in c.components if x.ref == "M1")
        m.parameters["Kp"] = Quantity(m.parameters["Kp"].value * factor, m.parameters["Kp"].unit)
        return next(n.voltage.to_base() for n in solve_nonlinear_dc(c).node_voltages if n.node == "d"), m.parameters["Kp"].to_base()

    r = solve_dc_sensitivity(_circuito(), SensitivityConfig((ParamAddress("M1", "Kp"),), (ObservableSpec(OBS_NODE_VOLTAGE, "d"),)))
    assert r.status.name == "COMPLETED"
    (arriba, kp1), (abajo, kp0) = vd(1 + D("1e-7")), vd(1 - D("1e-7"))
    sale = next(iter(next(iter(r.observables.values()))["sensitivities"].values()))["derivative"]
    assert abs(sale / ((arriba - abajo) / (kp1 - kp0)) - 1) < D("1e-6")
    # la de un parámetro que no es del MOSFET sí se calcula (la jacobiana es la del EKV)
    r = solve_dc_sensitivity(_circuito(), SensitivityConfig((ParamAddress("R1", "value"),)))
    assert r.status.name == "COMPLETED"


def test_spice_no_inventa_un_nivel_1():
    from academic_core.domain.circuits.circuits.spice import genera_spice_informe
    texto, avisos = genera_spice_informe(_circuito())
    assert "LEVEL=1" not in texto.upper().replace(" ", "")
    assert any("EKV" in a for a in avisos)


def test_pequena_senal_usa_el_gm_del_ekv():
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    c = _circuito()
    r = solve_small_signal_ac(c, "1 kHz")
    mp_ = next(m for m in r.mosfet_parameters if m.ref.upper() == "M1")
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    v = {nv.node: nv.voltage.value for nv in solve_nonlinear_dc(c).node_voltages}
    gm = mpmath.diff(lambda x: id_mp(x, v["d"], 0, "1.3", "1e-4", "0.7"), _mp(v["g"]))
    assert abs(_mp(mp_.g_m) - gm) <= mpmath.mpf("1e-25") * gm


def test_el_servicio_crea_ekv_o_nivel_1():
    from academic_core.application.circuits import CircuitsService
    s = CircuitsService.__new__(CircuitsService)
    todo = {"polarity": "NMOS", "Kp": "1e-4", "Vto": "0.7 V", "Lambda": "0.02", "Phi": "0.6 V",
            "Gamma": "0.5", "N": "1.3", "Ut": "25.852 mV"}
    e = s.make_parameters("M", dict(todo, Model="ekv"))
    assert set(e) == {"polarity", "Model", "Kp", "Vto", "N", "Ut"} and e["Model"] == "EKV"
    p = extract_mosfet_params(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, e))
    assert p.model == "EKV" and p.N == D("1.3") and p.Ut == D("0.025852")
    for modelo in ("L1", ""):
        l1 = s.make_parameters("M", dict(todo, Model=modelo))
        assert set(l1) == {"polarity", "Kp", "Vto", "Lambda", "Phi", "Gamma"}
        assert extract_mosfet_params(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                                               l1)).model == "L1"
    with pytest.raises(ValueError):
        s.make_parameters("M", dict(todo, Model="BSIM"))


def test_editar_conserva_la_opcion_actual(qtbot, tmp_path, monkeypatch):
    """Defecto previo: el desplegable empezaba siempre por la primera opción y al
    guardar un PMOS (o un EKV) sin tocarlo pasaba a NMOS (o L1)."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    import academic_core.ui.circuits as ui
    from academic_core.ui.circuits import EngineeringPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    c = _circuito(params={"polarity": "PMOS", "Model": "EKV", "Kp": kp("1e-4"), "Vto": q("0.7 V"),
                          "N": dl("1.3"), "Ut": q("0.025852 V")})
    core.engineering.repo.save_circuit("P", c)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    vistos = {}

    def falso(_parent, _titulo, campos, **_k):
        for clave, _l, defecto, tipo in campos:
            vistos[clave] = defecto
        # «guardar sin tocar»: lo que el formulario muestra primero
        return {clave: (defecto[0][1] if tipo == "combo" else defecto) for clave, _l, defecto, tipo in campos}
    monkeypatch.setattr(ui, "prompt_form", falso)
    panel._sch_edit("M1")
    assert vistos["param:polarity"][0][0] == "PMOS" and vistos["param:Model"][0][0] == "EKV"
    m = next(x for x in core.engineering.repo.load_circuit("P", "ekv").components if x.ref == "M1")
    assert m.parameters["polarity"] == "PMOS" and m.parameters["Model"] == "EKV"
    assert m.parameters["N"].value == D("1.3")
