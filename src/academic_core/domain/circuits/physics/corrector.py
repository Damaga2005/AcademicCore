# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: corrector fisico de respuestas (CORE-004, spec §9.3/§9.26).

Diagnostica por magnitud con reglas deterministas. No evalúa texto libre ni
pasos escritos por el alumno: solo valores numéricos con unidad opcional.
Las unidades declaradas por el alumno nunca se ignoran si no se reconocen.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from academic_core.domain.circuits.physics.contrato import ResultadoFisica
from academic_core.domain.circuits.physics.unidades import (
    convertir as _convertir_motor,
    parse_unidad as _parse_unidad_motor,
)

_FACTOR_CARACTERISTICO = (2.0, 0.5, math.pi, 1.0 / math.pi, 1000.0, 0.001, 100.0, 0.01, 3.6, 1.0 / 3.6)
#: Textos con los que los resultados del motor declaran una magnitud sin unidad.
_SIN_UNIDAD = frozenset({"1", "-", "adimensional"})


def parse_unidad(unidad: str) -> tuple[tuple[int, ...], float] | None:
    """(dimension, factor a SI) via el motor comun de unidades."""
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


def _convertir(valor: float, unidad_alumno: str, unidad_ref: str) -> float:
    """Convierte también temperaturas afines mediante el motor común."""
    convertido = _convertir_motor(valor, unidad_alumno, unidad_ref)
    if convertido is None:
        raise ValueError(f"unidades incompatibles: {unidad_alumno} → {unidad_ref}")
    return convertido


def _numero(valor, clave: str) -> float:
    if isinstance(valor, bool):
        raise ValueError(f"{clave}: un booleano no es una magnitud")
    numero = float(valor)
    if not math.isfinite(numero):
        raise ValueError(f"{clave}: la magnitud debe ser finita")
    return numero


def _unidad_segura(unidad: str | None):
    if not unidad:
        return None
    try:
        return parse_unidad(unidad)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None


def diagnosticar(referencia: ResultadoFisica, respuesta: dict,
                 tolerancia_relativa: float = 1e-3,
                 procedimiento_aportado: bool = True) -> Correccion:
    """Clasifica el error por magnitud; las entradas inválidas nunca se puntúan."""
    if isinstance(tolerancia_relativa, bool):
        raise ValueError("tolerancia_relativa debe ser finita y no negativa")
    try:
        tol = float(tolerancia_relativa)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("tolerancia_relativa debe ser finita y no negativa") from None
    if not math.isfinite(tol) or tol < 0:
        raise ValueError("tolerancia_relativa debe ser finita y no negativa")
    if not isinstance(respuesta, Mapping):
        raise TypeError("respuesta debe ser un mapping de magnitudes")

    diagnosticos: list[Diagnostico] = []
    aciertos = total = 0
    for clave, ref_val in referencia.valores.items():
        if isinstance(ref_val, bool) or not isinstance(ref_val, (int, float)):
            continue
        total += 1
        try:
            ref = float(ref_val)
        except (TypeError, ValueError, OverflowError):
            diagnosticos.append(Diagnostico(clave, "referencia_invalida",
                f"La referencia de «{clave}» no se puede representar como número finito.", None, None))
            continue
        if not math.isfinite(ref):
            diagnosticos.append(Diagnostico(clave, "referencia_invalida",
                f"La referencia de «{clave}» no es finita; no se puede puntuar.", None, None))
            continue
        if clave not in respuesta:
            diagnosticos.append(Diagnostico(clave, "procedimiento_incompleto",
                f"Falta la magnitud «{clave}» en la respuesta.", ref, None))
            continue
        entrada = respuesta[clave]
        try:
            if isinstance(entrada, (tuple, list)):
                if len(entrada) != 2:
                    raise ValueError("se esperaba exactamente (valor, unidad)")
                aval = _numero(entrada[0], clave)
                unidad_entrada = entrada[1]
                aunidad = (str(unidad_entrada).strip() or None) if unidad_entrada is not None else None
            else:
                aval, aunidad = _numero(entrada, clave), None
        except (TypeError, ValueError, OverflowError) as exc:
            diagnosticos.append(Diagnostico(clave, "entrada_invalida",
                f"Entrada no válida para «{clave}»: {exc}.", ref, None))
            continue

        ref_unidad = referencia.unidades.get(clave)
        sin_unidad = isinstance(ref_unidad, str) and ref_unidad.strip() in _SIN_UNIDAD
        if sin_unidad:
            ref_unidad = None
            if aunidad in _SIN_UNIDAD:
                aunidad = None
        info_ref = _unidad_segura(ref_unidad)
        info_al = _unidad_segura(aunidad)
        if sin_unidad and info_al is not None and not any(info_al[0]):
            aval, aunidad = aval * info_al[1], None  # «50 %» frente a 0,5
        # «dB», «°»…: el lector de unidades no los conoce, pero el mismo texto es la misma unidad
        mismo_texto = isinstance(ref_unidad, str) and aunidad == ref_unidad.strip()
        if ref_unidad and info_ref is None and not mismo_texto:
            diagnosticos.append(Diagnostico(clave, "unidad_referencia_no_reconocida",
                f"No se reconoce la unidad de referencia «{ref_unidad}» para «{clave}».", ref, aval))
            continue
        if ref_unidad and not aunidad:
            diagnosticos.append(Diagnostico(clave, "unidad_ausente",
                f"Falta indicar la unidad de «{clave}»; se esperaba «{ref_unidad}».", ref, aval))
            continue
        if aunidad and info_al is None and not mismo_texto:
            diagnosticos.append(Diagnostico(clave, "unidad_no_reconocida",
                f"No se reconoce la unidad «{aunidad}» de «{clave}»; no se compara el valor.", ref, aval))
            continue
        if aunidad and not ref_unidad:
            diagnosticos.append(Diagnostico(clave, "unidad_sin_referencia",
                f"La respuesta aporta «{aunidad}», pero la referencia no declara unidad para «{clave}».", ref, aval))
            continue
        if aunidad and not mismo_texto and info_al[0] != info_ref[0]:
            diagnosticos.append(Diagnostico(clave, "dimensional",
                f"La unidad «{aunidad}» es dimensionalmente incompatible con «{ref_unidad}».", ref, aval))
            continue
        if aunidad and not mismo_texto:
            try:
                aval = _convertir(aval, aunidad, ref_unidad)
            except (TypeError, ValueError, OverflowError) as exc:
                diagnosticos.append(Diagnostico(clave, "conversion_invalida",
                    f"No se pudo convertir la unidad de «{clave}»: {exc}.", ref, aval))
                continue

        # tolerancia relativa: absoluta solo si la referencia es cero (con «max(1, |ref|)» cualquier
        # respuesta diminuta, incluso 0, valía para una carga de 1e-19 C)
        if math.isclose(aval, ref, rel_tol=tol, abs_tol=tol if ref == 0.0 else 0.0):
            aciertos += 1
            continue
        if ref != 0.0 and math.isclose(aval, -ref, rel_tol=max(tol, 1e-9), abs_tol=0.0):
            diagnosticos.append(Diagnostico(clave, "signo",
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
            diagnosticos.append(Diagnostico(clave, "algebraico",
                f"Factor {factor:g} en «{clave}»: revisa la fórmula (¿factor 2, pi o unidades?).",
                ref, aval, detalle=f"ratio={ratio:.6g}"))
        elif ratio is not None and ratio != 0.0 and abs(math.log10(abs(ratio))) >= 2.0:
            diagnosticos.append(Diagnostico(clave, "magnitud",
                f"Orden de magnitud en «{clave}»: difiere en {abs(math.log10(abs(ratio))):.1f} órdenes.",
                ref, aval, detalle=f"ratio={ratio:.6g}"))
        else:
            diagnosticos.append(Diagnostico(clave, "algebraico",
                f"Valor distinto en «{clave}» sin factor característico: revisa el cálculo.",
                ref, aval, detalle=f"ratio={ratio:.6g}" if ratio is not None else "referencia cero"))
    if not procedimiento_aportado:
        diagnosticos.append(Diagnostico("*", "procedimiento",
            "Respuesta sin desarrollo: se evalúa el número, no el procedimiento.", None, None))
    if total > 0 and aciertos == total and procedimiento_aportado and not diagnosticos:
        veredicto = "correcto"
    elif aciertos > 0:
        veredicto = "parcial"
    else:
        veredicto = "incorrecto"
    return Correccion(veredicto, tuple(diagnosticos), aciertos, total)
