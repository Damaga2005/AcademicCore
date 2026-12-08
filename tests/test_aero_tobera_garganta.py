# SPDX-License-Identifier: MIT
"""AE propulsión: tobera fija dada por su garganta (``tobera_garganta`` / ``throat_nozzle``), tests de dominio.

Evidencia independiente: diferencial frente a las entradas previas ``velocidad_salida_tobera`` y ``salida_tobera``
(otro código: área de garganta desde el caudal), cálculo en float con ``math`` y casos límite (tobera adaptada,
vacío, rechazos).
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P

BASE = dict(chamber_pressure="7 MPa", chamber_temperature="3500 K", k="1.22", molar_mass="22", throat_area="0.05 m^2")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def test_diferencial_con_entradas_previas():
    x = P.tobera_garganta(**BASE, exit_pressure="50 kPa")
    ve = P.velocidad_salida_tobera(k="1.22", molar_mass="22", chamber_temperature="3500 K",
                                   chamber_pressure="7 MPa", exit_pressure="50 kPa")
    ex = P.salida_tobera(chamber_pressure="7 MPa", chamber_temperature="3500 K", k="1.22", molar_mass="22",
                         mass_flow=f"{x.mass_flow_kg_s} kg/s", exit_pressure="50 kPa")
    assert abs(x.exit_velocity_m_s - ve.ve_m_s) < D("1E-30")
    assert abs(x.exit_mach - ex.exit_mach) < D("1E-30")
    assert abs(x.area_ratio - ex.area_ratio) < D("1E-30")
    assert abs(x.exit_area_m2 - ex.exit_area_m2) < D("1E-30")


def test_oraculo_float():
    x = P.tobera_garganta(**BASE, exit_pressure="50 kPa", ambient_pressure="101325 Pa")
    g, m, tc, pc, at, pe, pa = 1.22, 22.0, 3500.0, 7e6, 0.05, 5e4, 101325.0
    r = 8314.46261815324 / m
    gam = math.sqrt(g) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    mdot = pc * at * gam / math.sqrt(r * tc)
    me = math.sqrt(2 / (g - 1) * ((pc / pe) ** ((g - 1) / g) - 1))
    ar = (1 / me) * ((1 + (g - 1) / 2 * me * me) / ((g + 1) / 2)) ** ((g + 1) / (2 * (g - 1)))
    ue = math.sqrt(2 * g / (g - 1) * r * tc * (1 - (pe / pc) ** ((g - 1) / g)))
    fv = mdot * ue + pe * ar * at
    for got, ref in ((x.mass_flow_kg_s, mdot), (x.exit_mach, me), (x.area_ratio, ar), (x.exit_velocity_m_s, ue),
                     (x.vacuum_thrust_n, fv), (x.thrust_n, fv - pa * ar * at)):
        assert math.isclose(float(got), ref, rel_tol=1e-12)


def test_adaptada_empuje_igual_a_momento():
    x = P.tobera_garganta(**BASE, exit_to_ambient_ratio="1", ambient_pressure="40 kPa")
    assert x.exit_pressure_pa == x.ambient_pressure_pa == D(40000)
    assert abs(x.thrust_n - x.mass_flow_kg_s * x.exit_velocity_m_s) < D("1E-30")


def test_vacio_sin_presion_ambiente():
    x = P.tobera_garganta(**BASE, exit_pressure="10 kPa")
    assert x.thrust_n is None and x.ambient_pressure_pa is None and x.verified
    y = P.tobera_garganta(**BASE, exit_pressure="10 kPa", ambient_pressure="0 Pa")
    assert y.thrust_n == y.vacuum_thrust_n


def test_mas_expansion_mas_empuje_en_vacio():
    lo = P.tobera_garganta(**BASE, exit_pressure="100 kPa")
    hi = P.tobera_garganta(**BASE, exit_pressure="10 kPa")
    assert hi.vacuum_thrust_n > lo.vacuum_thrust_n and hi.area_ratio > lo.area_ratio
    assert hi.mass_flow_kg_s == lo.mass_flow_kg_s and hi.c_star_m_s == lo.c_star_m_s


@pytest.mark.parametrize("kw", [
    dict(exit_pressure="10 kPa", exit_to_ambient_ratio="0.4", ambient_pressure="1 atm"),
    dict(),
    dict(exit_to_ambient_ratio="0.4"),
    dict(exit_to_ambient_ratio="0.4", ambient_pressure="0 Pa"),
    dict(exit_to_ambient_ratio="-0.4", ambient_pressure="1 atm"),
    dict(exit_to_ambient_ratio="abc", ambient_pressure="1 atm"),
    dict(exit_pressure="7 MPa"),
    dict(exit_pressure="8 MPa"),
])
def test_rechazos_salida(kw):
    with pytest.raises(ControlError) as e:
        P.tobera_garganta(**BASE, **kw)
    assert e.value.status is ControlStatus.INVALID


@pytest.mark.parametrize("field,value", [("k", "1"), ("k", "0.9"), ("molar_mass", "0"), ("throat_area", "0 m^2"),
                                         ("chamber_temperature", "0 K"), ("chamber_pressure", "-1 MPa")])
def test_rechazos_camara(field, value):
    kw = dict(BASE, **{field: value})
    with pytest.raises(ControlError) as e:
        P.tobera_garganta(**kw, exit_pressure="10 kPa")
    assert e.value.status is ControlStatus.INVALID


def test_velocidad_salida_rechaza_pe_igual_a_pc():
    # Regresión de mutación: con Pe = Pc la entrada previa devolvía ve = 0 si el límite no fuera estricto.
    with pytest.raises(ControlError) as e:
        P.velocidad_salida_tobera(k="1.22", molar_mass="22", chamber_temperature="3500 K",
                                  chamber_pressure="7 MPa", exit_pressure="7 MPa")
    assert e.value.status is ControlStatus.INVALID


# -- modo área de salida y constante del gas -----------------------------------------------------------

def test_area_de_salida_ida_y_vuelta_con_presion():
    # El área que da el modo presión, devuelta al modo área, recupera pe y Me (bisección supersónica).
    x = P.tobera_garganta(**BASE, exit_pressure="50 kPa")
    y = P.tobera_garganta(**BASE, exit_area=f"{x.exit_area_m2} m^2")
    assert abs(y.exit_pressure_pa - D(50000)) < D("1E-30") and abs(y.exit_mach - x.exit_mach) < D("1E-35")


def test_constante_del_gas_equivale_a_masa_molar():
    x = P.tobera_garganta(**BASE, exit_pressure="50 kPa")
    kw = {k: v for k, v in BASE.items() if k != "molar_mass"}
    y = P.tobera_garganta(**kw, gas_constant=str(x.gas_constant_j_kg_k), exit_pressure="50 kPa")
    assert y.molar_mass is None and abs(y.vacuum_thrust_n - x.vacuum_thrust_n) < D("1E-30")


def test_isp_coherentes():
    x = P.tobera_garganta(**BASE, exit_pressure="50 kPa", ambient_pressure="1 atm")
    g0 = D("9.80665")
    assert abs(x.isp_vacuum_s * x.mass_flow_kg_s * g0 - x.vacuum_thrust_n) < D("1E-30")
    assert abs(x.isp_s * x.mass_flow_kg_s * g0 - x.thrust_n) < D("1E-30")
    assert abs(x.isp_exit_velocity_s * g0 - x.exit_velocity_m_s) < D("1E-30")
    assert x.isp_vacuum_s > x.isp_exit_velocity_s > x.isp_s     # pe > 0 y pa > pe
    assert P.tobera_garganta(**BASE, exit_pressure="50 kPa").isp_s is None


def test_isp_none_si_empuje_no_positivo():
    x = P.tobera_garganta(**BASE, exit_pressure="1 kPa", ambient_pressure="10 MPa")
    assert x.thrust_n <= 0 and x.isp_s is None


@pytest.mark.parametrize("kw", [
    dict(exit_area="0.05 m^2"), dict(exit_area="0.04 m^2"), dict(exit_area="0.5 m^2", exit_pressure="1 kPa"),
])
def test_rechazos_area(kw):
    with pytest.raises(ControlError) as e:
        P.tobera_garganta(**BASE, **kw)
    assert e.value.status is ControlStatus.INVALID


def test_rechazo_gas_doble_o_ausente():
    kw = {k: v for k, v in BASE.items() if k != "molar_mass"}
    for extra in (dict(), dict(molar_mass="22", gas_constant="300")):
        with pytest.raises(ControlError) as e:
            P.tobera_garganta(**kw, **extra, exit_pressure="10 kPa")
        assert e.value.status is ControlStatus.INVALID


# -- ascenso vertical --------------------------------------------------------------------------------

def test_ascenso_vertical_oraculo_rk4():
    x = P.ascenso_vertical(initial_mass="50 kg", propellant_mass="35 kg", exhaust_velocity="2600 m/s",
                           mass_flow="2 kg/s", g="9.81 m/s^2")
    c, q, g, m0, n = 2600.0, 2.0, 9.81, 50.0, 20000
    tb = 35 / q
    h = v = 0.0
    dt = tb / n
    f = lambda t, v: c * q / (m0 - q * t) - g  # noqa: E731
    for i in range(n):
        t = i * dt
        k1 = f(t, v); k2 = f(t + dt / 2, v); k4 = f(t + dt, v)  # noqa: E702
        h += dt * (v + dt / 6 * (k1 + 2 * k2))
        v += dt / 6 * (k1 + 4 * k2 + k4)
    assert math.isclose(float(x.burnout_speed_m_s), v, rel_tol=1e-9)
    assert math.isclose(float(x.burnout_height_m), h, rel_tol=1e-6)
    assert x.apex_height_m == x.burnout_height_m + x.coast_height_m


def test_ascenso_vertical_rechazos():
    for kw in (dict(propellant_mass="50 kg"), dict(propellant_mass="60 kg"), dict(mass_flow="0.1 kg/s"),
               dict(exhaust_velocity="9.80665 m/s", mass_flow="50 kg/s"), dict(exhaust_velocity=None), dict(nozzle=dict(BASE, exit_pressure="1 kPa"))):
        base = dict(initial_mass="50 kg", propellant_mass="35 kg", exhaust_velocity="2600 m/s", mass_flow="2 kg/s")
        base.update(kw)
        base = {k: v for k, v in base.items() if v is not None}
        with pytest.raises(ControlError) as e:
            P.ascenso_vertical(**base)
        assert e.value.status is ControlStatus.INVALID


# -- relación de áreas y vistas ---------------------------------------------------------------------

def test_relacion_de_areas_equivale_a_area():
    x = P.tobera_garganta(**BASE, exit_area_ratio="8")
    y = P.tobera_garganta(**BASE, exit_area="0.4 m^2")
    assert x.exit_mach == y.exit_mach and x.exit_area_m2 == D("0.40")


def test_vistas_coherentes():
    x = P.tobera_garganta(**BASE, exit_area_ratio="8", ambient_pressure="1 atm")
    assert abs(x.pressure_thrust_n - (x.exit_pressure_pa - D(101325)) * x.exit_area_m2) < D("1E-30")
    assert abs(x.pressure_ratio * x.exit_pressure_pa - x.chamber_pressure_pa) < D("1E-30")
    te = x.chamber_temperature_k / (1 + (x.k - 1) / 2 * x.exit_mach ** 2)
    assert abs(x.exit_temperature_k - te) < D("1E-30")
    pi = D("3.14159265358979323846264338327950288419716939937510")
    assert abs(pi * x.exit_diameter_m ** 2 / 4 - x.exit_area_m2) < D("1E-30")
    assert x.thrust_kn * 1000 == x.thrust_n and x.momentum_thrust_kn * 1000 == x.momentum_thrust_n
    v = P.tobera_garganta(**BASE, exit_area_ratio="8")
    assert v.pressure_thrust_n is None and v.pressure_thrust_kn is None and v.thrust_kn is None


@pytest.mark.parametrize("r", ["1", "0.5", "-2"])
def test_rechazo_relacion_no_divergente(r):
    with pytest.raises(ControlError) as e:
        P.tobera_garganta(**BASE, exit_area_ratio=r)
    assert e.value.status is ControlStatus.INVALID


# -- grano sólido con regresión dada ------------------------------------------------------------------

def test_grano_area_y_diametro_equivalentes():
    pi = D("3.14159265358979323846264338327950288419716939937510")
    a = P.grano_solido(burn_rate="5 mm/s", density="1.8 g/cm^3", end_burning_diameter="0.5 m")
    b = P.grano_solido(burn_rate="5 mm/s", density="1.8 g/cm^3", burn_area=f"{pi / 16} m^2")
    assert abs(a.mass_flow_kg_s - b.mass_flow_kg_s) < D("1E-40")
    assert a.web_thickness_m is None and a.burn_time_s is None


def test_grano_completo():
    x = P.grano_solido(burn_rate="1 cm/s", density="1600 kg/m^3", burn_area="2 m^2", burn_time="30 s")
    assert x.mass_flow_kg_s == D("32.00") and x.web_thickness_m == D("0.30")


@pytest.mark.parametrize("kw", [
    dict(), dict(density="1600 kg/m^3"), dict(burn_area="1 m^2"),
    dict(density="1600 kg/m^3", burn_area="1 m^2", end_burning_diameter="1 m"),
    dict(burn_time="0 s"), dict(density="0 kg/m^3", burn_area="1 m^2"),
])
def test_grano_rechazos(kw):
    with pytest.raises(ControlError) as e:
        P.grano_solido(burn_rate="8 mm/s", **kw)
    assert e.value.status is ControlStatus.INVALID


def test_grano_rechaza_regresion_no_positiva():
    with pytest.raises(ControlError):
        P.grano_solido(burn_rate="0 mm/s", burn_time="10 s")
