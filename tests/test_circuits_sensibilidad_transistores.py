# SPDX-License-Identifier: MIT
"""Sensibilidad de continua con cualquier transistor, y el cálculo rápido del diodo en inversa (2026-12-26).

Antes: el MOS de nivel 2 y el que conduce con drenador y fuente cambiados usaban sin avisar las fórmulas del nivel 1 en
directo (hasta con el signo al revés), y se rechazaban Gummel-Poon, EKV y los JFET con uniones de puerta, que son los que
salen de cualquier modelo SPICE. Lo esperado sale de volver a resolver el circuito entero con el valor movido ±1e-7: otra
cuenta, pero con el mismo modelo del transistor; no dice nada de si ese modelo es bueno.
"""

from decimal import Context
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.mna import diode as DI
from academic_core.domain.circuits.mna import mosfet as MO
from academic_core.domain.circuits.mna import rapido_no_lineal as R
from academic_core.domain.circuits.mna import sensitivity as S
from academic_core.domain.circuits.mna.analysis import OBS_NODE_VOLTAGE, ObservableSpec, ParamAddress
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity

CASES = {
    "mos nivel 2": ("d", "V1 vd 0 10\nV2 g 0 3\nR1 vd d 1k\nR2 s 0 1k\nM1 d g s 0 X W=50u L=5u\n.model X NMOS(LEVEL=2 VTO=0.7 TOX=5e-8 NSUB=1e16 UO=600 UEXP=0.1 UCRIT=1e4 VMAX=5e4)",
                    ("Kp", "Vto", "Gamma", "Phi", "Tox", "W", "Le", "U0", "Ucrit", "Vmax")),
    "mos al reves": ("d", "V1 vd 0 5\nV2 g 0 4\nR1 vd d 1k\nR2 s 0 1k\nM1 s g d 0 X W=50u L=2u\n.model X NMOS(LEVEL=1 VTO=0.7 KP=1e-4 LAMBDA=0.05 GAMMA=0.5 PHI=0.65)",
                     ("Kp", "Vto", "Lambda", "Gamma", "Phi")),
    "jfet con puerta": ("d", "V1 vd 0 10\nR1 vd d 1k\nR2 s 0 100\nJ1 d 0 s X\n.model X NJF(VTO=-2 BETA=1e-3 LAMBDA=0.02 IS=1e-14 B=0.6)", ("Idss", "Vp", "Lambda", "B", "Pb")),
    "jfet al reves, puerta en directa": ("d", "V1 vd 0 5\nR1 vd d 1k\nR2 s 0 100\nV2 g 0 1.5\nJ1 s g d X\n.model X NJF(VTO=-2 BETA=1e-3 LAMBDA=0.02 IS=1e-14)", ("Idss", "Vp", "Lambda", "Is", "N", "Vt")),
    "bipolar gummel-poon": ("c", "V1 vc 0 -12\nR1 vc c 1k\nR2 vc b 100k\nR3 e 0 100\nQ1 c b e X\n.model X PNP(IS=1e-15 BF=100 VAF=80 IKF=0.02 ISE=1e-14 NE=1.6 VAR=20)",
                            ("Is", "Bf", "Vaf", "Ikf", "Ise", "Ne", "Var", "Nf", "Vt")),
}


def _circuit(text):
    c, _info = SP.parse_spice("t\n" + text + "\n.end")
    return c


def _volts(c, node):
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    return next(n.voltage.to_base() for n in r.node_voltages if n.node == node)


def _moved(c, ref, field, k):
    out = Circuit(c.name)
    for x in c.components:
        if x.ref == ref:
            value, pars = x.value, dict(x.parameters)
            if field == "value":
                value = Quantity(value.value * k, value.unit)
            else:
                pars[field] = Quantity(pars[field].value * k, pars[field].unit)
            x = Component(ref=x.ref, type=x.type, value=value, pins=dict(x.pins), parameters=pars, metadata=dict(x.metadata))
        out.add(x)
    return out


def _derivative(c, ref, field, node):
    r = S.solve_dc_sensitivity(c, S.SensitivityConfig((ParamAddress(ref, field),), (ObservableSpec(OBS_NODE_VOLTAGE, node),)))
    assert r.status.name == "COMPLETED", r.diagnostics
    return next(iter(next(iter(r.observables.values()))["sensitivities"].values()))["derivative"], r


@pytest.mark.parametrize("name", CASES)
def test_against_solving_again(name):
    node, text, fields = CASES[name]
    c = _circuit(text)
    device = next(x for x in c.components if x.ref[0] in "MJQ")
    h = D("1e-7")
    for ref, field in [(device.ref, f) for f in fields] + [("R1", "value"), ("V1", "value")]:
        comp = next(x for x in c.components if x.ref == ref)
        p0 = (comp.value if field == "value" else comp.parameters[field]).to_base()
        got, _r = _derivative(c, ref, field, node)
        want = (_volts(_moved(c, ref, field, 1 + h), node) - _volts(_moved(c, ref, field, 1 - h), node)) / (2 * h * p0)
        assert abs((got - want) * p0) <= D("1e-5") * abs(want * p0) + D("1e-10"), (name, ref, field, got, want)


def test_says_which_ones_come_from_the_device_law():
    c = _circuit(CASES["bipolar gummel-poon"][1])
    assert _derivative(c, "Q1", "Bf", "c")[1].provenance["device_law_quotients"] == ["Q1.Bf"]
    assert "device_law_quotients" not in _derivative(c, "R1", "value", "c")[1].provenance


def test_fast_diode_keeps_the_recombination_in_the_reverse_tail():
    """El cálculo rápido se dejaba el término de ISR por debajo de −3·n·Vt: daba −1,0e-12 donde el exacto da −2,0e-9."""
    comp = next(x for x in _circuit("V1 a 0 1\nD1 a 0 X\n.model X D(IS=1e-12 ISR=1e-9 N=1.3 VJ=0.7 M=0.33)").components if x.ref == "D1")
    exact, fast = DI.extract_diode_params(comp), R._params_diodo(comp)
    for v in (-10, -3, -1, -0.11, -0.05, 0.3):
        i, g = R._diodo_f(v, fast)
        assert i == pytest.approx(float(DI.shockley_current(D(str(v)), exact, Context(prec=40))), rel=1e-9)
        assert g == pytest.approx(float(DI.shockley_conductance(D(str(v)), exact, Context(prec=40))), rel=1e-9)


def test_level_2_below_threshold_with_no_saturation_voltage():
    """Con NFS y la puerta muy por debajo, la función reventaba por una variable sin valor."""
    comp = next(x for x in _circuit("V1 d 0 1\nM1 d g 0 0 X W=20u L=2u\nR1 g 0 1k\n.model X NMOS(LEVEL=2 VTO=0.7 TOX=2e-8 NSUB=1e16 UO=600 NFS=1e11)").components if x.ref == "M1")
    exact, fast = MO.extract_mosfet_params(comp), R._params_mos(comp)
    for vg in (-3, -1.5, -0.5, 0):
        a = MO.mos_terminal_currents(D(1), D(str(vg)), D(0), D(0), exact, Context(prec=40))
        b = R._mos_f(1.0, float(vg), 0.0, 0.0, fast)[0]
        assert [float(x) for x in a] == pytest.approx(list(b), rel=1e-9, abs=1e-25)
