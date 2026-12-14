# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: codigos.

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``codigos.py``.

Incluye: Reexporta todo ``codigos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import campos_gf2m as _campos_gf2m
from academic_core.domain.circuits.mathlab import cifrado_clasico as _cifrado_clasico
from academic_core.domain.circuits.mathlab import codigos_base as _codigos_base
from academic_core.domain.circuits.mathlab import (
    codigos_correccion as _codigos_correccion,
)
from academic_core.domain.circuits.mathlab import (
    criptografia_claves as _criptografia_claves,
)
from academic_core.domain.circuits.mathlab import hash_modular as _hash_modular
from academic_core.domain.circuits.mathlab import polinomios_gfp as _polinomios_gfp
from academic_core.domain.circuits.mathlab import privacidad_datos as _privacidad_datos

_SUBMODULOS = (_codigos_base, _cifrado_clasico, _hash_modular, _campos_gf2m, _polinomios_gfp, _codigos_correccion, _criptografia_claves, _privacidad_datos)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
