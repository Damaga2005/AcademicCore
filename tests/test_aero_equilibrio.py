# SPDX-License-Identifier: MIT
"""Equilibrio químico (T,P) y adiabático contra oráculos float independientes.

Las especies entran como datos (coeficientes NASA construidos desde ΔHf y S° a 298 K
con Cp constante: el motor no embebe ninguna tabla). El oráculo de composición es una
minimización de Gibbs en float con scipy (SLSQP), camino numérico distinto del Newton
Decimal del motor."""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.optimize import minimize

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.equilibrium import (
    SpeciesThermo,
    adiabatic_equilibrium_temperature,
    equilibrium_tp,
    nasa_h_over_rt,
    nasa_s_over_r,
    species_enthalpy_j_mol,
)

R_F = 8.31446261815324
T0 = 298.15


def _sp(name, atoms, cp_r, dh_j_mol, s_j_mol_k):
    a6 = dh_j_mol / R_F - cp_r * T0
    a7 = s_j_mol_k / R_F - cp_r * math.log(T0)
    return SpeciesThermo(
        name=name, atoms=tuple(D(a) for a in atoms),
        nasa_coeffs=(D(str(cp_r)), D(0), D(0), D(0), D(0), D(str(a6)), D(str(a7))),
        t_min_k=D(200), t_max_k=D(6000))


SPECIES = (
    _sp("H2", (2, 0), 3.47, 0.0, 130.68),
    _sp("O2", (0, 2), 3.53, 0.0, 205.15),
    _sp("H2O", (2, 1), 4.04, -241826.0, 188.83),
)
ELEMENTS = ("H", "O")


def _gamma_float(sp, temp_k, pressure_bar):
    g = float(nasa_h_over_rt(sp.nasa_coeffs, D(temp_k))) - float(
        nasa_s_over_r(sp.nasa_coeffs, D(temp_k)))
    return g + math.log(pressure_bar)


def _scipy_equilibrium(temp_k, pressure_bar, balance):
    gamma = np.array([_gamma_float(sp, temp_k, pressure_bar) for sp in SPECIES])
    amat = np.array([[float(sp.atoms[j]) for sp in SPECIES] for j in range(2)])
    bal = np.array(balance, float)

    def gibbs(n):
        ntot = n.sum()
        return float(np.sum(n * (gamma + np.log(np.maximum(n, 1e-300) / ntot))))

    def jac(n):
        ntot = n.sum()
        return gamma + np.log(np.maximum(n, 1e-300) / ntot)

    res = minimize(gibbs, np.array([0.5, 0.25, 0.5]), jac=jac, bounds=[(1e-14, None)] * 3,
                   constraints=[{"type": "eq", "fun": lambda n: amat @ n - bal,
                                 "jac": lambda n: amat}],
                   method="SLSQP", options={"ftol": 1e-14, "maxiter": 500})
    return res.x


def test_equilibrio_tp_298_casi_todo_agua():
    eq = equilibrium_tp(species=SPECIES, elements=ELEMENTS, atom_balance=(D(2), D(1)),
                        temperature_k=D("298.15"), pressure_bar=1)
    moles = {n: float(m) for n, m in zip(eq.species_names, eq.moles)}
    total = sum(moles.values())
    assert moles["H2O"] / total > 0.999
    # Balance atómico exacto
    assert abs(2 * moles["H2"] + 2 * moles["H2O"] - 2) < 1e-9
    assert abs(2 * moles["O2"] + moles["H2O"] - 1) < 1e-9
    # Estacionaridad con los potenciales devueltos (condición de Lagrange, float)
    pot = [float(p) for p in eq.element_potentials]
    for sp in SPECIES:
        n_i = moles[sp.name]
        stat = (_gamma_float(sp, 298.15, 1.0) + math.log(n_i / total)
                + sum(float(sp.atoms[j]) * pot[j] for j in range(2)))
        assert abs(stat) < 1e-6


@pytest.mark.parametrize("temp_k,pressure", [(298.15, 1.0), (3000.0, 100.0), (2000.0, 10.0)])
def test_equilibrio_tp_contra_scipy(temp_k, pressure):
    eq = equilibrium_tp(species=SPECIES, elements=ELEMENTS, atom_balance=(D(2), D(1)),
                        temperature_k=D(str(temp_k)), pressure_bar=D(str(pressure)))
    got = np.array([float(m) for m in eq.moles])
    exp = _scipy_equilibrium(temp_k, pressure, (2.0, 1.0))
    got_f = got / got.sum()
    exp_f = exp / exp.sum()
    assert np.max(np.abs(got_f - exp_f)) < 2e-3


def test_temperatura_adiabatica_balance_entalpico():
    res = adiabatic_equilibrium_temperature(
        species=SPECIES, elements=ELEMENTS, reactant_moles=(D(2), D(1), D(0)),
        reactant_temperature_k=D("298.15"), pressure_bar=1,
        t_low_k=D(500), t_high_k=D(4000))
    temp = float(res.temperature_k)
    assert 2000.0 < temp < 3800.0
    moles = {n: float(m) for n, m in zip(res.equilibrium.species_names,
                                        res.equilibrium.moles)}
    h_eq = sum(moles[sp.name] * float(species_enthalpy_j_mol(
        coeffs=sp.nasa_coeffs, temperature_k=res.temperature_k)) for sp in SPECIES)
    h_react = float(res.reactant_enthalpy_j)
    # H(reactantes) = 0 exacto con estos coeficientes (ΔHf=0 en H2/O2): el residuo se
    # juzga en absoluto (bisección de 0.01 K × Cp total ~ 40 J/K ≈ 0.4 J).
    assert abs(h_eq - h_react) < 5.0
    # Balance atómico de reactantes: H=4, O=2 (2 mol H2 + 1 mol O2)
    assert abs(2 * moles["H2"] + 2 * moles["H2O"] - 4) < 1e-7
    assert abs(2 * moles["O2"] + moles["H2O"] - 2) < 1e-7
    # Con disociación apreciable a esa T (no todo es agua)
    assert moles["H2O"] / sum(moles.values()) < 0.999


def test_equilibrio_dominio():
    with pytest.raises(ControlError):
        equilibrium_tp(species=SPECIES, elements=ELEMENTS, atom_balance=(D(2), D(1)),
                       temperature_k=D(100), pressure_bar=1)
    with pytest.raises(ControlError):
        equilibrium_tp(species=SPECIES, elements=ELEMENTS, atom_balance=(D(2), D(1)),
                       temperature_k=D("298.15"), pressure_bar=0)


def _cp_r(sp, temp):
    a = [float(c) for c in sp.nasa_coeffs]
    return a[0] + a[1] * temp + a[2] * temp ** 2 + a[3] * temp ** 3 + a[4] * temp ** 4


def test_biblioteca_nasa7_embebida_cp_hf_y_continuidad():
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.orbital.thermo_species import (
        embedded_species,
        nasa7_species,
    )

    assert _cp_r(nasa7_species("H2", "low"), 298.15) == pytest.approx(3.468, abs=0.01)
    assert _cp_r(nasa7_species("O2", "low"), 298.15) == pytest.approx(3.533, abs=0.01)
    assert _cp_r(nasa7_species("H2O", "low"), 298.15) == pytest.approx(4.04, abs=0.01)
    assert _cp_r(nasa7_species("CO2", "low"), 298.15) == pytest.approx(4.466, abs=0.02)
    for name in ("H2", "O2", "H2O", "CO", "CO2", "OH", "H", "O", "CH4") :
        assert _cp_r(nasa7_species(name, "low"), 1000.0) == pytest.approx(
            _cp_r(nasa7_species(name, "high"), 1000.0), abs=0.02)
    h_h2o = float(species_enthalpy_j_mol(
        coeffs=nasa7_species("H2O", "low").nasa_coeffs, temperature_k=D("298.15")))
    assert h_h2o == pytest.approx(-241826.0, abs=3000.0)
    h_co2 = float(species_enthalpy_j_mol(
        coeffs=nasa7_species("CO2", "low").nasa_coeffs, temperature_k=D("298.15")))
    assert h_co2 == pytest.approx(-393522.0, abs=3000.0)
    assert [s.name for s in embedded_species(("H", "O"), "high")] == [
        "H2", "H", "O", "O2", "OH", "H2O"]
    with pytest.raises(ControlError):
        nasa7_species("Xe", "high")
    with pytest.raises(ControlError):
        nasa7_species("H2", "mid")


def test_camara_adiabatica_embebida_h2o2_y_limite_ch4():
    from academic_core.domain.circuits.orbital import problems as P

    r = P.camara_equilibrio_adiabatica(
        elements=["H", "O"], reactant_moles={"H2": "2", "O2": "1"},
        reactant_temperature="298.15 K", pressure="1 bar")
    assert 2800.0 < float(r.temperature_k) < 3500.0
    assert r.element_balance == (D(4), D(2))
    moles = dict(zip(r.species_names, r.moles))
    assert moles["H2O"] > moles["H2"] and moles["H2O"] > moles["O2"]
    assert moles["H2O"] > moles["OH"]
    assert abs(float(r.product_enthalpy_j - r.reactant_enthalpy_j)) < 100.0
    with pytest.raises(ControlError):  # límite declarado del Newton (conjunto con CH4)
        P.camara_equilibrio_adiabatica(
            elements=["C", "H", "O"], reactant_moles={"CH4": "1", "O2": "2"},
            reactant_temperature="298.15 K", pressure="1 bar")
