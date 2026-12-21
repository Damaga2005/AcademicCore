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
    assert "ctx.prec = 50" in inspect.getsource(TNL._canonical_cascade_terms)
    # 2026-12-21: the adapter still calls the engine, and returns the certified (correctly rounded) values
    assert "_canonical_cascade_terms(" in src and "_cr_sat.friis_from_db(" in src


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


# ----------------------------------------------------------------------------- Teorema C (2026-12-21)

def test_h6_decimal_transcendentals_are_documented_correctly_rounded():
    """H6: CPython documents exp, ln and log10 of Decimal as correctly rounded with ROUND_HALF_EVEN."""
    for name in ("exp", "ln", "log10"):
        doc = " ".join((getattr(Decimal, name).__doc__ or "").split())
        assert "correctly rounded" in doc and "ROUND_HALF_EVEN" in doc, name


def test_h4_h5_exact_rationals_and_isqrt():
    import math

    for n in (0, 1, 2, 10 ** 40 + 7, (1 << 2000) - 1):
        r = math.isqrt(n)
        assert r * r <= n < (r + 1) * (r + 1)
    assert Fraction(0.1) + Fraction(0.2) != Fraction(0.3)  # exact binary values, no decimal rounding
    assert Fraction(Decimal("1E-400")) == Fraction(1, 10 ** 400)


def test_theorem_c_certifier_only_returns_agreeing_endpoints():
    from academic_core.domain.circuits.certified import correct_rounding as CR
    from academic_core.domain.circuits.certified.rigorous_interval import Iv

    assert CR.PRECISIONS[-1] == 1000 and list(CR.PRECISIONS) == sorted(CR.PRECISIONS)
    src = inspect.getsource(CR.round_interval)
    assert "if a != b:" in src and "return None" in src
    assert CR.round_interval(Iv(1, Fraction(1) + Fraction(1, 2 ** 52))) is None


def test_theorem_c_adapters_return_the_certified_values():
    """The adapters in the table of §6 end in the certified evaluators (the engine is called before)."""
    from academic_core.domain.signals import gaussian_q as GQ
    from academic_core.domain.signals import trs_digital as TD

    expect = {
        TL.calculate_vswr: "_crf.vswr(", TL.calculate_vswr_from_load: "_crf.vswr_from_load(",
        TL.calculate_return_loss_db: "_crf.return_loss_db(", TL.calculate_mismatch_loss_db: "_crf.mismatch_loss_db(",
        TL.calculate_insertion_loss_db: "_crf.insertion_loss_db(", TL.input_impedance_line: "_crf.input_impedance(",
        TL.load_reflection_coefficient: "_crf.reflection(", TL.reflection_at_distance: "_crf.reflection_at_distance(",
        TL.load_reflection_summary: "_crf.vswr_from_load(", TL.calculate_propagation_constant: "_crf.propagation_constant(",
        TNL.compute_free_space_path_loss: "_cr_sat.fspl_db(", TNL.compute_friis_cascade: "_cr_sat.friis_from_db(",
        GQ._q_func_cached: "_cr_comms.q(", TD._rc_cached: "_cr_comms.raised_cosine(",
        TD._rrc_cached: "_cr_comms.root_raised_cosine(", TD.compute_ber: "_cr_comms.ber(",
        TD.ber_square_qam: "_cr_comms.ber_square_qam(", TD.shannon_spectral_efficiency: "_cr_comms.shannon_efficiency(",
        TD.es_n0_db_from_eb_n0: "_cr_comms.db_plus_log10(",
    }
    for fn, call in expect.items():
        src = inspect.getsource(getattr(fn, "__wrapped__", fn))
        assert call in src, (fn.__name__, call)
    assert not hasattr(TL, "UNIT_GAMMA_TOL")  # no tolerance band left
