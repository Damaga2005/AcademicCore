# SPDX-License-Identifier: MIT
"""AE elementos → (r, v) en ECI: ejemplos resueltos de ASU MAE 462, lección 7 (regla 11).

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 7: Converting
to/from r, v and orbital elements», diapositivas 23-24 («Numerical Example: r and v in ECI») y «Numerical Example:
Targeting», con la solución impresa. Descargada el 2026-12-08 de
<https://control.asu.edu/Classes/MAE462/462Lecture07.pdf>.

**Ejemplos y motor:**
- **ECI:** a = 35 960 km = 5.64 ER, e = .832, f = 92.335°, i = 87.87°, Ω = 227.9°, ω = 53.39°. Unidades
  canónicas, μ = 1, como dice la propia lección. ``problems.estado_desde_elementos`` en modo canónico.
- **T («Targeting»):** el observador está en a = 9.41 ER, e = .9, f = 130°, i = 80°, Ω = 220° y ω = 70°. El blanco
  es la órbita ECI. Se comparan r1 (del observador) y r2 (del blanco) por la misma entrada.

**No soportado** (3): el motor no tiene una entrada de apuntado relativo entre dos satélites. Quedan fuera
r2 − r1 = (−3.7, −4.89, 9.75) ER, δ = 1.0097 rad y α = −2.2173 rad. Además, esos valores salen del r1 erróneo de
la fuente (ver abajo).

**Discrepancias** (``xfail`` estricto):
- **ECI, r = 1.7947 ER:** con p = 1.735, p/(1 + e cos f) = 1.79588. El motor da 1.79676 con p sin redondear.
- **ECI, r_PQW = (−.07319, 1.7947):** la fuente pone r en la componente q̂. Con su r, r sen f = 1.7944. En la
  componente p̂, r cos f arrastra el r erróneo. El motor da (−.073204, 1.79527).
- **ECI, h = 1.3172:** es √1.735, con p redondeado. El motor da 1.31751.
- **ECI, v_PQW = (−.7585, .6013):** con h = 1.3172 sale −sen f/h = −.75856. El valor .6013 no se reproduce, y
  (e + cos f)/h = .6007. El motor da −.75837 y .60056.
- **T, r1 = (4.71, 5.97, −8.74) ER:** |r1| = 11.585 ER, incompatible con la ecuación de la órbita del enunciado.
  En f = 130°, r = p/(1 + e cos f) = 4.2418 ER. El motor da (2.8915, 2.7552, −1.4288). No se reproduce.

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


def eci():
    return P.estado_desde_elementos(mu="1 DU^3/TU^2", a="5.64 DU", e=".832", true_anomaly="92.335 deg",
                                    inclination="87.87 deg", raan="227.9 deg", arg_perigee="53.39 deg")


def obs():
    return P.estado_desde_elementos(mu="1 DU^3/TU^2", a="9.41 DU", e=".9", true_anomaly="130 deg",
                                    inclination="80 deg", raan="220 deg", arg_perigee="70 deg")


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


RED = "la fuente redondea p o arrastra un error de cálculo"
R1 = "r1 de la fuente incompatible con la ecuación de la órbita"

CASES = [
    ("ECI-p", eci, lambda x: x.p, "1.735"),
    _x(RED, "ECI-r", eci, lambda x: x.r, "1.7947"),
    _x(RED, "ECI-h", eci, lambda x: x.h, "1.3172"),
    _x(RED, "ECI-rP", eci, lambda x: x.r_perifocal_component(0), "-.07319"),
    _x(RED, "ECI-rQ", eci, lambda x: x.r_perifocal_component(1), "1.7947"),
    _x(RED, "ECI-vP", eci, lambda x: x.v_perifocal_component(0), "-.7585"),
    _x(RED, "ECI-vQ", eci, lambda x: x.v_perifocal_component(1), ".6013"),
    ("ECI-rI", eci, lambda x: x.r_component(0), "1.023"),
    ("ECI-rJ", eci, lambda x: x.r_component(1), "1.076"),
    ("ECI-rK", eci, lambda x: x.r_component(2), "1.011"),
    ("ECI-vI", eci, lambda x: x.v_component(0), ".62"),
    ("ECI-vJ", eci, lambda x: x.v_component(1), ".7"),
    ("ECI-vK", eci, lambda x: x.v_component(2), "-.25"),
    _x(R1, "T-r1I", obs, lambda x: x.r_component(0), "4.71"),
    _x(R1, "T-r1J", obs, lambda x: x.r_component(1), "5.97"),
    _x(R1, "T-r1K", obs, lambda x: x.r_component(2), "-8.74"),
    ("T-r2I", eci, lambda x: x.r_component(0), "1.023"),
    ("T-r2J", eci, lambda x: x.r_component(1), "1.076"),
    ("T-r2K", eci, lambda x: x.r_component(2), "1.011"),
]
UNSUPPORTED = ["T r2 − r1 = (−3.7, −4.89, 9.75) ER", "T δ = 1.0097 rad", "T α = −2.2173 rad"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_asu_elementos(cid, f, get, official):
    x = f()
    assert x.verified and x.units == "canonical"
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    f = math.radians(92.335)
    assert abs(math.sqrt(1.735) - 1.3172) < 5e-5
    assert abs(-math.sin(f) / 1.3172 - (-.75856)) < 5e-6
    assert abs((.832 + math.cos(f)) / 1.3172 - .6007) < 5e-5
    assert abs(1.735 / (1 + .832 * math.cos(f)) - 1.79588) < 5e-6
    assert abs(math.sqrt(4.71 ** 2 + 5.97 ** 2 + 8.74 ** 2) - 11.585) < 5e-4
    p = 9.41 * (1 - .81)
    assert abs(p / (1 + .9 * math.cos(math.radians(130))) - 4.2418) < 5e-5


def test_discrepancias_acotadas():
    bounds = {"ECI-rP": D("0.0001"), "ECI-r": D("0.003"), "ECI-h": D("0.001"), "ECI-rQ": D("0.001"), "ECI-vP": D("0.0002"),
              "ECI-vQ": D("0.001")}
    for c in CASES:
        if _is_param(c) and c.id in bounds:
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (19, 9, 3)
