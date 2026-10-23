"""F8-P1 CI-CT-12: linealización de sistemas no lineales (spec 13.3.8).

La no linealidad se declara con polinomios racionales exactos, así que el
Jacobiano sale de la regla del cociente evaluada en el punto de operación.

Golden checks:
    * oscilador de Duffing ``ẋ1 = x2``, ``ẋ2 = -x1 - x1³/2`` en ``(2, 0)``:
      ``A = [[0, 1], [-7, 0]]`` y ``f = (0, -6)``;
    * ``f(x, u) = (x² + u)/(1 + x)`` en ``(1; 2)``: ``∂f/∂x = 1/4``,
      ``∂f/∂u = 1/2`` y ``f = 3/2``;
    * no linealidad estática ``y = u²/(1 + u²)`` en ``u = 1``: ganancia ``1/2``;
    * un punto que no es equilibrio se declara como tal.

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import nonlinear as NL
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

F = Fraction
NONLINEAR_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                    / "domain" / "engineering" / "control" / "nonlinear.py")


# --------------------------------------------------------------------------
# Utilidades de polinomios
# --------------------------------------------------------------------------

class TestPolyHelpers:
    def test_poly_from_coeffs_descending(self):
        poly = NL.poly_from_coeffs([1, 0, 2])          # z² + 2
        assert poly == (((0,), F(2)), ((2,), F(1)))

    def test_poly_from_matrix_bivariate(self):
        poly = NL.poly_from_matrix([[1, 0], [0, 2]])  # 1 + 2·x·u
        assert poly == (((0, 0), F(1)), ((1, 1), F(2)))

    def test_poly_from_dict(self):
        poly = NL.poly_from_dict({(1, 0): 3})
        assert poly == (((1, 0), F(3)),)

    def test_zero_coefficients_are_dropped(self):
        assert NL.poly_from_coeffs([0, 0]) == ()

    def test_rejects_bad_exponents(self):
        with pytest.raises(ControlError):
            NL.poly_from_dict({(1, -2): 1})
        with pytest.raises(ControlError):
            NL.poly_from_dict({(1, 0): 1, (1,): 2})

    def test_rejects_bool_coefficient(self):
        with pytest.raises(ControlError):
            NL.poly_from_dict({(0,): True})


# --------------------------------------------------------------------------
# CI-CT-12: linealización
# --------------------------------------------------------------------------

class TestLinearization:
    def test_duffing_jacobian(self):
        eq1 = NL.rational(NL.poly_from_dict({(0, 1, 0): 1}))
        eq2 = NL.rational(NL.poly_from_dict({(1, 0, 0): -1, (3, 0, 0): F(-1, 2)}))
        lin = NL.linearize([eq1, eq2], [F(2), F(0)], [F(0)])
        assert lin.a == ((F(0), F(1)), (F(-7), F(0)))
        assert lin.b == ((F(0),), (F(0),))
        assert lin.values == (F(0), F(-6))
        assert lin.equilibrium is False
        assert lin.status == ControlStatus.COMPLETED

    def test_bivariate_rational(self):
        # f(x, u) = (x^2 + u)/(1 + x) en (1; 2)
        eq = NL.rational(NL.poly_from_matrix([[0, 1], [0, 0], [1, 0]]),
                         NL.poly_from_matrix([[1, 0], [1, 0]]))
        lin = NL.linearize([eq], [F(1)], [F(2)])
        assert lin.a == ((F(1, 4),),)
        assert lin.b == ((F(1, 2),),)
        assert lin.values == (F(3, 2),)

    def test_equilibrium_is_detected(self):
        # ẋ1 = x2 - u ; ẋ2 = -x1  en el equilibrio (0, 0; 0)
        eq1 = NL.rational(NL.poly_from_dict({(0, 1, 0): 1, (0, 0, 1): -1}))
        eq2 = NL.rational(NL.poly_from_dict({(1, 0, 0): -1}))
        lin = NL.linearize([eq1, eq2], [F(0), F(0)], [F(0)])
        assert lin.equilibrium is True
        assert "equilibrio" in lin.detail

    def test_lti_system_linearizes_to_itself(self):
        # z = (x1, x2, u): ẋ1 = x2 ; ẋ2 = -2 x1 - 3 x2 + u
        eq1 = NL.rational(NL.poly_from_dict({(0, 1, 0): 1}))
        eq2 = NL.rational(NL.poly_from_dict({(1, 0, 0): -2, (0, 1, 0): -3,
                                             (0, 0, 1): 1}))
        lin = NL.linearize([eq1, eq2], [F(0), F(0)], [F(0)])
        assert lin.a == ((F(0), F(1)), (F(-2), F(-3)))
        assert lin.b == ((F(0),), (F(1),))
        assert lin.equilibrium is True

    def test_singular_denominator_is_declared(self):
        eq = NL.rational(NL.poly_from_dict({(0, 0): 1}),
                         NL.poly_from_dict({(1, 0): 1}))     # D = x
        with pytest.raises(ControlError) as exc:
            NL.linearize([eq], [F(0)], [F(0)])
        assert exc.value.status == ControlStatus.SINGULAR

    def test_rejects_empty_equations(self):
        with pytest.raises(ControlError):
            NL.linearize([], [F(0)], [F(0)])

    def test_rejects_empty_state(self):
        eq = NL.rational(NL.poly_from_dict({(0,): 1}))
        with pytest.raises(ControlError):
            NL.linearize([eq], [], [F(0)])

    def test_rejects_non_equation(self):
        with pytest.raises(ControlError):
            NL.linearize(["no"], [F(0)], [F(0)])

    def test_to_dict(self):
        eq = NL.rational(NL.poly_from_dict({(0, 1, 0): 1}))
        data = NL.linearize([eq], [F(0), F(0)], [F(0)]).to_dict()
        assert data["equilibrium"] is True
        assert data["status"] == ControlStatus.COMPLETED.value


# --------------------------------------------------------------------------
# CI-CT-12: no linealidad estática
# --------------------------------------------------------------------------

class TestStaticLinearization:
    def test_static_gain(self):
        eq = NL.rational(NL.poly_from_coeffs([1, 0, 0]),      # u²
                         NL.poly_from_coeffs([1, 0, 1]))      # 1 + u²
        ganancia, valor = NL.static_linearization(eq, F(1))
        assert ganancia == F(1, 2)
        assert valor == F(1, 2)

    def test_static_at_origin(self):
        eq = NL.rational(NL.poly_from_coeffs([1, 0, 0]))
        ganancia, valor = NL.static_linearization(eq, F(0))
        assert ganancia == F(0)
        assert valor == F(0)

    def test_static_rejects_singular(self):
        eq = NL.rational(NL.poly_from_coeffs([0, 1]), NL.poly_from_coeffs([1, 0]))
        with pytest.raises(ControlError) as exc:
            NL.static_linearization(eq, F(0))
        assert exc.value.status == ControlStatus.SINGULAR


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
    def test_nonlinear_module_no_float(self):
        assert _float_violations(NONLINEAR_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.linearize is NL.linearize
        assert CT.static_linearization is NL.static_linearization
        assert CT.rational is NL.rational
        assert CT.Linearization is NL.Linearization
