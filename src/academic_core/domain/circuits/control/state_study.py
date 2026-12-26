# SPDX-License-Identifier: MIT
"""Un sistema en variables de estado, entero: ``x' = A·x + B·u``, ``y = C·x + D·u`` con una entrada y una salida.

Reúne lo que hay en ``statespace`` y ``state_design`` y añade lo que faltaba para el problema completo: qué polos no se pueden
mover o no se ven, la ganancia de referencia, la acción integral, el regulador óptimo (LQR), el controlador equivalente al
observador con realimentación y la respuesta en el tiempo.

Las matrices, los polinomios y las ganancias se calculan con fracciones exactas. Las raíces y la respuesta, con decimales. La
respuesta sale de la exponencial de la matriz, no de fracciones simples: los polos repetidos no son un caso aparte."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.loop_study import _roots, _scale_of
from academic_core.domain.circuits.control.ratio import Poly, Ratio, _gcd, _quotient, add, mul
from academic_core.domain.circuits.control.state_design import _char_poly_coeffs, _controllability, _decimal_fraction, _frac_matrix, _ident, _inv_fraction, _mmul, _mscale, _madd, _poly_from_poles, _transpose, lyapunov
from academic_core.domain.circuits.control.statespace import _fraction_rank

MAX_STATES = 6
ZERO = Fraction(0)
Matrix = tuple


@dataclass(frozen=True)
class System:
    a: Matrix
    b: Matrix
    c: Matrix
    d: Fraction
    poly: Poly
    ctrb: Matrix
    obsv: Matrix
    ctrb_rank: int
    obsv_rank: int
    fixed: Poly                                             # el polinomio de los polos que la entrada no mueve
    unseen: Poly                                            # el de los que no se ven en la salida
    transfer: Ratio                                         # sin simplificar
    minimal: Ratio

    @property
    def order(self) -> int:
        return len(self.a)


@dataclass(frozen=True)
class Feedback:
    """``u = −K·x + N·r`` o, con acción integral, ``u = −K·x + ki·∫(r − y)dt``."""

    k: tuple
    desired: Poly
    a: Matrix                                               # la del lazo cerrado (con el estado de la integral, si lo hay)
    b: Matrix                                               # por donde entra la referencia
    c: Matrix
    d: Fraction                                             # de la referencia a la salida
    reference: Fraction | None = None                       # N; ``None`` si ninguna ganancia sirve
    integral: Fraction | None = None                        # ki
    p: Matrix = ()                                          # la solución de Riccati, si es un LQR


@dataclass(frozen=True)
class Observer:
    gain: tuple
    desired: Poly
    a: Matrix                                               # A − L·C: cómo se borra el error
    controller: Ratio | None = None                         # de y a −u, con la realimentación puesta


@dataclass(frozen=True)
class Motion:
    times: tuple
    states: tuple                                           # una lista por estado
    output: tuple = ()
    drive: tuple = ()


def _row(v) -> Matrix:
    return (tuple(v),)


def _column(v) -> Matrix:
    return tuple((x,) for x in v)


def _reached(a: Matrix, b: Matrix) -> Poly:
    """El polinomio de los modos a los que llega ``b``: el primer ``Aʳ·b`` que ya es combinación de los anteriores."""
    n = len(a)
    seen: list[tuple] = []
    now = b
    while len(seen) < n:
        vector = tuple(row[0] for row in now)
        weights = _combination(seen, vector)
        if weights is not None:
            break
        seen.append(vector)
        now = _mmul(a, now)
    else:
        weights = _combination(seen, tuple(row[0] for row in now))
    return (Fraction(1), *(-w for w in reversed(weights or ())))


def _combination(base: list[tuple], vector: tuple) -> list[Fraction] | None:
    """Los pesos con los que ``base`` (independiente) da ``vector``; ``None`` si no lo da."""
    rows = [[v[i] for v in base] + [vector[i]] for i in range(len(vector))]
    at = 0
    for col in range(len(base)):
        pivot = next((r for r in range(at, len(rows)) if rows[r][col]), None)
        if pivot is None:
            return None
        rows[at], rows[pivot] = rows[pivot], rows[at]
        rows[at] = [v / rows[at][col] for v in rows[at]]
        for r in range(len(rows)):
            if r != at and rows[r][col]:
                rows[r] = [v - rows[r][col] * w for v, w in zip(rows[r], rows[at], strict=True)]
        at += 1
    return None if any(r[-1] for r in rows[at:]) else [rows[i][-1] for i in range(len(base))]


def _transfer(a: Matrix, b: Matrix, c: Matrix, d: Fraction) -> Ratio:
    """``C·adj(sI − A)·B + D·det(sI − A)`` entre ``det(sI − A)``, por Faddeev-LeVerrier."""
    n, den = len(a), _char_poly_coeffs(a)
    m, num = _ident(n), []
    for k in range(n):
        num.append(_mmul(_mmul(c, m), b)[0][0])
        m = _madd(_mmul(a, m), _mscale(_ident(n), den[k + 1]))
    top = add(tuple(num), tuple(d * x for x in den))
    return Ratio(top, den)


def _reduced(r: Ratio) -> Ratio:
    if not any(r.num):
        return Ratio((ZERO,), (Fraction(1),))
    common = _gcd(r.num, r.den)
    num, den = _quotient(r.num, common), _quotient(r.den, common)
    return Ratio(tuple(x / den[0] for x in num), tuple(x / den[0] for x in den))


def system(a, b, c, d=0) -> System:
    """Comprueba las medidas y calcula lo que solo depende del sistema."""
    a, b, c = _frac_matrix(a, "A"), _frac_matrix(b, "B"), _frac_matrix(c, "C")
    n = len(a)
    if any(len(row) != n for row in a):
        raise ControlError(ControlStatus.INVALID, "A tiene que ser cuadrada")
    if n > MAX_STATES:
        raise ControlError(ControlStatus.INVALID, f"son más de {MAX_STATES} estados")
    if len(b) != n or len(b[0]) != 1:
        raise ControlError(ControlStatus.INVALID, f"B tiene que ser una columna de {n}")
    if len(c) != 1 or len(c[0]) != n:
        raise ControlError(ControlStatus.INVALID, f"C tiene que ser una fila de {n}")
    d = _frac_matrix(((d,),), "D")[0][0]
    poly = _char_poly_coeffs(a)
    ctrb, obsv = _controllability(a, b), _transpose(_controllability(_transpose(a), _transpose(c)))
    transfer = _transfer(a, b, c, d)
    return System(a, b, c, d, poly, ctrb, obsv, _fraction_rank(ctrb), _fraction_rank(obsv), _quotient(poly, _reached(a, b)), _quotient(poly, _reached(_transpose(a), _transpose(c))), transfer, _reduced(transfer))


def from_transfer(g: Ratio) -> System:
    """La forma canónica controlable de una función de transferencia."""
    if not g.proper:
        raise ControlError(ControlStatus.INVALID, "tiene más ceros que polos: no se puede poner en variables de estado")
    if len(g.den) == 1:
        raise ControlError(ControlStatus.INVALID, "no tiene polos: no hay ningún estado")
    den = tuple(x / g.den[0] for x in g.den)
    num = (ZERO,) * (len(den) - len(g.num)) + tuple(x / g.den[0] for x in g.num)
    n = len(den) - 1
    a = tuple(tuple(Fraction(int(j == i + 1)) for j in range(n)) for i in range(n - 1)) + (tuple(-den[n - j] for j in range(n)),)
    b = _column([ZERO] * (n - 1) + [Fraction(1)])
    c = _row([num[n - j] - den[n - j] * num[0] for j in range(n)])
    return system(a, b, c, num[0])


def poles_of(poly: Poly) -> tuple:
    """Las raíces, de la más lenta a la más rápida, como parejas (parte real, parte imaginaria).

    Las repetidas se separan antes, con el máximo común divisor con la derivada: así son exactamente iguales y no un corro."""
    out: list = []
    left = poly
    while len(left) > 1:
        slope = tuple(c * (len(left) - 1 - i) for i, c in enumerate(left[:-1]))
        again = _gcd(left, slope) if len(left) > 2 else (Fraction(1),)
        out += _single_roots(_quotient(left, again))
        left = again
    return tuple(sorted(out, key=lambda z: (-z[0], abs(z[1]), -z[1])))


def _single_roots(poly: Poly) -> list:
    if not poly[-1]:                                        # la del origen, sin calcularla
        return [(Decimal(0), Decimal(0)), *(_single_roots(poly[:-1]) if len(poly) > 2 else [])]
    if len(poly) == 2:
        return [(_decimal_fraction(-poly[1] / poly[0]), Decimal(0))]
    w0 = _scale_of([Ratio((Fraction(1),), poly)])
    scaled = Ratio((Fraction(1),), poly).scaled(w0).den
    w = _decimal_fraction(w0)
    found = [(z.re * w, z.im * w) for z in _roots(scaled)]
    size = max((max(abs(re), abs(im)) for re, im in found), default=Decimal(1)) or Decimal(1)
    clean = [(Decimal(0) if abs(re) < size * Decimal("1e-14") else re, Decimal(0) if abs(im) < size * Decimal("1e-14") else im) for re, im in found]
    return clean


def _closed(s: System, k: tuple) -> Matrix:
    return tuple(tuple(s.a[i][j] - s.b[i][0] * k[j] for j in range(s.order)) for i in range(s.order))


def _gain_for(a: Matrix, b: Matrix, desired: Poly) -> tuple:
    """Ackermann exacto: ``K = [0 … 0 1]·𝒞⁻¹·φ(A)``."""
    n = len(a)
    phi = _mscale(_ident(n), desired[0])
    for x in desired[1:]:
        phi = _madd(_mmul(phi, a), _mscale(_ident(n), x))
    last = _row([ZERO] * (n - 1) + [Fraction(1)])
    return _mmul(_mmul(last, _inv_fraction(_controllability(a, b))), phi)[0]


def _with_reference(s: System, k: tuple, desired: Poly, p: Matrix = ()) -> Feedback:
    a = _closed(s, k)
    c = _row([s.c[0][j] - s.d * k[j] for j in range(s.order)])
    still = None
    if desired[-1]:                                         # sin polo en el origen, hay valor final
        still = s.d - _mmul(_mmul(c, _inv_fraction(a)), s.b)[0][0]
    n = 1 / still if still else None
    drive = n if n is not None else Fraction(1)
    return Feedback(k, desired, a, _mscale(s.b, drive), c, s.d * drive, n, None, p)


def _wanted(poles, count: int) -> Poly:
    if len(poles) != count:
        raise ControlError(ControlStatus.INVALID, f"hacen falta {count} polos y hay {len(poles)}")
    return _poly_from_poles(poles)


def place(s: System, poles) -> Feedback:
    """Realimentación del estado que lleva los polos a ``poles`` (números o parejas (real, imaginaria))."""
    if s.ctrb_rank < s.order:
        raise ControlError(ControlStatus.SINGULAR, "no es controlable")
    desired = _wanted(poles, s.order)
    return _with_reference(s, _gain_for(s.a, s.b, desired), desired)


def place_with_integral(s: System, poles) -> Feedback:
    """Un estado más, la integral del error: quita el error de posición aunque la planta no sea exacta."""
    if s.ctrb_rank < s.order:
        raise ControlError(ControlStatus.SINGULAR, "no es controlable")
    if not s.transfer.num[-1] or len(s.transfer.num) == 1 and not s.transfer.num[0]:
        raise ControlError(ControlStatus.SINGULAR, "la planta tiene un cero en el origen: la integral no puede llegar a la salida")
    n = s.order
    a = tuple((*s.a[i], ZERO) for i in range(n)) + ((*(-x for x in s.c[0]), ZERO),)
    b = (*s.b, (-s.d,))
    desired = _wanted(poles, n + 1)
    k = _gain_for(a, b, desired)
    closed = tuple(tuple(a[i][j] - b[i][0] * k[j] for j in range(n + 1)) for i in range(n + 1))
    c = _row([(s.c[0][j] if j < n else ZERO) - s.d * k[j] for j in range(n + 1)])
    return Feedback(k[:n], desired, closed, _column([ZERO] * n + [Fraction(1)]), c, ZERO, None, -k[n])


def optimal(s: System, weights, effort) -> Feedback:
    """LQR: la ``K`` que hace mínima ``∫(xᵀ·Q·x + R·u²)dt`` con ``Q`` diagonal.

    Los polos óptimos son las raíces estables del hamiltoniano; con una entrada, ``K`` queda fijada por ellos. ``P`` se halla
    después con Lyapunov y sirve de comprobación: tiene que dar la misma ``K``."""
    n = s.order
    q = tuple(Fraction(w) for w in weights)
    r = Fraction(effort)
    if len(q) != n or any(w < 0 for w in q) or not any(q):
        raise ControlError(ControlStatus.INVALID, f"Q son {n} pesos, ninguno negativo y alguno mayor que cero")
    if r <= 0:
        raise ControlError(ControlStatus.INVALID, "R tiene que ser mayor que cero")
    if s.ctrb_rank < n:
        raise ControlError(ControlStatus.SINGULAR, "no es controlable")
    push = _mscale(_mmul(s.b, _transpose(s.b)), -1 / r)
    ham = tuple((*s.a[i], *push[i]) for i in range(n)) + tuple(tuple(-q[i] if i == j else ZERO for j in range(n)) + tuple(-s.a[j][i] for j in range(n)) for i in range(n))
    roots = poles_of(_char_poly_coeffs(ham))
    size = max(max(abs(re), abs(im)) for re, im in roots)
    left = [z for z in roots if z[0] < -size * Decimal("1e-12")]
    if len(left) != n:
        raise ControlError(ControlStatus.SINGULAR, "con esos pesos hay un polo que no se ve en el coste: no hay regulador óptimo estable")
    desired = _paired(left)
    k = _gain_for(s.a, s.b, desired)
    closed = _closed(s, k)
    cost = tuple(tuple((q[i] if i == j else ZERO) + r * k[i] * k[j] for j in range(n)) for i in range(n))
    p = _frac_matrix(lyapunov(closed, cost).p, "P")
    again = tuple(sum((s.b[i][0] * p[i][j] for i in range(n)), ZERO) / r for j in range(n))
    top = max((abs(x) for x in k), default=ZERO) or Fraction(1)
    if any(abs(x - y) > top / 10 ** 8 for x, y in zip(k, again, strict=True)):
        raise ControlError(ControlStatus.NUMERIC_ERROR, "la ganancia y la ecuación de Riccati no coinciden")
    return _with_reference(s, k, desired, p)


def _paired(roots) -> Poly:
    """El polinomio real de unas raíces calculadas: cada pareja conjugada, con un solo factor."""
    out: Poly = (Fraction(1),)
    for re, im in roots:
        if im == 0:
            out = mul(out, (Fraction(1), -Fraction(re)))
        elif im > 0:
            out = mul(out, (Fraction(1), -2 * Fraction(re), Fraction(re) ** 2 + Fraction(im) ** 2))
    return out


def observe(s: System, poles, control: Feedback | None = None) -> Observer:
    """Observador completo ``x̂' = A·x̂ + B·u + L·(y − ŷ)`` y, con una realimentación, el controlador que forman los dos."""
    if s.obsv_rank < s.order:
        raise ControlError(ControlStatus.SINGULAR, "no es observable")
    desired = _wanted(poles, s.order)
    gain = _gain_for(_transpose(s.a), _transpose(s.c), desired)
    n = s.order
    error = tuple(tuple(s.a[i][j] - gain[i] * s.c[0][j] for j in range(n)) for i in range(n))
    both = None
    if control is not None and control.integral is None:
        k = control.k
        inner = tuple(tuple(error[i][j] - (s.b[i][0] - gain[i] * s.d) * k[j] for j in range(n)) for i in range(n))
        both = _transfer(inner, _column(gain), _row(k), ZERO)
    return Observer(gain, desired, error, both)


# -------------------------------------------------------------------- en el tiempo

def _exp(m: list[list[Decimal]]) -> list[list[Decimal]]:
    """``e^m`` por mitades y serie de Taylor."""
    n = len(m)

    def by(x, y):
        return [[sum((x[i][k] * y[k][j] for k in range(n)), Decimal(0)) for j in range(n)] for i in range(n)]
    size = max(sum(abs(v) for v in row) for row in m)
    halves = 0
    while size > Decimal("0.25"):
        size, halves = size / 2, halves + 1
    small = [[v / (Decimal(2) ** halves) for v in row] for row in m]
    out = [[Decimal(int(i == j)) for j in range(n)] for i in range(n)]
    term = [row[:] for row in out]
    for k in range(1, 40):
        term = [[v / k for v in row] for row in by(term, small)]
        out = [[x + y for x, y in zip(p, q, strict=True)] for p, q in zip(out, term, strict=True)]
        if max(abs(v) for row in term for v in row) < Decimal("1e-26"):
            break
    for _ in range(halves):
        out = by(out, out)
    return out


def horizon(poly: Poly) -> Decimal:
    """Hasta cuándo dibujar: que se apague lo más lento o, si no se apaga, unas vueltas o unas pocas constantes de tiempo."""
    roots = poles_of(poly)
    size = max(max(abs(re), abs(im)) for re, im in roots)
    if not size:
        return Decimal(10)
    slow = [abs(re) for re, _im in roots if abs(re) > size * Decimal("1e-9")]
    turns = [abs(im) for _re, im in roots if im and _re >= -size * Decimal("1e-9")]
    if any(re > size * Decimal("1e-9") for re, _im in roots):
        return Decimal(4) / max(re for re, _im in roots)
    ends = [Decimal(7) / min(slow)] if slow else []
    return max(ends + [Decimal(20) / w for w in turns[:1]] or [Decimal(10)])


def move(a: Matrix, b: Matrix, end: Decimal, start: tuple = (), points: int = 240) -> Motion:
    """``x' = A·x + B·1`` desde ``start``. En cada punto es la solución, no una aproximación paso a paso."""
    n = len(a)
    h = end / points
    big = [[_decimal_fraction(a[i][j]) * h for j in range(n)] + [_decimal_fraction(b[i][0]) * h] for i in range(n)] + [[Decimal(0)] * (n + 1)]
    step = _exp(big)
    x = [Decimal(str(v)) if not isinstance(v, Fraction) else _decimal_fraction(v) for v in (start or [0] * n)] + [Decimal(1)]
    seen = [x[:n]]
    for _ in range(points):
        x = [sum((step[i][j] * x[j] for j in range(n + 1)), Decimal(0)) for i in range(n + 1)]
        seen.append(x[:n])
    return Motion(tuple(h * i for i in range(points + 1)), tuple(tuple(p[i] for p in seen) for i in range(n)))


def respond(s: System, control: Feedback | None = None) -> Motion:
    """La respuesta a un escalón de valor 1, en lazo abierto o con la realimentación, y lo que se le pide a la planta."""
    if control is None:
        a, b, c, d, poly = s.a, s.b, s.c, s.d, s.poly
    else:
        a, b, c, d, poly = control.a, control.b, control.c, control.d, control.desired
    m = move(a, b, horizon(poly))
    cs = [_decimal_fraction(v) for v in c[0]]
    out = tuple(sum((w * x[i] for w, x in zip(cs, m.states, strict=True)), Decimal(0)) + _decimal_fraction(d) for i in range(len(m.times)))
    if control is None:
        return Motion(m.times, m.states, out, (Decimal(1),) * len(m.times))
    k = [_decimal_fraction(v) for v in control.k] + ([-_decimal_fraction(control.integral)] if control.integral is not None else [])
    ref = Decimal(0) if control.integral is not None else _decimal_fraction(control.reference) if control.reference is not None else Decimal(1)
    drive = tuple(ref - sum((w * x[i] for w, x in zip(k, m.states, strict=True)), Decimal(0)) for i in range(len(m.times)))
    return Motion(m.times, m.states[:s.order], out, drive)


__all__ = ["Feedback", "MAX_STATES", "Motion", "Observer", "System", "from_transfer", "horizon", "move", "observe", "optimal", "place", "place_with_integral", "poles_of", "respond", "system"]
