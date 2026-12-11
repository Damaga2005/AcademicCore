# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: corrector fisico de respuestas (CORE-004, spec §9.3/§9.26).

Diagnostica por magnitud el error de una respuesta de alumno frente a
un `ResultadoFisica` de referencia, con reglas deterministas y
acotadas: dimensional (adaptador al motor comun de unidades de PhysicsLab
escolares habituales, con conversion al sistema de la referencia cuando
la pareja es conocida), de signo, algebraico (factor 2, 1/2, pi, 1000,
3.6...), de magnitud (ordenes >= 100x) y de procedimiento (magnitud
ausente o respuesta sin desarrollo). No evalua texto libre ni pasos
escritos por el alumno: solo valores numericos con unidad opcional.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.domain.circuits.physics.contrato import ResultadoFisica
from academic_core.domain.circuits.physics.unidades import (
    parse_unidad as _parse_unidad_motor,
)

# Dimension y factor: motor comun via physics/unidades.py (CORE-002).
_FACTOR_CARACTERISTICO = (2.0, 0.5, math.pi, 1.0 / math.pi, 1000.0, 0.001, 100.0, 0.01, 3.6, 1.0 / 3.6)


def parse_unidad(unidad: str) -> tuple[tuple[int, ...], float] | None:
    """(dimension, factor a SI) via el motor comun de unidades (physics/unidades.py)."""
    return _parse_unidad_motor(unidad)


@dataclass(frozen=True)
class Diagnostico:
    clave: str
    categoria: str
    mensaje: str
    referencia: float | None = None
    alumno: float | None = None
    detalle: str = ""


@dataclass(frozen=True)
class Correccion:
    veredicto: str
    diagnosticos: tuple[Diagnostico, ...]
    aciertos: int
    total: int


def _convertir(valor: float, unidad_alumno: str, unidad_ref: str,
               info_al: tuple[tuple[int, ...], float],
               info_ref: tuple[tuple[int, ...], float]) -> float:
    ua = unidad_alumno.strip().lower()
    ur = unidad_ref.strip().lower()
    if ua in ("°c", "celsius") and ur in ("k", "kelvin"):
        return valor + 273.15
    if ur in ("°c", "celsius") and ua in ("k", "kelvin"):
        return valor - 273.15
    return valor * info_al[1] / info_ref[1]


def diagnosticar(
    referencia: ResultadoFisica,
    respuesta: dict,
    tolerancia_relativa: float = 1e-3,
    procedimiento_aportado: bool = True,
) -> Correccion:
    """Clasifica el error de `respuesta` (clave -> valor o (valor, unidad)) por magnitud."""
    diagnosticos: list[Diagnostico] = []
    aciertos = 0
    total = 0
    tol = float(tolerancia_relativa)
    for clave, ref_val in referencia.valores.items():
        if isinstance(ref_val, bool) or not isinstance(ref_val, (int, float)):
            continue
        total += 1
        ref = float(ref_val)
        if clave not in respuesta:
            diagnosticos.append(Diagnostico(
                clave, "procedimiento_incompleto",
                f"Falta la magnitud «{clave}» en la respuesta.", ref, None))
            continue
        entrada = respuesta[clave]
        if isinstance(entrada, (tuple, list)) and len(entrada) >= 2:
            aval, aunidad = float(entrada[0]), str(entrada[1])
        else:
            aval, aunidad = float(entrada), None
        ref_unidad = referencia.unidades[clave] if clave in referencia.unidades else None
        info_ref = parse_unidad(ref_unidad) if ref_unidad else None
        info_al = parse_unidad(aunidad) if aunidad else None
        if aunidad and ref_unidad and info_al is not None and info_ref is not None \
                and info_al[0] != info_ref[0]:
            diagnosticos.append(Diagnostico(
                clave, "dimensional",
                f"La unidad «{aunidad}» es dimensionalmente incompatible con «{ref_unidad}».",
                ref, aval))
            continue
        if aunidad and ref_unidad and info_al is not None and info_ref is not None:
            aval = _convertir(aval, aunidad, ref_unidad, info_al, info_ref)
        if abs(aval - ref) <= tol * max(1.0, abs(ref)):
            aciertos += 1
            continue
        if ref != 0.0 and math.isclose(aval, -ref, rel_tol=max(tol, 1e-9), abs_tol=tol):
            diagnosticos.append(Diagnostico(
                clave, "signo",
                f"Signo cambiado en «{clave}»: debería ser {-ref:g}.", ref, aval))
            continue
        ratio = aval / ref if ref != 0.0 else None
        factor = None
        if ratio is not None and ratio != 0.0:
            for candidato in _FACTOR_CARACTERISTICO:
                if math.isclose(abs(ratio), candidato, rel_tol=max(10 * tol, 0.02)):
                    factor = candidato
                    break
        if factor is not None:
            diagnosticos.append(Diagnostico(
                clave, "algebraico",
                f"Factor {factor:g} en «{clave}»: revisa la fórmula (¿factor 2, pi o unidades?).",
                ref, aval, detalle=f"ratio={ratio:.6g}"))
        elif ratio is not None and ratio != 0.0 and abs(math.log10(abs(ratio))) >= 2.0:
            diagnosticos.append(Diagnostico(
                clave, "magnitud",
                f"Orden de magnitud en «{clave}»: difiere en {abs(math.log10(abs(ratio))):.1f} órdenes.",
                ref, aval, detalle=f"ratio={ratio:.6g}"))
        else:
            diagnosticos.append(Diagnostico(
                clave, "algebraico",
                f"Valor distinto en «{clave}» sin factor característico: revisa el cálculo.",
                ref, aval, detalle=f"ratio={ratio:.6g}" if ratio is not None else "referencia cero"))
    if not procedimiento_aportado:
        diagnosticos.append(Diagnostico(
            "*", "procedimiento",
            "Respuesta sin desarrollo: se evalúa el número, no el procedimiento.", None, None))
    if total > 0 and aciertos == total and procedimiento_aportado:
        veredicto = "correcto"
    elif aciertos > 0 or (total > 0 and aciertos == total):
        veredicto = "parcial"
    else:
        veredicto = "incorrecto"
    return Correccion(veredicto, tuple(diagnosticos), aciertos, total)
