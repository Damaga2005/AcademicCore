# SPDX-License-Identifier: MIT
"""Biblioteca de materiales con procedencia (capa 93, AE-STR-002).

Oráculo manual (float): rigidez específica E/ρ, velocidad de onda
√(E/ρ), tensión térmica E·α·ΔT, deformación de fluencia σy/E y
ΔT hasta fluencia σy/(E·α) sobre valores de ejemplo aportados por el
llamante (sin tabla embebida).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    MaterialSpec,
    material_derived_properties,
    material_from_data,
    material_from_registry,
    validate_material,
)

SPEC = MaterialSpec("Ejemplo (datos del usuario)", D("200000000000"),
                    D("0.3"), D(7850), D("0.000012"),
                    "Datos introducidos por el usuario (ejemplo)",
                    D("250000000"))


def test_propiedades_derivadas_a_mano():
    r = material_derived_properties(SPEC, delta_t_k=D(50))
    assert float(r.specific_stiffness_m2_s2) == pytest.approx(
        200e9 / 7850.0, rel=1e-12)
    assert float(r.bar_wave_speed_m_s) == pytest.approx(
        math.sqrt(200e9 / 7850.0), rel=1e-12)
    assert float(r.thermal_stress_pa) == pytest.approx(
        200e9 * 12e-6 * 50.0, rel=1e-12)
    assert float(r.yield_strain) == pytest.approx(250e6 / 200e9, rel=1e-12)
    assert float(r.delta_t_to_yield_k) == pytest.approx(
        250e6 / (200e9 * 12e-6), rel=1e-12)


def test_sin_alpha_ni_fluenia():
    spec = MaterialSpec("Genérico", D("100000000000"), D("0.25"), D(5000),
                        None, "Fuente del llamante")
    r = material_derived_properties(spec)
    assert r.thermal_stress_pa is None
    assert r.yield_strain is None
    assert r.delta_t_to_yield_k is None
    assert float(r.specific_stiffness_m2_s2) == pytest.approx(2.0e7, rel=1e-12)


def test_registro_y_validacion():
    reg = {"Ejemplo (datos del usuario)": SPEC}
    assert material_from_registry(reg, "Ejemplo (datos del usuario)") == \
        validate_material(SPEC)
    with pytest.raises(ControlError):
        material_from_registry(reg, "Acero")
    bad_nu = MaterialSpec("X", D(100), D("0.5"), D(1000), None, "fuente")
    with pytest.raises(ControlError):
        validate_material(bad_nu)
    with pytest.raises(ControlError):
        validate_material(
            MaterialSpec("X", D(100), D("0.3"), D(1000), None, "  "))
    with pytest.raises(ControlError):
        validate_material(object())
    via_data = material_from_data(
        designation="Ejemplo (datos del usuario)",
        youngs_modulus_pa=D("200000000000"), poisson_ratio=D("0.3"),
        density_kg_m3=D(7850), thermal_expansion_per_k=D("0.000012"),
        yield_strength_pa=D("250000000"),
        source="Datos introducidos por el usuario (ejemplo)",
        delta_t_k=D(50))
    assert via_data.thermal_stress_pa is not None


def test_materiales_embebidos_con_procedencia_archivada():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.orbital.materials import (
        embedded_material,
        embedded_materials,
        material_derived_properties,
    )

    names = [m.designation for m in embedded_materials()]
    assert len(names) >= 5
    st = embedded_material("Steel, high strength 4340")
    assert st.youngs_modulus_pa == DD("210e9")
    assert st.density_kg_m3 == DD("7800")
    assert st.yield_strength_pa == DD("1240e6")
    assert "mit-3-11-props.pdf" in st.source
    dv = material_derived_properties(st, delta_t_k=DD(100))
    assert float(dv.bar_wave_speed_m_s) == pytest.approx(5188.7, abs=2.0)
    assert dv.delta_t_to_yield_k is not None
    assert float(dv.delta_t_to_yield_k) == pytest.approx(
        1240e6 / (210e9 * 14e-6), rel=1e-9)
    ti = embedded_material("Titanium alloy (6Al4V)")
    assert ti.youngs_modulus_pa == DD("100e9") and ti.poisson_ratio == DD("0.36")
    with pytest.raises(ControlError):
        embedded_material("Adamantium")


def test_biblioteca_embebida_completa_filtrada():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.orbital.materials import (
        embedded_material,
        embedded_materials,
    )

    ms = embedded_materials()
    assert len(ms) >= 28
    names = {m.designation for m in ms}
    assert "CFRP Laminate (graphite)" not in names  # fila inconsistente (G/E) excluida
    assert "Copper alloys" in names and "Titanium alloy (6Al4V)" in names
    assert embedded_material("Copper alloys").youngs_modulus_pa == DD("135e9")
    assert embedded_material("Alumina (Al2O3)").yield_strength_pa == DD("4800e6")
    assert embedded_material("Silicon Carbide (SiC)").youngs_modulus_pa == DD("450e9")
