# SPDX-License-Identifier: MIT
"""∮ f(z) dz con senos, tangentes y exponenciales en el denominador: lo esperado, por el teorema de los residuos a mano."""

import math

import pytest

from academic_core.application.math_solver import solve

PI = math.pi


@pytest.mark.parametrize("f, radio, centro, imaginaria", [
    ("tan(z)", 2, "0", -4 * PI), ("tan(z)", 5, "0", -8 * PI), ("cot(z)", 1, "0", 2 * PI), ("1/sin(z)", 4, "0", -2 * PI), ("1/(exp(z)-1)", 7, "0", 6 * PI),
    ("1/(exp(z)+1)", 4, "0", -4 * PI), ("1/(exp(z)-2)", 1, "0", PI), ("1/(exp(z)-2)", 7, "0", 3 * PI), ("z*exp(1/z)", 1, "0", PI), ("exp(1/z)", "1/2", "0", 2 * PI),
    ("1/(z^2*sin(z))", 1, "0", PI / 3), ("1/sinh(z)", 4, "0", -2 * PI), ("tan(pi*z)", 1, "0", -4), ("exp(z)/sin(z)", 4, "0", 2 * PI * (1 - math.exp(PI) - math.exp(-PI))),
    ("1/(z*(exp(z)-1))", 1, "0", -PI), ("sin(z)/z", 1, "0", 0), ("tan(z)", 1, "pi/2", -2 * PI), ("1/(exp(2*z)-1)", 4, "0", 3 * PI), ("z/sin(z)^2", 4, "0", 6 * PI)])
def test_integral(f, radio, centro, imaginaria):
    r = solve("integral_contorno", {"expr": f, "radio": radio, "centro": centro})
    assert r.seal["id"] == "ok"
    visto = r.approx.replace("−", "-").replace(",", ".")
    if not imaginaria:
        assert r.rows[0]["text"] == "0"
    else:
        assert visto.endswith(" i") and float(visto[:-2]) == pytest.approx(imaginaria, rel=1e-8)


def test_escrito_sin_parentesis_de_mas():
    assert solve("integral_contorno", {"expr": "tan(z)", "radio": 2, "centro": "0"}).rows[0]["text"] == "-4·π·i"


@pytest.mark.parametrize("f, radio", [("tan(z)", "pi/2"), ("1/(sin(z)+2)", 1), ("ln(z)", 1), ("1/(z^2-1)*sin(1/z)", 2)])
def test_lo_que_no_se_sabe_no_se_contesta(f, radio):
    with pytest.raises(Exception, match="SINGULARITY_ON_CONTOUR|UNSUPPORTED"):
        solve("integral_contorno", {"expr": f, "radio": radio, "centro": "0"})
