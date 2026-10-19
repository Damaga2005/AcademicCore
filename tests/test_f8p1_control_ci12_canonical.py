"""F8-P1 CI-CT-11/12: formas canónicas, modos ocultos y series de Taylor (jets).

Golden checks:
    * forma controlable y observable: ``T·A' = A·T`` y ``C_o = e_1^T``;
    * forma modal: diagonal con los autovalores verificados, y bloque 2x2 para
      un par complejo;
    * autovalores irracionales o repetidos → ``UNSUPPORTED`` (nunca se
      aproximan);
    * modos ocultos: el veredicto de Routh decide si la autocancelación es
      inofensiva (sistema detectable);
    * jets: ``sin'(0) = 1``, ``cos'(0) = 0``, ``exp'(0) = 1``, y el péndulo
      linealizado da ``A = [[0, 1], [-1, 0]]``.

Exact (Fraction/Decimal); no ``float`` en ninguna parte.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import canonical as CA
from academic_core.domain.engineering.control import jet as JT
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.kalman import hidden_modes
from academic_core.domain.engineering.control.statespace import make_statespace

D = Decimal
F = Fraction
CANONICAL_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                     / "domain" / "engineering" / "control" / "canonical.py")
JET_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
              / "domain" / "engineering" / "control" / "jet.py")


def _ss(a, b, c):
    return make_statespace(a, b, c, ((D(0),),))


def _similar(transform, a_canonica, a):
    n = len(a)
    for i in range(n):
        for j in range(n):
            izquierda = sum(transform[i][k] * a_canonica[k][j] for k in range(n))
            derecha = sum(a[i][k] * transform[k][j] for k in range(n))
            if izquierda != derecha:
                return False
    return True


# --------------------------------------------------------------------------
# CI-CT-11: formas canónicas
# --------------------------------------------------------------------------

class TestCanonicalForms:
    def test_controllable_form_is_similar(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        res = CA.controllable_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.kind == "controlable"
        assert res.b == ((D(1),), (D(0),))
        assert _similar(res.transform, res.a, a) is True

    def test_observable_form_is_similar(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        res = CA.observable_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.kind == "observable"
        assert res.c == ((D(1), D(0)),)
        assert _similar(res.transform, res.a, a) is True

    def test_golden_companion(self):
        a = ((D(0), D(1)), (D(0), D(0)))
        res = CA.controllable_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.a == ((D(0), D(0)), (D(1), D(0)))
        assert res.b == ((D(1),), (D(0),))

    def test_non_controllable_is_declared(self):
        a = ((D(0), D(0)), (D(0), D(0)))
        with pytest.raises(ControlError) as exc:
            CA.controllable_canonical_form(_ss(a, ((D(1),), (D(0),)), ((D(1), D(0)),)))
        assert exc.value.status == ControlStatus.SINGULAR

    def test_non_observable_is_declared(self):
        a = ((D(0), D(0)), (D(0), D(0)))
        with pytest.raises(ControlError) as exc:
            CA.observable_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(0), D(0)),)))
        assert exc.value.status == ControlStatus.SINGULAR

    def test_modal_form_with_real_poles(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        res = CA.modal_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.kind == "modal"
        assert res.a == ((D(-1), D(0)), (D(0), D(-2)))
        assert res.poles == ("-1", "-2")
        assert _similar(res.transform, res.a, a) is True

    def test_modal_form_with_complex_pair(self):
        a = ((D(0), D(1)), (D(-1), D(0)))
        res = CA.modal_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.a == ((D(0), D(-1)), (D(1), D(0)))
        assert _similar(res.transform, res.a, a) is True

    def test_irrational_poles_are_exact(self):
        # Espectro cuadrático: la forma modal exacta vive en Q(sqrt(3)).
        a = ((D(0), D(1)), (D(-1), D(-1)))
        res = CA.modal_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.a == ()                      # no hay forma numérica racional
        assert len(res.poles) == 2
        assert all("√3" in polo for polo in res.poles)
        assert res.blocks                      # los bloques exactos
        assert res.columns                     # las cadenas de la base
        assert "√3" in res.detail

    def test_repeated_poles_give_the_jordan_form(self):
        a = ((D(0), D(1)), (D(0), D(0)))
        res = CA.modal_canonical_form(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        assert res.blocks == (("0", 2, 1),)     # J2(0)
        assert "no diagonaliza" in res.detail

    def test_irreducible_cubic_is_exact_over_the_symbolic_lambda(self):
        a = ((D(0), D(1), D(0)), (D(0), D(0), D(1)), (D(1), D(1), D(0)))
        res = CA.modal_canonical_form(_ss(a, ((D(0),), (D(0),), (D(1),)),
                                           ((D(1), D(0), D(0)),)))
        assert res.poles == ("λ [λ^3 − λ − 1 = 0]",)
        assert res.columns                     # las cadenas exactas en Q(λ)

    def test_rejects_non_statespace(self):
        with pytest.raises(ControlError):
            CA.controllable_canonical_form("nope")


# --------------------------------------------------------------------------
# CI-CT-11: modos ocultos y detectabilidad
# --------------------------------------------------------------------------

class TestHiddenModes:
    def test_fully_observable(self):
        res = hidden_modes(_ss(((D(0), D(1)), (D(0), D(0))), ((D(0),), (D(1),)),
                               ((D(1), D(0)),)))
        assert res.dimension == 0
        assert res.detectable is True

    def test_stable_hidden_mode_is_harmless(self):
        # C = 0: todo el estado es oculto, pero A es estable.
        res = hidden_modes(_ss(((D(0), D(1)), (D(-2), D(-3))), ((D(0),), (D(1),)),
                               ((D(0), D(0)),)))
        assert res.dimension == 2
        assert res.verdict == "STABLE"
        assert res.detectable is True

    def test_unstable_hidden_mode_is_harmful(self):
        res = hidden_modes(_ss(((D(0), D(1)), (D(2), D(-3))), ((D(0),), (D(1),)),
                               ((D(0), D(0)),)))
        assert res.verdict == "UNSTABLE"
        assert res.detectable is False

    def test_polynomial_is_exact(self):
        res = hidden_modes(_ss(((D(0), D(1)), (D(-2), D(-3))), ((D(0),), (D(1),)),
                               ((D(0), D(0)),)))
        assert res.polynomial == (D(1), D(3), D(2))


# --------------------------------------------------------------------------
# CI-CT-12: series de Taylor exactas (jets)
# --------------------------------------------------------------------------

class TestJets:
    def test_sin_cos_exp_at_the_origin(self):
        assert JT.linearize_jets([JT.jet_sin(JT.jet_var(0))], [F(0)], [F(0)]).a == ((F(1),),)
        assert JT.linearize_jets([JT.jet_cos(JT.jet_var(0))], [F(0)], [F(0)]).a == ((F(0),),)
        assert JT.linearize_jets([JT.jet_exp(JT.jet_var(0))], [F(0)], [F(0)]).a == ((F(1),),)
        assert JT.linearize_jets([JT.jet_log1p(JT.jet_var(0))], [F(0)], [F(0)]).a == ((F(1),),)
        assert JT.linearize_jets([JT.jet_tan(JT.jet_var(0))], [F(0)], [F(0)]).a == ((F(1),),)

    def test_pendulum_small_angle(self):
        eqs = [JT.jet_var(1), JT.jet_scale(JT.jet_sin(JT.jet_var(0)), F(-1))]
        res = JT.linearize_jets(eqs, [F(0), F(0)], [F(0)])
        assert res.a == ((F(0), F(1)), (F(-1), F(0)))
        assert res.equilibrium is True

    def test_argument_that_does_not_vanish_is_declared(self):
        argumento = JT.jet_add(JT.jet_var(0), JT.jet_const(F(1)))
        with pytest.raises(ControlError) as exc:
            JT.jet_sin(argumento)
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_algebra(self):
        # (1 + x^2) * x  ->  valor 0, derivada 1
        producto = JT.jet_mul(JT.jet_add(JT.jet_const(F(1)),
                                         JT.jet_pow(JT.jet_var(0), 2)),
                              JT.jet_var(0))
        valor, gradiente = JT.jet_value_grad(producto, 1)
        assert valor == F(0)
        assert gradiente == (F(1),)

    def test_inverse_series(self):
        # 1 / (1 + x)  ->  derivada -1 en el origen
        inversa = JT.jet_inv(JT.jet_add(JT.jet_const(F(1)), JT.jet_var(0)))
        valor, gradiente = JT.jet_value_grad(inversa, 1)
        assert valor == F(1)
        assert gradiente == (F(-1),)

    def test_multivariate(self):
        # f(x1, u) = x1 * u  ->  en el punto (2; 3): d/dx1 = 3, d/du = 2
        producto = JT.jet_mul(
            JT.jet_add(JT.jet_const(F(2)), JT.jet_var(0)),
            JT.jet_add(JT.jet_const(F(3)), JT.jet_var(1)))
        res = JT.linearize_jets([producto], [F(2)], [F(3)])
        assert res.a == ((F(3),),)
        assert res.b == ((F(2),),)

    def test_rejects_non_jet(self):
        with pytest.raises(ControlError):
            JT.linearize_jets(["nope"], [F(0)], [F(0)])

    def test_rejects_empty_equations(self):
        with pytest.raises(ControlError):
            JT.linearize_jets([], [F(0)], [F(0)])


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
    def test_modules_no_float(self):
        assert _float_violations(CANONICAL_MODULE) == []
        assert _float_violations(JET_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.controllable_canonical_form is CA.controllable_canonical_form
        assert CT.observable_canonical_form is CA.observable_canonical_form
        assert CT.modal_canonical_form is CA.modal_canonical_form
        assert CT.hidden_modes is hidden_modes
        assert CT.linearize_jets is JT.linearize_jets
        assert CT.Jet is JT.Jet
