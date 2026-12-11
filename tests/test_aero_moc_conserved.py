# SPDX-License-Identifier: MIT
"""MoC axisimétrico con cierre integral de masa (λ calibrado por secante).

La red sin cerrar (λ=1) deja (h/rt)² un ~22 % por debajo de A/A* y el déficit
crece al refinar (estructural). El solver conservado impone por construcción
la altura isentrópica √(A/A*)·rt y el Mach de salida; λ≠1 y el diagnóstico de
trazado (altura de la streamline del hombro, masa media por tubo) miden el
resto de inconsistencia local no cerrada. Tolerancias fijadas a la evidencia
observada (Me=2,4: λ=0,804, trazada −3,7 %, masa media 0,94)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.moc_nozzle import (
    moc_axisymmetric_nozzle_conserved,
    moc_minimum_length_nozzle,
)


def test_conserved_cierra_area_mach_y_acorta():
    r = moc_axisymmetric_nozzle_conserved(
        exit_mach=D("2.4"), gamma=D("1.4"), throat_radius_m=D(1),
        n_characteristics=12)
    # Área exacta por construcción (error observado <0,01 %; tolerancia 0,5 %).
    assert abs(float(r.exit_height_m) / float(r.required_exit_height_m) - 1) < 0.005
    assert abs(float(r.exit_mach) - 2.4) < 1e-4
    assert abs(float(r.wall_points[-1].theta_rad)) < 1e-6
    # λ calibrado observado 0,804: cierre integral con fuente atenuada.
    assert 0.7 < float(r.source_scale) < 0.9
    # Diagnóstico de trazado: la streamline del hombro cierra al −3,7 % y la
    # masa media por tubo a 0,94 (no es conservación local exacta).
    assert abs(float(r.traced_exit_height_m) / float(r.required_exit_height_m) - 1) < 0.06
    assert 0.85 < float(r.mean_mass_ratio) < 1.05
    # Longitud menor que la planar de igual diseño (observado 5,37 < 7,82).
    pla = moc_minimum_length_nozzle(
        exit_mach=D("2.4"), gamma=D("1.4"), throat_half_height_m=D(1),
        n_characteristics=12)
    assert float(r.length_m) < float(pla.length_m)
    pts = [(float(p.x_m), float(p.y_m)) for p in r.wall_points]
    assert all(b[0] > a[0] for a, b in zip(pts, pts[1:]))
    assert all(b[1] >= a[1] - 1e-9 for a, b in zip(pts, pts[1:]))


def test_conserved_autosimilar_en_rt():
    r1 = moc_axisymmetric_nozzle_conserved(
        exit_mach=D("2.4"), gamma=D("1.4"), throat_radius_m=D(1),
        n_characteristics=12)
    r2 = moc_axisymmetric_nozzle_conserved(
        exit_mach=D("2.4"), gamma=D("1.4"), throat_radius_m=D("2.5"),
        n_characteristics=12)
    assert abs(float(r2.height_ratio) / float(r1.height_ratio) - 1) < 0.005
    assert abs(float(r2.source_scale) - float(r1.source_scale)) < 0.02
    assert abs(float(r2.length_m) / float(r1.length_m) - 2.5) < 0.025


def test_conserved_me3_cierra_area_con_deficit_local():
    r = moc_axisymmetric_nozzle_conserved(
        exit_mach=D("3.0"), gamma=D("1.4"), throat_radius_m=D(1),
        n_characteristics=12)
    assert abs(float(r.exit_height_m) / float(r.required_exit_height_m) - 1) < 0.005
    assert abs(float(r.exit_mach) - 3.0) < 1e-4
    # λ observado 0,673 a Me=3 (el cierre integral exige atenuar más la fuente).
    assert 0.55 < float(r.source_scale) < 0.8
    assert abs(float(r.traced_exit_height_m) / float(r.required_exit_height_m) - 1) < 0.06
    # A Me=3 el trazador de campo cercano mide masa media 0,66: el cierre es
    # integral (área/Mach), no local por tubo; se fija como evidencia, no como meta.
    assert 0.5 < float(r.mean_mass_ratio) < 0.85


def test_conserved_dominio():
    with pytest.raises(ControlError):
        moc_axisymmetric_nozzle_conserved(exit_mach=D(1), gamma=D("1.4"),
                                          throat_radius_m=D(1))
    with pytest.raises(ControlError):
        moc_axisymmetric_nozzle_conserved(exit_mach=D("2.4"), gamma=D("1.4"),
                                          throat_radius_m=D(1), n_characteristics=5)
    with pytest.raises(ControlError):
        moc_axisymmetric_nozzle_conserved(exit_mach=D("2.4"), gamma=D(1),
                                          throat_radius_m=D(1))