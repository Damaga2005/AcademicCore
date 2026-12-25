# SPDX-License-Identifier: MIT
"""Endurecimiento de cada operación, una a una: basura en cualquier dato, datos que faltan, extremos.

Para las 333 operaciones (y sus formas alternativas de entrada): el ejemplo calcula, repite el mismo
resultado y no modifica la entrada; ningún dato hostil produce una excepción sin controlar ni un ``nan``
en el resultado; ``nan``, infinito o texto en un dato numérico se rechazan.
"""

from __future__ import annotations

import copy
import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS, VARIANTES
from academic_core.errors import AcademicCoreError

#: claves en las que el infinito es un dato: superficie plana
_INFINITO_VALIDO = {"radios_m"}
_BASURA = {"nan": math.nan, "inf": math.inf, "-inf": -math.inf, "texto": "abc", "lista": [], "objeto": {}}
_EXTREMOS = (0, -1, 1e308, 5e-324, 1e12, 10**9, "", None)


def _hojas(x, ruta=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _hojas(v, ruta + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x[:2]):
            yield from _hojas(v, ruta + (i,))
    else:
        yield ruta, x


def _poner(entrada, ruta, valor):
    copia = copy.deepcopy(entrada)
    nodo = copia
    for k in ruta[:-1]:
        nodo = nodo[k]
    nodo[ruta[-1]] = valor
    return copia


def _nan(v) -> bool:
    if isinstance(v, float):
        return v != v
    if isinstance(v, (list, tuple)):
        return any(map(_nan, v))
    return isinstance(v, dict) and any(map(_nan, v.values()))


def _probar(op, entrada):
    """El resultado, o ``None`` si se rechazó de forma controlada. Cualquier otra excepción se propaga."""
    try:
        return calcular({"operacion": op, "entrada": entrada})
    except AcademicCoreError:
        return None


def _formas(op):
    yield MUESTRAS[op]
    for _nombre, datos in VARIANTES[op] if op in VARIANTES else ():
        yield datos


@pytest.mark.parametrize("op", sorted(MUESTRAS))
def test_endurecida(op):
    for base in _formas(op):
        antes = repr(base)
        res = _probar(op, copy.deepcopy(base))
        assert res is not None and not _nan(res.valores)
        assert repr(_probar(op, copy.deepcopy(base)).valores) == repr(res.valores), "no es determinista"
        assert repr(base) == antes
        for ruta, original in list(_hojas(base)):
            numero = isinstance(original, (int, float)) and not isinstance(original, bool)
            for nombre, valor in _BASURA.items():
                res = _probar(op, _poner(base, ruta, valor))
                if res is None:
                    continue
                assert not _nan(res.valores), (ruta, nombre)
                infinito_valido = nombre in ("inf", "-inf") and ruta[0] in _INFINITO_VALIDO
                assert not numero or infinito_valido, f"acepta «{nombre}» en {ruta}"
            for valor in _EXTREMOS:
                res = _probar(op, _poner(base, ruta, valor))
                assert res is None or not _nan(res.valores), (ruta, valor)
        for clave in list(base):
            resto = copy.deepcopy(base)
            del resto[clave]
            res = _probar(op, resto)
            assert res is None or not _nan(res.valores), ("falta", clave)


@pytest.mark.parametrize("escala", [1.0, 2.0, 1e-3, 1e3])
def test_equilibrio_3d_da_newtons_sea_cual_sea_la_longitud_de_la_direccion(escala):
    """Regresión: en 3D las direcciones no se normalizaban y la «magnitud en N» salía dividida."""
    r = calcular({"operacion": "equilibrio_general_3d", "entrada": {
        "fuerzas_conocidas_N": [[-500.0, 0.0, 0.0]],
        "direcciones": [[escala, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]}})
    assert r.valores["magnitud_1_N"] == pytest.approx(500.0, rel=1e-12)
