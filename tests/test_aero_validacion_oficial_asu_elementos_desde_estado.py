# SPDX-License-Identifier: MIT
"""AE elementos desde (r, v): ejemplo resuelto de ASU MAE 462, lección 6 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 6», ejemplo
«Finding Orbital Elements», con la solución impresa. Descargada el 2026-12-08 de
<https://control.asu.edu/Classes/MAE462/462Lecture06.pdf>.

**Enunciado:** r = (6524.8, 6862.8, 6448.3) km, v = (4.901, 5.534, −1.976) km/s en ECI; «determine the orbital
elements». La solución trabaja en unidades canónicas con 1 ER = 6378.14 km.

**Supuesto declarado.** El problema no da μ. Se usa μ = 398 600 km³/s², la convención del curso (lección 10). La
línea de solución escribe «1 TU = 806.3 s», pero convierte v con «806.8 s»; √(ER³/μ) = 806.81 s. El motor fija las
unidades canónicas por DU y μ (``elementos_orbitales(mu=…, du="6378.14 km")``, TU = √(DU³/μ)). Con 806.3 s no
coincidirían e, a, ω ni f: ``test_tu_impreso_no_reproduce``.

Las magnitudes adimensionales y los ángulos se comprueban también por la entrada de AS-11,
``elementos_desde_estado`` en SI (8 casos más).

**Excluidos** (3): r' y v' canónicos (pasos de conversión, impresos a 2-3 cifras) y «Ω = ±132.10°» (paso
intermedio antes de resolver el cuadrante).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

R = ["6524.8 km", "6862.8 km", "6448.3 km"]
V = ["4.901 km/s", "5.534 km/s", "-1.976 km/s"]


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def el():
    return P.elementos_orbitales(mu="398600 km^3/s^2", du="6378.14 km", r=R, v=V)


CASES = [
    ("h-x", lambda x: x.h_vec[0], "-0.9767"),
    ("h-y", lambda x: x.h_vec[1], "0.882"),
    ("h-z", lambda x: x.h_vec[2], "0.049"),
    ("n-x", lambda x: x.node_vec[0], "-0.882"),
    ("n-y", lambda x: x.node_vec[1], "-0.9767"),
    ("n-z", lambda x: x.node_vec[2], "0"),
    ("evec-x", lambda x: x.e_vec[0], "-0.315"),
    ("evec-y", lambda x: x.e_vec[1], "-0.385"),
    ("evec-z", lambda x: x.e_vec[2], "0.668"),
    ("e", lambda x: x.e, "0.8328"),
    ("E", lambda x: x.energy, "-0.088"),
    ("a", lambda x: x.a, "5.664"),
    ("p", lambda x: x.p, "1.735"),
    ("i", lambda x: x.inclination_deg, "87.9"),
    ("Omega", lambda x: x.raan_deg, "227.9"),
    ("omega", lambda x: x.arg_periapsis_deg, "53.4"),
    ("f", lambda x: x.true_anomaly_deg, "92.3"),
]
# Las mismas magnitudes adimensionales y angulares por la entrada de AS-11 (``elementos_desde_estado``, en SI).
SI_CASES = [
    ("si-e", lambda x: x.e, "0.8328"),
    ("si-evec-x", lambda x: x.e_vec[0], "-0.315"),
    ("si-evec-y", lambda x: x.e_vec[1], "-0.385"),
    ("si-evec-z", lambda x: x.e_vec[2], "0.668"),
    ("si-i", lambda x: x.inclination_deg, "87.9"),
    ("si-Omega", lambda x: x.raan_deg, "227.9"),
    ("si-omega", lambda x: x.arg_perigee_deg, "53.4"),
    ("si-f", lambda x: x.true_anomaly_deg, "92.3"),
]
EXCLUDED = ["r' canónico (conversión)", "v' canónico (conversión)", "Ω = ±132.10° antes del cuadrante"]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_asu_l6_elementos(cid, get, official):
    x = el()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


@pytest.mark.parametrize("cid,get,official", SI_CASES, ids=[c[0] for c in SI_CASES])
def test_asu_l6_elementos_si(cid, get, official):
    x = P.elementos_desde_estado(mu="398600 km^3/s^2", r=R, v=V)
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_tu_impreso_no_reproduce():
    """Con TU = 806.3 s (μ = DU³/TU²) e saldría .8318, fuera de una unidad del .8328 impreso."""
    mu = D("6378.14") ** 3 / D("806.3") ** 2
    x = P.elementos_orbitales(mu=f"{mu} km^3/s^2", du="6378.14 km", r=R, v=V)
    assert (x.e - D("0.8328")).copy_abs() > D("0.0005")


def test_recuento():
    assert (len(CASES), len(SI_CASES), len(EXCLUDED)) == (17, 8, 3)
