# SPDX-License-Identifier: MIT
"""AE ecuación de la energía: ejemplos de Virginia Tech AOE 4134, cap. 3 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «3. Angular Momentum and Energy», pp. 6-10
(cinco «Example»). Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/3AngularMomentumEnergy.pdf>.

Datos de la fuente (JGM-2): μ = 3.9860×10⁵ km³/s² y R = 6378.1363 km. En dos ejemplos la fuente escribe
μ = 3.986×10⁵, que es el mismo valor.

**Ejemplos y motor:**
- **ej1:** lanzamiento a 3 km/s desde la superficie; velocidad a 300 km. ``problems.energia_orbital``.
- **ej2:** el mismo lanzamiento con φ = 30°; r_max, r_min, alturas y velocidades en ellos.
  ``problems.orbita_desde_apagado``.
- **ej3:** lanzamiento vertical a 3 km/s; altura máxima. ``problems.energia_orbital``.
- **ej4:** lanzamiento a 15 km/s; En y V∞. ``problems.energia_orbital``.
- **ej5:** velocidad de escape desde la superficie, en km/s y en mi/s. ``problems.energia_orbital``.
- **ej4 y ej5 por AM-10:** ``problems.exceso_hiperbolico``.

**No soportado:**
- **ej5, 6.7469 mi/s:** el motor no admite millas, ni en los datos (9.563×10⁴ mi³/s², 3963.1902 mi) ni en la
  salida. El rechazo de la unidad se comprueba en ``test_no_soportado_millas``.

**Discrepancias** (``xfail`` estricto). La fuente arrastra En = −57.9947 redondeada; cada caso se reproduce en
``test_diagnosticos``:
- **ej3, r_max = 6873.0418 y h = 494.9055:** 3.986×10⁵/57.9947 = 6873.0418. El motor da 6873.0365 y 494.9002.
- **ej2, r_max = 6509.3483 y h_max = 131.2120:** la fuente obtiene r_max de la cuadrática con su coeficiente
  redondeado 6873.0418, que es la suma de las raíces, y 6873.0418 − 363.6935 = 6509.3483. El motor da 6509.3430
  y 131.2067.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def ej1():
    return P.energia_orbital(mu="3.9860E5 km^3/s^2", speed="3 km/s", altitude="0 km", body_radius="6378.1363 km",
                             altitude_target="300 km")


def ej2():
    return P.orbita_desde_apagado(mu="3.986E5 km^3/s^2", r="6378.1363 km", body_radius="6378.1363 km",
                                  speed="3 km/s", flight_path_angle="30 deg")


def ej3():
    return P.energia_orbital(mu="3.986E5 km^3/s^2", speed="3 km/s", altitude="0 km", body_radius="6378.1363 km")


def ej4():
    return P.energia_orbital(mu="3.986E5 km^3/s^2", speed="15 km/s", r="6378.1363 km")


def ej4_am10():
    """El mismo ej4 por la entrada de AM-10 (exceso hiperbólico desde el apagado)."""
    return P.exceso_hiperbolico(mu="3.986E5 km^3/s^2", burnout_speed="15 km/s", r="6378.1363 km")


RED = pytest.mark.xfail(strict=True, reason="la fuente arrastra En = −57.9947 redondeada")


def _x(cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=RED, id=cid)


CASES = [
    ("ej1-En", ej1, lambda x: x.energy_km2_s2, "-57.9947"),
    ("ej1-V300", ej1, lambda x: x.v_at_r_km_s, "1.8399"),
    ("ej2-h", ej2, lambda x: x.h_km2_s, "16570.8842"),
    ("ej2-En", ej2, lambda x: x.energy_km2_s2, "-57.9947"),
    _x("ej2-rmax", ej2, lambda x: x.ellipse.ra_km, "6509.3483"),
    ("ej2-rmin", ej2, lambda x: x.ellipse.rp_km, "363.6935"),
    _x("ej2-hmax", ej2, lambda x: x.ellipse.apogee_altitude_km, "131.2120"),
    ("ej2-hmin", ej2, lambda x: x.ellipse.perigee_altitude_km, "-6014.4428"),
    ("ej2-Vrmax", ej2, lambda x: x.ellipse.va_km_s, "2.5457"),
    ("ej2-Vrmin", ej2, lambda x: x.ellipse.vp_km_s, "45.5628"),
    _x("ej3-rmax", ej3, lambda x: x.r_max_vertical_km, "6873.0418"),
    _x("ej3-hmax", ej3, lambda x: x.max_altitude_vertical_km, "494.9055"),
    ("ej4-En", ej4, lambda x: x.energy_km2_s2, "50.0052"),
    ("ej4-Vinf", ej4, lambda x: x.v_inf_km_s, "10.00"),
    ("ej5-Vesc", ej4, lambda x: x.v_escape_r0_km_s, "11.1799"),
    ("ej4-En-AM10", ej4_am10, lambda x: x.energy_km2_s2, "50.0052"),
    ("ej4-Vinf-AM10", ej4_am10, lambda x: x.v_inf_km_s, "10.00"),
    ("ej5-Vesc-AM10", ej4_am10, lambda x: x.v_escape_km_s, "11.1799"),
]
UNSUPPORTED = ["ej5-Vesc-mi (6.7469 mi/s): sin unidades de millas"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_energia(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_no_soportado_millas():
    with pytest.raises(ControlError):
        P.energia_orbital(mu="9.563E4 mi^3/s^2", speed="0 mi/s", r="3963.1902 mi")


def test_diagnosticos():
    assert abs(D("3.986E5") / D("57.9947") - D("6873.0418")) < D("0.00005")
    assert D("6873.0418") - D("6378.1363") == D("494.9055")
    assert D("6873.0418") - D("363.6935") == D("6509.3483")
    assert D("6509.3483") - D("6378.1363") == D("131.2120")


def test_discrepancias_acotadas():
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= D("0.01"), cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (18, 4, 1)
