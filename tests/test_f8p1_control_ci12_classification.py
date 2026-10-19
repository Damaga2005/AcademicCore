"""F8-P1 CI-CT-12: clasificación del origen y matrices de controlabilidad/observabilidad.

Spec 13.3.8 pide clasificar el origen (nodo, silla, foco, centro) por autovalores
y exponer 𝒞 = [B, AB, …] y 𝒪 = [C; CA; …].

Golden checks:
    * A = [[0,1],[-2,-3]]  -> nodo estable (autovalores -1, -2);
    * A = [[0,1],[1,0]]    -> silla (signo mixto);
    * A = [[0,1],[-1,-1]]  -> foco (par complejo con parte real negativa);
    * A = [[0,1],[-1,0]]   -> centro (imaginarios puros, marginal);
    * A = [[0,1],[0,0]]    -> caso degenerado (autovalor nulo);
    * 𝒞 y 𝒪 se devuelven explícitos y su rango es el de siempre.

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import statespace as SSP
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

D = Decimal
TOL = D("1e-12")
DESIGN_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                 / "domain" / "engineering" / "control" / "statespace.py")


def _ss(a, b, c):
    return SSP.make_statespace(a, b, c, ((D(0),),))


A_NODE = ((D(0), D(1)), (D(-2), D(-3)))
A_SADDLE = ((D(0), D(1)), (D(1), D(0)))
A_FOCUS = ((D(0), D(1)), (D(-1), D(-1)))
A_CENTRE = ((D(0), D(1)), (D(-1), D(0)))
A_DEGEN = ((D(0), D(1)), (D(0), D(0)))
B = ((D(0),), (D(1),))
C = ((D(1), D(0)),)


def _kind(a):
    return SSP.classify_eigenvalues(_ss(a, B, C))


# --------------------------------------------------------------------------
# CI-CT-12: clasificación del origen
# --------------------------------------------------------------------------

class TestClassification:
    def test_node_stable(self):
        res = _kind(A_NODE)
        assert res.kind == "nodo"
        assert res.stable is True
        assert res.marginal is False
        assert res.status == ControlStatus.COMPLETED

    def test_saddle(self):
        res = _kind(A_SADDLE)
        assert res.kind == "silla"
        assert res.stable is False
        assert res.marginal is False

    def test_focus(self):
        res = _kind(A_FOCUS)
        assert res.kind == "foco"
        assert res.stable is True

    def test_centre_is_marginal(self):
        res = _kind(A_CENTRE)
        assert res.kind == "centro"
        assert res.marginal is True
        assert res.stable is False

    def test_degenerate(self):
        res = _kind(A_DEGEN)
        assert res.kind == "degenerate"
        assert res.stable is False

    def test_eigenvalues_are_reported(self):
        res = _kind(A_NODE)
        assert len(res.eigenvalues) == 2
        reales = sorted(z.re for z in res.eigenvalues)
        assert abs(reales[0] - D(-2)) < TOL
        assert abs(reales[1] - D(-1)) < TOL

    def test_unstable_node(self):
        res = _kind(((D(0), D(1)), (D(-2), D(3))))
        assert res.kind == "nodo"
        assert res.stable is False

    def test_rejects_non_statespace(self):
        with pytest.raises(ControlError) as exc:
            SSP.classify_eigenvalues("nope")
        assert exc.value.status == ControlStatus.INVALID

    def test_to_dict(self):
        data = _kind(A_NODE).to_dict()
        assert data["kind"] == "nodo"
        assert data["stable"] is True
        assert data["status"] == ControlStatus.COMPLETED.value


# --------------------------------------------------------------------------
# CI-CT-12: controlabilidad y observabilidad
# --------------------------------------------------------------------------

class TestMatrices:
    def test_controllability_matrix(self):
        ss = _ss(A_NODE, B, C)
        assert SSP.controllability_matrix(ss) == ((D(0), D(1)), (D(1), D(-3)))
        assert SSP.ctrb_rank(ss) == 2

    def test_observability_matrix(self):
        ss = _ss(A_NODE, B, C)
        assert SSP.observability_matrix(ss) == ((D(1), D(0)), (D(0), D(1)))
        assert SSP.obsv_rank(ss) == 2

    def test_rank_loss_is_visible(self):
        dead_b = _ss(A_NODE, ((D(0),), (D(0),)), C)
        assert SSP.ctrb_rank(dead_b) == 0
        assert SSP.controllability_matrix(dead_b) == ((D(0), D(0)), (D(0), D(0)))
        blind_c = _ss(A_NODE, B, ((D(0), D(0)),))
        assert SSP.obsv_rank(blind_c) == 0

    def test_matrices_reject_non_statespace(self):
        with pytest.raises(ControlError):
            SSP.controllability_matrix(42)
        with pytest.raises(ControlError):
            SSP.observability_matrix(42)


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
    def test_statespace_module_no_float(self):
        assert _float_violations(DESIGN_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.classify_eigenvalues is SSP.classify_eigenvalues
        assert CT.controllability_matrix is SSP.controllability_matrix
        assert CT.observability_matrix is SSP.observability_matrix
        assert CT.EigenClassification is SSP.EigenClassification
