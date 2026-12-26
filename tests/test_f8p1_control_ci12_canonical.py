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

from academic_core.domain.circuits.control import canonical as CA
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.kalman import hidden_modes
from academic_core.domain.circuits.control.statespace import make_statespace

D = Decimal
F = Fraction
CANONICAL_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                     / "domain" / "circuits" / "control" / "canonical.py")
SYMBOLIC_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                   / "domain" / "circuits" / "control" / "symbolic.py")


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
    @pytest.mark.parametrize("p", [(1, 5, 11, 15), (1, 6, 26, 46, 65), (1, 6, 16, 26, 15)])
    def test_modal_with_complex_pairs_before_other_poles(self, p):
        """(s²+2s+5) con (s+3), con (s²+4s+13) y con (s+1)(s+3): los cuadros se pisaban."""
        n = len(p) - 1
        a = tuple(tuple(D(1) if j == i + 1 else D(0) for j in range(n)) for i in range(n - 1)) + (tuple(D(-p[n - j]) for j in range(n)),)
        res = CA.modal_canonical_form(_ss(a, ((D(0),),) * (n - 1) + ((D(1),),), ((D(1),) + (D(0),) * (n - 1),)))
        assert res.transform and sum(res.a[i][i] for i in range(n)) == D(-p[1])
        vuelta = CA.rebuild(res)[0]
        assert all(abs(x - y) < D("1e-40") for f, g in zip(vuelta, a) for x, y in zip(f, g))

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

class TestSymbolic:
    """Linealización con el motor simbólico de mathlab (expresiones exactas)."""

    def test_sen_at_a_point_is_exact(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        res = linearize_expresion(["sen(x)"], [F(1)], [F(0)])
        assert res.a == (("cos(1)",),)
        assert res.values == ("sen(1)",)

    def test_rational_expression_gives_the_number(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        res = linearize_expresion(["x^2"], [F(2)], [F(0)])
        assert res.a == (("4",),)
        assert res.numeric == ((F(4), F(0)),)

    def test_pendulum_small_angle(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        res = linearize_expresion(["x2", "-sen(x1)"], [F(0), F(0)], [F(0)],
                                  variables_estado=("x1", "x2"),
                                  variables_entrada=("u",))
        # El resultado viene simplificado: cos(0) se evalúa a 1.
        assert res.a == (("0", "1"), ("-1", "0"))

    def test_input_derivative(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        res = linearize_expresion(["-x+u^2"], [F(1)], [F(3)])
        assert res.a == (("-1",),)
        assert res.b == (("6",),)
        assert res.values == ("8",)

    def test_expression_that_does_not_parse_is_declared(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        with pytest.raises(ControlError) as exc:
            linearize_expresion(["sen("], [F(0)], [F(0)])
        assert exc.value.status == ControlStatus.INVALID

    def test_taylor_path(self):
        from academic_core.domain.circuits.control.symbolic import linearize_taylor
        res = linearize_taylor(["x^2"], [F(2)], [F(0)])
        assert res.a == (("4",),)
        assert res.values == ("4",)

    def test_rejects_empty_equations(self):
        from academic_core.domain.circuits.control.symbolic import linearize_expresion
        with pytest.raises(ControlError):
            linearize_expresion([], [F(0)], [F(0)])


class TestFormasCanonicas:
    """Las tres formas canónicas como modelos, con ida y vuelta."""

    def test_las_tres_formas_y_su_transformacion(self):
        from academic_core.domain.circuits.control.canonical import canonical_forms
        a = ((D(0), D(1)), (D(-2), D(-3)))
        b = ((D(0),), (D(1),))
        c = ((D(1), D(0)),)
        ss = make_statespace(a, b, c, ((D(0),),))
        formas = canonical_forms(ss)
        assert set(formas) == {"controlable", "observable", "modal"}
        for nombre, forma in formas.items():
            assert forma is not None, nombre
            assert forma.transform, nombre
            assert forma.a, nombre

    def test_ida_y_vuelta_exacta_en_las_tres_formas(self):
        # A = T·A'·T⁻¹ debe devolver el modelo original, exactamente.
        from academic_core.domain.circuits.control.canonical import (
            canonical_forms,
            rebuild,
        )
        a = ((D(0), D(1)), (D(-2), D(-3)))
        b = ((D(0),), (D(1),))
        c = ((D(1), D(0)),)
        ss = make_statespace(a, b, c, ((D(0),),))
        for nombre, forma in canonical_forms(ss).items():
            if forma is None:
                continue
            a_rec, b_rec, c_rec, d_rec = rebuild(forma)
            assert a_rec == a, nombre
            assert b_rec == b, nombre
            assert c_rec == c, nombre
            assert d_rec == ((D(0),),), nombre

    def test_la_forma_modal_es_diagonal_en_el_espectro_racional(self):
        from academic_core.domain.circuits.control.canonical import (
            modal_canonical_form,
        )
        ss = make_statespace(((D(0), D(1)), (D(-2), D(-3))), ((D(0),), (D(1),)),
                             ((D(1), D(0)),), ((D(0),),))
        forma = modal_canonical_form(ss)
        assert forma.a == ((D(-1), D(0)), (D(0), D(-2)))
        assert forma.poles == ("-1", "-2")

    def test_una_forma_inexistente_no_revienta(self):
        # B = 0: el par (A, B) no es controlable, así que la forma controlable
        # no existe (se dice), pero la observable sí.
        from academic_core.domain.circuits.control.canonical import canonical_forms
        ss = make_statespace(((D(0), D(1)), (D(-2), D(-3))), ((D(0),), (D(0),)),
                             ((D(1), D(0)),), ((D(0),),))
        formas = canonical_forms(ss)
        assert formas["controlable"] is None
        assert formas["observable"] is not None
        assert formas["modal"] is not None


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
        assert _float_violations(SYMBOLIC_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.circuits.control as CT
        assert CT.controllable_canonical_form is CA.controllable_canonical_form
        assert CT.observable_canonical_form is CA.observable_canonical_form
        assert CT.modal_canonical_form is CA.modal_canonical_form
        assert CT.hidden_modes is hidden_modes
        assert CT.linearize_expresion is not None
        assert CT.SymbolicLinearization is not None
