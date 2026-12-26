# SPDX-License-Identifier: MIT
"""Unidades de lo que escribe el alumno frente a las del resultado del motor."""

from __future__ import annotations

import math
import re
from typing import Any

from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics import unidades

_EXPONENTES = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_ADIMENSIONAL = (0, 0, 0, 0, 0, 0, 0)


def normalizar(unidad: str) -> str:
    """«J·kg⁻¹», «J/(kg K)» y «J/kg/K» se escriben igual."""
    texto = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "^" + m[0].translate(_EXPONENTES), str(unidad).strip())
    texto = texto.replace("·", "*").replace("×", "*").rstrip(".")
    texto = re.sub(r"/\(([^()]*)\)", lambda m: "/" + "/".join(t for t in re.split(r"[*\s]+", m[1]) if t), texto)
    return texto


def leer(unidad: str) -> tuple[tuple[int, ...], float] | None:
    if unidad == "%":
        return _ADIMENSIONAL, 0.01
    texto = normalizar(unidad)
    return unidades.parse_unidad(texto) if texto else None


def unidad_de(nombre: str, valor: float, valores: dict[str, Any], declaradas: dict[str, str]) -> str:
    """La unidad del resultado que corresponde a un paso; «» si no se sabe."""
    enseñada = simbolos.unidad_propia(nombre)
    if enseñada is not None:
        return enseñada
    iguales = [k for k, v in valores.items() if k in declaradas and isinstance(v, (int, float))
               and not isinstance(v, bool) and math.isclose(v, valor, rel_tol=1e-9)]
    for clave in sorted(iguales, key=lambda k: k != nombre):
        return declaradas[clave]
    if nombre in valores:
        return ""  # es un resultado sin unidad declarada: «fraccion_L» no son litros
    return unidades.unidad_esperada_de_clave(nombre) or ""


def convertir(valor: float, escrita: str, esperada: str, nombre: str = "") -> float | None:
    """``valor`` en la unidad esperada; ``None`` si la escrita es de otra magnitud."""
    if escrita == "%" and (not esperada or esperada == "1"):
        return valor * 0.01
    if not escrita or not esperada:
        return valor
    suya, buena = leer(escrita), leer(esperada)
    if suya is None or buena is None:
        return valor  # no se reconoce: no se juzga
    if suya[0] != buena[0]:
        return None
    # una diferencia de temperaturas vale lo mismo en °C que en K
    if not nombre.lower().startswith(("delta", "dt")):
        convertido = unidades.convertir(valor, normalizar(escrita), normalizar(esperada))
        if convertido is not None and escrita.strip().startswith("°"):
            return convertido
    return valor * suya[1] / buena[1]
