# SPDX-License-Identifier: MIT
"""Premisas mecánicas de docs/labs/SIGNALS_FLOAT_DECIMAL_BOUND.md (teoremas F y V).

La demostración es el documento; aquí se comprueba que el código sigue cumpliendo lo que ella supone: la precisión
y el redondeo del contexto, el rango de exponentes, el número máximo de etapas, la forma sin cancelación de las
funciones usadas, y la aritmética de las cotas (γ_k y el Lema R). Si alguna premisa cambia, esta prueba falla y la
cota deja de estar respaldada.
"""
from __future__ import annotations

import ast
import inspect
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.rf import margins as M
from academic_core.domain.circuits.satcom import noise as N
from academic_core.domain.signals import transmission_lines as TL
from academic_core.domain.signals import trs_noise_link as TNL

U = Fraction(1, 2) * Fraction(1, 10 ** 49)  # ½·10^(1−50)


def gamma(k: int) -> Fraction:
    return k * U / (1 - k * U)


def test_h1_h2_context():
    c = make_context()
    assert c.prec == 50 and c.rounding == ROUND_HALF_EVEN
    assert c.Emax >= 20000 and c.Emin <= -20000  # 64 productos de dobles: |exp| <= 64·309 < 20000


def test_h3_conversions_exact_and_rounded():
    for x in (0.1, 5e-324, 1.7976931348623157e308, -2.5e-300):
        assert Fraction(Decimal(x)) == Fraction(x)  # Decimal(float) exacto
    with localcontext() as ctx:
        ctx.prec = 60
        mid = (Decimal(1.0) + Decimal(1.0000000000000002)) / 2  # punto medio exacto
    assert float(mid) == 1.0  # empate al par
    assert float(Decimal("2e400")) == float("inf")


def test_theorem_f_bound_arithmetic():
    assert N.MAX_FRIIS_FACTOR_STAGES == 64
    eta = gamma(2 * 64 + 1)
    assert eta < Fraction(65, 10 ** 49)
    assert Fraction(1, 2) + 2 ** 54 * eta < Fraction(1, 2) + Fraction(12, 10 ** 31)


def test_theorem_v_bound_arithmetic():
    eta = gamma(11)
    assert eta < Fraction(56, 10 ** 50)
    assert 2 ** 54 * eta < Fraction(1, 10 ** 32)


def _calls(fn) -> set:
    tree = ast.parse(inspect.getsource(fn).lstrip())
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            names.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
    return names


def test_friis_excess_form_has_no_subtraction():
    """Teorema F: en los términos y la suma no hay restas (solo productos, cocientes y sumas de no negativos)."""
    assert "subtract" not in _calls(N.friis_excess_terms)
    src = inspect.getsource(TNL.compute_friis_cascade)
    assert "friis_excess_terms" in inspect.getsource(TNL._canonical_cascade_terms)
    assert " - " not in src.split("terms = _canonical_cascade_terms")[1].split("contribs")[0]
    assert "ctx.prec = 50" in src and "ctx.prec = 50" in inspect.getsource(TNL._canonical_cascade_terms)


def test_vswr_from_load_form_has_no_one_minus_gamma():
    """Teorema V: la VSWR no forma 1 − |Γ|; usa (|z+1| + |z−1|)²/(4x)."""
    calls = _calls(M.vswr_from_load)
    assert "subtract" not in calls and "modulus" in calls and "divide" in calls
    assert "vswr_from_load" in inspect.getsource(TL.load_reflection_summary)


def test_results_do_not_depend_on_the_ambient_decimal_context():
    """H1 is about the 50-digit context; a 5-digit global context must not leak into either theorem."""
    from academic_core.domain.circuits.math import DecimalComplex

    z = DecimalComplex(Decimal(1e-30), Decimal(0.3))
    stages = [TNL.StageNoise("a", 20.0, 0.5), TNL.StageNoise("b", -3.0, 7.0), TNL.StageNoise("c", 30.0, 1.2)]
    ref_v = M.vswr_from_load(z).value
    ref_f = TNL.compute_friis_cascade(stages)
    ref_l = TL.load_reflection_summary(complex(1e-30, 0.3)).vswr
    with localcontext() as amb:
        amb.prec = 5
        assert M.vswr_from_load(z).value == ref_v
        rep = TNL.compute_friis_cascade(stages)
        assert (rep.cascade_noise_factor, rep.cascade_equivalent_temp_k, rep.total_gain_linear) == (
            ref_f.cascade_noise_factor, ref_f.cascade_equivalent_temp_k, ref_f.total_gain_linear)
        assert TL.load_reflection_summary(complex(1e-30, 0.3)).vswr == ref_l
