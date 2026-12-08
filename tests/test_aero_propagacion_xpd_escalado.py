"""AE-A03 escalado de la XPD en frecuencia y polarización: P.618-14 §4.3, ec. (79).

Estado: IMPLEMENTADO Y VERIFICADO SOLO CON IDENTIDADES. El libro de validación
de la UIT (v8.3.0) no trae hoja de §4.3, así que la regla 11 queda pendiente.
Se comprueban: identidad (mismas f y τ), transitividad 1→2→3 = 1→3, inversa
2→1, un caso de cálculo directo con log10 y raíz en float (segunda
transcripción), periodicidad de 90° en τ y el dominio 4-30 GHz.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.propagation import xpd_frequency_polarization_scaling as scale


def test_identidad():
    assert scale(xpd1_db=D("25.3"), f1_ghz=12, tilt1_deg=10, f2_ghz=12, tilt2_deg=10) == D("25.3")


@pytest.mark.parametrize("a, b, c", [((12, 10), (20, 45), (30, 0)), ((4, 0), (30, 30), (11, 80))])
def test_transitividad_e_inversa(a, b, c):
    x12 = scale(xpd1_db=D(30), f1_ghz=a[0], tilt1_deg=a[1], f2_ghz=b[0], tilt2_deg=b[1])
    x23 = scale(xpd1_db=x12, f1_ghz=b[0], tilt1_deg=b[1], f2_ghz=c[0], tilt2_deg=c[1])
    x13 = scale(xpd1_db=D(30), f1_ghz=a[0], tilt1_deg=a[1], f2_ghz=c[0], tilt2_deg=c[1])
    assert abs(x23 - x13) < D("1E-40")
    back = scale(xpd1_db=x12, f1_ghz=b[0], tilt1_deg=b[1], f2_ghz=a[0], tilt2_deg=a[1])
    assert abs(back - 30) < D("1E-40")


def test_segunda_transcripcion_float():
    got = scale(xpd1_db=D(30), f1_ghz=12, tilt1_deg=10, f2_ghz=20, tilt2_deg=45)
    g = lambda t: math.sqrt(1 - 0.484 * (1 + math.cos(math.radians(4 * t))))
    ref = 30 - 20 * math.log10(20 * g(45) / (12 * g(10)))
    assert abs(float(got) - ref) < 1e-12


def test_periodo_90_grados_y_simetria():
    a = scale(xpd1_db=D(30), f1_ghz=12, tilt1_deg=0, f2_ghz=20, tilt2_deg=20)
    b = scale(xpd1_db=D(30), f1_ghz=12, tilt1_deg=90, f2_ghz=20, tilt2_deg=110)
    c = scale(xpd1_db=D(30), f1_ghz=12, tilt1_deg=0, f2_ghz=20, tilt2_deg=-20)
    assert abs(a - b) < D("1E-30") and abs(a - c) < D("1E-30")


def test_mas_frecuencia_menos_xpd():
    assert scale(xpd1_db=D(30), f1_ghz=12, tilt1_deg=45, f2_ghz=24, tilt2_deg=45) < 30


@pytest.mark.parametrize("kw, status", [
    ({"f1_ghz": 3, "f2_ghz": 20}, ControlStatus.UNSUPPORTED),
    ({"f1_ghz": 12, "f2_ghz": 31}, ControlStatus.UNSUPPORTED),
    ({"f1_ghz": 12.0, "f2_ghz": 20}, ControlStatus.INVALID),
])
def test_dominio(kw, status):
    with pytest.raises(ControlError) as e:
        scale(xpd1_db=D(30), tilt1_deg=0, tilt2_deg=0, **kw)
    assert e.value.status is status
