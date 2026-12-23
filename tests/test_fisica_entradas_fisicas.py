# SPDX-License-Identifier: MIT
"""Las magnitudes sin signo se rechazan en negativo; las que lo admiten, no."""

import copy

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.entradas_fisicas import no_admite_signo
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.errors import AcademicCoreError


def _negar(valor):
    if isinstance(valor, list):
        return [_negar(v) for v in valor]
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return -abs(valor) if valor else -1.0
    return valor


CASOS = [(op, k) for op, e in sorted(MUESTRAS.items()) for k, v in e.items()
         if no_admite_signo(k, op) and _negar(v) != v]


def test_hay_casos_suficientes():
    assert len({op for op, _ in CASOS}) > 200


@pytest.mark.parametrize("op, clave", CASOS)
def test_en_negativo_se_rechaza(op, clave):
    entrada = copy.deepcopy(MUESTRAS[op])
    entrada[clave] = _negar(entrada[clave])
    with pytest.raises(AcademicCoreError, match="no puede ser negativa"):
        calcular({"operacion": op, "entrada": entrada})


@pytest.mark.parametrize("op, clave, valor", [
    ("operadores_momento_angular", "m", -1),
    ("resistencia_geometria_temperatura", "T", -5.0),
    ("cinematica_polar", "dr_dt", -6.0),
    ("colision_dos_cuerpos_1d", "v1i", -2.0),
])
def test_lo_que_admite_signo_no_se_rechaza(op, clave, valor):
    calcular({"operacion": op, "entrada": {**copy.deepcopy(MUESTRAS[op]), clave: valor}})
