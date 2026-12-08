# SPDX-License-Identifier: MIT
"""Dominio de ``elements_from_state_general`` / ``problems.elementos_orbitales`` (AS-11b).

Evidencia independiente:
- ida y vuelta con ``state_vector.state_from_elements``, otra implementación de la rotación 3-1-3 con
  sus propios casos especiales (convención de Vallado);
- caso general idéntico a ``elements_from_state``, el camino ya validado de AS-11;
- valores cerrados a mano (órbitas circulares y ecuatoriales con ángulos exactos).

En el caso retrógrado, ϖ y l son geométricos, medidos desde X en sentido antihorario visto desde +Z, como en
Lutze. La convención de Vallado que usa ``state_from_elements`` da 360° − ϖ y 360° − l. Los tests lo fijan.
"""

from __future__ import annotations

import decimal
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital.lambert import (
    elements_from_state,
    elements_from_state_general as G,
)


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def rad(deg):
    return D(deg) * decimal_pi() / 180


def close(a, b, tol="1E-20"):
    return (D(a) - D(b)).copy_abs() <= D(tol)


def ang_close(a, b, tol="1E-18"):
    d = (D(a) - D(b)) % 360
    return min(d, 360 - d) <= D(tol)


MU = D(1)


def test_circular_ecuatorial_prograda():
    x = G((D(0), D(2), D(0)), (-(D(1) / D(2)).sqrt(), D(0), D(0)), MU)
    assert x.circular and x.equatorial and not x.retrograde and x.verified
    assert close(x.inclination_deg, 0) and ang_close(x.true_longitude_deg, 90)
    assert x.true_anomaly_deg is None and x.raan_deg is None and x.arg_periapsis_deg is None
    assert x.longitude_of_periapsis_deg is None and x.arg_latitude_deg is None
    assert close(x.a, 2)


def test_circular_ecuatorial_retrograda():
    x = G((D(0), D(-1), D(0)), (D(-1), D(0), D(0)), MU)
    assert x.circular and x.equatorial and x.retrograde and x.verified
    assert close(x.inclination_deg, 180) and ang_close(x.true_longitude_deg, 270)


def test_circular_inclinada():
    # órbita polar (i = 90°): r = k̂, v = î, h = ĵ, n = k̂ × h = −î (Ω = 180°), u = 90°
    x = G((D(0), D(0), D(1)), (D(1), D(0), D(0)), MU)
    assert x.circular and not x.equatorial and x.verified
    assert close(x.inclination_deg, 90)
    assert x.arg_latitude_deg is not None and x.true_anomaly_deg is None and x.arg_periapsis_deg is None
    assert ang_close(x.raan_deg, 180) and ang_close(x.arg_latitude_deg, 90)
    assert x.longitude_of_periapsis_deg is None


def test_ecuatorial_prograda_varpi():
    # periapsis en 90°: r = rp ĵ, v = −vp î
    rp, e = D(1), D("0.5")
    vp = ((1 + e) / rp).sqrt()
    x = G((D(0), rp, D(0)), (-vp, D(0), D(0)), MU)
    assert x.equatorial and not x.circular and not x.retrograde and x.verified
    assert ang_close(x.longitude_of_periapsis_deg, 90) and ang_close(x.true_anomaly_deg, 0)
    assert close(x.e, e)


def test_ecuatorial_retrograda_varpi_geometrico():
    rp, e = D(1), D("0.5")
    vp = ((1 + e) / rp).sqrt()
    x = G((D(0), rp, D(0)), (vp, D(0), D(0)), MU)
    assert x.retrograde and ang_close(x.longitude_of_periapsis_deg, 90)   # e apunta a +Y


def test_caso_general_igual_que_as11():
    r = (D("6045000"), D("3490000"), D(0))
    v = (D("-2457"), D("6618"), D("2533"))
    mu = D("3.986004418E14")
    g, o = G(r, v, mu), elements_from_state(r, v, mu)
    assert not g.equatorial and not g.circular and g.verified
    for a, b in ((g.raan_rad, o.raan_rad), (g.arg_periapsis_rad, o.arg_perigee_rad),
                 (g.true_anomaly_rad, o.true_anomaly_rad), (g.arg_latitude_rad, o.arg_latitude_rad),
                 (g.inclination_rad, o.inclination_rad), (g.e, o.e)):
        assert close(a, b, "1E-40")
    assert close(g.a, o.a_m, "1E-30")


def test_hiperbola_ecuatorial():
    x = G((D(1), D(0), D(0)), (D(0), D(2), D(0)), MU)
    assert x.a < 0 and x.e > 1 and x.verified and ang_close(x.longitude_of_periapsis_deg, 0)


def _roundtrip(e, i, w_or_varpi, nu_or_lon, raan=D(40)):
    """Elementos → state_from_elements (otra implementación) → elementos generales."""
    inc = rad(i)
    circ, eq = e == 0, i in (0, 180)
    kw = dict(a_m=D(2) if e < 1 else D(-2))
    if circ and eq:
        lam = nu_or_lon if i == 0 else (360 - D(nu_or_lon))   # Vallado
        s = SV.state_from_elements(MU, D(e), inc, None, None, None, true_longitude_rad=rad(lam), **kw)
    elif circ:
        s = SV.state_from_elements(MU, D(e), inc, rad(raan), None, None, arg_latitude_rad=rad(nu_or_lon), **kw)
    elif eq:
        vv = w_or_varpi if i == 0 else (360 - D(w_or_varpi))   # Vallado
        s = SV.state_from_elements(MU, D(e), inc, None, None, rad(nu_or_lon),
                                   true_longitude_of_perigee_rad=rad(vv), **kw)
    else:
        s = SV.state_from_elements(MU, D(e), inc, rad(raan), rad(w_or_varpi), rad(nu_or_lon), **kw)
    return G(s.r_vec, s.v_vec, MU)


@pytest.mark.parametrize("seed", range(40))
def test_ida_y_vuelta_aleatoria(seed):
    rng = random.Random(seed)
    kind = seed % 4
    e = D(0) if kind in (2, 3) else D(str(round(rng.uniform(0.05, 0.9), 6)))
    i = rng.choice([0, 180]) if kind in (1, 3) else D(str(round(rng.uniform(1, 179), 6)))
    a1 = D(str(round(rng.uniform(0, 359.9), 6)))
    a2 = D(str(round(rng.uniform(0, 359.9), 6)))
    x = _roundtrip(e, i, a1, a2)
    assert x.verified
    assert close(x.inclination_deg, i, "1E-18")
    if kind == 0:
        assert ang_close(x.arg_periapsis_deg, a1) and ang_close(x.true_anomaly_deg, a2)
        assert ang_close(x.raan_deg, 40)
    elif kind == 1:
        assert ang_close(x.longitude_of_periapsis_deg, a1) and ang_close(x.true_anomaly_deg, a2)
    elif kind == 2:
        assert ang_close(x.arg_latitude_deg, a2) and ang_close(x.raan_deg, 40)
    else:
        assert ang_close(x.true_longitude_deg, a2)


@pytest.mark.parametrize("bump", ["0", "1E-35"])
def test_parabola_no_soportada(bump):
    v = D(2).sqrt() * (1 + D(bump))          # calculado a 50 cifras dentro del test
    with pytest.raises(ControlError) as ei:
        G((D(1), D(0), D(0)), (D(0), v, D(0)), MU)
    assert ei.value.status == ControlStatus.UNSUPPORTED


def test_casi_parabola():
    """Fuera del umbral resuelve; muy cerca de la parábola, p = a(1 − e²) cancela y el motor falla cerrado."""
    x = G((D(1), D(0), D(0)), (D(0), D(2).sqrt() * (1 + D("1E-12")), D(0)), MU)
    assert x.e > 1 and x.verified
    y = G((D(1), D(0), D(0)), (D(0), D(2).sqrt() * (1 + D("1E-20")), D(0)), MU)
    assert not y.verified
    with pytest.raises(ControlError) as ei:
        P.elementos_orbitales(mu="1 DU^3/TU^2", r=["1 DU", "0 DU", "0 DU"],
                              v=["0 DU/TU", "1.41421356237309504880168872420969807856967187537694 DU/TU",
                                 "0 DU/TU"])
    assert ei.value.status in (ControlStatus.UNSUPPORTED, ControlStatus.INCONSISTENT)


@pytest.mark.parametrize("r,v", [((D(0),) * 3, (D(1), D(0), D(0))),
                                 ((D(1), D(0), D(0)), (D(0),) * 3),
                                 ((D(1), D(0), D(0)), (D(2), D(0), D(0)))])
def test_invalidos(r, v):
    with pytest.raises(ControlError) as ei:
        G(r, v, MU)
    assert ei.value.status == ControlStatus.INVALID


def test_mu_no_positivo_y_tipos():
    with pytest.raises(ControlError):
        G((D(1), D(0), D(0)), (D(0), D(1), D(0)), D(0))
    with pytest.raises(ControlError):
        G((1.0, 0, 0), (D(0), D(1), D(0)), MU)


# -- entrada de enunciado ----------------------------------------------------------------------

def test_entrada_exacta_igual_que_numerica():
    a = P.elementos_orbitales(mu="1 DU^3/TU^2", r=["-sqrt(1/2) DU", "sqrt(1/2) DU", "0 DU"],
                              v=["0 DU/TU", "1/2 DU/TU", "0 DU/TU"])
    s = (D(1) / D(2)).sqrt()
    b = G((-s, s, D(0)), (D(0), D("0.5"), D(0)), MU)
    assert a.e == b.e and a.longitude_of_periapsis_rad == b.longitude_of_periapsis_rad


def test_entrada_si():
    x = P.elementos_orbitales(mu="398600.4418 km^3/s^2", r=["7000 km", "0 km", "0 km"],
                              v=["0 km/s", "7.5 km/s", "0 km/s"])
    # 7.5 km/s < v_circ(7000 km) ≈ 7.546 km/s: r está en el apoapsis, el periapsis en −X
    assert x.equatorial and x.verified and ang_close(x.longitude_of_periapsis_deg, 180)
    assert ang_close(x.true_anomaly_deg, 180)


@pytest.mark.parametrize("r", [
    ["1 km", "0 DU", "0 DU"],            # mezcla canónica/SI
    ["sqrt(-1) DU", "0 DU", "0 DU"],      # raíz negativa
    ["1/0 DU", "0 DU", "0 DU"],           # división por cero
    ["sqrt(1/2 DU", "0 DU", "0 DU"],      # paréntesis
    ["1 DU", "0 DU"],                     # dos componentes
    [1, "0 DU", "0 DU"],                  # no texto
])
def test_entrada_canonica_invalida(r):
    with pytest.raises(ControlError) as ei:
        P.elementos_orbitales(mu="1 DU^3/TU^2", r=r, v=["0 DU/TU", "1 DU/TU", "0 DU/TU"])
    assert ei.value.status == ControlStatus.INVALID


def test_au_con_canonicas_rechazado():
    with pytest.raises(ControlError):
        P.elementos_orbitales(mu="1 DU^3/TU^2", r=["1 DU", "0 DU", "0 DU"],
                              v=["0 DU/TU", "1 DU/TU", "0 DU/TU"], au="1.496E11 m")
