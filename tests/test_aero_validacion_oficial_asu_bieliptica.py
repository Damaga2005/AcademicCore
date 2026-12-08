# SPDX-License-Identifier: MIT
"""AE bielíptica en unidades canónicas: ejemplo resuelto de ASU MAE 462, lección 9 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9:
Bi-elliptics and Out-of-Plane Maneuvers», «Numerical Example» (bielíptica), con la solución impresa. Descargada
el 2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture09.pdf>.

**Enunciado transcrito.** Órbita circular de aparcamiento a 191 km de altitud. Se quiere una órbita final a
376 310 km. La solución elige la bielíptica con radio de transferencia r* = 80 ER (dato de diseño de la solución, se
transcribe tal cual). Unidades canónicas del curso (lección 6): 1 ER = 6378.14 km y 1 TU = 806.8 s.

**Motor.** ``problems.transferencia_bieliptica`` en modo canónico (nuevo): DU = radio del cuerpo, altitudes en km y
r* en DU. Da a1, a2, las velocidades de cada elipse, Δv1, Δv2, Δv3 con signo, el total en DU/TU y en km/s, y el
tiempo en TU, horas y días. La comparación con Hohmann (4.0 km/s) se hace con ``problems.hohmann_alrededor`` en SI,
con μ = 398 600 km³/s². La fuente no imprime μ en SI en este ejemplo; es el valor que usa el curso (lecciones 10 y 11).

**Tolerancia:** una unidad del último dígito impreso. Coinciden los 19 valores; no hay ``xfail``, excluidos ni
no soportados.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def bi():
    return P.transferencia_bieliptica(mu="1 DU^3/TU^2", body_radius="6378.14 km", altitude_1="191 km",
                                      altitude_2="376310 km", rb="80 DU", time_unit="806.8 s")


def hoh():
    return P.hohmann_alrededor(mu="398600 km^3/s^2", body_radius="6378.14 km", altitude_1="191 km",
                               altitude_2="376310 km")


CASES = [
    ("ri", bi, lambda x: x.r1_m, "1.03"),
    ("rf", bi, lambda x: x.r2_m, "60"),
    ("a1", bi, lambda x: x.a1_m, "40.5"),
    ("vi", bi, lambda x: x.v_circ_1, ".985"),
    ("v1p", bi, lambda x: x.v1_r1, "1.385"),
    ("v1a", bi, lambda x: x.v1_rb, ".0178"),
    ("dv1", bi, lambda x: x.dv1_m_s, ".4"),
    ("a2", bi, lambda x: x.a2_m, "70"),
    ("vf", bi, lambda x: x.v_circ_2, ".129"),
    ("v2p", bi, lambda x: x.v2_r2, ".138"),
    ("v2a", bi, lambda x: x.v2_rb, ".103"),
    ("dv2", bi, lambda x: x.dv2_m_s, ".0857"),
    ("dv3", bi, lambda x: x.dv3_signed, "-.009"),
    ("dv", bi, lambda x: x.dv_total_m_s, ".4938"),
    ("dv-km", bi, lambda x: x.dv_total_canonical_km_s, "3.9"),
    ("t-TU", bi, lambda x: x.transfer_time_s, "2650"),
    ("t-h", bi, lambda x: x.transfer_time_h, "593.9"),
    ("t-d", bi, lambda x: x.transfer_time_days, "24.75"),
    ("hohmann-km", hoh, lambda x: x.dv_total_km_s, "4.0"),
]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c[0] for c in CASES])
def test_asu_bieliptica(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_recuento():
    assert len(CASES) == 19
