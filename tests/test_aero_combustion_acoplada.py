# SPDX-License-Identifier: MIT
"""Combustión sólida acoplada (AS-16b): Pc de equilibrio grano-tobera contra oráculo float.

Sin caso oficial del acoplado: se contrasta la forma cerrada con una transcripción float
independiente y con la identidad de gastos (grano = garganta en el equilibrio hallado).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P

# Datos como de un enunciado (grano cilíndrico + gas dado); a en mm/s con Pc en Pa (convención de la fuente).
KW = dict(coefficient="0.1", exponent="0.3", density="1700 kg/m^3", channel_length="10 m",
          channel_diameter="1 m", throat_area="0.05 m^2", chamber_temperature="3000 K",
          k="1.2", molar_mass="25")


def test_equilibrio_contra_oraculo_float():
    res = P.combustion_solido_acoplado(**KW)
    # Oráculo float: c* y Pc en forma cerrada, transcritos aquí.
    r_gas = 8314.462618 / 25.0
    gam = math.sqrt(1.2) * (2 / 2.2) ** (2.2 / (2 * 0.2))
    cstar = math.sqrt(r_gas * 3000) / gam
    ab = math.pi * 1.0 * 10.0
    pc_expected = (1700 * ab * 0.1 * cstar / (1000 * 0.05)) ** (1 / (1 - 0.3))
    assert abs(float(res.chamber_pressure_pa) - pc_expected) <= 1e-9 * pc_expected
    assert abs(float(res.characteristic_velocity_m_s) - cstar) <= 1e-9 * cstar  # R* de la fuente vs motor
    assert res.verified
    # En el equilibrio, el gasto por el lado del grano (Saint-Robert) es el de la garganta.
    burn = P.combustion_solido(coefficient="0.1", exponent="0.3",
                               chamber_pressure=f"{float(res.chamber_pressure_pa):.6f} Pa",
                               density="1700 kg/m^3", channel_length="10 m", channel_diameter="1 m")
    assert abs(float(burn.mass_flow_kg_s) - float(res.mass_flow_kg_s)) <= 1e-4 * float(res.mass_flow_kg_s)


@pytest.mark.parametrize("override", [
    dict(exponent="1"),
    dict(exponent="1.5"),
    dict(exponent="-0.3"),
    dict(throat_area="0 m^2"),
    dict(k="1.0"),
    dict(molar_mass="0"),
    dict(channel_diameter="-1 m"),
])
def test_dominio(override):
    kw = dict(KW, **override)
    with pytest.raises(ControlError):
        P.combustion_solido_acoplado(**kw)