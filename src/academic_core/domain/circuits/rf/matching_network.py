# SPDX-License-Identifier: MIT
"""Redes de adaptación enteras: las soluciones cerradas de ``matching`` como listas de piezas, y lo que hacen con la frecuencia.

Cada red se escribe desde la carga hacia el generador y se resuelve propagando la pareja (V, I) pieza a pieza. Así un
circuito abierto, un corto o un stub en resonancia no dividen entre cero, y el camino es otro que el de las fórmulas
que han dado los valores: ``reflection`` a la frecuencia de diseño las comprueba.

Líneas ideales, sin dispersión: su longitud eléctrica crece con f. Las longitudes van en λ a la frecuencia de diseño."""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.math import DecimalComplex, decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_cosh, decimal_sinh
from academic_core.domain.circuits.rf.matching import lc_match, single_stub_series_match, single_stub_shunt_match

ZERO, ONE, TWO = Decimal(0), Decimal(1), Decimal(2)
FAMILIES = ("lc", "stub_shunt", "stub_series", "quarter")


@dataclass(frozen=True)
class RfLoad:
    """La carga a la frecuencia de diseño. ``kind``: value, open o short. ``reactive``: su reactancia es de una bobina o un condensador en serie y cambia con f."""

    z: DecimalComplex = DecimalComplex(ZERO, ZERO)
    kind: str = "value"
    reactive: bool = True

    def wave(self, ratio: Decimal) -> tuple[DecimalComplex, DecimalComplex]:
        if self.kind == "open":
            return DecimalComplex(ONE, ZERO), DecimalComplex(ZERO, ZERO)
        if self.kind == "short":
            return DecimalComplex(ZERO, ZERO), DecimalComplex(ONE, ZERO)
        x = self.z.im
        if self.reactive:
            x = x * ratio if x > 0 else x / ratio
        return DecimalComplex(self.z.re, x), DecimalComplex(ONE, ZERO)


@dataclass(frozen=True)
class Piece:
    """``where``: series, shunt o line. ``part``: L (H), C (F), short y open (stubs, λ) o line (λ)."""

    where: str
    part: str
    value: Decimal
    z0: Decimal = ZERO


@dataclass(frozen=True)
class MatchingNetwork:
    family: str
    pieces: tuple[Piece, ...]                                              # desde la carga


def _j(x: Decimal, z: DecimalComplex) -> DecimalComplex:
    return DecimalComplex(-x * z.im, x * z.re)


def _scale(x: Decimal, z: DecimalComplex) -> DecimalComplex:
    return DecimalComplex(x * z.re, x * z.im)


def _turn(turns: Decimal, ctx) -> tuple[Decimal, Decimal]:
    angle = TWO * decimal_pi(ctx) * turns
    return decimal_sin(angle, ctx), decimal_cos(angle, ctx)


def _through(piece: Piece, v: DecimalComplex, i: DecimalComplex, f0: Decimal, ratio: Decimal, ctx) -> tuple[DecimalComplex, DecimalComplex]:
    if piece.part in ("L", "C"):
        w = TWO * decimal_pi(ctx) * f0 * ratio
        # reactancia o susceptancia: positiva si crece con f
        amount = w * piece.value if (piece.part == "L") == (piece.where == "series") else -ONE / (w * piece.value)
        return (v + _j(amount, i), i) if piece.where == "series" else (v, i + _j(amount, v))
    s, c = _turn(piece.value * ratio, ctx)
    if piece.where == "line":
        return _scale(c, v) + _j(s * piece.z0, i), _scale(c, i) + _j(s / piece.z0, v)
    # stub: la inmitancia es num/den y (V, I) se multiplican por den, que puede ser cero
    if piece.where == "shunt":
        num, den = (-c / piece.z0, s) if piece.part == "short" else (s / piece.z0, c)
        return _scale(den, v), _scale(den, i) + _j(num, v)
    num, den = (s * piece.z0, c) if piece.part == "short" else (-c * piece.z0, s)
    return _scale(den, v) + _j(num, i), _scale(den, i)


def _gamma(v: DecimalComplex, i: DecimalComplex, z0: Decimal) -> DecimalComplex:
    zi = _scale(z0, i)
    return (v - zi) / (v + zi)


def reflection(net: MatchingNetwork, load: RfLoad, z0: Decimal, f0: Decimal, ratio: Decimal = ONE, ctx=None) -> DecimalComplex:
    """Γ a la entrada de la red a la frecuencia ``ratio·f0``."""
    c = ctx or make_context()
    v, i = load.wave(ratio)
    for piece in net.pieces:
        v, i = _through(piece, v, i, f0, ratio, c)
    return _gamma(v, i, z0)


def _slices(piece: Piece, count: int):
    """La pieza creciendo de nada a su valor, como se recorre en la carta."""
    for k in range(count + 1):
        part = Decimal(k) / count
        if piece.part in ("L", "C"):
            grows = (piece.part == "L") == (piece.where == "series")       # si no, crece su inverso: 1/(ωC) o 1/(ωL)
            if not part and not grows:
                yield None
                continue
            yield replace(piece, value=piece.value * part if grows else piece.value / part) if part else None
        else:
            yield replace(piece, value=piece.value * part)


def chart_path(net: MatchingNetwork, load: RfLoad, z0: Decimal, f0: Decimal, count: int = 24, ctx=None) -> tuple[tuple[DecimalComplex, ...], ...]:
    """El camino de Γ en la carta, una curva por pieza. Los stubs, por su susceptancia o reactancia y no por su longitud."""
    c = ctx or make_context()
    v, i = load.wave(ONE)
    out = []
    for piece in net.pieces:
        if piece.where != "line" and piece.part not in ("L", "C"):
            out.append(_stub_path(piece, v, i, z0, count, c))
        else:
            out.append(tuple(_gamma(*(_through(p, v, i, f0, ONE, c) if p else (v, i)), z0) for p in _slices(piece, count)))
        v, i = _through(piece, v, i, f0, ONE, c)
    return tuple(out)


def _stub_path(piece: Piece, v, i, z0, count, c) -> tuple[DecimalComplex, ...]:
    s, k = _turn(piece.value, c)
    num, den = (-k, s) if (piece.part == "short") == (piece.where == "shunt") else (s, k)
    if not den:
        return (_gamma(v, i, z0),)
    amount = num / den / piece.z0 if piece.where == "shunt" else num / den * piece.z0
    steps = (amount * n / count for n in range(count + 1))
    return tuple(_gamma(v, i + _j(b, v), z0) if piece.where == "shunt" else _gamma(v + _j(b, i), i, z0) for b in steps)


# --------------------------------------------------------------------------- las redes

def _reactive(where: str, amount: Decimal, w: Decimal) -> tuple[Piece, ...]:
    """Una reactancia (en serie) o susceptancia (en paralelo) como bobina o condensador."""
    if amount == 0:
        return ()
    direct = "L" if where == "series" else "C"
    inverse = "C" if where == "series" else "L"
    return (Piece(where, direct, amount / w) if amount > 0 else Piece(where, inverse, -ONE / (w * amount)),)


def _lc(z: DecimalComplex, z0: Decimal, f0: Decimal, ctx) -> list[MatchingNetwork]:
    w = TWO * decimal_pi(ctx) * f0
    out = []
    for s in lc_match(z, z0, ctx):
        a, b = _reactive("series", s.series_reactance, w), _reactive("shunt", s.shunt_susceptance, w)
        out.append(MatchingNetwork("lc", a + b if s.topology == "series-then-shunt" else b + a))
    return out


def _stubs(z: DecimalComplex, z0: Decimal, where: str, ctx) -> list[MatchingNetwork]:
    beta = TWO * decimal_pi(ctx)                                             # longitudes en λ
    found = (single_stub_shunt_match if where == "shunt" else single_stub_series_match)(z, z0, beta, ctx)
    return [MatchingNetwork(f"stub_{where}", (*((Piece("line", "line", s.tap_distance, z0),) if s.tap_distance else ()), Piece(where, s.stub_kind, s.stub_length, z0))) for s in found]


def _quarter(z: DecimalComplex, z0: Decimal, ctx) -> list[MatchingNetwork]:
    """Hasta un máximo o un mínimo de tensión, donde la impedancia es real, y de ahí λ/4 de otra Z₀."""
    g = _gamma(z, DecimalComplex(ONE, ZERO), z0)
    size = g.modulus()
    if not size:
        return []
    swr = (ONE + size) / (ONE - size)
    angle = decimal_atan2(g.im, g.re, ctx) / (TWO * decimal_pi(ctx))        # en vueltas; el giro es 2·d/λ
    out = []
    for target, zt in ((ZERO, z0 * decimal_sqrt(swr, ctx)), (ONE / 2, z0 / decimal_sqrt(swr, ctx))):
        d = ((angle - target) % 1 + 1) % 1 / 2
        out.append(MatchingNetwork("quarter", (*((Piece("line", "line", d, z0),) if d else ()), Piece("line", "line", ONE / 4, zt))))
    return out


def networks(family: str, z: DecimalComplex, z0: Decimal, f0: Decimal, ctx=None) -> tuple[MatchingNetwork, ...]:
    """Todas las redes de una familia que adaptan ``z`` a ``z0``. Sin parte real positiva no hay ninguna."""
    c = ctx or make_context()
    if z.re <= 0:
        return ()
    if family == "quarter":
        found = _quarter(z, z0, c)
    else:
        try:
            found = _lc(z, z0, f0, c) if family == "lc" else _stubs(z, z0, family.removeprefix("stub_"), c)
        except ControlError:
            return ()
    return tuple(n for n in found if n.pieces)


# --------------------------------------------------------------------------- con la frecuencia

def band(net: MatchingNetwork, load: RfLoad, z0: Decimal, f0: Decimal, limit: Decimal, ctx=None) -> tuple[Decimal | None, Decimal | None]:
    """Los extremos (f/f₀) del tramo alrededor de f₀ con |Γ| ≤ ``limit``. None: no se sale entre f₀/20 y 20·f₀.

    Se anda desde f₀ con pasos del 1 % y se afina el primer cruce por bisección; una salida y vuelta más estrecha que un
    paso no se ve."""
    c = ctx or make_context()

    def inside(ratio: Decimal) -> bool:
        return reflection(net, load, z0, f0, ratio, c).squared_modulus() <= limit * limit
    ends = []
    for step in (Decimal("0.99"), Decimal("1.01")):
        good, ratio = ONE, ONE
        while Decimal("0.05") <= ratio <= 20:
            ratio *= step
            step = step * step if ratio > 2 or ratio < Decimal("0.5") else step
            if not inside(ratio):
                break
            good = ratio
        else:
            ends.append(None)
            continue
        bad = ratio
        for _ in range(24):
            mid = (good + bad) / 2
            good, bad = (mid, bad) if inside(mid) else (good, mid)
        ends.append(good)
    return ends[0], ends[1]


# --------------------------------------------------------------------------- la línea hasta la carga

@dataclass(frozen=True)
class FeedLine:
    """La línea que lleva a la carga: longitud en λ y pérdidas de toda ella en nepers."""

    z0: Decimal
    turns: Decimal
    nepers: Decimal = ZERO


def input_wave(line: FeedLine, load: RfLoad, part: Decimal = ONE, ctx=None) -> tuple[DecimalComplex, DecimalComplex]:
    """(V, I) a la fracción ``part`` de la línea contada desde la carga, con la carga a V = Z_L e I = 1."""
    c = ctx or make_context()
    v, i = load.wave(ONE)
    s, k = _turn(line.turns * part, c)
    a = line.nepers * part
    sh, ch = decimal_sinh(a, c), decimal_cosh(a, c)
    cosh, sinh = DecimalComplex(ch * k, sh * s), DecimalComplex(sh * k, ch * s)
    return v * cosh + _scale(line.z0, i * sinh), i * cosh + _scale(ONE / line.z0, v * sinh)


__all__ = ["FAMILIES", "FeedLine", "MatchingNetwork", "Piece", "RfLoad", "band", "chart_path", "input_wave", "networks", "reflection"]
