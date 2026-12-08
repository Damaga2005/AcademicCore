# SPDX-License-Identifier: MIT
"""AE cambio combinado de inclinación y nodo: ejemplo resuelto de ASU MAE 462, lección 9 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9:
Bi-elliptics and Out-of-Plane Maneuvers», diapositivas 25-26, «Numerical Example: Combined Change – BOTH i and
Ω», con la solución impresa. Descargada el 2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture09.pdf>.

**Enunciado.** Órbita inicial con i = 55°, Ω = 0° y a = 1.8 ER, circular según la solución. Pasar a i = 40° y
Ω = 45°. Calcular el instante y el ∆v. Unidades canónicas de la Tierra: μ = 1 ER³/TU².

**Motor:**
- θ y cos θ: ``problems.angulo_cambio_de_plano`` (AM-06).
- u y cos u del punto de encendido: ``problems.nodos_interseccion`` (AS-08).
- v y ∆v = 2 v sen(θ/2): ``problems.cambio_de_plano`` con Ω1 y Ω2, en modo canónico (AM-04 combinado).

**Excluido:** «f = u − ω = 128.9°». La solución elige ω = 0 porque la órbita es circular, así que f es el mismo u
que ya se comprueba.

**Discrepancias:** ninguna.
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


PLANES = dict(inclination_1="55 deg", raan_1="0 deg", inclination_2="40 deg", raan_2="45 deg")


def angulo():
    return P.angulo_cambio_de_plano(**PLANES)


def nodos():
    return P.nodos_interseccion(**PLANES)


def dv():
    return P.cambio_de_plano(mu="1 DU^3/TU^2", a="1.8 DU", **PLANES)


CASES = [
    ("cos-theta", angulo, lambda x: x.cos_angle, ".8117"),
    ("theta", angulo, lambda x: x.angle_deg, "35.74"),
    ("theta-dv", dv, lambda x: x.delta_i_deg, "35.74"),
    ("cos-u", nodos, lambda x: x.cos_arg_latitude_1_orbit_1, "-.628"),
    ("u", nodos, lambda x: x.arg_latitude_1_orbit_1_deg, "128.9"),
    ("v", dv, lambda x: x.v, ".745"),
    ("dv", dv, lambda x: x.dv, ".457"),
]
EXCLUDED = ["f = u − ω = 128.9°: ω = 0 elegido por la solución; es el mismo u"]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c[0] for c in CASES])
def test_asu_plano(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_unidades_canonicas_no_dan_km_s():
    from academic_core.domain.circuits.control.errors import ControlError
    with pytest.raises(ControlError):
        _ = dv().dv_km_s


def test_recuento():
    assert (len(CASES), 0, len(EXCLUDED)) == (7, 0, 1)
