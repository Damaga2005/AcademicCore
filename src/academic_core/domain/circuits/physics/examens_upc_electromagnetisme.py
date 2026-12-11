# SPDX-License-Identifier: MIT
"""Módulo de Resolutores de Exámenes Oficiales de Electromagnetismo (UPC - ETSETB / GREELEC).

Cubre las convocatorias oficiales completas de Parciales y Finales (2018-2025):
- Esferas conductoras con corteza y conexiones a tierra (Parcial 2022, 2024, 2025; Final 2021, 2024).
- Distribuciones radiales no uniformes rho(r) = a*r^n en esferas y cilindros (Parcial 2019, 2022a, 2024; Final 2023).
- Distribuciones lineales no uniformes en arcos y varillas en U / cruzadas (Parcial 2019, 2022, 2024, 2025; Final 2021).
- Potenciales polinómicos en 3D, campo, Poisson, flujo y carga en cubo (Parcial 2022, 2022a, 2024, 2025).
- Hilo infinito y espira rectangular coplanar: fuerza neta, flujo, M y fem inducida (Final 2021, 2023).
- Solenoide con espira interior giratoria o corriente rampa: M(alpha), fem y corriente (Final 2021, 2022, 2024).
- Espira poligonal regular de n lados por Biot-Savart y límite continuo de L'Hôpital (Final 2023).
- Onda plana electromagnética con perfil arbitrario, dispersión de Maxwell y relación E/B (Final 2023, 2024).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.contract import Graph, Serie
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)
from academic_core.domain.circuits.physics.electromagnetisme_motor import (
    calculadora_conductors_i_capacitat_general,
    calculadora_distribucio_lineal_general,
    calculadora_electrostatica_continua_simetries,
    calculadora_induccio_i_acoblament_general,
    calculadora_magnetostatica_corrents_general,
    calculadora_potencial_camp_3d_poisson,
    calculadora_poynting_i_medis_general,
)

from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")  # F/m
MU_0 = 4.0 * math.pi * 1e-7   # H/m
C_LUZ = 299792458.0           # m/s
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


def esferes_conductores_closca_connexio_terra(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema de esfera conductora y corteza con conexiones a tierra (Final 29/05/2024 P1, Parcial 04/04/2022 P5).

    Delega en el motor canónico universal calculadora_conductors_i_capacitat_general, deduciendo
    la redistribución de carga por inducción electrostática total y el balance de energía en ambas vías.
    """
    return calculadora_conductors_i_capacitat_general(entrada, traza)



def densitat_volum_no_uniforme_esfera_cilindre(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribuciones radiales de carga no uniformes rho(r) = a*r^n (Parcial 03/04/2019 P2, Final 13/06/2023 P1).

    Delega en el motor canónico universal calculadora_electrostatica_continua_simetries, deduciendo
    campo, potencial y energía electrostática total mediante la Ley de Gauss y la densidad u_e = 1/2 eps_0 E^2.
    """
    return calculadora_electrostatica_continua_simetries(entrada, traza)



def distribucio_lineal_no_uniforme_arc_varetes(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribución lineal en arcos (lambda=a*sin(theta/k)) y varillas en U / cruzadas (Parcial 2019 P1, 2025 P1).

    Delega en el motor canónico universal calculadora_distribucio_lineal_general, deduciendo
    campo, potencial y carga total desde la ley de Coulomb con contraprueba por cuadratura numérica.
    """
    return calculadora_distribucio_lineal_general(entrada, traza)



def potencial_polinomic_i_flux_cub(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencial electrostático polinómico, campo E, Poisson rho y flujo por cubo (Parciales 2022, 2024, 2025).

    Delega en el motor canónico universal calculadora_potencial_camp_3d_poisson, contrastando el flujo
    superficial cara a cara con la integral de volumen de la ecuación de Poisson (Teorema de la Divergencia).
    """
    return calculadora_potencial_camp_3d_poisson(entrada, traza)



def fil_indefinit_espira_rectangular_forca_i_fem(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Hilo infinito y espira rectangular coplanar: fuerza neta, flujo, M y fem inducida (Final 2021 P5, 2023 P4).

    Delega en el motor canónico universal calculadora_magnetostatica_corrents_general.
    """
    return calculadora_magnetostatica_corrents_general(dict(entrada, tipo="hilo_espira_rectangular"), traza)


def solenoide_amb_espira_giratoria_acoblament(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Solenoide y bobina interior giratoria o corriente rampa (Final 2021, 2022, 2024 P4).

    Delega en el motor canónico universal calculadora_induccio_i_acoblament_general.
    """
    return calculadora_induccio_i_acoblament_general(dict(entrada, tipo="espira_giratoria_solenoide"), traza)


def espira_poligonal_regular_biot_savart(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo magnético en centro de polígono regular de n lados y límite continuo (Final 13/06/2023 P2).

    Delega en el motor canónico universal calculadora_magnetostatica_corrents_general.
    """
    return calculadora_magnetostatica_corrents_general(dict(entrada, tipo="espira_poligonal_regular"), traza)


def ona_electromagnetica_propagacio_arbitraria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Onda electromagnética plana con perfil arbitrario y ecuaciones de Maxwell (Final 2023, 2024 P5).

    Delega en el motor canónico universal calculadora_poynting_i_medis_general.
    """
    return calculadora_poynting_i_medis_general(dict(entrada, tipo="onda_electromagnetica_plana"), traza)
