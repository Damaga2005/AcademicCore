# SPDX-License-Identifier: MIT
"""Dominio de ``patched_mission`` / ``problems.mision_conicas_empalmadas``.

Oráculos independientes:
- Hohmann en forma cerrada: V∞1 = √(2r2/(r1+r2)) − 1 y V∞2 = √(1/r2) − √(2r1/(r2(r1+r2))). El motor llega por
  energía, momento angular y la ley de cosenos.
- Energía heliocéntrica tras el sobrevuelo por V3²/2 − 1/r frente a componentes.
- Simetría: con β2 = 180° (Hohmann), sobre y bajo dan el mismo V3.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


BASE = dict(departure_radius="1 AU", arrival_radius="1.524 AU", sun_ref_speed="29.784852 km/s",
            departure_ref_speed="7.9053661 km/s", parking_radius="1.05 DU", arrival_mu="4.305E4 km^3/s^2",
            arrival_body_radius="3380 km", periapsis_radius="1.1 DU", flyby_side="over")


def run(**kw):
    d = dict(BASE)
    d.update(kw)
    if "transfer_a" not in d and "transfer_period" not in d:
        d["transfer_period"] = "2 yr"
    return P.mision_conicas_empalmadas(**d)


@pytest.mark.parametrize("r2", ["1.524", "5.2", "1.3"])
def test_hohmann_forma_cerrada(r2):
    r1, r2d = D(1), D(r2)
    m = run(arrival_radius=f"{r2} AU", transfer_a=f"{(r1 + r2d) / 2} AU")
    v1 = (2 * r2d / (r1 + r2d)).sqrt()
    vinf2 = (1 / r2d).sqrt() - (2 * r1 / (r2d * (r1 + r2d))).sqrt()
    assert (m.v_inf1_sun - (v1 - 1)).copy_abs() < D("1E-40")
    assert (m.v_inf2_sun - vinf2).copy_abs() < D("1E-20")      # φ2 = acos(≈1): pérdida de cifras en el ápside
    assert (m.deg("beta2_rad") - 180).copy_abs() < D("1E-15") and m.e_transfer > 0


def test_sobrevuelo_simetrico_en_hohmann():
    a = run(transfer_a="1.262 AU", flyby_side="over")
    b = run(transfer_a="1.262 AU", flyby_side="under")
    assert (a.v3 - b.v3).copy_abs() < D("1E-15") and (a.phi3_rad + b.phi3_rad).copy_abs() < D("1E-15")


def test_sobrevuelo_bajo_y_sobre_difieren():
    a, b = run(flyby_side="over"), run(flyby_side="under")
    assert a.deg("beta3_rad") < a.deg("beta2_rad") < b.deg("beta3_rad")
    assert a.energy3 != b.energy3


def test_periodo_igual_que_semieje():
    a = run()
    b = run(transfer_period=None, transfer_a=f"{a.a_transfer} AU")
    assert (a.v3 - b.v3).copy_abs() < D("1E-40")


def test_referencia_desde_mu_y_radio():
    a = run(departure_ref_speed=None, departure_mu="398600.4418 km^3/s^2", departure_body_radius="6378.137 km")
    assert (a.v_inf1 - run().v_inf1).copy_abs() < D("1E-6")
    assert (run().arrival_ref_speed_km_s - D("3.5688")).copy_abs() < D("1E-4")


def test_captura_frena_y_d_coherente():
    m = run()
    assert m.dv_capture < 0 and m.aim_distance > m.r_p and m.e_arrival > 1 and m.e_escape > 1


@pytest.mark.parametrize("kw,status", [
    (dict(transfer_period=None, transfer_a="0.9 AU"), ControlStatus.INVALID),      # a ≤ r1
    (dict(transfer_period="1.05 yr"), ControlStatus.UNSUPPORTED),                    # Marte fuera del afelio
    (dict(arrival_radius="0.7 AU"), ControlStatus.UNSUPPORTED),                     # interior
    (dict(periapsis_radius="0.9 DU"), ControlStatus.INVALID),                       # bajo la superficie
    (dict(parking_radius="0.5 DU"), ControlStatus.INVALID),
    (dict(flyby_side="side"), ControlStatus.INVALID),
    (dict(transfer_period="2 yr", transfer_a="1.6 AU"), ControlStatus.INVALID),     # periodo y a a la vez
    (dict(departure_ref_speed=None), ControlStatus.INVALID),                        # sin referencia
    (dict(departure_radius="1 km"), ControlStatus.INVALID),                         # unidad
    (dict(transfer_period="2 s"), ControlStatus.INVALID),
])
def test_invalidos(kw, status):
    with pytest.raises(ControlError) as ei:
        run(**kw)
    assert ei.value.status == status
