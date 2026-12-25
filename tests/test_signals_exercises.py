# SPDX-License-Identifier: MIT
"""Tests del generador sembrado y del corrector determinista de ejercicios (§21)."""

from __future__ import annotations

import pytest

from academic_core.domain.signals.exercise_corrector import grade_exercise
from academic_core.domain.signals.exercise_generator import EXERCISE_FAMILIES, generate_exercise
from academic_core.domain.signals.iir_design import design_butterworth_iir
from academic_core.domain.signals.template import FilterTemplate, FilterType


def test_all_10_families_generate_reproducible_exercises():
    assert len(EXERCISE_FAMILIES) == 10
    for fam, _ in EXERCISE_FAMILIES:
        ex1 = generate_exercise(fam, seed=20260930, level=1)
        ex2 = generate_exercise(fam, seed=20260930, level=1)
        ex3 = generate_exercise(fam, seed=20260931, level=1)
        assert ex1.digest == ex2.digest
        assert ex1.statement == ex2.statement
        assert ex1.verification_seal == "VERIFIED"
        assert len(ex1.hints) == 3
        assert len(ex1.solution_steps) >= 1
        assert ex1.digest != ex3.digest


def test_corrector_accepts_expected_and_diagnoses_common_errors():
    # SS-12 level 1: missing factor 2 diagnostic
    ex = generate_exercise("SS-12", seed=42, level=1)
    assert grade_exercise(ex, ex.expected_answer).passed is True
    rep_err = grade_exercise(ex, ex.expected_answer / 2.0)
    assert rep_err.passed is False
    assert rep_err.diagnosed_error_code == "ERR-A-NO-FACTOR-2"

    # SS-12 level 2: interval containment
    ex_iv = generate_exercise("SS-12", seed=42, level=2)
    mid = 0.5 * (ex_iv.expected_answer[0] + ex_iv.expected_answer[1])
    assert grade_exercise(ex_iv, mid).passed is True
    assert grade_exercise(ex_iv, ex_iv.expected_answer[1] + 50.0).passed is False

    # SS-11 level 1: tuple & missing delay diagnostic
    ex_echo = generate_exercise("SS-11", seed=7, level=1)
    assert grade_exercise(ex_echo, ex_echo.expected_answer).passed is True
    rep_echo_err = grade_exercise(ex_echo, (ex_echo.expected_answer[0], 1))
    assert rep_echo_err.passed is False
    assert rep_echo_err.diagnosed_error_code == "ERR-ECHO-NO-DELAY"

    # String fraction parsing (e.g. "0,5" == "1/2")
    ex_trs = generate_exercise("TRS-3_8", seed=123, level=1)
    assert grade_exercise(ex_trs, str(ex_trs.expected_answer).replace(".", ",")).passed is True


def test_corrector_grades_filter_by_property_and_rejects_invalid():
    ex = generate_exercise("SS-16_17", seed=99, level=3)
    d = ex.data
    tpl = FilterTemplate.from_db(
        FilterType.LOWPASS,
        Fp=d["fp_hz"] / d["fm_hz"],
        Fa=d["fa_hz"] / d["fm_hz"],
        alpha_p_db=d["alpha_p_db"],
        alpha_a_db=d["alpha_a_db"],
        fm_hz=d["fm_hz"],
    )
    valid_filt = design_butterworth_iir(tpl)
    rep_ok = grade_exercise(ex, (valid_filt.b_poly, valid_filt.a_poly))
    assert rep_ok.passed is True

    # Trivial all-pass fails stopband
    rep_bad = grade_exercise(ex, ([1.0], [1.0]))
    assert rep_bad.passed is False
    assert "banda eliminada" in rep_bad.feedback

    # Unstable IIR rejected
    rep_unst = grade_exercise(ex, ([1.0], [1.0, -2.0]))
    assert rep_unst.passed is False
    assert "inestable" in rep_unst.feedback.lower()


@pytest.mark.parametrize("family", [f for f, _ in EXERCISE_FAMILIES])
def test_a_wrong_number_is_never_right(family):
    """Con respuestas pequeñas (0,0025) la tolerancia tenía un suelo de 1 y valía hasta un 0."""
    for level in (1, 2, 3, 4):
        for seed in range(1, 60):
            ex = generate_exercise(family, seed=seed, level=level)
            if ex.answer_kind == "number":
                good = ex.expected_answer
                assert grade_exercise(ex, good).passed
                assert not any(grade_exercise(ex, v).passed for v in (0, good * 1.1, good * 0.9, -good)), ex.statement
