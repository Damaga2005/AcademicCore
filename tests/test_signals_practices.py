# SPDX-License-Identifier: MIT
"""Tests de prácticas P0–P11, verificador de dimensiones P0, código MATLAB e informes (§18)."""

from __future__ import annotations

import pytest

from academic_core.domain.signals.practices_guide import (
    PRACTICE_IDS,
    generate_practice_matlab_script,
    get_practice_guide,
    render_practice_report_html,
    render_practice_report_markdown,
    sanitize_matlab_filename,
    verify_matlab_dimension_op,
)


def test_all_12_practices_present_and_p3_p8_honestly_reserved():
    assert len(PRACTICE_IDS) == 12
    for pid in PRACTICE_IDS:
        g = get_practice_guide(pid)
        if pid in ("P3", "P8"):
            assert g.status == "RESERVADA"
            assert g.steps == ()
        else:
            assert g.status == "DISPONIBLE"
            assert len(g.steps) >= 1


def test_p0_matrix_dimension_verifier():
    # Valid matrix multiply (1x3) * (3x1) -> (1x1)
    r1 = verify_matlab_dimension_op("*", (1, 3), (3, 1), expression="a*b")
    assert r1.valid is True and r1.result_shape == (1, 1)

    # Invalid matrix multiply (1x3) * (1x3)
    r2 = verify_matlab_dimension_op("*", (1, 3), (1, 3), expression="a*a")
    assert r2.valid is False and r2.result_shape is None

    # Transpose (1x3)' -> (3x1), then elementwise .* (3x1)
    r3 = verify_matlab_dimension_op("'", (1, 3), expression="a'")
    assert r3.valid is True and r3.result_shape == (3, 1)
    r4 = verify_matlab_dimension_op(".*", (3, 1), (3, 1), expression="a'.*b")
    assert r4.valid is True and r4.result_shape == (3, 1)

    # Right division C/a (3x3)/(1x3) -> (3x1)
    r5 = verify_matlab_dimension_op("/", (3, 3), (1, 3), expression="C/a")
    assert r5.valid is True and r5.result_shape == (3, 1)

    # Left division A\b (3x3)\(3x1) -> (3x1)
    r6 = verify_matlab_dimension_op("\\", (3, 3), (3, 1), expression="A\\b")
    assert r6.valid is True and r6.result_shape == (3, 1)

    # Matrix power requires square matrix
    assert verify_matlab_dimension_op("^", (2, 3), (1, 1)).valid is False
    assert verify_matlab_dimension_op("^", (3, 3), (1, 1)).valid is True


def test_matlab_filename_and_practice_report_generation():
    assert sanitize_matlab_filename("D.M.", "pràctica_9_dft") == "d_m_practica_9_dft.m"
    fname, code = generate_practice_matlab_script("P9", author="D. M.", initials="dm", date_str="2026-12-23")
    assert fname == "dm_p9_dft.m"
    assert "Apartado 1-6" in code and "fft" in code

    md = render_practice_report_markdown(
        "P10", authors=["Alumno 1", "Alumno 2"], group="G12", date_str="2026-12-23",
        observations={"1": "dp=0.05750"}, conclusions="Hamming cumple con L=121.",
    )
    assert "# Informe de práctica P10" in md and "Alumno 1, Alumno 2" in md and "dp=0.05750" in md

    html_doc = render_practice_report_html(
        "P10", authors=["Alumno 1"], group="G12", date_str="2026-12-23",
        conclusions="OK",
    )
    assert "<h1>Informe de práctica P10" in html_doc
