# SPDX-License-Identifier: MIT
"""AE diseño con J2: sol-síncrona, inclinación crítica y Molniya (``orbit_design``).

Oráculo independiente: las fórmulas de primer orden en coma flotante (``math``), escritas
aquí por separado, y propiedades (umbral de existencia, monotonía, simetría prógrada/
retrógrada). No hay caso oficial con solución impresa (regla 11) en este corte: se buscó y
no se encontró una fuente accesible; queda como hueco en la matriz.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import orbit_design as OD
from academic_core.domain.circuits.orbital import problems as P

MU, R, J2, YEAR = D("3.986004418E14"), D("6378137"), D("0.00108263"), D("31556925.2")
MUF, RF, J2F, YEARF = float(MU), float(R), float(J2), float(YEAR)
TXT = dict(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", j2="0.00108263",
           year="31556925.2 s")


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def sso_float(a, e):
    n = math.sqrt(MUF / a ** 3)
    p = a * (1 - e * e)
    return math.degrees(math.acos(-(2 * math.pi / YEARF) / (1.5 * n * J2F * (RF / p) ** 2)))


@pytest.mark.parametrize("h_km, e", [(300, 0), (800, 0), (1500, 0), (4000, 0), (800, 0.05), (2000, 0.2)])
def test_sun_synchronous_float_oracle(h_km, e):
    a = (RF + h_km * 1000) / (1 - e) if e else RF + h_km * 1000
    res = OD.sun_synchronous_inclination(D(repr(a)), D(repr(e)), MU, R, J2, YEAR)
    assert res.verified and float(res.inclination_deg) == pytest.approx(sso_float(a, e), rel=1e-12)
    assert 90 < float(res.inclination_deg) < 180
    assert float(res.raan_rate_deg_day) == pytest.approx(360 * 86400 / YEARF, rel=1e-12)


def test_sun_synchronous_monotone_and_existence_threshold():
    incs = [OD.sun_synchronous_inclination(R + D(h * 1000), D(0), MU, R, J2, YEAR).inclination_deg
            for h in (300, 600, 1000, 2000, 5000)]
    assert incs == sorted(incs)  # más alta → más retrógrada
    # umbral circular: cos i = −1 ⇔ 1,5·sqrt(μ)·J2·R²·a^(-7/2) = 2π/año
    a_max = (1.5 * math.sqrt(MUF) * J2F * RF ** 2 * YEARF / (2 * math.pi)) ** (2 / 7)
    below = OD.sun_synchronous_inclination(D(repr(a_max * 0.999)), D(0), MU, R, J2, YEAR)
    assert float(below.inclination_deg) > 175
    with pytest.raises(ControlError) as exc:
        OD.sun_synchronous_inclination(D(repr(a_max * 1.001)), D(0), MU, R, J2, YEAR)
    assert exc.value.status is ControlStatus.UNSUPPORTED


def test_sun_synchronous_invalid():
    for args in ((R - 1, D(0)), (R + D(800000), D(1)), (R + D(800000), D(-0.1)),
                 (D(7000000), D("0.2"))):  # perigeo dentro de la Tierra en el último
        with pytest.raises(ControlError):
            OD.sun_synchronous_inclination(args[0], args[1], MU, R, J2, YEAR)
    with pytest.raises(ControlError):
        OD.sun_synchronous_inclination(R + D(800000), D(0), MU, R, J2, 31556925.2)


def test_critical_inclination():
    assert float(OD.critical_inclination()) == pytest.approx(math.asin(math.sqrt(0.8)), rel=1e-15)
    assert float(OD.critical_inclination(True)) == pytest.approx(math.pi - math.asin(math.sqrt(0.8)),
                                                                 rel=1e-15)


@pytest.mark.parametrize("retro", [False, True])
def test_molniya_float_oracle(retro):
    t, hp = 43082.05, 500e3  # medio día sidéreo, perigeo a 500 km
    res = OD.molniya_design(D("43082.05"), D(500000), MU, R, J2, retrograde=retro)
    assert res.verified
    a = (MUF * (t / (2 * math.pi)) ** 2) ** (1 / 3)
    e = 1 - (RF + hp) / a
    assert float(res.a_m) == pytest.approx(a, rel=1e-13) and float(res.e) == pytest.approx(e, rel=1e-12)
    assert float(res.ra_m) == pytest.approx(2 * a - RF - hp, rel=1e-13)
    i = math.asin(math.sqrt(0.8))
    i = math.pi - i if retro else i
    n, p = math.sqrt(MUF / a ** 3), a * (1 - e * e)
    raan = -1.5 * n * J2F * (RF / p) ** 2 * math.cos(i) * 86400 * 180 / math.pi
    assert float(res.raan_rate_deg_day) == pytest.approx(raan, rel=1e-10)
    assert (raan > 0) is retro
    assert res.perigee_rate_deg_day.copy_abs() < D("1E-30")


def test_molniya_invalid():
    with pytest.raises(ControlError):  # perigeo por encima del semieje
        OD.molniya_design(D(5000), D(500000), MU, R, J2)
    with pytest.raises(ControlError):
        OD.molniya_design(D("43082"), D(0), MU, R, J2)


def test_statement_entries_and_fail_closed(monkeypatch):
    res = P.orbita_sol_sincrona(**TXT, altitude="800 km")
    assert float(res.inclination_deg) == pytest.approx(sso_float(RF + 8e5, 0), rel=1e-12)
    assert P.orbita_sol_sincrona(**TXT, a="7178.137 km").inclination_rad == res.inclination_rad
    with pytest.raises(ControlError):
        P.orbita_sol_sincrona(**TXT)
    mol = P.orbita_molniya(mu=TXT["mu"], body_radius=TXT["body_radius"], j2=TXT["j2"],
                           period="718.0342 min", perigee_altitude="500 km")
    assert mol.verified and 26000 < float(mol.a_km) < 27000
    from academic_core.domain.circuits.orbital import transfers as T

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(OD, "compare", broken)
    for call in (lambda: P.orbita_sol_sincrona(**TXT, altitude="800 km"),
                 lambda: P.orbita_molniya(mu=TXT["mu"], body_radius=TXT["body_radius"], j2=TXT["j2"],
                                          period="718.0342 min", perigee_altitude="500 km")):
        with pytest.raises(ControlError) as exc:
            call()
        assert exc.value.status is ControlStatus.INCONSISTENT
