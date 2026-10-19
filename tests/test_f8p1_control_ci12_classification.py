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
# CI-CT-12: plano de fases y matriz de lazo cerrado
# --------------------------------------------------------------------------

class TestPhasePortrait:
    def test_node_trajectory_decays(self):
        ss = _ss(A_NODE, B, C)
        retrato = SSP.phase_portrait(ss, t_end=D("8"), steps=200)
        assert retrato.kind == "nodo"
        assert len(retrato.trajectories) == 4
        inicio = retrato.trajectories[0][0]
        final = retrato.trajectories[0][-1]
        norma_inicio = inicio[0] ** 2 + inicio[1] ** 2
        norma_final = final[0] ** 2 + final[1] ** 2
        assert norma_final < norma_inicio / 10000

    def test_centre_keeps_the_radius(self):
        ss = _ss(A_CENTRE, B, C)
        retrato = SSP.phase_portrait(ss, t_end=D("6"), steps=200)
        assert retrato.kind == "centro"
        radio2 = [(x ** 2 + y ** 2) for (x, y) in retrato.trajectories[0]]
        for valor in radio2:
            assert abs(valor - radio2[0]) < D("1e-6")

    def test_saddle_is_reported_as_diverging(self):
        ss = _ss(A_SADDLE, B, C)
        retrato = SSP.phase_portrait(ss, t_end=D("30"), steps=200)
        assert retrato.kind == "silla"
        assert "divergencia" in retrato.detail

    def test_rejects_three_states(self):
        ss = SSP.make_statespace(
            ((D(0), D(1), D(0)), (D(0), D(0), D(1)), (D(-1), D(-2), D(-3))),
            ((D(0),), (D(0),), (D(1),)),
            ((D(1), D(0), D(0)),),
            ((D(0),),),
        )
        with pytest.raises(ControlError) as exc:
            SSP.phase_portrait(ss)
        assert exc.value.status == ControlStatus.INVALID

    def test_rejects_bad_steps(self):
        with pytest.raises(ControlError):
            SSP.phase_portrait(_ss(A_NODE, B, C), steps=0)

    def test_to_dict(self):
        data = SSP.phase_portrait(_ss(A_NODE, B, C), t_end=D("2"), steps=20).to_dict()
        assert data["kind"] == "nodo"
        assert len(data["trajectories"]) == 4
        assert len(data["trajectories"][0]) == 21


class TestClosedLoopMatrix:
    def test_closed_loop_matrix(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        b = ((D(0),), (D(1),))
        assert SSP.closed_loop_matrix(a, b, (D(2), D(3))) == (
            (D(0), D(1)), (D(-4), D(-6)))

    def test_rejects_wrong_sizes(self):
        with pytest.raises(ControlError):
            SSP.closed_loop_matrix(((D(0), D(1)), (D(-2), D(-3))),
                                   ((D(0),), (D(1),)), (D(2),))
        with pytest.raises(ControlError):
            SSP.closed_loop_matrix(((D(0), D(1)), (D(-2), D(-3))),
                                   ((D(0), D(1)),), (D(2), D(3)))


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
        assert CT.phase_portrait is SSP.phase_portrait
        assert CT.PhasePortrait is SSP.PhasePortrait
        assert CT.closed_loop_matrix is SSP.closed_loop_matrix
