"""F8-P1 CI-CT-01/CI-CT-02 (spec 13.3.2): time response and specifications.

Golden (spec 13.3.2 / 13.10.4):
    * first order ``K/(tau s + 1)`` with ``tau = 1`` ->
      ``tr = tau*ln 9``, ``ts(2 %) = tau*ln 50``, ``t95 = tau*ln 20``
      (ratios 2.197 / 3.912 / 2.996);
    * second order ``wn = 10``, ``zeta = 0.5`` -> ``Mp = 16.30 %``,
      ``tp = 0.363 s``, ``ts ~ 0.8 s``, and the inversion
      ``zeta = -ln Mp / sqrt(pi^2 + ln^2 Mp)`` maps ``0.1630`` back to 0.5;
    * ``step_specifications`` MEASURES those numbers off the sampled step
      curve of the closed loop and agrees with the analytic reference.

Reference hierarchy: ANALYTICAL (spec closed forms, high-precision stdlib
``Context.ln``) > INDEPENDENT MEASUREMENT (curve read off, not the formula)
> PROPERTY > REGRESSION. Everything is Decimal/Fraction; no float anywhere.
"""

from __future__ import annotations

import ast
from decimal import Context, Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import response as RESP
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

D = Decimal
# Independent high-precision reference (stdlib C ln path), distinct from the
# engine's ln(10)*log10(x) route.
REF = Context(prec=60)
RESPONSE_PY = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
               / "domain" / "engineering" / "control" / "response.py")


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def rel(actual: Decimal, ref: Decimal) -> Decimal:
    base = ref.copy_abs()
    if base == 0:
        base = D("1e-30")
    return (actual - ref).copy_abs() / base


# --------------------------------------------------------------------------
# CI-CT-01: first-order specifications (golden ratios)
# --------------------------------------------------------------------------

class TestFirstOrderMetrics:
    def test_record_shape_and_dc_gain(self):
        m = RESP.first_order_metrics(2, 1)
        assert m.status == ControlStatus.COMPLETED
        assert m.dc_gain == "2"
        assert m.detail

    def test_golden_ratios_ln9_ln50_ln20(self):
        m = RESP.first_order_metrics(1, 1)
        assert rel(D(m.tr_ratio), REF.ln(D(9))) < D("1e-9"), m.tr_ratio
        assert rel(D(m.ts_ratio), REF.ln(D(50))) < D("1e-9"), m.ts_ratio
        assert rel(D(m.t95_ratio), REF.ln(D(20))) < D("1e-9"), m.t95_ratio
        # The displayed coefficients from the spec (rounded to 3 decimals).
        assert str(D(m.tr_ratio).quantize(D("0.001"))) == "2.197", m.tr_ratio
        assert str(D(m.ts_ratio).quantize(D("0.001"))) == "3.912", m.ts_ratio
        assert str(D(m.t95_ratio).quantize(D("0.001"))) == "2.996", m.t95_ratio

    def test_golden_times_tau_equals_one(self):
        m = RESP.first_order_metrics(1, 1)
        assert rel(D(m.rise_time_10_90), REF.ln(D(9))) < D("1e-9")
        assert rel(D(m.settling_2pct), REF.ln(D(50))) < D("1e-9")
        assert rel(D(m.t95), REF.ln(D(20))) < D("1e-9")

    def test_times_scale_linearly_with_tau(self):
        tau = D("2.5")
        m = RESP.first_order_metrics(D(3), tau)
        assert rel(D(m.rise_time_10_90), tau * REF.ln(D(9))) < D("1e-9")
        assert rel(D(m.settling_2pct), tau * REF.ln(D(50))) < D("1e-9")
        assert rel(D(m.t95), tau * REF.ln(D(20))) < D("1e-9")
        assert rel(D(m.rise_time_10_90), tau * D(m.tr_ratio)) < D("1e-25")

    @pytest.mark.parametrize("tau", [D(0), D("-1"), D("-0.001")])
    def test_tau_must_be_positive(self, tau):
        with pytest.raises(ControlError) as exc:
            RESP.first_order_metrics(1, tau)
        assert exc.value.status == ControlStatus.INVALID

    def test_rejects_bool(self):
        with pytest.raises(ControlError) as exc:
            RESP.first_order_metrics(True, 1)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# CI-CT-01: overshoot -> damping inversion
# --------------------------------------------------------------------------

class TestZetaFromOvershoot:
    def test_golden_inversion(self):
        got = RESP.zeta_from_overshoot(D("0.1630"))
        assert (got - D("0.5")).copy_abs() < D("1e-3"), got

    def test_round_trip_with_second_order_metrics(self):
        for zeta in (D("0.2"), D("0.5"), D("0.7")):
            met = RESP.second_order_metrics(D(10), zeta)
            mp = D(met.overshoot)
            back = RESP.zeta_from_overshoot(mp)
            assert rel(back, zeta) < D("1e-15"), (zeta, back)

    def test_known_value_sqrt2_over_2(self):
        # zeta = 1/sqrt(2) corresponds to Mp = exp(-pi) (classic value).
        mp = RESP.decimal_exp(-RESP.decimal_pi())
        got = RESP.zeta_from_overshoot(mp)
        assert rel(got, D(1) / D(2).sqrt()) < D("1e-12"), got

    @pytest.mark.parametrize("mp", [D(0), D(1), D("-0.5"), D("2"), D("1.0001")])
    def test_invalid_outside_open_interval(self, mp):
        with pytest.raises(ControlError) as exc:
            RESP.zeta_from_overshoot(mp)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# CI-CT-01/02: step specifications measured on the curve
# --------------------------------------------------------------------------

class TestStepSpecifications:
    def _golden(self):
        # loop = 100/(s(s+10)) -> T = 100/(s^2 + 10 s + 100), wn=10, zeta=0.5.
        return RESP.step_specifications(TF_of((100,), (1, 10, 0)))

    def test_reports_samples_and_grid(self):
        s = self._golden()
        assert s.status == ControlStatus.COMPLETED
        assert s.samples == len(s.grid) > 1000
        assert s.grid[0] == D(0)
        assert all(s.grid[i] < s.grid[i + 1] for i in range(len(s.grid) - 1))
        assert s.detail

    def test_grid_is_deterministic(self):
        a = self._golden()
        b = self._golden()
        assert a.grid == b.grid
        assert a.overshoot_pct == b.overshoot_pct

    def test_golden_measured_values(self):
        s = self._golden()
        over = D(s.overshoot_pct)
        tp = D(s.peak_time)
        ts = D(s.settling_2pct)
        # Spec golden: Mp = 16.30 %, tp = 0.363 s, ts ~ 0.8 s.
        assert (over - D("16.3")).copy_abs() < D("0.05"), over
        assert (tp - D("0.363")).copy_abs() < D("0.005"), tp
        assert (ts - D("0.8")).copy_abs() < D("0.05"), ts
        assert rel(D(s.steady_state_value), D(1)) < D("1e-6"), s.steady_state_value
        assert D(s.rise_time_10_90) > 0 and D(s.rise_time_10_90) < tp

    def test_measured_agrees_with_analytic_reference(self):
        s = self._golden()
        assert s.analytic.get("form") == "second-order"
        assert s.analytic.get("regime") == "underdamped"
        assert rel(D(s.analytic["zeta"]), D("0.5")) < D("1e-12")
        assert rel(D(s.analytic["omega_n"]), D(10)) < D("1e-12")
        # Independent analytic source, not the report's own copy.
        met = RESP.second_order_metrics(D(10), D("0.5"))
        ana_over = D(met.overshoot) * D(100)
        ana_tp = D(met.peak_time)
        ana_ts = D(met.settling_2pct)
        assert rel(D(s.overshoot_pct), ana_over) < D("1e-4"), s.overshoot_pct
        assert rel(D(s.peak_time), ana_tp) < D("1e-3"), s.peak_time
        assert (D(s.settling_2pct) - ana_ts).copy_abs() < D("0.03"), s.settling_2pct
        # And the analytic field reproduces the same reference.
        assert rel(D(s.analytic["overshoot_pct"]), ana_over) < D("1e-12")
        assert rel(D(s.analytic["peak_time"]), ana_tp) < D("1e-12")

    def test_explicit_grid_parameters(self):
        s = RESP.step_specifications(TF_of((100,), (1, 10, 0)),
                                     t_end=D("1"), points=101)
        assert s.samples == 101
        assert len(s.grid) == 101
        assert s.grid[0] == D(0) and s.grid[-1] == D("1")
        # Still in the right neighbourhood on the coarser grid.
        assert (D(s.overshoot_pct) - D("16.3")).copy_abs() < D("0.5")

    def test_analytic_reference_non_monic_denominator(self):
        # loop = 100/(2s^2 + 20s) -> T = 100/(2 s^2 + 20 s + 100):
        # normalized s^2 + 10 s + 50 -> wn = sqrt(50), zeta = 1/sqrt(2).
        s = RESP.step_specifications(TF_of((100,), (2, 20, 0)))
        assert s.status == ControlStatus.COMPLETED
        assert s.analytic.get("form") == "second-order"
        assert rel(D(s.analytic["omega_n"]), D(50).sqrt()) < D("1e-9")
        assert rel(D(s.analytic["zeta"]), D(1) / D(2).sqrt()) < D("1e-9")

    def test_unstable_closed_loop_is_declared(self):
        # loop = 10/(s(s+1)(s+2)) -> s^3 + 3 s^2 + 2 s + 10 has RHP poles.
        s = RESP.step_specifications(TF_of((10,), (1, 3, 2, 0)))
        assert s.status == ControlStatus.INVALID
        assert s.overshoot_pct == "" and s.samples == 0
        assert "unstable" in s.detail

    def test_marginal_closed_loop_is_declared(self):
        # loop = 1/s^2 -> T = 1/(s^2 + 1): poles on the jw axis.
        s = RESP.step_specifications(TF_of((1,), (1, 0, 0)))
        assert s.status == ControlStatus.UNSUPPORTED
        assert s.overshoot_pct == ""
        assert "marginal" in s.detail

    def test_bad_arguments(self):
        with pytest.raises(ControlError) as exc:
            RESP.step_specifications("not a tf")
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            RESP.step_specifications(TF_of((100,), (1, 10, 0)), points=1)
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            RESP.step_specifications(TF_of((100,), (1, 10, 0)), t_end=D("-1"))
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# CI-CT-02: dominant poles and pole-zero cancellation
# --------------------------------------------------------------------------

class TestDominantPoles:
    def test_complex_pair_is_entirely_dominant(self):
        rep = RESP.dominant_poles(TF_of((100,), (1, 10, 0)))
        assert rep.status == ControlStatus.COMPLETED
        assert len(rep.poles) == 2 and len(rep.dominant) == 2
        assert rep.ratio == ""
        assert rel(D(rep.slowest_magnitude), D(5)) < D("1e-9")

    def test_separated_real_poles_are_flagged(self):
        # loop = 10/(s(s+11)) -> T = 10/((s+1)(s+10)): poles -1 and -10.
        rep = RESP.dominant_poles(TF_of((10,), (1, 11, 0)))
        assert rep.status == ControlStatus.COMPLETED
        assert len(rep.poles) == 2 and len(rep.dominant) == 1
        assert rel(D(rep.ratio), D(10)) < D("1e-6"), rep.ratio
        assert rep.dominant[0][0].startswith("-1"), rep.dominant
        assert "1 of 2" in rep.verdict

    def test_unstable_declared(self):
        rep = RESP.dominant_poles(TF_of((10,), (1, 3, 2, 0)))
        assert rep.status == ControlStatus.INVALID
        assert rep.dominant == ()

    def test_bad_loop(self):
        with pytest.raises(ControlError) as exc:
            RESP.dominant_poles(42)
        assert exc.value.status == ControlStatus.INVALID


class TestPoleZeroCancellation:
    def test_golden_cancellation(self):
        # (s+2)/((s+2)(s+1)): zero at -2 coincides with a pole.
        rep = RESP.pole_zero_cancellation(TF_of((1, 2), (1, 3, 2)))
        assert rep.status == ControlStatus.COMPLETED
        assert rep.near_count >= 1
        assert rep.verdict == "near pole-zero cancellation"
        assert D(rep.min_distance) < D("1e-6")
        assert any(p[0].startswith("-2") and p[2].startswith("-2") for p in rep.pairs)

    def test_no_zeros_declared(self):
        rep = RESP.pole_zero_cancellation(TF_of((1,), (1, 1)))
        assert rep.status == ControlStatus.COMPLETED
        assert rep.verdict == "no zeros: no cancellation possible"

    def test_tolerance_is_honoured(self):
        # Zero at -2.0000001 vs pole at -2: distance 1e-7.
        h = TF_of((1, "2.0000001"), (1, 3, 2))
        wide = RESP.pole_zero_cancellation(h, tol=D("1e-6"))
        tight = RESP.pole_zero_cancellation(h, tol=D("1e-9"))
        assert wide.near_count == 1 and wide.verdict == "near pole-zero cancellation"
        assert tight.near_count == 0 and tight.verdict == "no near cancellation"
        assert D(wide.min_distance) < D("1e-6")
        assert D(tight.min_distance) > D("1e-9")

    def test_bad_arguments(self):
        with pytest.raises(ControlError) as exc:
            RESP.pole_zero_cancellation("x")
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            RESP.pole_zero_cancellation(TF_of((1, 2), (1, 3, 2)), tol=D("-1"))
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Exactness: no float anywhere in this module
# --------------------------------------------------------------------------

def _float_violations(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: list = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            out.append("float literal " + repr(node.value))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "float"):
            out.append("float() call")
    return out


class TestExactness:
    def test_response_module_no_float(self):
        assert _float_violations(RESPONSE_PY) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []
