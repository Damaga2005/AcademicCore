# SPDX-License-Identifier: MIT
"""AE J2: órbita sol-síncrona e inclinación crítica, de Virginia Tech AOE 4134, cap. 14 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «15. Topics In Astrodynamics»
(fichero 14AstrodynamicTopics), pp. 1-2. Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/14AstrodynamicTopics.pdf>.

**Enunciados:**
- **Inclinación crítica** (ec. 3): 5 sen² i − 4 = 0, i = 63.4349°.
- **Órbita sol-síncrona circular** a 400 km de altitud. La fuente toma R = 6378.1363 km (= 1 DU),
  J2 = 0.00108263, año de 365.25 días, 1 TU = 13.44685 min y μ = 1 DU³/TU². Se pide la inclinación.

**Motor.** ``problems.orbita_sol_sincrona`` en modo canónico (``time_unit``) e ``problems.inclinacion_critica``.
Tolerancia: una unidad del último dígito impreso.

**Excluido:** la ecuación intermedia con los factores de conversión (π/180, 1 día/1440 min, 13.44685 min/TU), que
es aritmética de la fuente y no un resultado.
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


def sso():
    return P.orbita_sol_sincrona(mu="1 DU^3/TU^2", body_radius="6378.1363 km", time_unit="13.44685 min",
                                 j2="0.00108263", year="365.25 day", altitude="400 km")


CASES = [
    ("i_crit", lambda: P.inclinacion_critica(), "63.4349"),
    ("Omega_dot", lambda: sso().required_rate_deg_day, "0.9856"),
    ("a_DU", lambda: sso().a_du, "1.0627"),
    ("n", lambda: sso().mean_motion_rad_tu, "0.9128"),
    ("cos_i", lambda: sso().cos_inclination, "-0.1224"),
    ("i", lambda: sso().inclination_deg, "97.03"),
]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_vt_j2(cid, get, official):
    assert (D(get()) - D(official)).copy_abs() <= _tol(official), (cid, get(), official)


def test_sso_verificada():
    x = sso()
    assert x.verified and (x.raan_rate_deg_day - x.required_rate_deg_day).copy_abs() < D("1E-25")


def test_recuento():
    assert (len(CASES), sum(hasattr(c, "marks") for c in CASES)) == (6, 0)


# -- dominio del modo canónico -------------------------------------------------------------------

def test_canonico_igual_que_si():
    """Mismo caso con μ en SI (μ = DU³/TU², calculado aquí como oráculo del modo canónico, no como dato)."""
    du, tu = D("6378136.3"), D("13.44685") * 60
    si = P.orbita_sol_sincrona(mu=f"{du ** 3 / tu ** 2} m^3/s^2", body_radius="6378.1363 km", j2="0.00108263",
                               year="365.25 day", altitude="400 km")
    assert (si.inclination_rad - sso().inclination_rad).copy_abs() < D("1E-40")


@pytest.mark.parametrize("kw", [dict(time_unit=None), dict(mu="1 AU^3/TU^2"), dict(mu="398600.4418 km^3/s^2")])
def test_canonico_invalido(kw):
    from academic_core.domain.circuits.control.errors import ControlError
    base = dict(mu="1 DU^3/TU^2", body_radius="6378.1363 km", time_unit="13.44685 min", j2="0.00108263",
                year="365.25 day", altitude="400 km")
    base.update(kw)
    with pytest.raises(ControlError):
        P.orbita_sol_sincrona(**base)


def test_sin_unidades_canonicas_no_hay_a_du():
    from academic_core.domain.circuits.control.errors import ControlError
    si = P.orbita_sol_sincrona(mu="398600.4418 km^3/s^2", body_radius="6378.1363 km", j2="0.00108263",
                               year="365.25 day", altitude="400 km")
    with pytest.raises(ControlError):
        _ = si.a_du


def test_critica_retrograda_y_tipo():
    from academic_core.domain.circuits.control.errors import ControlError
    assert (P.inclinacion_critica(retrograde=True) + P.inclinacion_critica() - 180).copy_abs() < D("1E-40")
    with pytest.raises(ControlError):
        P.inclinacion_critica(retrograde="no")
