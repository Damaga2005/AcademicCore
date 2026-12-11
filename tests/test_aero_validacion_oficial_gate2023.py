# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2023 (AE): caso corrido por el motor.

Fuentes primarias oficiales (IIT Kanpur, organizador GATE 2023): papers y
claves alojados en el portal GATE 2026 de IIT Guwahati
(`gate2026.iitg.ac.in/doc/download/2023/` y `.../Answer_keys2023/`),
descargados el 2026-12-11:
- AE2023.pdf SHA256 57F8EE7ECEB147195F67C780E3B1E0B30E07CF7A081E4133AFB1536866F1C6FE
- AE2023_Keys.pdf SHA256 D747834D269ECE433EB63F494C3FAEF1DA933585DA9AEB9CC79BD554C3AB94EF
- EC2023.pdf SHA256 38BF51BCD3AB44DDC8FEBCC39EBC5F09641CF28A045A33492DA17FBB52E8D970
- EC2023_Keys.pdf SHA256 6925765C563B40105E153A95ED652C7C4D7D95056D9B6197D629372CB3784513

EC 2023 no tuvo enunciados de enlace/BER/Shannon aprovechables (barrido por
palabras clave: 0 aciertos). Ver AEROSPACE_VALIDACION_OFICIAL_GATE2023.md."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P


def test_gate2023_ae_q63_altitud_circular():
    # AE Q63: periodo circular 90 min; R_T = 6370 km, M_T = 5.98e24 kg,
    # G = 6.67e-11; altitud sobre el nivel del mar (entero más cercano).
    # Clave oficial: rango 260 a 300 km.
    alt_m = P.altitud_orbita_circular_desde_periodo(
        periodo_s="5400", masa_kg="5.98e24",
        constante_gravitacional="6.67e-11", radio_m="6370000")
    assert 260000.0 <= float(alt_m) <= 300000.0


def test_gate2023_dominio():
    with pytest.raises(ControlError):  # masa nula
        P.altitud_orbita_circular_desde_periodo(
            periodo_s="5400", masa_kg="0",
            constante_gravitacional="6.67e-11", radio_m="6370000")