"""Helpers comunes de validación numérica (Decimal/float) y errores de control.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus


_MP_KG = Decimal("1.67262192369E-27")


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)

def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = Decimal(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v

def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v

def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v

def _f(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera número")
    v = float(value)
    if not math.isfinite(v):
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v

def _vec3f(value: object, label: str) -> tuple:
    try:
        out = tuple(_f(v, label) for v in value)
    except TypeError:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    if len(out) != 3:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return out

def _steps(duration: float, step: float, label: str) -> tuple:
    if duration < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: duración >= 0")
    if step <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: paso > 0")
    n = int(math.ceil(duration / step)) if duration > 0 else 0
    if n > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, f"{label}: demasiados pasos")
    return n, (duration / n if n else 0.0)
