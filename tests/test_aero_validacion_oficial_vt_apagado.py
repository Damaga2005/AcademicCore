# SPDX-License-Identifier: MIT
"""AE órbita desde el apagado (r, V, φ): ejemplo de Virginia Tech AOE 4134, cap. 5 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «5. Orbit Characteristics», pp. 8-10
(«Example»). Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/5OrbitCharacteristics.pdf>.

**Enunciado:** lanzamiento desde la superficie terrestre con V = 3 km/s y ángulo de trayectoria de 30°. Se piden
las propiedades de la órbita. La fuente toma μ = 3.9860×10⁵ km³/s² y R = 6378.1363 km, y lo resuelve de dos
formas:
- en km y s;
- en canónicas, con r = 1 DU y 1 DU/TU = 7.9054 km/s.

**Motor.** ``problems.orbita_desde_apagado`` con ``flight_path_angle``, en SI y en modo canónico
(``reference_speed``, ``distance_unit``). Tolerancia: una unidad del último dígito impreso.

**Discrepancias** (``xfail`` estricto). La fuente arrastra sus redondeos; cada caso se reproduce en
``test_diagnosticos``:
- **a = 3436.5209 km:** sale de su En = −57.9947 redondeada, μ/(2·57.9947) = 3436.5209. El motor da 3436.5183.
- **r_max = 6509.4579, r_min = 363.5839 y h_alt = 131.3216 km:** salen de su a redondeada y de e = 0.8942. El
  motor da 6509.3430, 363.6935 y 131.2067.
- **r_max = 6509.5 km (forma canónica):** la fuente multiplica 1.0206 redondeado por 6378.1363 (= 6509.52). El
  motor da 6509.343.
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


def si():
    return P.orbita_desde_apagado(mu="3.9860E5 km^3/s^2", r="6378.1363 km", body_radius="6378.1363 km",
                                  speed="3 km/s", flight_path_angle="30 deg")


def canon():
    return P.orbita_desde_apagado(mu="1 DU^3/TU^2", r="1 DU", speed="3 km/s", reference_speed="7.9054 km/s",
                                  distance_unit="6378.1363 km", flight_path_angle="30 deg")


RED = pytest.mark.xfail(strict=True, reason="la fuente arrastra En, a o e redondeados")
K = D(10) ** 6


def _x(cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=RED, id=cid)


CASES = [
    ("En", si, lambda x: x.energy / K, "-57.9947"),
    ("h", si, lambda x: x.h / K, "16570.8842"),
    ("e", si, lambda x: x.ellipse.e, "0.8942"),
    _x("a", si, lambda x: x.ellipse.a_km, "3436.5209"),
    _x("rmax", si, lambda x: x.ellipse.ra_km, "6509.4579"),
    _x("rmin", si, lambda x: x.ellipse.rp_km, "363.5839"),
    _x("h_alt", si, lambda x: x.ellipse.apogee_altitude_km, "131.3216"),
    ("V_DU", canon, lambda x: x.v_m_s, "0.3794"),
    ("En_DU", canon, lambda x: x.energy, "-0.9280"),
    ("h_DU", canon, lambda x: x.h, "0.3286"),
    ("e_DU", canon, lambda x: x.ellipse.e, "0.8942"),
    ("a_DU", canon, lambda x: x.ellipse.a_m, "0.5388"),
    ("rmax_DU", canon, lambda x: x.ellipse.ra_m, "1.0206"),
    _x("rmax_km_DU", canon, lambda x: x.ra_km_from_du, "6509.5"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_apagado(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    a = D("3.9860E5") / (2 * D("57.9947"))
    assert abs(a - D("3436.5209")) < D("0.00005")
    assert abs(D("3436.5209") * D("1.8942") - D("6509.4579")) < D("0.00005")
    assert abs(D("3436.5209") * (1 - D("0.8942")) - D("363.5839")) < D("0.00005")
    assert D("6509.4579") - D("6378.1363") == D("131.3216")
    assert abs(D("1.0206") * D("6378.1363") - D("6509.5")) < D("0.05")


def test_discrepancias_acotadas():
    bounds = {"a": "0.005", "rmax": "0.2", "rmin": "0.2", "h_alt": "0.2", "rmax_km_DU": "0.2"}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= D(bounds[cid]), cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (14, 5)


# -- dominio de las entradas nuevas ------------------------------------------------------------

def test_trayectoria_igual_que_cenital():
    z = P.orbita_desde_apagado(mu="3.9860E5 km^3/s^2", r="6378.1363 km", speed="3 km/s", zenith_angle="60 deg")
    assert (z.ellipse.e - si().ellipse.e).copy_abs() < D("1E-40") and (si().flight_path_deg - 30).copy_abs() < D("1E-40")


def test_canonico_igual_que_si_escalado():
    """Oráculo metamórfico: con la DU y la referencia coherentes (√(μ/R)), canónico = SI escalado."""
    mu, R = D("3.9860E5"), D("6378.1363")
    ref = (mu / R).sqrt()
    c = P.orbita_desde_apagado(mu="1 DU^3/TU^2", r="1 DU", speed="3 km/s", reference_speed=f"{ref} km/s",
                               flight_path_angle="30 deg")
    assert (c.ellipse.e - si().ellipse.e).copy_abs() < D("1E-40")
    assert (c.ellipse.a_m * R - si().ellipse.a_km).copy_abs() < D("1E-35")


@pytest.mark.parametrize("kw", [
    dict(zenith_angle="60 deg"),                 # dos ángulos
    dict(flight_path_angle=None),                # ninguno
    dict(reference_speed=None),                  # canónico sin referencia
    dict(r="6378 km"),                           # r no canónico
])
def test_canonico_invalido(kw):
    from academic_core.domain.circuits.control.errors import ControlError
    base = dict(mu="1 DU^3/TU^2", r="1 DU", speed="3 km/s", reference_speed="7.9054 km/s",
                flight_path_angle="30 deg")
    base.update(kw)
    with pytest.raises(ControlError):
        P.orbita_desde_apagado(**base)


def test_si_rechaza_referencia_y_du_ausente():
    from academic_core.domain.circuits.control.errors import ControlError
    with pytest.raises(ControlError):
        P.orbita_desde_apagado(mu="3.9860E5 km^3/s^2", r="6378.1363 km", speed="3 km/s",
                               flight_path_angle="30 deg", reference_speed="7.9 km/s")
    c = P.orbita_desde_apagado(mu="1 DU^3/TU^2", r="1 DU", speed="3 km/s", reference_speed="7.9054 km/s",
                               flight_path_angle="30 deg")
    with pytest.raises(ControlError):
        _ = c.ra_km_from_du
