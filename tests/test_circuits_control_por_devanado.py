# SPDX-License-Identifier: MIT
"""L7 (2026-11-09): una H o una F controlada por la corriente de un devanado de
un transformador ideal en **todos** los motores, no solo en Laplace.

``control_ref = "T1:1"`` es la corriente del primario (entra por el pin 1, 1→2) y
``"T1:2"`` la del secundario (3→4): son justo las dos incógnitas auxiliares que
el estampado del T ya reserva, así que el control es un coeficiente más.
``"T1"`` a secas sigue siendo ambiguo y se rehúsa diciendo cuál usar.

Oráculos:

* **a mano** (DC): V1 = 10 V, R0 = 1 kΩ, T de razón 2 con R1 = 1 kΩ en el
  secundario: R1/n² = 250 Ω, v_a = 2 V, I(T1:1) = 8 mA, I(T1:2) = −4 mA
  (I1 + n·I2 = 0); con H1 = 100 Ω, v_c = 0,8 V o −0,4 V;
* **metamórfico, por otro camino del motor**: la misma red con un amperímetro de
  0 V explícito en serie con el devanado y el control puesto en el amperímetro
  (el camino de una V, que existía antes de este cambio). Cada motor —DC exacto,
  AC exacto, Newton no lineal, pequeña señal, sensibilidad, transitorio— debe dar
  lo mismo en los nudos comunes;
* **invariante** en el transitorio: con H1 = 100·I(T1:1) e I(T1:1) = v_a/250,
  v_c = 0,4·v_a en cada instante calculado;
* **derivada a mano** en la sensibilidad: v_c = 100·10/(R0 + 250), así que
  ∂v_c/∂R0 = −1000/(R0 + 250)² = −6,4·10⁻⁴ V/Ω.

No cubre: la UI ni el lector SPICE (no tiene sintaxis para un devanado como
control).
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.ac import ACStatus, solve_ac
from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna import solve_linear_dc
from academic_core.domain.circuits.mna.analysis import ObservableSpec, ParamAddress
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.sensitivity import (
    SensitivityConfig,
    solve_dc_sensitivity,
)
from academic_core.domain.circuits.mna.transient import (
    TransientConfig,
    TransientStatus,
    solve_transient,
)
from academic_core.domain.circuits.units import parse_quantity as q


def red(ctrl, *, tipo="H", ganancia="100 ohm", amperimetro=False, extra=(),
        fuente=None, c1=False, l1=False):
    """La red del docstring. Con ``amperimetro`` el devanado lleva en serie una V
    de 0 V (V8 en el primario, V9 en el secundario) y el control va a ella."""
    c = Circuit("tleg")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, fuente or {}))
    c.add(Component("R0", "R", q("1 kohm"), {"1": "s", "2": "a"}))
    pa, pb = ("a2", "b2") if amperimetro else ("a", "b")
    if amperimetro:
        c.add(Component("V8", "V", q("0 V"), {"+": "a", "-": "a2"}))
        c.add(Component("V9", "V", q("0 V"), {"+": "b", "-": "b2"}))
        ctrl = {"T1:1": "V8", "T1:2": "V9"}[ctrl]
    c.add(Component("T1", "T", q("2"), {"1": pa, "2": "0", "3": pb, "4": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    if c1:
        c.add(Component("C1", "C", q("1 uF"), {"1": "a", "2": "0"}))
    if l1:
        c.add(Component("L1", "L", q("10 mH"), {"1": "b", "2": "0"}))
    c.add(Component(f"{tipo}1", tipo, q(ganancia), {"+": "c", "-": "0"},
                    {"control_ref": ctrl}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "c", "2": "0"}))
    for comp in extra:
        c.add(comp)
    return c


def _v(res, nudo):
    return next(n.voltage.to_base() for n in res.node_voltages if n.node == nudo)


def _fasor(res, nudo):
    return next(n.phasor for n in res.node_voltages if n.node == nudo)


def _dif(za, zb):
    """|za − zb| por componentes, exacto (RationalComplex o DecimalComplex)."""
    return max(abs(Fraction(za.re) - Fraction(zb.re)),
               abs(Fraction(za.im) - Fraction(zb.im)))


COMUNES = ("s", "a", "b", "c")


@pytest.mark.parametrize("ctrl, esperado", [("T1:1", Fraction(4, 5)),
                                            ("T1:2", Fraction(-2, 5)),
                                            ("t1:1", Fraction(4, 5))])
def test_dc_exacto_contra_la_mano(ctrl, esperado):
    r = solve_linear_dc(red(ctrl))
    assert r.status == SolveStatus.SOLVED, r.diagnostics
    assert Fraction(_v(r, "c")) == esperado
    assert Fraction(_v(r, "a")) == 2


@pytest.mark.parametrize("ctrl", ["T1:1", "T1:2"])
@pytest.mark.parametrize("tipo, ganancia", [("H", "100 ohm"), ("F", "3")])
def test_dc_igual_que_con_amperimetro(ctrl, tipo, ganancia):
    a = solve_linear_dc(red(ctrl, tipo=tipo, ganancia=ganancia))
    b = solve_linear_dc(red(ctrl, tipo=tipo, ganancia=ganancia, amperimetro=True))
    assert a.status == b.status == SolveStatus.SOLVED
    for n in COMUNES:
        assert _v(a, n) == _v(b, n), n
    # la corriente que reporta la dependiente también coincide
    ia = next(x.current.to_base() for x in a.branch_currents if x.ref == f"{tipo}1")
    ib = next(x.current.to_base() for x in b.branch_currents if x.ref == f"{tipo}1")
    assert ia == ib


@pytest.mark.parametrize("ctrl", ["T1:1", "T1:2"])
@pytest.mark.parametrize("tipo, ganancia", [("H", "100 ohm"), ("F", "3")])
def test_ac_igual_que_con_amperimetro(ctrl, tipo, ganancia):
    kw = dict(tipo=tipo, ganancia=ganancia, c1=True, l1=True)
    a = solve_ac(red(ctrl, **kw), "1 kHz")
    b = solve_ac(red(ctrl, amperimetro=True, **kw), "1 kHz")
    assert a.status == b.status, (a.diagnostics, b.diagnostics)
    assert a.status not in (ACStatus.INVALID,)
    for n in COMUNES:
        za, zb = _fasor(a, n), _fasor(b, n)
        assert _dif(za, zb) < Fraction(1, 10**30), n
    ia = next(x.current for x in a.branch_currents if x.ref == f"{tipo}1")
    ib = next(x.current for x in b.branch_currents if x.ref == f"{tipo}1")
    assert _dif(ia, ib) < Fraction(1, 10**30)


def _diodo():
    return (Component("D1", "D", None, {"A": "c", "K": "d"},
                      {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025 V")}),
            Component("R3", "R", q("100 ohm"), {"1": "d", "2": "0"}))


@pytest.mark.parametrize("ctrl", ["T1:1", "T1:2"])
def test_newton_no_lineal_igual_que_con_amperimetro(ctrl):
    # F de 30·I: v_c pasa de 0,6 V y el diodo conduce
    kw = dict(tipo="F", ganancia="30", extra=_diodo())
    a = solve_nonlinear_dc(red(ctrl, **kw))
    b = solve_nonlinear_dc(red(ctrl, amperimetro=True, **kw))
    assert a.status == b.status == NonlinearStatus.CONVERGED, a.diagnostics
    for n in COMUNES + ("d",):
        assert abs(_v(a, n) - _v(b, n)) < D("1e-20"), n
    ia = next(x.current.to_base() for x in a.branch_currents if x.ref == "F1")
    ib = next(x.current.to_base() for x in b.branch_currents if x.ref == "F1")
    assert abs(ia - ib) < D("1e-20") and ia != 0
    if ctrl == "T1:1":
        # con F de 30·8 mA = 0,24 A el diodo conduce de verdad
        assert _v(a, "d") > D("1")


def test_pequena_senal_igual_que_con_amperimetro():
    kw = dict(tipo="F", ganancia="30", extra=_diodo(), c1=True,
              fuente={"ac_mag": q("1 V")})
    a = solve_small_signal_ac(red("T1:1", **kw), "1 kHz")
    b = solve_small_signal_ac(red("T1:1", amperimetro=True, **kw), "1 kHz")
    assert a.status == b.status and a.status != ACStatus.INVALID, a.diagnostics
    for n in COMUNES + ("d",):
        za, zb = _fasor(a, n), _fasor(b, n)
        assert _dif(za, zb) < Fraction(1, 10**18), n
    ia = next(x.current for x in a.branch_currents if x.ref == "F1")
    ib = next(x.current for x in b.branch_currents if x.ref == "F1")
    assert _dif(ia, ib) < Fraction(1, 10**18)


def test_sensibilidad_contra_la_derivada_a_mano():
    cfg = SensitivityConfig((ParamAddress("R0", "value"),),
                            (ObservableSpec("node_voltage", "c"),))
    for amp in (False, True):
        r = solve_dc_sensitivity(red("T1:1", amperimetro=amp), cfg)
        d = r.observables["node_voltage:c"]["sensitivities"]["R0.value"]["derivative"]
        assert abs(D(str(d)) - D("-0.00064")) < D("1e-30"), (amp, d)


def test_transitorio_cumple_vc_igual_a_04_va_y_coincide_con_amperimetro():
    onda = {"wave": {"type": "sine", "vo": q("0 V"), "va": q("10 V"),
                     "freq": D(1000), "td": D(0)}}
    cfg = TransientConfig(method="TR", tstop=D("0.0005"), h_init=D("1e-5"),
                          h_min=D("1e-5"), h_max=D("1e-5"), reltol=D("1e-6"),
                          abstol=D("1e-9"), adaptive=False)
    a = solve_transient(red("T1:1", c1=True, fuente=onda), cfg)
    b = solve_transient(red("T1:1", c1=True, fuente=onda, amperimetro=True), cfg)
    assert a.status == b.status == TransientStatus.COMPLETED, a.diagnostics
    va, vc = a.node_trajectory("a"), a.node_trajectory("c")
    assert max(abs(x) for x in va) > D("1")          # hay señal
    for x, y in zip(va, vc):
        assert abs(y - D("0.4") * x) < D("1e-25")
    assert a.times == b.times
    for x, y in zip(vc, b.node_trajectory("c")):
        assert abs(x - y) < D("1e-25")


@pytest.mark.parametrize("ctrl, motivo", [
    ("T1", "T1:1 \\(primary"),          # ambiguo: dice cuál usar
    ("T1:3", "names no component"),     # un T solo tiene dos devanados
    ("R1:1", "names no component"),     # ':1' solo vale tras un T
    ("T9:1", "names no component"),
])
def test_controles_que_no_son_un_devanado_se_rehusan(ctrl, motivo):
    import re
    for r in (solve_linear_dc(red(ctrl)), solve_ac(red(ctrl), "1 kHz")):
        assert r.status in (SolveStatus.INVALID, ACStatus.INVALID)
        assert any(re.search(motivo, d) for d in r.diagnostics), r.diagnostics
