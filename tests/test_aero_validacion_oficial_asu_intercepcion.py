# SPDX-License-Identifier: MIT
"""AE intercepción a tiempo fijo (Lambert): ejemplo resuelto de ASU MAE 462, lección 10 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 10: Spacecraft
Dynamics» (Lambert), diapositivas 24-28, «Numerical Example of Missile Targeting», con la solución impresa.
Descargada el 2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture10.pdf>.

**Enunciado transcrito.** Interceptor en r1 = (6045, 3490, 0) km con v1 = (−2.457, 6.618, 2.533) km/s. Misil seguido
en r_t(t1) = (12214.839, 10249.467, 2000) km con v_t(t1) = (−3.448, .924, 0) km/s. Hay que hallar el Δv para
interceptarlo en 30 min. En la extracción de texto, la tercera componente se solapa con la palabra «heading»; la
diapositiva 24 renderizada muestra 2000 km. Se toma μ = 398 600 km³/s², el valor de la Tierra del curso (la
lección no lo repite en el ejemplo).

**Motor.** ``problems.intercepcion``: propaga el misil 30 min, calcula la geometría (r1, r2, c, s), los tiempos
parabólico y de energía mínima, y resuelve Lambert. Da A, B, los unitarios, v(t1) y Δv. La tabla de la búsqueda de a
(a → TOF) la evalúa la vista ``time_of_flight_min(a)`` con los a impresos en la diapositiva.

**Excluidos** (3): los propios a1 = 9085, a2 = 7549 y a3 = 6794 km. Son pasos de la bisección del curso, es decir,
del algoritmo y no del resultado (el test no reproduce búsquedas). Además no siguen la regla impresa: con
[a_l, a_h] = [a_m, 2s], a1 = (6039 + 24156)/2 = 15 097 km, no 9085 km.

**Discrepancias** (``xfail`` estricto):
- **A = .2687:** con el a de la solución (6065.8 km) el motor da A = .27024, y con a = 6066 km da .27107. A ∝
  cot(α/2) está mal condicionado cerca de a_m = s/2. A = .2687 corresponde a a = 6065.53 km, cuyo TOF es 30.016 min,
  no 30.
- **v(t1) = (2.1827, ·, 1.1335) y |Δv| = 4.847:** arrastran el A redondeado. Con A = .2687, B = 4.508 y los
  unitarios impresos sale (2.1823, 6.5147, 1.1335). El motor da (2.18090, 6.51580, 1.13387) y |Δv| = 4.84543.
- **TOF(9085 km) = 16.52 min:** la ecuación de Lagrange da 16.496 min. 16.52 corresponde a a ≈ 9061 km.

Se reproducen en ``test_diagnosticos``.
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


def mis():
    return P.intercepcion(mu="398600 km^3/s^2", r1=["6045 km", "3490 km", "0 km"],
                          v1=["-2.457 km/s", "6.618 km/s", "2.533 km/s"],
                          r_target=["12214.839 km", "10249.467 km", "2000 km"],
                          v_target=["-3.448 km/s", ".924 km/s", "0 km/s"], time_of_flight="30 min")


def _x(reason, cid, get, o):
    return pytest.param(cid, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


AR = "A de la fuente redondeado (mal condicionado cerca de a_m)"
CASES = [
    ("r1", lambda x: x.r1_km, "6980"),
    ("r2", lambda x: x.r2_km, "10520"),
    ("c", lambda x: x.c_km, "6655"),
    ("s", lambda x: x.s_km, "12078"),
    ("tmin", lambda x: x.t_parabolic_min, "11.55"),
    ("amin", lambda x: x.a_min_km, "6039"),
    ("tmax", lambda x: x.t_min_energy_min, "33.05"),
    _x("la ecuación de Lagrange da 16.496 min en a = 9085 km", "TOF-9085",
       lambda x: x.time_of_flight_min(D("9085")), "16.52"),
    ("TOF-7549", lambda x: x.time_of_flight_min(D("7549")), "18.85"),
    ("TOF-6794", lambda x: x.time_of_flight_min(D("6794")), "21.36"),
    ("TOF-6066", lambda x: x.time_of_flight_min(D("6066")), "29.99"),
    ("a", lambda x: x.a_km, "6066"),
    _x(AR, "A", lambda x: x.A_km_s, ".2687"),
    ("B", lambda x: x.B_km_s, "4.508"),
    ("u1x", lambda x: x.u1[0], ".866"),
    ("u1y", lambda x: x.u1[1], ".5"),
    ("u1z", lambda x: x.u1[2], "0"),
    ("u2x", lambda x: x.u2[0], ".377"),
    ("u2y", lambda x: x.u2[1], ".9138"),
    ("u2z", lambda x: x.u2[2], ".1501"),
    ("ucx", lambda x: x.uc[0], "-.3117"),
    ("ucy", lambda x: x.uc[1], ".9201"),
    ("ucz", lambda x: x.uc[2], ".2373"),
    _x(AR, "vx", lambda x: x.v_transfer_1_km_s(0), "2.1827"),
    ("vy", lambda x: x.v_transfer_1_km_s(1), "6.515"),
    _x(AR, "vz", lambda x: x.v_transfer_1_km_s(2), "1.1335"),
    ("dvx", lambda x: x.dv_km_s(0), "4.64"),
    ("dvy", lambda x: x.dv_km_s(1), "-.103"),
    ("dvz", lambda x: x.dv_km_s(2), "-1.40"),
    _x(AR, "dv", lambda x: x.dv_total_km_s, "4.847"),
]
EXCLUDED = ["a1 = 9085 km (paso de la bisección)", "a2 = 7549 km (paso de la bisección)",
            "a3 = 6794 km (paso de la bisección)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_asu_intercepcion(cid, get, official):
    x = mis()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_propagacion_del_blanco_entrada_publica():
    """AS-21: el blanco (r_t, v_t del enunciado) propagado 30 min con ``propagar_estado`` da |r_t(t2)| = 10 520 km
    (oficial, «r2 = ∥r_t(t2)∥ = 10,520km»). Un solo valor: la fuente no imprime el vector."""
    x = P.propagar_estado(mu="398600 km^3/s^2", r=["12214.839 km", "10249.467 km", "2000 km"],
                          v=["-3.448 km/s", ".924 km/s", "0 km/s"], time="30 min")
    assert x.verified
    assert (x.r_magnitude_km - D("10520")).copy_abs() <= _tol("10520")


def test_diagnosticos():
    mu, s, c = 398600.0, 12077.975, 6655.434

    def tof(a):
        al = 2 * math.asin(math.sqrt(s / (2 * a)))
        be = 2 * math.asin(math.sqrt((s - c) / (2 * a)))
        return math.sqrt(a ** 3 / mu) * (al - be - (math.sin(al) - math.sin(be))) / 60

    def big_a(a):
        return math.sqrt(mu / (4 * a)) / math.tan(math.asin(math.sqrt(s / (2 * a))))

    assert abs(big_a(6066) - .27107) < 5e-5
    assert abs(big_a(6065.53) - .2687) < 5e-5 and abs(tof(6065.53) - 30.016) < 5e-3
    assert abs(tof(9085) - 16.496) < 5e-4 and abs(tof(9061) - 16.52) < 5e-3
    u1, uc = (.866, .5, 0), (-.3117, .9201, .2373)
    v = [(4.508 + .2687) * a + (4.508 - .2687) * b for a, b in zip(uc, u1)]
    assert abs(v[0] - 2.1823) < 5e-5 and abs(v[2] - 1.1335) < 5e-5
    assert (6039 + 2 * 12078) / 2 == 15097.5


def test_discrepancias_acotadas():
    bounds = {"A": D("0.002"), "vx": D("0.002"), "vz": D("0.0005"), "dv": D("0.002"), "TOF-9085": D("0.03")}
    for c in CASES:
        if _is_param(c):
            cid, get, o = c.values
            assert (D(get(mis())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(EXCLUDED)) == (30, 5, 3)
