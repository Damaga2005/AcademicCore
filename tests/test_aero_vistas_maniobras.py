# SPDX-License-Identifier: MIT
"""Vistas de presentación añadidas para la validación UCSD: energías, Δi en grados, adelanto y fase.

Se contrastan por un camino distinto: energía por vis-viva con las velocidades del propio resultado
(v²/2 − μ/r), y la condición de llegada por propagación de posiciones."""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU = "3.986E5 km^3/s^2"


@pytest.mark.parametrize("r1,r2", [("6570 km", "42160 km"), ("7000 km", "9000 km"), ("42160 km", "6570 km")])
def test_energias_por_vis_viva(r1, r2):
    h = P.hohmann_alrededor(mu=MU, r1=r1, r2=r2)
    mu = h.mu_m3_s2
    vv = lambda v, r: (v * v / 2 - mu / r) / D(10) ** 6
    assert abs(h.transfer_energy_km2_s2 - vv(h.v_transfer_1_m_s, h.r1_m)) < D("1E-30")
    assert abs(h.transfer_energy_km2_s2 - vv(h.v_transfer_2_m_s, h.r2_m)) < D("1E-30")
    assert abs(h.energy_1_km2_s2 - vv(h.v_circ_1_m_s, h.r1_m)) < D("1E-30")
    assert abs(h.energy_2_km2_s2 - vv(h.v_circ_2_m_s, h.r2_m)) < D("1E-30")


def test_energia_orbita_circular():
    o = P.orbita_circular(mu=MU, r="6628 km")
    assert abs(o.energy_km2_s2 - (-(o.v_km_s ** 2) / 2)) < D("1E-30")


@pytest.mark.parametrize("i1,i2,deg", [("28 deg", "57 deg", "29"), ("57 deg", "28 deg", "29"), ("0 deg", "90 deg", "90")])
def test_delta_i_deg_en_valor_absoluto(i1, i2, deg):
    p = P.cambio_de_plano(mu=MU, inclination_1=i1, inclination_2=i2, r="7000 km")
    assert abs(p.delta_i_deg - D(deg)) < D("1E-40") and p.v_km_s * 1000 == p.v_m_s


def test_adelanto_fase_y_minutos():
    f = P.fechas_hohmann(mu_sun=MU, distance_1="6570 km", distance_2="42160 km", theta_1="0 deg", theta_2="180 deg")
    assert abs(f.lead_angle_rad + f.phase_at_departure_rad - decimal_pi()) < D("1E-40")
    assert abs(f.lead_angle_rad - f.n2_rad_s * f.transfer_time_s) < D("1E-40")
    assert abs(f.departure_min * 60 - f.departure_s) < D("1E-40")
    # al salir, la fase objetivo − interceptor propagada desde t0 es la fase de salida
    pi = decimal_pi()
    fase = pi + (f.n2_rad_s - f.n1_rad_s) * f.departure_s
    assert abs(fase - f.phase_at_departure_rad) < D("1E-35")


# -- cambio combinado de i y Ω, modo canónico y argumento de latitud del nodo --------------------

import math  # noqa: E402
import random  # noqa: E402

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus  # noqa: E402


def _u_float(i1, o1, i2, o2):
    """u del nodo de latitud positiva en la órbita 1, por rotaciones en float (oráculo)."""
    n = lambda i, o: (math.sin(i) * math.sin(o), -math.sin(i) * math.cos(o), math.cos(i))
    a, b = n(i1, o1), n(i2, o2)
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    if c[2] < 0:
        c = tuple(-x for x in c)
    nn = math.sqrt(sum(x * x for x in c))
    x = tuple(v / nn for v in c)
    node = (math.cos(o1), math.sin(o1), 0.0)
    perp = (-math.sin(o1) * math.cos(i1), math.cos(o1) * math.cos(i1), math.sin(i1))   # h × N
    return math.atan2(sum(p * q for p, q in zip(x, perp)), sum(p * q for p, q in zip(x, node))) % (2 * math.pi)


def test_u_oraculo_float():
    rng = random.Random(3)
    for _ in range(30):
        i1, i2 = rng.uniform(1, 179), rng.uniform(1, 179)
        o1, o2 = rng.uniform(0, 360), rng.uniform(0, 360)
        nd = P.nodos_interseccion(inclination_1=f"{i1} deg", raan_1=f"{o1} deg",
                                  inclination_2=f"{i2} deg", raan_2=f"{o2} deg")
        u = _u_float(*map(math.radians, (i1, o1, i2, o2)))
        assert abs(math.remainder(float(nd.arg_latitude_1_orbit_1_rad) - u, 2 * math.pi)) < 1e-9
        # simetría: intercambiando las órbitas, u en la órbita 2 es el u en la órbita 1 del caso intercambiado
        u2 = _u_float(*map(math.radians, (i2, o2, i1, o1)))
        assert abs(math.remainder(float(nd.arg_latitude_1_orbit_2_rad) - u2, 2 * math.pi)) < 1e-9


def test_u_orbita_ecuatorial_no_definido():
    nd = P.nodos_interseccion(inclination_1="0 deg", raan_1="0 deg", inclination_2="30 deg", raan_2="10 deg")
    with pytest.raises(ControlError) as e:
        _ = nd.arg_latitude_1_orbit_1_rad
    assert e.value.status is ControlStatus.UNSUPPORTED
    assert nd.arg_latitude_1_orbit_2_rad >= 0


def test_combinado_con_mismo_nodo_es_simple():
    a = P.cambio_de_plano(mu=MU, inclination_1="28 deg", inclination_2="57 deg", r="7000 km")
    b = P.cambio_de_plano(mu=MU, inclination_1="28 deg", inclination_2="57 deg", r="7000 km",
                          raan_1="40 deg", raan_2="40 deg")
    assert abs(a.dv_m_s - b.dv_m_s) < D("1E-30")


def test_canonico_igual_a_si_escalado():
    """Mismo problema en SI y en canónicas: Δv_SI = Δv_can · √(μ/DU)."""
    du, mu = D("6378137"), D("3.986004418E14")
    si = P.cambio_de_plano(mu="3.986004418E14 m^3/s^2", r="11480646.6 m", **{
        "inclination_1": "55 deg", "raan_1": "0 deg", "inclination_2": "40 deg", "raan_2": "45 deg"})
    can = P.cambio_de_plano(mu="1 DU^3/TU^2", r="1.8 DU", inclination_1="55 deg", raan_1="0 deg",
                            inclination_2="40 deg", raan_2="45 deg")
    assert abs(si.dv_m_s - can.dv * (mu / du).sqrt()) < D("1E-20")
    assert can.units == "canonical" and si.units == "SI"


@pytest.mark.parametrize("kw", [
    dict(mu="1 DU^3/TU^2", altitude="1 DU", body_radius="1 DU"),
    dict(mu="1 DU^3/TU^2"),
    dict(mu="1 DU^3/TU^2", r="1.8 DU", a="1.8 DU"),
    dict(mu="1 DU^3/TU^2", r="1.8 km"),
    dict(mu="1 DU^3/TU^2", r="-1.8 DU"),
    dict(mu=MU, r="7000 km", raan_1="0 deg"),
    dict(mu=MU, r="7000 km", raan_2="45 deg"),
    dict(mu="1 DU^3/TU^2", r="1.8 DU", body_radius="1 DU"),
])
def test_rechazos_cambio_de_plano(kw):
    with pytest.raises(ControlError):
        P.cambio_de_plano(inclination_1="10 deg", inclination_2="20 deg", **kw)
