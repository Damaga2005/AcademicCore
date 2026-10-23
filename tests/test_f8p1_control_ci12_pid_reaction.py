"""F8-P1 CI-CT-09: Ziegler-Nichols reaction curve, derivative filter, anti-windup.

Golden checks:
    * reaction curve ``K = 2, tau = 3, L = 1`` ->
      ``P: Kp = 1.5``; ``PI: Kp = 1.35, Ti = L/0.3``;
      ``PID: Kp = 1.8, Ti = 2, Td = 0.5``.
    * derivative filter ``Kp = Ti = Td = 1, N = 8`` -> num ``(9/8, 9/8, 1)`` over
      den ``(1/8, 1, 0)``, with a filter pole at ``-N/Td`` and HF gain ``Kp(1+N)``.
    * anti-windup freezes the integral under saturation; plain integration winds up.

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import pid as P
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

D = Decimal
TOL = D("1e-15")


def approx(a, b, eps=TOL):
    return abs(a - b) <= eps


# --------------------------------------------------------------------------
# Ziegler-Nichols reaction curve (open loop)
# --------------------------------------------------------------------------

class TestReactionCurve:
    def test_p(self):
        r = P.ziegler_nichols_reaction(D(2), D(3), D(1), "P")
        assert r.kp == str(D("1.5"))
        assert r.compensator.kp == D("1.5")
        assert r.compensator.form == "ziegler-nichols"

    def test_pi(self):
        r = P.ziegler_nichols_reaction(D(2), D(3), D(1), "PI")
        assert approx(D(r.kp), D("1.35"))
        assert approx(D(r.ti), D(1) / D("0.3"))
        assert approx(D(r.ki), D("1.35") / (D(1) / D("0.3")))

    def test_pid(self):
        r = P.ziegler_nichols_reaction(D(2), D(3), D(1), "PID")
        assert approx(D(r.kp), D("1.8"))
        assert approx(D(r.ti), D(2))
        assert approx(D(r.td), D("0.5"))
        assert approx(D(r.ki), D("0.9"))
        assert approx(D(r.kd), D("0.9"))

    def test_rejects_bad_arguments(self):
        with pytest.raises(ControlError):
            P.ziegler_nichols_reaction(D(2), D(3), D(1), "PIDX")
        with pytest.raises(ControlError):
            P.ziegler_nichols_reaction(D(0), D(3), D(1), "PID")
        with pytest.raises(ControlError):
            P.ziegler_nichols_reaction(D(2), D(0), D(1), "PID")
        with pytest.raises(ControlError):
            P.ziegler_nichols_reaction(D(2), D(3), D(0), "PID")


# --------------------------------------------------------------------------
# Derivative filter
# --------------------------------------------------------------------------

class TestDerivativeFilter:
    def test_exact_coefficients(self):
        c = P.pid_with_derivative_filter(D(1), D(1), D(1), D(8))
        assert c.num.coeffs == (D("1.125"), D("1.125"), D(1))
        assert c.den.coeffs == (D("0.125"), D(1), D(0))

    def test_high_frequency_gain_limits_to_kp_1_plus_n(self):
        c = P.pid_with_derivative_filter(D(1), D(1), D(1), D(8))
        value = c.evaluate(D("1000000"))
        assert approx(value.re, D(9), D("1e-3"))

    def test_filter_pole_at_minus_n_over_td(self):
        from academic_core.domain.engineering.control.poly import durand_kerner_roots
        c = P.pid_with_derivative_filter(D(2), D("0.5"), D(1), D(10))
        # den = Ti a s^2 + Ti s = Ti s (a s + 1); a = Td/N, so the real pole is -N/Td.
        roots = durand_kerner_roots(c.den).roots
        assert any(approx(r.re, D(-10)) for r in roots)

    def test_rejects_bad_arguments(self):
        with pytest.raises(ControlError):
            P.pid_with_derivative_filter(D(1), D(0), D(1), D(8))
        with pytest.raises(ControlError):
            P.pid_with_derivative_filter(D(1), D(1), D(0), D(8))
        with pytest.raises(ControlError):
            P.pid_with_derivative_filter(D(1), D(1), D(1), D(0))


# --------------------------------------------------------------------------
# Anti-windup
# --------------------------------------------------------------------------

class TestAntiWindup:
    def test_plain_integrator_winds_up(self):
        sim = P.simulate_pid([D(1)] * 15, D(1), D(1), D(0), D(1),
                             u_min=D(-10), u_max=D(10), anti_windup=False)
        assert sim.integral[-1] == D(15)          # keeps growing while saturated
        assert all(sim.saturated[9:])

    def test_anti_windup_freezes_integral(self):
        sim = P.simulate_pid([D(1)] * 15, D(1), D(1), D(0), D(1),
                             u_min=D(-10), u_max=D(10), anti_windup=True)
        assert sim.integral[-1] == D(9)           # frozen at the saturation boundary
        assert sim.output[-1] == D(10)
        assert sim.saturated[-1] is True

    def test_anti_windup_unwinds_when_error_reverses(self):
        errors = [D(1)] * 12 + [D(-1)] * 12
        sim = P.simulate_pid(errors, D(1), D(1), D(0), D(1),
                             u_min=D(-10), u_max=D(10), anti_windup=True)
        # after the reversal the integral is allowed to fall again
        assert sim.integral[-1] < sim.integral[11]

    def test_no_saturation_means_linear(self):
        sim = P.simulate_pid([D(1)] * 4, D(2), D(1), D(0), D(1))
        assert sim.output[0] == D(3)
        assert sim.output[3] == D(6)

    def test_rejects_bad_arguments(self):
        with pytest.raises(ControlError):
            P.simulate_pid([], D(1), D(1), D(0), D(1))
        with pytest.raises(ControlError):
            P.simulate_pid([D(1)], D(1), D(1), D(0), D(0))
        with pytest.raises(ControlError):
            P.simulate_pid([D(1)], D(1), D(1), D(0), D(1), u_min=D(1), u_max=D(-1))


class TestAntiWindupBackCalculation:
    def test_backcalc_bounds_the_integrator(self):
        sim = P.simulate_pid([D(1)] * 12, D(1), D(1), D(0), D(1),
                             u_min=D(-10), u_max=D(10), anti_windup=True,
                             mode="backcalc", tracking_time=D(2))
        assert sim.mode == "backcalc"
        assert sim.tracking_time == D(2)
        # Not windup: it converges to a finite fixed point (below the plain 12).
        assert sim.integral[-1] < D(12)
        assert sim.integral[-1] > sim.integral[8]
        # Successive corrections halve (Tt = 2, dt = 1): 9 -> 9.5 -> 9.75 -> 9.875.
        assert sim.integral[8] == D(9)
        assert sim.integral[9] == D("9.5")
        assert sim.integral[10] == D("9.75")
        assert sim.integral[11] == D("9.875")

    def test_backcalc_vs_conditional_vs_none(self):
        args = ([D(1)] * 12, D(1), D(1), D(0), D(1))
        kwargs = dict(u_min=D(-10), u_max=D(10))
        none = P.simulate_pid(*args, **kwargs)
        cond = P.simulate_pid(*args, anti_windup=True, **kwargs)
        back = P.simulate_pid(*args, anti_windup=True, mode="backcalc",
                              tracking_time=D(1), **kwargs)
        assert none.integral[-1] == D(12)          # winds up
        assert cond.integral[-1] == D(9)           # frozen
        assert back.integral[-1] == D(9)           # Tt = Ti = Kp/Ki balances here

    def test_backcalc_rejects_bad_tracking(self):
        with pytest.raises(ControlError) as exc:
            P.simulate_pid([D(1)], D(1), D(1), D(0), D(1), anti_windup=True,
                           mode="backcalc")
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError):
            P.simulate_pid([D(1)], D(1), D(1), D(0), D(1), anti_windup=True,
                           mode="backcalc", tracking_time=D(0))

    def test_rejects_unknown_mode(self):
        with pytest.raises(ControlError) as exc:
            P.simulate_pid([D(1)], D(1), D(1), D(0), D(1), mode="nope")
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
    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.ziegler_nichols_reaction is P.ziegler_nichols_reaction
        assert CT.pid_with_derivative_filter is P.pid_with_derivative_filter
        assert CT.simulate_pid is P.simulate_pid
        assert CT.PIDSimulation is P.PIDSimulation
        assert CT.ZN_REACTION_TABLE is P.ZN_REACTION_TABLE
