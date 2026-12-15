"""Helpers Decimal/vectoriales y constantes compartidos del motor orbital avanzado.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt
from decimal import Decimal


ADVANCED_ORBIT_VERSION = "ae-advanced-orbit/1"

_D = Decimal

_G0 = _D("9.80665")

_SIGMA_SB = _D("5.670374419E-8")  # Stefan-Boltzmann exacta (SI)

_MU0_OVER_4PI = _D("1E-7")  # μ0/4π; μ0 medida difiere de 4πe-7 en <1e-9 (aprox. declarada)

def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)

def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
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

def _vec3(value: object, label: str) -> tuple:
    v = tuple(_dec(x, label) for x in value)
    if len(v) != 3:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return v

def _dot(ctx, a: tuple, b: tuple) -> Decimal:
    return ctx.add(ctx.add(ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                   ctx.multiply(a[2], b[2]))

def _cross(ctx, a: tuple, b: tuple) -> tuple:
    return (
        ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
        ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
        ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])),
    )

def _norm(ctx, a: tuple) -> Decimal:
    return decimal_sqrt(_dot(ctx, a, a))

def _add(ctx, a: tuple, b: tuple) -> tuple:
    return tuple(ctx.add(a[i], b[i]) for i in range(3))

def _sub(ctx, a: tuple, b: tuple) -> tuple:
    return tuple(ctx.subtract(a[i], b[i]) for i in range(3))

def _scale(ctx, a: tuple, s: Decimal) -> tuple:
    return tuple(ctx.multiply(s, v) for v in a)

def _unit(ctx, a: tuple, label: str) -> tuple:
    n = _norm(ctx, a)
    if n == 0:
        raise _fail(ControlStatus.INVALID, f"{label}: vector nulo")
    return _scale(ctx, a, ctx.divide(1, n))

def _invert_matrix(matrix: list, ctx) -> list:
    """Gauss-Jordan Decimal con pivoteo parcial; singular -> UNSUPPORTED."""
    n = len(matrix)
    aug = [list(matrix[i]) + [_D(1) if i == j else _D(0) for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "matriz singular (geometría degenerada)")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [ctx.divide(v, pv) for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [ctx.subtract(v, ctx.multiply(factor, u))
                          for v, u in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]

def _solve(matrix: list, rhs: list, ctx) -> list:
    inv = _invert_matrix(matrix, ctx)
    return [sum((ctx.multiply(inv[i][k], rhs[k]) for k in range(len(rhs))), _D(0))
            for i in range(len(rhs))]

D = Decimal

def _asin_dec(ctx, x: Decimal) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_asin
    return decimal_asin(x)
