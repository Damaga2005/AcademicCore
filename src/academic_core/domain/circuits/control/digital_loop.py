# SPDX-License-Identifier: MIT
"""El mismo lazo con el controlador en un micro: C por Tustin, la planta vista por un retenedor de orden cero.

El sensor se muestrea a la vez que se saca el mando; no se cuenta el tiempo de cálculo."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.discrete import tustin, zoh
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.loop_study import Loop, _tf
from academic_core.domain.circuits.control.poly import durand_kerner_roots, make_polynomial
from academic_core.domain.circuits.control.ratio import Ratio
from academic_core.domain.circuits.control.stability import jury_of_poly
from academic_core.domain.circuits.control.statespace import make_statespace, ss_to_tf, tf_to_ss

ZERO = Decimal(0)
MAX_SAMPLES = 400


@dataclass(frozen=True)
class Digital:
    """``b``/``a``: C(z) en potencias de z⁻¹ con a₀ = 1. ``radius``: el módulo del polo más lejano al centro."""

    ts: Decimal
    b: tuple[Decimal, ...]
    a: tuple[Decimal, ...]
    stable: bool
    radius: Decimal
    t: tuple[Decimal, ...]
    y: tuple[Decimal, ...]
    u: tuple[Decimal, ...]


def _controller(c: Ratio, t: Decimal) -> tuple[tuple[Decimal, ...], tuple[Decimal, ...]]:
    if len(c.den) == 1:
        if len(c.num) > 1:
            raise ControlError(ControlStatus.INVALID, "C deriva sin filtro: no se puede discretizar")
        k = c.num[0] / c.den[0]
        return (Decimal(k.numerator) / Decimal(k.denominator),), (Decimal(1),)
    if not c.proper:
        raise ControlError(ControlStatus.INVALID, "C tiene más ceros que polos: no se puede discretizar")
    z = tustin(_tf(c.num, c.den), t).tf
    num = (ZERO,) * (len(z.den.coeffs) - len(z.num.coeffs)) + z.num.coeffs
    b, a = [v / z.den.coeffs[0] for v in num], [v / z.den.coeffs[0] for v in z.den.coeffs]
    for _ in range(len(c.num) - 1):                                        # ``tustin`` deja en los dos un factor (z + 1) por cada grado del numerador
        b, a = _over(b), _over(a)
    return tuple(b), tuple(a)


def _over(p) -> list[Decimal]:
    """``p`` entre (z + 1)."""
    out = [p[0]]
    for c in p[1:-1]:
        out.append(c - out[-1])
    return out


def _plant(g: Ratio, h: Ratio):
    """Estados de G seguidos de los de H. Salidas: la de G y la del sensor."""
    if len(g.num) >= len(g.den):
        raise ControlError(ControlStatus.INVALID, "la planta responde al instante a su entrada: el lazo muestreado no se puede plantear así")
    if not h.proper:
        raise ControlError(ControlStatus.INVALID, "H tiene más ceros que polos")
    first = tf_to_ss(_tf(g.num, g.den))
    n = first.order
    if len(h.den) == 1:
        k = h.num[0] / h.den[0]
        k = Decimal(k.numerator) / Decimal(k.denominator)
        return first.a, first.b, first.c[0], tuple(v * k for v in first.c[0])
    second = tf_to_ss(_tf(h.num, h.den))
    m = second.order
    a = [list(row) + [ZERO] * m for row in first.a] + [[second.b[i][0] * v for v in first.c[0]] + list(second.a[i]) for i in range(m)]
    b = [list(row) for row in first.b] + [[ZERO] for _ in range(m)]
    return tuple(map(tuple, a)), tuple(map(tuple, b)), (*first.c[0], *(ZERO,) * m), (*(v * second.d[0][0] for v in first.c[0]), *second.c[0])


def digital(loop: Loop, ts: Decimal) -> Digital:
    if ts <= 0:
        raise ControlError(ControlStatus.INVALID, "el periodo de muestreo tiene que ser mayor que cero")
    c, g, h = loop._p
    t = ts * loop._w
    b, a = _controller(c, t)
    big_a, big_b, out, sensor = _plant(g, h)
    held = zoh(big_a, big_b, t)
    seen = ss_to_tf(make_statespace(held.phi, held.gamma, (sensor,), ((ZERO,),)))
    chain = _polys(b, a, seen.num.coeffs, seen.den.coeffs)
    poly = make_polynomial(chain)
    roots = durand_kerner_roots(poly)
    if roots.status != ControlStatus.COMPLETED:
        raise ControlError(roots.status, "no se han podido hallar los polos del lazo muestreado")
    radius = max(z.modulus() for z in roots.roots)
    jury = jury_of_poly(poly)
    stable = jury.stable if jury.status == ControlStatus.COMPLETED else radius < 1
    count = min(MAX_SAMPLES, max(2, int(loop.horizon / ts) + 1))
    n = len(big_a)
    x, y, u, e = [ZERO] * n, [], [], []
    for k in range(count):
        y.append(sum((p * q for p, q in zip(out, x, strict=True)), ZERO))
        e.append(1 - sum((p * q for p, q in zip(sensor, x, strict=True)), ZERO))
        now = sum((b[i] * e[k - i] for i in range(len(b)) if k >= i), ZERO) - sum((a[i] * u[k - i] for i in range(1, len(a)) if k >= i), ZERO)
        u.append(now)
        x = [sum((held.phi[i][j] * x[j] for j in range(n)), ZERO) + held.gamma[i][0] * now for i in range(n)]
        if abs(y[-1]) > 10 ** 6:                                           # se ha ido: no hay nada más que ver
            break
    return Digital(ts, b, a, stable, radius, tuple(ts * k for k in range(len(y))), tuple(y), tuple(u))


def _polys(b, a, num, den) -> tuple[Decimal, ...]:
    """a·den + b·num, los cuatro en potencias descendentes y con a y b del mismo grado."""
    num = (ZERO,) * (len(den) - len(num)) + tuple(num)
    out = [ZERO] * (len(a) + len(den) - 1)
    for i in range(len(a)):
        for j in range(len(den)):
            out[i + j] += a[i] * den[j] + b[i] * num[j]
    return tuple(out)


__all__ = ["Digital", "digital"]
