# SPDX-License-Identifier: MIT
"""CI-14 §5.1 (2026-11-28): trazas de las familias que no son filas de §16.1 (convertidores
aislados, filtros, osciladores, PLL, ADC/DAC, RF, magnéticos, térmico) explicadas en los cinco
niveles con el verificador de cifras pasando.

Un caso por productor (dos en algunas familias): **no** es un barrido de entradas. Defecto hallado
al hacerlo: la explicación del PLL se descartaba entera porque el resultado ``engancha_1.2`` dejaba
la cifra «.2» suelta al enmascarar el identificador (regresión abajo).
"""

from __future__ import annotations

import pytest

from academic_core.application import circuits_tutor_cobertura as CO
from academic_core.domain.circuits.tutor import cifras as CF

FAMILIAS = {"convertidores aislados", "filtros", "osciladores", "PLL", "ADC/DAC", "RF", "magnéticos", "térmico"}


def test_cada_familia_tiene_productor():
    assert {f for _i, f, _p in CO.EXTRA} == FAMILIAS
    assert len({i for i, _f, _p in CO.EXTRA}) == len(CO.EXTRA)


@pytest.mark.parametrize("fila", CO.evalua_extra(), ids=lambda f: f[0])
def test_explica_en_los_cinco_niveles(fila):
    i, familia, ok, fallo = fila
    assert ok, f"{i} ({familia}): {fallo}"


def test_regresion_nombre_con_decimal_no_deja_cifra_suelta():
    ctx = CF.Contexto()
    ctx.anade_texto("engancha_1.2 = True")
    assert CF.verifica("resultado engancha_1.2 = True", ctx).ok
    assert CF.verifica("x_3.75 = 1", CF.Contexto()).numeros_nuevos == ("1",)   # el valor sí se mira
    assert not CF.verifica("la ganancia es 1.2", CF.Contexto()).ok             # la cifra suelta sí
    assert not CF.verifica("engancha_1 .2", CF.Contexto()).ok


def test_la_parte_imaginaria_tambien_es_una_cifra():
    """«j0.25» se partía en el nombre «j0» y la cifra suelta «.25»."""
    ctx = CF.Contexto()
    ctx.anade_texto("Delta = 0.10 + j0.25")
    assert CF.verifica("Delta = 0.10 + j0.25", ctx).ok and CF.verifica("la parte imaginaria es 0.25", ctx).ok
    assert CF.verifica("Delta = 0.10 + j0.26", ctx).numeros_nuevos == ("0.26",)
    assert CF.verifica("Delta = 0.10 + j7", ctx).numeros_nuevos == ("7",)
