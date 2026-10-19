"""F8-P1 CI-CT-14: step-response identification (spec 13.3.9).

Golden checks (parameters recovered from synthetic exact responses):
    * first-order: ``tau = 2`` and ``L = 0`` from ``1 - e^{-t/2}``;
    * plus delay: ``L = 1`` from a delayed first order;
    * ``K`` from a non-unit input amplitude;
    * second-order: ``zeta = 0.5``, ``omega_n = 2`` from the exact response;
    * monotone data (no overshoot) is declared, not guessed.

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import identification as ID
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.math import (
    decimal_cos,
    decimal_sin,
    decimal_sqrt,
    make_context,
)

D = Decimal
CTX = make_context()
TOL = D("1e-18")
MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
          / "domain" / "engineering" / "control" / "identification.py")


def approx(a, b, eps=TOL):
    return abs(a - b) <= eps


def grid(count, step):
    return [D(step) * k for k in range(count)]


def first_order_samples(times, tau, delay=D(0)):
    out = []
    for t in times:
        if t <= delay:
            out.append(D(0))
        else:
            out.append(D(1) - decimal_exp(CTX.divide(-(t - delay), tau), CTX))
    return out


def second_order_samples(times, zeta, wn):
    sigma = CTX.multiply(zeta, wn)
    wd = CTX.multiply(wn, decimal_sqrt(D(1) - zeta * zeta))
    out = []
    for t in times:
        decay = decimal_exp(CTX.multiply(-sigma, t), CTX)
        c = decimal_cos(CTX.multiply(wd, t), CTX)
        s = decimal_sin(CTX.multiply(wd, t), CTX)
        out.append(D(1) - CTX.multiply(decay, CTX.add(c, CTX.multiply(CTX.divide(sigma, wd), s))))
    return out


# --------------------------------------------------------------------------
# First order
# --------------------------------------------------------------------------

class TestFirstOrder:
    def test_recovers_tau_and_no_delay(self):
        times = grid(401, "0.05")
        r = ID.first_order_fit(times, first_order_samples(times, D(2)), final_value=D(1))
        assert r.status == ControlStatus.COMPLETED
        assert approx(r.gain, D(1), D("1e-20"))
        assert approx(r.tau, D(2), D("1e-20"))
        assert approx(r.delay, D(0), D("1e-20"))
        assert r.samples_used > 100

    def test_recovers_transport_delay(self):
        times = grid(401, "0.05")
        r = ID.first_order_fit(times, first_order_samples(times, D(2), D(1)),
                               final_value=D(1))
        assert approx(r.tau, D(2), D("1e-18"))
        assert approx(r.delay, D(1), D("1e-18"))

    def test_gain_from_input_amplitude(self):
        times = grid(401, "0.05")
        r = ID.first_order_fit(times, first_order_samples(times, D(2)),
                               input_amplitude=D(2), final_value=D(1))
        assert approx(r.gain, D("0.5"), D("1e-20"))

    def test_final_value_estimated_from_tail(self):
        times = grid(2001, "0.05")           # 0 .. 100
        r = ID.first_order_fit(times, first_order_samples(times, D(2)))
        assert approx(r.tau, D(2), D("1e-6"))
        assert r.initial_value == D(0)

    def test_flat_response_declared(self):
        times = grid(5, "1")
        with pytest.raises(ControlError) as exc:
            ID.first_order_fit(times, [D(3)] * 5)
        assert exc.value.status == ControlStatus.UNSUPPORTED


# --------------------------------------------------------------------------
# Second order
# --------------------------------------------------------------------------

class TestSecondOrder:
    def test_recovers_zeta_and_omega_n(self):
        times = grid(3001, "0.002")          # 0 .. 6
        r = ID.second_order_fit(times, second_order_samples(times, D("0.5"), D(2)),
                                final_value=D(1))
        assert r.status == ControlStatus.COMPLETED
        assert approx(r.gain, D(1), D("1e-20"))
        assert approx(r.zeta, D("0.5"), D("2e-3"))
        assert approx(r.omega_n, D(2), D("1e-2"))
        assert r.overshoot > 0

    def test_monotone_data_declared(self):
        times = grid(10, "1")
        values = [D(k + 1) for k in range(10)]        # strictly increasing
        with pytest.raises(ControlError) as exc:
            ID.second_order_fit(times, values, final_value=values[-1])
        assert exc.value.status == ControlStatus.UNSUPPORTED


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------

class TestValidation:
    def test_short_record(self):
        with pytest.raises(ControlError) as exc:
            ID.first_order_fit([D(0), D(1)], [D(0), D(1)])
        assert exc.value.status == ControlStatus.INVALID

    def test_non_increasing_times(self):
        with pytest.raises(ControlError) as exc:
            ID.first_order_fit([D(0), D(1), D(1)], [D(0), D(1), D(2)])
        assert exc.value.status == ControlStatus.INVALID

    def test_zero_amplitude(self):
        with pytest.raises(ControlError) as exc:
            ID.first_order_fit(grid(4, "1"), [D(0), D(1), D(2), D(3)], input_amplitude=0)
        assert exc.value.status == ControlStatus.INVALID

    def test_step_time_outside(self):
        with pytest.raises(ControlError) as exc:
            ID.first_order_fit(grid(4, "1"), [D(0), D(1), D(2), D(3)], step_time=D(10))
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Exactness and public surface
# --------------------------------------------------------------------------

def _float_violations(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            out.append("float literal " + repr(node.value))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "float"):
            out.append("float() call")
    return out


class TestExactness:
    def test_module_no_float(self):
        assert _float_violations(MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.first_order_fit is ID.first_order_fit
        assert CT.second_order_fit is ID.second_order_fit
        assert CT.FirstOrderFit is ID.FirstOrderFit
        assert CT.SecondOrderFit is ID.SecondOrderFit
