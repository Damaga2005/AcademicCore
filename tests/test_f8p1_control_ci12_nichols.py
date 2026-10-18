"""F8-P1 CI-CT-06/07: Nichols chart.

Spec 13.3.6. Reads ``margins.nichols``.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import margins as MAR
from academic_core.domain.engineering.control import stability as STAB
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

EPS = Decimal("1e-30")


def D(value):
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def golden(k):
    return TF_of((k,), (1, 3, 2, 0))


class TestNicholsGolden:
    def test_curve_nonempty_and_critical_point(self):
        loop = golden(1)
        rep = MAR.nichols(loop)
        assert rep.status == ControlStatus.COMPLETED
        assert isinstance(rep.curva, tuple)
        assert len(rep.curva) > 0
        for pt in rep.curva:
            assert isinstance(pt, tuple) and len(pt) == 2
            assert all(isinstance(x, str) for x in pt)
        assert rep.critico == ("-180", "0")

    def test_estable_and_margins(self):
        loop = golden(1)
        rep = MAR.nichols(loop)
        assert rep.estable is True
        m = rep.margenes
        assert m.gain_margin_db != ""
        # gain margin ~6 -> ~15.56 dB
        assert abs(D(m.gain_margin) - Decimal(6)) < Decimal("1e-6")
        assert abs(D(m.omega_pc) - Decimal("1.41421356")) < Decimal("1e-6")

    def test_m_circles(self):
        loop = golden(1)
        rep = MAR.nichols(loop)
        assert len(rep.m_circulos) == len(rep.m_valores)
        for c in rep.m_circulos:
            assert isinstance(c, tuple)
            assert len(c) > 0

    def test_n_circles(self):
        loop = golden(1)
        rep = MAR.nichols(loop)
        assert len(rep.n_circulos) == len(rep.n_valores)
        for c in rep.n_circulos:
            assert isinstance(c, tuple)
            assert len(c) > 0

    def test_unstable_high_gain(self):
        loop = golden(10)
        rep = MAR.nichols(loop)
        assert rep.estable is False

    def test_custom_sweep(self):
        loop = golden(1)
        rep = MAR.nichols(loop, desde=D("0.1"), hasta=D("10"), por_decada=6)
        assert len(rep.curva) > 0
        assert rep.status == ControlStatus.COMPLETED

    def test_custom_circles(self):
        loop = golden(1)
        rep = MAR.nichols(loop, m_valores=(D("0.25"), D("1.0")), n_valores=(D("-45"), D("45")))
        assert len(rep.m_circulos) == 2
        assert len(rep.n_circulos) == 2
        assert rep.m_valores == ("0.25", "1.0")
        assert rep.n_valores == ("-45", "45")


class TestNicholsBadInput:
    def test_bad_loop(self):
        with pytest.raises(ControlError) as exc:
            MAR.nichols("not a TF")
        assert exc.value.status == ControlStatus.INVALID

    def test_bad_desde(self):
        loop = golden(1)
        for bad in (D(0), D(-1), True, "bad"):
            with pytest.raises(ControlError) as exc:
                MAR.nichols(loop, desde=bad)
            assert exc.value.status == ControlStatus.INVALID, bad

    def test_bad_hasta(self):
        loop = golden(1)
        for bad in (D(0),):
            with pytest.raises(ControlError) as exc:
                MAR.nichols(loop, hasta=bad)
            assert exc.value.status == ControlStatus.INVALID

    def test_bad_por_decada(self):
        loop = golden(1)
        for bad in (0, True, 1.5):
            with pytest.raises(ControlError) as exc:
                MAR.nichols(loop, por_decada=bad)
            assert exc.value.status == ControlStatus.INVALID, bad

    def test_bad_m_valores(self):
        loop = golden(1)
        with pytest.raises(ControlError):
            MAR.nichols(loop, m_valores="abc")

    def test_bad_n_valores(self):
        loop = golden(1)
        with pytest.raises(ControlError):
            MAR.nichols(loop, n_valores=5)


class TestNicholsExactness:
    def test_no_float(self):
        path = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "engineering" / "control" / "margins.py"
        text = path.read_text(encoding="utf-8")
        assert "float(" not in text
        tree = ast.parse(text)
        floats = [n.value for n in ast.walk(tree)
                  if isinstance(n, ast.Constant) and isinstance(n.value, float)]
        assert not floats, floats

    def test_report_types(self):
        rep = MAR.nichols(golden(1))
        assert isinstance(rep.curva, tuple)
        assert isinstance(rep.m_circulos, tuple)
        assert isinstance(rep.n_circulos, tuple)
        assert isinstance(rep.m_valores, tuple)
        assert isinstance(rep.n_valores, tuple)
        assert isinstance(rep.critico, tuple)
        assert isinstance(rep.margenes, MAR.MarginsReport)
        assert isinstance(rep.estable, bool)
        assert isinstance(rep.status, ControlStatus)
        assert isinstance(rep.detail, str)
        for row in rep.m_circulos + rep.n_circulos:
            for pt in row:
                assert isinstance(pt, tuple)
                assert all(isinstance(x, str) for x in pt)
