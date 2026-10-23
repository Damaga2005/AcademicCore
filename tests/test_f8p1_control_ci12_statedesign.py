"""F8-P1 CI-CT-11/12: state feedback, observer and Lyapunov (spec 13.3.8).

Golden checks:
    * Ackermann and coefficient matching both give ``K = [2 3]`` for
      ``A = [[0,1],[0,0]]``, ``B = [0;1]`` and poles ``-1, -2``.
    * observer by duality: ``C = [1,0]``, poles ``-3, -4`` -> ``L = [7;12]``.
    * Lyapunov ``A = [[0,1],[-2,-3]]``, ``Q = I`` -> ``P = [[5/4,1/4],[1/4,1/4]]``
      and ``P > 0``; an unstable ``A`` gives a non-positive ``P``.

Everything is exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import state_design as SD
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.statespace import make_statespace, ss_eigenvalues

EPS = Decimal("1e-40")
DESIGN_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                 / "domain" / "engineering" / "control" / "state_design.py")

A_GOLD = [[0, 1], [0, 0]]
B_GOLD = [[0], [1]]


def _eig(a, b, c):
    ss = make_statespace(a, b, c, [[0]])
    return sorted((z.re for z in ss_eigenvalues(ss)), key=lambda v: v)


def _approx(a, b, eps=EPS):
    return abs(a - b) <= eps


# --------------------------------------------------------------------------
# CI-CT-11: pole placement by two methods
# --------------------------------------------------------------------------

class TestPolePlacement:
    def test_ackermann_golden(self):
        assert SD.ackermann_gain(A_GOLD, B_GOLD, [-1, -2]) == (Decimal(2), Decimal(3))

    def test_coefficient_matching_golden(self):
        assert SD.place_poles(A_GOLD, B_GOLD, [-1, -2]) == (Decimal(2), Decimal(3))

    def test_both_methods_agree(self):
        a = [[0, 1, 0], [0, 0, 1], [-6, -11, -6]]
        b = [[0], [0], [1]]
        assert SD.ackermann_gain(a, b, [-1, -2, -3]) == SD.place_poles(a, b, [-1, -2, -3])

    def test_both_methods_agree_outside_the_canonical_basis(self):
        # Coeff. matching must cascade c_i k_{j-i}; without it the two methods
        # only agree when A already sits in the reachable basis.
        a = [[0, 1], [-2, -3]]
        b = [[0], [1]]
        assert SD.place_poles(a, b, [-4, -5]) == SD.ackermann_gain(a, b, [-4, -5])
        assert SD.place_poles(a, b, [-4, -5]) == (Decimal(18), Decimal(6))

    def test_non_canonical_closed_loop_eigenvalues_are_desired(self):
        a = [[0, 1], [-2, -3]]
        b = [[0], [1]]
        k = SD.place_poles(a, b, [-4, -5])
        ak = [[a[i][j] - b[i][0] * k[j] for j in range(2)] for i in range(2)]
        assert _approx(_eig(ak, [[0], [0]], [[1, 0]])[0], Decimal(-5))
        assert _approx(_eig(ak, [[0], [0]], [[1, 0]])[1], Decimal(-4))

    def test_closed_loop_eigenvalues_are_desired(self):
        k = SD.ackermann_gain(A_GOLD, B_GOLD, [-1, -2])
        ak = [[A_GOLD[i][j] - B_GOLD[i][0] * k[j] for j in range(2)] for i in range(2)]
        assert _approx(_eig(ak, [[0], [0]], [[1, 0]])[0], Decimal(-2))
        assert _approx(_eig(ak, [[0], [0]], [[1, 0]])[1], Decimal(-1))

    def test_rejects_wrong_pole_count(self):
        with pytest.raises(ControlError) as exc:
            SD.place_poles(A_GOLD, B_GOLD, [-1])
        assert exc.value.status == ControlStatus.INVALID

    def test_non_controllable_is_declared(self):
        with pytest.raises(ControlError) as exc:
            SD.place_poles([[0, 0], [0, 0]], [[1], [0]], [-1, -2])
        assert exc.value.status == ControlStatus.SINGULAR


# --------------------------------------------------------------------------
# CI-CT-11: observer by duality
# --------------------------------------------------------------------------

class TestObserver:
    def test_observer_golden(self):
        assert SD.observer_gain(A_GOLD, [[1, 0]], [-3, -4]) == ((Decimal(7),), (Decimal(12),))

    def test_observer_closed_loop_eigenvalues(self):
        l_gain = SD.observer_gain(A_GOLD, [[1, 0]], [-3, -4])
        al = [[A_GOLD[i][j] - l_gain[i][0] * (1 if j == 0 else 0) for j in range(2)]
              for i in range(2)]
        eigs = _eig(al, [[0], [0]], [[1, 0]])
        assert _approx(eigs[0], Decimal(-4))
        assert _approx(eigs[1], Decimal(-3))

    def test_rejects_bad_c_shape(self):
        with pytest.raises(ControlError):
            SD.observer_gain(A_GOLD, [[1], [1]], [-3, -4])

    def test_observer_outside_the_canonical_basis(self):
        # Duality inherits the coefficient cascade: L must place the poles.
        a = [[0, 1], [-2, -3]]
        c = [[1, 0]]
        l_gain = SD.observer_gain(a, c, [-4, -5])
        assert l_gain == ((Decimal(6),), (Decimal(0),))
        al = [[a[i][j] - l_gain[i][0] * c[0][j] for j in range(2)] for i in range(2)]
        eigs = _eig(al, [[0], [0]], [[1, 0]])
        assert _approx(eigs[0], Decimal(-5))
        assert _approx(eigs[1], Decimal(-4))


# --------------------------------------------------------------------------
# CI-CT-12: Lyapunov
# --------------------------------------------------------------------------

class TestLyapunov:
    def test_golden_solution_and_positivity(self):
        res = SD.lyapunov([[0, 1], [-2, -3]], [[1, 0], [0, 1]])
        assert res.status == ControlStatus.COMPLETED
        assert res.stable is True
        assert res.p == ((Decimal("1.25"), Decimal("0.25")),
                         (Decimal("0.25"), Decimal("0.25")))
        assert res.minors[0] == Decimal("1.25")
        assert res.minors[1] == Decimal("0.25")

    def test_unstable_gives_non_positive_p(self):
        res = SD.lyapunov_stability([[1, 0], [0, 1]])
        assert res.stable is False

    def test_stable_state_is_hurwitz(self):
        assert SD.lyapunov_stability([[0, 1], [-2, -3]]).stable is True

    def test_singular_equation_is_declared(self):
        with pytest.raises(ControlError) as exc:
            SD.lyapunov([[1, 0], [0, -1]], [[1, 0], [0, 1]])
        assert exc.value.status == ControlStatus.SINGULAR

    def test_rejects_non_square(self):
        with pytest.raises(ControlError):
            SD.lyapunov([[1, 0, 0], [0, 1, 0]], [[1, 0], [0, 1]])


# --------------------------------------------------------------------------
# CI-CT-11: integral action by augmented state
# --------------------------------------------------------------------------

class TestIntegralAction:
    def test_golden_augmented_model(self):
        res = SD.integral_action([[0, 1], [0, 0]], [[0], [1]], [[1, 0]],
                                 [-1, -2, -3])
        assert res.a == ((0, 1, 0), (0, 0, 0), (-1, 0, 0))
        assert res.b == ((0,), (1,), (0,))
        assert res.c == ((1, 0, 0),)
        assert res.kx == (Decimal(11), Decimal(6))
        assert res.ki == (Decimal(6),)
        assert res.status == ControlStatus.COMPLETED

    def test_closed_loop_poles_are_the_desired_ones(self):
        res = SD.integral_action([[0, 1], [0, 0]], [[0], [1]], [[1, 0]],
                                 [-1, -2, -3])
        a_aug = [[res.a[i][j] for j in range(3)] for i in range(3)]
        b_aug = [[res.b[i][0]] for i in range(3)]
        k = res.k
        cerrada = [[a_aug[i][j] - b_aug[i][0] * k[j] for j in range(3)]
                   for i in range(3)]
        eigs = _eig(cerrada, [[0], [0], [0]], [[1, 0, 0]])
        assert _approx(eigs[0], Decimal(-3))
        assert _approx(eigs[1], Decimal(-2))
        assert _approx(eigs[2], Decimal(-1))

    def test_rejects_wrong_pole_count(self):
        with pytest.raises(ControlError) as exc:
            SD.integral_action([[0, 1], [0, 0]], [[0], [1]], [[1, 0]], [-1, -2])
        assert exc.value.status == ControlStatus.INVALID

    def test_rejects_bad_c_shape(self):
        with pytest.raises(ControlError):
            SD.integral_action([[0, 1], [0, 0]], [[0], [1]], [[1], [1]], [-1, -2, -3])

    def test_to_dict(self):
        data = SD.integral_action([[0, 1], [0, 0]], [[0], [1]], [[1, 0]],
                                  [-1, -2, -3]).to_dict()
        assert data["ki"] == ["6"]
        assert data["status"] == ControlStatus.COMPLETED.value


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
    def test_design_module_no_float(self):
        assert _float_violations(DESIGN_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.ackermann_gain is SD.ackermann_gain
        assert CT.place_poles is SD.place_poles
        assert CT.observer_gain is SD.observer_gain
        assert CT.lyapunov is SD.lyapunov
