"""F8-P1 CI-CT-05: root locus with the Evans rules explained one by one.

Spec 13.3.5. Every expected value is an exact ``Decimal`` (analytical
reference ``-1 +/- 1/sqrt(3)`` for the breakaway roots, ``sqrt(2)`` and
``6`` for the jw crossing, ``60/180/300`` deg with centroid ``-1`` for
the asymptotes). No ``float`` appears anywhere: small ``Decimal``
tolerances cover the DK/bisection rounding only.
"""

from __future__ import annotations

import dataclasses
from decimal import ROUND_HALF_UP, Decimal

import pytest

from academic_core.domain.engineering.control import locus as LOC
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.math import DecimalComplex, make_context
from academic_core.domain.engineering.math.trig import decimal_pi

CTX = make_context()
PI = decimal_pi(CTX)


def D(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def rel(actual: Decimal, ref: Decimal) -> Decimal:
    denom = ref.copy_abs()
    if denom == 0:
        denom = Decimal(1)
    return (actual - ref).copy_abs() / denom


def rules(res) -> list:
    return [s.regla for s in res.steps]


def step(res, name):
    matches = [s for s in res.steps if s.regla == name]
    assert len(matches) == 1, (name, [s.regla for s in res.steps])
    return matches[0]


def norm180(deg: Decimal) -> Decimal:
    turns = CTX.divide(deg, D(360)).to_integral_value(rounding=ROUND_HALF_UP)
    deg = CTX.subtract(deg, CTX.multiply(turns, D(360)))
    if deg <= D(-180):
        deg = CTX.add(deg, D(360))
    return deg


def arg_deg(z: DecimalComplex) -> Decimal:
    if z.is_zero_exact():
        return D(0)
    return CTX.divide(CTX.multiply(z.phase(), D(180)), PI)


def departure_ref(zpk, pole: DecimalComplex) -> Decimal:
    """Independent departure formula: 180 + sum(zeros) - sum(other poles)."""
    total = D(180)
    for zero in zpk.zeros:
        diff = pole - zero
        if not diff.is_zero_exact():
            total = CTX.add(total, arg_deg(diff))
    for other in zpk.poles:
        diff = pole - other
        if not diff.is_zero_exact():
            total = CTX.subtract(total, arg_deg(diff))
    return norm180(total)


def arrival_ref(zpk, zero: DecimalComplex) -> Decimal:
    """Independent arrival formula: 180 + sum(poles) - sum(other zeros)."""
    total = D(180)
    for pole in zpk.poles:
        diff = zero - pole
        if not diff.is_zero_exact():
            total = CTX.add(total, arg_deg(diff))
    for other in zpk.zeros:
        diff = zero - other
        if not diff.is_zero_exact():
            total = CTX.subtract(total, arg_deg(diff))
    return norm180(total)


# Analytical golden roots of 3 s^2 + 6 s + 2 = 0: s = -1 +/- 1/sqrt(3).
INV_SQRT3 = CTX.divide(D(1), CTX.sqrt(D(3)))
S_VALID = CTX.add(D(-1), INV_SQRT3)
S_INVALID = CTX.subtract(D(-1), INV_SQRT3)
K_VALID = CTX.minus(
    CTX.multiply(CTX.multiply(S_VALID, CTX.add(S_VALID, D(1))),
                 CTX.add(S_VALID, D(2))))


# --------------------------------------------------------------------------
# Golden narrative: L = K / (s (s+1) (s+2))  (spec 13.3.5 / 13.10.4)
# --------------------------------------------------------------------------

class TestGoldenSteps:
    def _res(self):
        return LOC.locus_steps(TF_of((1,), (1, 3, 2, 0)))

    def test_rules_and_status(self):
        res = self._res()
        assert res.n_polos == 3 and res.m_ceros == 0
        assert res.status == ControlStatus.COMPLETED
        assert rules(res) == ["ramas", "simetria", "eje_real", "asintotas",
                              "ruptura", "cruce_jw", "modulo"]
        assert all(s.status == ControlStatus.COMPLETED for s in res.steps)
        assert isinstance(res.steps, tuple)

    def test_ramas_three(self):
        res = self._res()
        ramas = step(res, "ramas")
        assert ramas.datos["n_polos"] == 3
        assert len(ramas.datos["polos"]) == 3

    def test_eje_real_segments(self):
        res = self._res()
        segs = step(res, "eje_real").datos["segmentos"]
        assert len(segs) == 2
        assert segs[0][0] == "-inf"
        assert rel(D(segs[0][1]), D(-2)) < D("1e-9")
        assert rel(D(segs[1][0]), D(-1)) < D("1e-9")
        assert rel(D(segs[1][1]), D(0)) < D("1e-9")

    def test_asintotas_60_180_300_centroid_minus_1(self):
        res = self._res()
        a = step(res, "asintotas")
        assert a.datos["n_minus_m"] == 3
        angs = sorted(D(x) for x in a.datos["angulos_deg"])
        assert angs == [D(60), D(180), D(300)]
        assert rel(D(a.datos["centroide_re"]), D(-1)) < D("1e-12")
        assert rel(D(a.datos["centroide_im"]), D(0)) < D("1e-12")

    def test_ruptura_valid_and_rejected(self):
        res = self._res()
        cands = step(res, "ruptura").datos["candidatos"]
        valids = [c for c in cands if c[2]]
        rejected = [c for c in cands if not c[2]]
        assert len(valids) == 1 and len(rejected) == 1
        s_ok, k_ok, _ = valids[0]
        assert rel(D(s_ok), S_VALID) < D("1e-12")
        assert rel(D(k_ok), K_VALID) < D("1e-12")
        # Rounded golden values: -0.4226 (valid) and a K of ~0.385.
        assert D(s_ok).quantize(D("0.0001")) == D("-0.4226")
        assert D(k_ok).quantize(D("0.0001")) == D("0.3849")
        # The rejected root -1.577 is not on the locus (K < 0, even parity).
        s_no, _k_no, _ = rejected[0]
        assert rel(D(s_no), S_INVALID) < D("1e-12")
        assert D(s_no).quantize(D("0.0001")) == D("-1.5774")

    def test_cruce_jw_sqrt2_K6(self):
        res = self._res()
        cruces = step(res, "cruce_jw").datos["cruces"]
        assert len(cruces) == 1
        omega, gain = cruces[0]
        assert rel(D(omega), CTX.sqrt(D(2))) < D("1e-9")
        assert rel(D(gain), D(6)) < D("1e-9")

    def test_modulo_cross_checks_ruptura(self):
        res = self._res()
        mod = step(res, "modulo")
        assert mod.datos["fuente"] == "ruptura"
        assert rel(D(mod.datos["s_re"]), S_VALID) < D("1e-12")
        assert rel(D(mod.datos["K"]), K_VALID) < D("1e-12")


# --------------------------------------------------------------------------
# Honest handling of the n = m case: no asymptote rule
# --------------------------------------------------------------------------

class TestNoAsymptotes:
    def test_n_equals_m_declares_or_omits_asymptotes(self):
        res = LOC.locus_steps(TF_of((1, 3, 2), (1, 5, 6)))  # n = m = 2
        assert res.n_polos == res.m_ceros == 2
        names = rules(res)
        if "asintotas" in names:
            a = step(res, "asintotas")
            assert a.datos["n_minus_m"] == 0
            assert tuple(a.datos["angulos_deg"]) == ()
            assert "no" in a.texto.lower()
        else:
            # Omitted honestly: the rule does not apply when n == m.
            assert "asintotas" not in names
        # The remaining rules are still narrated in order.
        assert names[0] == "ramas"
        assert "ruptura" in names and "cruce_jw" in names and "modulo" in names


# --------------------------------------------------------------------------
# Complex singularities: departure / arrival angles
# --------------------------------------------------------------------------

class TestComplexSingularities:
    def test_complex_zero_adds_salida(self):
        loop = TF_of((1, 2, 5), (1, 3, 2, 0))  # zeros -1 +/- 2j
        res = LOC.locus_steps(loop)
        assert "salida" in rules(res)
        assert rules(res) == ["ramas", "simetria", "eje_real", "asintotas",
                              "ruptura", "salida", "cruce_jw", "modulo"]
        salida = step(res, "salida")
        llegadas = salida.datos["llegadas"]
        assert len(llegadas) == 2
        zpk = TF.tf_to_zpk(loop)
        for re_str, im_str, ang_str in llegadas:
            z = DecimalComplex(D(re_str), D(im_str))
            assert (norm180(D(ang_str)) - arrival_ref(zpk, z)).copy_abs() < D("1e-12")

    def test_complex_pole_adds_salida_departure(self):
        loop = TF_of((1,), (1, 2, 2, 0))  # poles 0, -1 +/- j
        res = LOC.locus_steps(loop)
        assert "salida" in rules(res)
        salida = step(res, "salida")
        salidas = salida.datos["salidas"]
        assert len(salidas) == 2
        zpk = TF.tf_to_zpk(loop)
        got = []
        for re_str, im_str, ang_str in salidas:
            pole = DecimalComplex(D(re_str), D(im_str))
            assert (norm180(D(ang_str)) - departure_ref(zpk, pole)).copy_abs() < D("1e-12")
            got.append(norm180(D(ang_str)))
        got_sorted = sorted(got)
        assert (got_sorted[0] - D(-45)).copy_abs() < D("1e-9")
        assert (got_sorted[1] - D(45)).copy_abs() < D("1e-9")


# --------------------------------------------------------------------------
# Terminal states: bad input and rules that cannot be produced
# --------------------------------------------------------------------------

class TestStatus:
    def test_bad_input_invalid(self):
        with pytest.raises(ControlError) as exc:
            LOC.locus_steps("not a tf")
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc2:
            LOC.locus_steps(True)
        assert exc2.value.status == ControlStatus.INVALID

    def test_unsupported_declared_not_omitted(self):
        # L = 2 (constant): D'N - D N' is identically zero -> degenerate.
        res = LOC.locus_steps(TF_of((2, 2), (1, 1)))
        assert res.status == ControlStatus.COMPLETED_WITH_FAILURES
        ruptura = step(res, "ruptura")
        assert ruptura.status == ControlStatus.UNSUPPORTED
        assert "ruptura" in res.detail
        # The rule is still present in the ordered narrative.
        assert "ruptura" in rules(res)

    def test_no_crossing_is_a_declared_negative(self):
        res = LOC.locus_steps(TF_of((1,), (1, 1)))  # first order, no jw crossing
        cruce = step(res, "cruce_jw")
        assert cruce.status == ControlStatus.COMPLETED
        assert cruce.datos["cruces"] == ()
        assert "no" in cruce.texto.lower()

    def test_steps_are_frozen_dataclasses(self):
        assert dataclasses.is_dataclass(LOC.LocusStep)
        assert dataclasses.is_dataclass(LOC.LocusSteps)
        res = LOC.locus_steps(TF_of((1,), (1, 3, 2, 0)))
        with pytest.raises(dataclasses.FrozenInstanceError):
            res.steps[0].regla = "otro"  # type: ignore[misc]
