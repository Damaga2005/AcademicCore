"""F8-P1 CI-CT-11: descomposición de Kalman (spec 13.3.8).

Golden checks:
    * sistema controlable y observable -> todo el estado es «co»;
    * salida muda (``C = 0``) -> todo el estado es «cu» (controlable, no
      observable) y ``C' = 0``;
    * entrada muda (``B = 0``) -> todo el estado es «uo» y ``B' = 0``;
    * el sistema transformado es semejante al original (mismos autovalores).

Exacto (``Fraction``/``Decimal``); no ``float`` en ninguna parte.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.control import kalman as KM
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.statespace import (
    make_statespace,
    ss_eigenvalues,
)

D = Decimal
KALMAN_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                 / "domain" / "circuits" / "control" / "kalman.py")


def _ss(a, b, c):
    return make_statespace(a, b, c, ((D(0),),))


def _eig_reales(matriz):
    ss = make_statespace(matriz, ((D(0),), (D(0),)), ((D(1), D(0)),), ((D(0),),))
    return sorted((z.re for z in ss_eigenvalues(ss)), key=lambda v: v)


# --------------------------------------------------------------------------
# CI-CT-11: subespacios
# --------------------------------------------------------------------------

class TestKalmanSubspaces:
    def test_controllable_and_observable(self):
        res = KM.kalman_decomposition(_ss(((D(0), D(1)), (D(-2), D(-3))),
                                          ((D(0),), (D(1),)),
                                          ((D(1), D(0)),)))
        assert res.dimensions() == {"co": 2, "cu": 0, "uo": 0, "uu": 0}
        assert res.status == ControlStatus.COMPLETED

    def test_unobservable_mode(self):
        # C = 0: el estado es controlable pero no observable.
        res = KM.kalman_decomposition(_ss(((D(0), D(1)), (D(0), D(0))),
                                          ((D(0),), (D(1),)),
                                          ((D(0), D(0)),)))
        assert res.dimensions() == {"co": 0, "cu": 2, "uo": 0, "uu": 0}
        assert res.c == ((D(0), D(0)),)

    def test_uncontrollable_mode(self):
        # B = 0: el estado es observable pero no controlable.
        res = KM.kalman_decomposition(_ss(((D(0), D(1)), (D(0), D(0))),
                                          ((D(0),), (D(0),)),
                                          ((D(1), D(0)),)))
        assert res.dimensions() == {"co": 0, "cu": 0, "uo": 2, "uu": 0}
        assert res.b == ((D(0),), (D(0),))

    def test_neither(self):
        res = KM.kalman_decomposition(_ss(((D(0), D(1)), (D(0), D(0))),
                                          ((D(0),), (D(0),)),
                                          ((D(0), D(0)),)))
        assert res.dimensions() == {"co": 0, "cu": 0, "uo": 0, "uu": 2}

    def test_mixed_case(self):
        # A = diag-ish: un modo controlable-observable y otro no controlable.
        res = KM.kalman_decomposition(_ss(((D(0), D(0)), (D(0), D(-1))),
                                          ((D(0),), (D(1),)),
                                          ((D(1), D(0)),)))
        dims = res.dimensions()
        assert dims["co"] + dims["cu"] == 1        # un solo modo controlable
        assert dims["co"] + dims["uo"] == 1        # un solo modo observable
        assert sum(dims.values()) == 2


    def test_bases_that_are_not_lined_up(self):
        # Antes: «the Kalman basis is not complete». Todo se ve y solo x1 se controla.
        res = KM.kalman_decomposition(_ss(((D(1), D(1)), (D(0), D(-2))),
                                          ((D(1),), (D(0),)),
                                          ((D(1), D(1)),)))
        assert res.dimensions() == {"co": 1, "cu": 0, "uo": 1, "uu": 0}

    def test_the_four_parts_mixed_by_a_change_of_basis(self):
        """diag(−1, −2, −3, −4) con las cuatro partes, mezclado con una T entera: deben volver las mismas."""
        modos, bs, cs = (-1, -2, -3, -4), (1, 1, 0, 0), (1, 0, 1, 0)       # co, cu, uo, uu
        t = ((1, 1, 0, 2), (0, 1, 1, 0), (0, 0, 1, 1), (0, 0, 0, 1))
        inversa = ((1, -1, 1, -3), (0, 1, -1, 1), (0, 0, 1, -1), (0, 0, 0, 1))
        assert all(sum(t[i][k] * inversa[k][j] for k in range(4)) == (i == j) for i in range(4) for j in range(4))
        a = tuple(tuple(D(sum(t[i][k] * modos[k] * inversa[k][j] for k in range(4))) for j in range(4)) for i in range(4))
        b = tuple((D(sum(t[i][k] * bs[k] for k in range(4))),) for i in range(4))
        c = (tuple(D(sum(cs[k] * inversa[k][j] for k in range(4))) for j in range(4)),)
        ss = _ss(a, b, c)
        res = KM.kalman_decomposition(ss)
        assert res.dimensions() == {"co": 1, "cu": 1, "uo": 1, "uu": 1}
        assert [res.a[i][i] for i in range(4)] == [D(v) for v in modos]
        assert res.b[2] == res.b[3] == (D(0),) and res.c[0][1] == res.c[0][3] == D(0)
        # ceros de la forma: lo controlable no sale de sí, y lo que no se ve tampoco
        assert all(res.a[i][j] == 0 for i, j in ((1 + 1, 0), (3, 0), (2, 1), (3, 1), (0, 1), (0, 3), (2, 3)))
        ocultos = KM.hidden_modes(ss)
        assert ocultos.polynomial == (D(1), D(6), D(8)) and ocultos.detectable       # (s + 2)(s + 4)

    def test_hidden_mode_in_a_corner(self):
        # Antes se recortaba A a sus primeras filas: aquí daba s − 5 en vez de s + 3.
        ocultos = KM.hidden_modes(_ss(((D(5), D(0)), (D(0), D(-3))), ((D(1),), (D(1),)), ((D(1), D(0)),)))
        assert ocultos.polynomial == (D(1), D(3)) and ocultos.detectable and ocultos.dimension == 1


# --------------------------------------------------------------------------
# CI-CT-11: el sistema transformado
# --------------------------------------------------------------------------

class TestKalmanForm:
    def test_transformed_model_is_similar(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        res = KM.kalman_decomposition(_ss(a, ((D(0),), (D(1),)), ((D(1), D(0)),)))
        antes = _eig_reales(a)
        despues = _eig_reales(res.a)
        for valor in antes:
            assert any(abs(valor - otro) < D("1e-20") for otro in despues)

    def test_transformed_model_keeps_the_io_behaviour(self):
        # y = C x con x' = A x + B u: el modelo transformado responde igual.
        a = ((D(0), D(1)), (D(-2), D(-3)))
        b = ((D(0),), (D(1),))
        c = ((D(1), D(0)),)
        res = KM.kalman_decomposition(_ss(a, b, c))
        t = res.transform
        # T·A' = A·T (A' semejante a A) y C' = C·T (misma salida).
        for i in range(2):
            for j in range(2):
                izquierda = sum(t[i][k] * res.a[k][j] for k in range(2))
                derecha = sum(a[i][k] * t[k][j] for k in range(2))
                assert abs(izquierda - derecha) < D("1e-30")
        for j in range(2):
            esperado = sum(c[0][k] * t[k][j] for k in range(2))
            assert abs(res.c[0][j] - esperado) < D("1e-30")

    def test_to_dict(self):
        res = KM.kalman_decomposition(_ss(((D(0), D(1)), (D(0), D(0))),
                                          ((D(0),), (D(1),)),
                                          ((D(1), D(0)),)))
        data = res.to_dict()
        assert data["status"] == ControlStatus.COMPLETED.value
        assert len(data["transform"]) == 2

    def test_rejects_non_statespace(self):
        with pytest.raises(ControlError) as exc:
            KM.kalman_decomposition("nope")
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
    def test_kalman_module_no_float(self):
        assert _float_violations(KALMAN_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.circuits.control as CT
        assert CT.kalman_decomposition is KM.kalman_decomposition
        assert CT.KalmanDecomposition is KM.KalmanDecomposition
