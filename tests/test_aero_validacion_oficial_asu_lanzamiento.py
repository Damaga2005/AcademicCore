# SPDX-License-Identifier: MIT
"""AE acimut de lanzamiento y tiempo sidéreo para una inclinación dada: ASU MAE 462, lección 9 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9:
Bi-elliptics and Out-of-Plane Maneuvers», diapositiva 19, «Example: Launching into the Ecliptic Plane». Es el mismo
PDF de `test_aero_validacion_oficial_asu_plano.py`, descargado el 2026-12-08 de
<https://control.asu.edu/Classes/MAE462/462Lecture09.pdf> (SHA-256 0fbabc4651f06f7b…).

**Enunciado.** Órbita de aparcamiento en el plano de la eclíptica:
- Ω deseado = 0, i deseada = 23.5°;
- sitio: Kourou, φgc = 5.2°.

Se piden β y θLST: «Find θLST and β!».

**Respuesta impresa.**
- β = 67.05°, 113°;
- θLST = 12.074°, 167.92°.

**Motor.** `problems.acimut_lanzamiento(inclination=, latitude=, raan=)`:
- β₁ = asin(cos i / cos φ) y β₂ = 180° − β₁;
- Δλ desde el problema directo de AS-04;
- θ = Ω + Δλ.

Tolerancia: una unidad del último dígito impreso.

**Discrepancia** (`xfail` estricto): θLST₁ = 12.074°.
- La fuente evalúa cos⁻¹(cos β / sin i) con β ya redondeado a 67.05°, lo que da 12.0742°.
- Con β exacto (67.0507°) se obtiene 12.0815°, que es lo que da el motor.
- Lo comprueba `test_diagnostico_redondeo`.

**Excluido.** La «corrección posígrada» β′ = β + 180° y la viabilidad frente al rango de Kourou [160°, 280°]:
- dependen del convenio de acimut de las tablas del curso, que la propia diapositiva 17 no fija («I am unsure
  whether these tables include this correction»);
- el motor no modela restricciones de rango.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def ej():
    res = P.acimut_lanzamiento(inclination="23.5 deg", latitude="5.2 deg", raan="0 deg")
    assert res.verified
    return res


ROUND = pytest.mark.xfail(strict=True, reason="la fuente usa β redondeado a 67.05° (12.0742° frente a 12.0815°)")

CASES = [
    ("beta_1", lambda x: x.azimuths_deg[0], "67.05"),
    ("beta_2", lambda x: x.azimuths_deg[1], "113"),
    pytest.param("thetaLST_1", lambda x: x.local_sidereal_deg[0], "12.074", marks=ROUND, id="thetaLST_1"),
    ("thetaLST_2", lambda x: x.local_sidereal_deg[1], "167.92"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_asu_lanzamiento(cid, get, official):
    v = D(get(ej()))
    assert (v - D(official)).copy_abs() <= _tol(official), (cid, v, official)


def test_diagnostico_redondeo():
    """Con β = 67.05° (redondeado) sale la cifra impresa; con el β exacto, la del motor."""
    src = math.degrees(math.acos(math.cos(math.radians(67.05)) / math.sin(math.radians(23.5))))
    assert abs(src - 12.074) < 5e-4
    assert abs(float(ej().local_sidereal_deg[0]) - 12.0815) < 5e-4


def test_recuento():
    assert len(CASES) == 4 and sum(_is_param(c) for c in CASES) == 1
