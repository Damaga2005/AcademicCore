# SPDX-License-Identifier: MIT
"""AE Kepler en el tiempo (elipse e hipérbola): ejemplos resueltos de ASU MAE 462, lecciones 4 y 5 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet). Diapositivas con la
solución impresa, descargadas el 2026-12-08:
- «Lecture 4: The Orbit in Time», diapositivas 12-13 y 21-22,
  <https://control.asu.edu/Classes/MAE462/462Lecture04.pdf>;
- «Lecture 5: Hyperbolic "Orbits" in Time», diapositivas 14-17,
  <https://control.asu.edu/Classes/MAE462/462Lecture05.pdf>.

**Ejemplos y motor:**
- **L4a «The Easy Problem»:** órbita terrestre con a = 10 000 km y e = 0.5. ¿En qué instantes r = 14 147 km?
  ``problems.paso_por_radio``. La lección no escribe μ⊕; su n = 6.3135·10⁻⁴ corresponde a μ⊕ = 3.986·10⁵ km³/s²,
  el valor del curso.
- **L4b «The Hard Problem»:** a = 25 512 km, e = 0.625, f(0) = 0; r y v a t = 4 h. ``problems.anomalia_tras``,
  con las vistas r y v de ``KeplerTime``.
- **L5 «Jupiter Flyby»:** V∞ = 10 km/s, e = 1.07 y μ = 1.267·10⁸ km³/s²; tiempo dentro de r = 100 000 km.
  ``problems.paso_por_radio(v_inf=...)``.

**Excluidos:**
- **L4b, los iterados de Newton** (E2 = 2.588, f(E2) = −.0284, E3 = 2.570 y f(E3) = −.000892). Son artefactos del
  método que elige la solución; el motor resuelve Kepler con su propio método. Sí se compara el E final.
- **L5, la conclusión cualitativa «may not survive».** Depende de la errata de abajo: con el ν correcto,
  Δt = 39.8 min < 1 h.

**Discrepancias** (``xfail`` estricto). Cada una se reproduce en ``test_diagnosticos``:
- **L4a, E = 146.0337°, M = 2.2694 y 4.0138 rad:** la fuente parte de f = 160° redondeado. Con f = 160° salen
  146.0339°, 2.26942 y 4.01376. El motor da 146.0372°, 2.26950 y 4.01368.
- **L4b, r = 38 920 km y v = 2.2043 km/s:** la fuente parte de f = 2.861 rad redondeado, que da 38 920.2 y
  2.20430. El motor da 38 917.8 y 2.20458.
- **L5, f = ±64.8°, errata de cálculo:** con los propios p = 1.8359·10⁵ km, r = 10⁵ km y e = 1.07 de la fuente,
  acos((p/r − 1)/e) = 38.63°. Los valores siguientes arrastran el 64.8°: H = .2345, M = .0187, t2 = 2372.5 s,
  ∆t = 4745.1 s y 79 min. Con 64.8° se reproducen H = .2345 y M = .0187. El motor da 38.63°, H = .12908,
  M = .0094195, t2 = 1193.46 s y ∆t = 2386.92 s = 39.78 min.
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


MU_E = "3.986E5 km^3/s^2"


def l4a():
    return P.paso_por_radio(mu=MU_E, a="10000 km", e=".5", r="14147 km")


def l4b():
    return P.anomalia_tras(mu=MU_E, true_anomaly_0="0 deg", elapsed="4 hr", a="25512 km", e=".625")


def l5():
    return P.paso_por_radio(mu="1.267E8 km^3/s^2", v_inf="10 km/s", e="1.07", r="100000 km")


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


RED_F = "la fuente parte de f redondeado"
ERR = "errata: f = 64.8° en vez de 38.63°, y lo que sigue la arrastra"

CASES = [
    ("L4a-cosf", l4a, lambda x: x.cos_nu, "-.9397"),
    ("L4a-f1", l4a, lambda x: x.nu_deg, "160"),
    ("L4a-f2", l4a, lambda x: x.nu_inbound_deg, "200"),
    ("L4a-tanE2", l4a, lambda x: x.tan_half_anomaly, "3.27"),
    _x(RED_F, "L4a-E", l4a, lambda x: x.anomaly_deg, "146.0337"),
    _x(RED_F, "L4a-M1", l4a, lambda x: x.mean_anomaly, "2.2694"),
    _x(RED_F, "L4a-M2", l4a, lambda x: x.mean_anomaly_inbound, "4.0138"),
    ("L4a-n", l4a, lambda x: x.mean_motion_rad_s, "6.3135E-4"),
    ("L4a-t1", l4a, lambda x: x.t_s, "3594"),
    ("L4a-t2", l4a, lambda x: x.t_inbound_s, "6357"),
    ("L4a-dt", l4a, lambda x: x.dt_through_apoapsis_s, "2763"),
    ("L4b-n", l4b, lambda x: x.mean_motion_rad_s, "1.549E-4"),
    ("L4b-M", l4b, lambda x: x.mean_rad, "2.231"),
    ("L4b-E", l4b, lambda x: x.eccentric_rad, "2.570"),
    ("L4b-f", l4b, lambda x: x.true_rad, "2.861"),
    _x(RED_F, "L4b-r", l4b, lambda x: x.r_km, "38920"),
    _x(RED_F, "L4b-v", l4b, lambda x: x.v_km_s, "2.2043"),
    ("L5-a", l5, lambda x: x.a_km, "-1.267E6"),
    ("L5-p", l5, lambda x: x.p_km, "1.8359E5"),
    _x(ERR, "L5-f", l5, lambda x: x.nu_deg, "64.8"),
    _x(ERR, "L5-H", l5, lambda x: x.anomaly, ".2345"),
    _x(ERR, "L5-M", l5, lambda x: x.mean_anomaly, "0.0187"),
    _x(ERR, "L5-t2", l5, lambda x: x.t_s, "2372.5"),
    _x(ERR, "L5-dt", l5, lambda x: x.dt_through_periapsis_s, "4745.1"),
    _x(ERR, "L5-dt-min", l5, lambda x: x.dt_through_periapsis_min, "79"),
]
EXCLUDED = ["L4b E2 = 2.588", "L4b f(E2) = −.0284", "L4b E3 = 2.570 (iterado)", "L4b f(E3) = −.000892",
            "L5 «may not survive» (conclusión cualitativa)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_asu_kepler(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    k = math.sqrt(.5 / 1.5)
    e_ = 2 * math.atan(k * math.tan(math.radians(80)))
    assert abs(math.degrees(e_) - 146.0337) < 5e-4
    assert abs((e_ - .5 * math.sin(e_)) - 2.2694) < 5e-5
    assert abs(2 * math.pi - (e_ - .5 * math.sin(e_)) - 4.0138) < 5e-5
    r = 25512 * (1 - .625 ** 2) / (1 + .625 * math.cos(2.861))
    assert abs(r - 38920) < 0.5 and abs(math.sqrt(398600 * (2 / r - 1 / 25512)) - 2.2043) < 5e-5
    assert abs(math.degrees(math.acos((1.8359e5 / 1e5 - 1) / 1.07)) - 38.63) < 5e-3
    h = 2 * math.atanh(math.sqrt(.07 / 2.07) * math.tan(math.radians(32.4)))
    assert abs(h - .2345) < 5e-5 and abs(1.07 * math.sinh(h) - h - .0187) < 5e-5


def test_discrepancias_acotadas():
    bounds = {"L4a-E": D("0.01"), "L4a-M1": D("0.001"), "L4a-M2": D("0.001"), "L4b-r": D("3"),
              "L4b-v": D("0.001")}
    for c in CASES:
        if _is_param(c) and c.id in bounds:
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(EXCLUDED)) == (25, 11, 5)
