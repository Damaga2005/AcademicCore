# SPDX-License-Identifier: MIT
"""Un lazo con controlador C, planta G y sensor H: ``L = C·G·H`` con realimentación negativa.

Reúne lo que ya calcula el paquete (Routh, márgenes, Nyquist, lugar de las raíces, respuesta temporal) y añade lo que
faltaba para estudiar el lazo entero: todos los cruces y no solo el primero, fase sin saltos, pico de sensibilidad, ancho de
banda, respuesta a la perturbación y esfuerzo de control, errores con sensor, y el ajuste de C.

Se trabaja con ``s = w0·p``, con ``w0`` potencia de diez cercana a las raíces: las tolerancias del paquete son absolutas y
con polos de megahercios no valdrían. Lo que sale de aquí ya está en rad/s y segundos."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from functools import cached_property

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.locus import breakaway_points
from academic_core.domain.circuits.control.locus_track import track
from academic_core.domain.circuits.control.margins import _wrapped_phase_deg
from academic_core.domain.circuits.control.poly import durand_kerner_roots, make_polynomial
from academic_core.domain.circuits.control.ratio import UNIT, Poly, Ratio, add, mul, raised
from academic_core.domain.circuits.control.response import _complex_exp, _partial_coefficients, step_response
from academic_core.domain.circuits.control.stability import pole_inventory, routh_gain_range, routh_of_poly
from academic_core.domain.circuits.control.tf import TransferFunctionTF, make_tf
from academic_core.domain.circuits.math import DecimalComplex, decimal_atan2, decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.logarithm import decimal_log10

ZERO, ONE = Decimal(0), Decimal(1)
PER_DECADE = 40
CYCLES = 40


def pi() -> Decimal:
    return decimal_pi(make_context())


def db(value: Decimal) -> Decimal:
    return 20 * decimal_log10(value, make_context())


def from_corners(k: Decimal, poles_hz, zeros_hz) -> Ratio:
    """``K·Π(1 + s/ω_z)/Π(1 + s/ω_p)`` con ω = 2πf. ``f = 0`` es un factor ``s``; ``f < 0``, el semiplano derecho."""
    def factors(freqs) -> Poly:
        return mul(*((Fraction(1), Fraction(0)) if f == 0 else (1 / Fraction(2 * pi() * f), Fraction(1)) for f in freqs))
    return Ratio(mul((Fraction(k),), factors(zeros_hz)), factors(poles_hz))


def _tf(num: Poly, den: Poly) -> TransferFunctionTF:
    if len(num) > len(den):
        raise ControlError(ControlStatus.INVALID, "tiene más ceros que polos")
    if len(den) == 1:
        raise ControlError(ControlStatus.INVALID, "no tiene polos: no hay nada que se mueva")
    lead = den[0]
    return make_tf(tuple(c / lead for c in num), tuple(c / lead for c in den))


def _over_factorial(t: Decimal, k: int) -> Decimal:
    out = ONE
    for i in range(1, k + 1):
        out = out * t / i
    return out


def _roots(p: Poly) -> tuple:
    if len(p) == 1:
        return ()
    found = durand_kerner_roots(make_polynomial(tuple(c / p[0] for c in p)))
    if found.status != ControlStatus.COMPLETED:
        raise ControlError(found.status, "no se han podido hallar las raíces")
    return found.roots


def _scale_of(ratios) -> Fraction:
    """Potencia de diez cercana a la media geométrica de las raíces que no están en el origen."""
    total, count = 0, 0
    for r in ratios:
        for p in (r.num, r.den):
            while len(p) > 1 and p[-1] == 0:
                p = p[:-1]
            n = len(p) - 1
            if n and any(p):
                size = Fraction(abs(p[-1] / p[0]))
                total += len(str(size.numerator)) - len(str(size.denominator))
                count += n
    return Fraction(10) ** round(total / count) if count else Fraction(1)


@dataclass(frozen=True)
class Cross:
    """Un cruce: de ganancia (|L| = 1, con su margen de fase) o de fase (−180°, con su factor de ganancia)."""

    w: Decimal
    margin: Decimal


@dataclass(frozen=True)
class Curve:
    """L(jω) en frecuencias crecientes: ω en rad/s, módulo en dB y fase continua en grados."""

    w: tuple[Decimal, ...]
    gain: tuple[Decimal, ...]
    phase: tuple[Decimal, ...]
    value: tuple[DecimalComplex, ...]


@dataclass(frozen=True)
class Step:
    t: tuple[Decimal, ...]
    y: tuple[Decimal, ...]
    final: Decimal | None                      # None: no se asienta


@dataclass(frozen=True)
class Measures:
    overshoot: Decimal | None
    peak_time: Decimal | None
    rise: Decimal | None
    settling: Decimal | None


@dataclass(frozen=True)
class Loop:
    """``w0`` y los polinomios en ``p`` se fijan al crear; lo demás se calcula cuando se pide."""

    c: Ratio
    g: Ratio
    h: Ratio = UNIT
    w0: Fraction = field(default=Fraction(0))

    def __post_init__(self) -> None:
        if not self.w0:
            object.__setattr__(self, "w0", _scale_of((self.c, self.g, self.h)))

    @cached_property
    def _p(self) -> tuple[Ratio, Ratio, Ratio]:
        return tuple(r.scaled(self.w0) for r in (self.c, self.g, self.h))

    @cached_property
    def _open(self) -> Ratio:
        c, g, h = self._p
        return c * g * h

    @cached_property
    def loop(self) -> TransferFunctionTF:
        """L en la variable escalada."""
        if not any(self._open.num):
            raise ControlError(ControlStatus.INVALID, "vale cero: no hay lazo")
        return _tf(self._open.num, self._open.den)

    @cached_property
    def _closed_den(self) -> Poly:
        den = add(self._open.den, self._open.num)
        if len(den) < len(self._open.den):
            raise ControlError(ControlStatus.SINGULAR, "1 + L se anula a frecuencia infinita: el lazo no está bien planteado")
        return den

    @cached_property
    def outputs(self) -> dict[str, tuple[Poly, Poly]]:
        """Numerador y denominador de la salida ante la referencia, ante una perturbación a la entrada de la planta y del mando."""
        c, g, h = self._p
        return {"y": (mul(c.num, g.num, h.den), self._closed_den), "d": (mul(c.den, g.num, h.den), self._closed_den), "u": (mul(c.num, g.den, h.den), self._closed_den)}

    # -- estabilidad -------------------------------------------------------------------------------
    @cached_property
    def inventory(self):
        return pole_inventory(_tf(self._open.num, self._closed_den) if len(self._open.num) <= len(self._closed_den) else self.loop)

    @cached_property
    def characteristic(self) -> Poly:
        """1 + L = 0 como polinomio mónico en s (rad/s)."""
        den = Ratio(self._closed_den).scaled(1 / self.w0).num
        return tuple(c / den[0] for c in den)

    @cached_property
    def routh_table(self) -> tuple[tuple[Fraction, ...], ...]:
        return tuple(tuple(Fraction(v) for v in row) for row in routh_of_poly(make_polynomial(self.characteristic)).table)

    @property
    def verdict(self) -> str:
        """STABLE, MARGINAL o UNSTABLE, por Routh."""
        return self.inventory.routh.verdict

    @property
    def stable(self) -> bool:
        return self.verdict == "STABLE"

    def _wide(self, z: DecimalComplex) -> tuple[Decimal, Decimal]:
        w = Decimal(self.w0.numerator) / Decimal(self.w0.denominator)
        tiny = Decimal("1e-20") * (1 + z.modulus())
        return (ZERO if abs(z.re) < tiny else z.re * w), (ZERO if abs(z.im) < tiny else z.im * w)

    @cached_property
    def closed_poles(self) -> tuple[tuple[Decimal, Decimal], ...]:
        return tuple(sorted((self._wide(z) for z in self.inventory.poles), key=lambda p: (-p[0], -p[1])))

    @cached_property
    def open_poles(self) -> tuple[tuple[Decimal, Decimal], ...]:
        return tuple(self._wide(z) for z in _roots(self._open.den))

    @cached_property
    def open_zeros(self) -> tuple[tuple[Decimal, Decimal], ...]:
        return tuple(self._wide(z) for z in _roots(self._open.num))

    @cached_property
    def gain_range(self) -> tuple[tuple[Decimal | None, Decimal | None], ...]:
        """Por cuánto se puede multiplicar L (x > 0) sin perder la estabilidad. ``None``: sin límite superior."""
        out = []
        for lo, hi in routh_gain_range(self.loop.den, self.loop.num).ranges:
            low, high = (None if isinstance(v, str) else v if isinstance(v, Decimal) else Decimal(v.numerator) / Decimal(v.denominator) for v in (lo, hi))
            if high is None or high > 0:
                out.append((max(ZERO, low or ZERO), high))
        return tuple(out)

    # -- frecuencia --------------------------------------------------------------------------------
    @property
    def _w(self) -> Decimal:
        return Decimal(self.w0.numerator) / Decimal(self.w0.denominator)

    @cached_property
    def _sizes(self) -> list[Decimal]:
        found = [z.modulus() for z in (*_roots(self._open.num), *_roots(self._open.den), *self.inventory.poles)]
        return [m for m in found if m > Decimal("1e-15")] or [ONE]

    @cached_property
    def curve(self) -> Curve:
        """Dos décadas a cada lado de las raíces, y más si hace falta para ver los cruces con 0 dB."""
        ctx, step = make_context(), Decimal(10) ** (ONE / PER_DECADE)
        lo, hi = min(self._sizes) / 100, max(self._sizes) * 100
        while hi / lo < Decimal("1e16") and self._size(lo) > 1 and self._size(lo / 10) < self._size(lo) * Decimal("0.99"):
            lo /= 10
        for _ in range(8):
            if self._size(hi) > 1 and self._size(hi * 10) < self._size(hi) * Decimal("0.99"):
                hi *= 10
            if self._size(lo) < 1 and self._size(lo / 10) > self._size(lo) * Decimal("1.01"):
                lo /= 10
        grid, w = set(), lo
        while w < hi:
            grid.add(ctx.plus(w))
            w = ctx.multiply(w, step)
        grid.add(hi)
        near = Decimal("1e-7")
        for m in self._sizes:                                              # una resonancia cabe entre dos puntos de la rejilla
            grid |= {m * (1 - near), m, m * (1 + near)}
        ws, values = [], []
        for w in sorted(grid):
            try:
                v = self.loop.evaluate(DecimalComplex(ZERO, w))
            except ControlError:
                continue
            if v.modulus() > 0:
                ws.append(w)
                values.append(v)
        phases = self._continuous(ws, values)
        return Curve(tuple(w * self._w for w in ws), tuple(db(v.modulus()) for v in values), phases, tuple(values))

    def _size(self, w: Decimal) -> Decimal:
        try:
            return self.loop.evaluate(DecimalComplex(ZERO, w)).modulus()
        except ControlError:
            return ZERO

    def _continuous(self, ws, values) -> tuple[Decimal, ...]:
        """Empieza donde le toca por los integradores y el signo de la ganancia, y sigue sin saltos de 360°."""
        def order(p: Poly) -> int:
            return next(i for i, c in enumerate(reversed(p)) if c != 0)
        num, den = self._open.num, self._open.den
        lead = next(c for c in reversed(num) if c != 0) / next(c for c in reversed(den) if c != 0)
        start = 90 * (order(num) - order(den)) - (180 if lead < 0 else 0)
        axis = [(z.im, turn) for p, turn in ((num, 180), (den, -180)) for z in _roots(p) if z.im > Decimal("1e-15") and abs(z.re) <= Decimal("1e-15") * z.im]
        out: list[Decimal] = []
        for i, v in enumerate(values):
            now, last = _wrapped_phase_deg(v), out[-1] if out else Decimal(start)
            if i:                                                          # un par en el eje gira media vuelta de golpe, hacia el lado que le toca
                last += sum(turn for w, turn in axis if ws[i - 1] < w < ws[i])
            out.append(now + 360 * ((last - now) / 360).to_integral_value())
        return tuple(out)

    def _bisect(self, f, lo: Decimal, hi: Decimal) -> Decimal:
        low = f(lo)
        for _ in range(60):
            mid = (lo * hi).sqrt()
            if (f(mid) > 0) == (low > 0):
                lo = mid
            else:
                hi = mid
        return (lo * hi).sqrt()

    def at(self, w: Decimal) -> DecimalComplex:
        """L(jω) con ω en rad/s."""
        return self.loop.evaluate(DecimalComplex(ZERO, w / self._w))

    @cached_property
    def gain_crossings(self) -> tuple[Cross, ...]:
        c, out = self.curve, []
        for i in range(1, len(c.w)):
            if (c.gain[i - 1] > 0) != (c.gain[i] > 0):
                w = self._bisect(lambda x: self.at(x).modulus() - 1, c.w[i - 1], c.w[i])
                margin = _wrapped_phase_deg(self.at(w)) + 180
                out.append(Cross(w, margin - 360 if margin > 180 else margin))
        return tuple(out)

    @cached_property
    def phase_crossings(self) -> tuple[Cross, ...]:
        """Donde L corta el semieje real negativo; ``margin`` es lo que hay que multiplicar L para llegar a −1."""
        c, out = self.curve, []
        for i in range(1, len(c.w)):
            a, b = c.value[i - 1], c.value[i]
            if (a.im > 0) != (b.im > 0) and a.re < 0 and b.re < 0 and abs(c.phase[i] - c.phase[i - 1]) < 90:
                w = self._bisect(lambda x: self.at(x).im, c.w[i - 1], c.w[i])
                out.append(Cross(w, 1 / self.at(w).modulus()))
        return tuple(out)

    @property
    def phase_margin(self) -> Cross | None:
        """El menor en valor absoluto: el primero que se pierde."""
        return min(self.gain_crossings, key=lambda c: abs(c.margin), default=None)

    @cached_property
    def sensitivity(self) -> tuple[Decimal, Decimal]:
        """El pico de |S| = 1/|1 + L| y su frecuencia. 1/M_s es la distancia mínima de L al punto −1."""
        c = self.curve
        near = [(v + DecimalComplex(ONE, ZERO)).modulus() for v in c.value]
        i = min(range(len(near)), key=near.__getitem__)
        lo, hi = c.w[max(0, i - 1)], c.w[min(len(near) - 1, i + 1)]
        for _ in range(40):
            a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            if (self.at(a) + DecimalComplex(ONE, ZERO)).modulus() < (self.at(b) + DecimalComplex(ONE, ZERO)).modulus():
                hi = b
            else:
                lo = a
        w = (lo + hi) / 2
        least = (self.at(w) + DecimalComplex(ONE, ZERO)).modulus()
        if least == 0:
            raise ControlError(ControlStatus.SINGULAR, "L pasa por −1")
        return 1 / least, w

    @cached_property
    def bandwidth(self) -> Decimal | None:
        """Donde |T| baja 3 dB por primera vez respecto de su valor en continua. ``None``: no hay o no baja."""
        rest = self.dc("y")
        if not rest:
            return None
        num, den = self.outputs["y"]
        t = _tf(num, den)
        limit = abs(rest) / Decimal(2).sqrt()

        def over(w: Decimal) -> Decimal:
            return t.evaluate(DecimalComplex(ZERO, w / self._w)).modulus() - limit
        ws = self.curve.w
        for a, b in zip(ws, ws[1:]):
            if over(b) < 0:
                return self._bisect(over, a, b)
        return None

    # -- régimen permanente --------------------------------------------------------------------------
    def dc(self, which: str) -> Decimal | None:
        return _limit(*self.outputs[which], 0, self.w0)

    @property
    def errors(self) -> dict[str, Decimal | None]:
        """Referencia menos salida, para escalón, rampa y parábola de valor uno. ``None``: crece sin parar."""
        num, den = self.outputs["y"]
        rest = add(den, tuple(-c for c in num))
        return {k: _limit(rest, den, n, self.w0) for n, k in enumerate(("step", "ramp", "parabola"))}

    @property
    def constants(self) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
        """K_p, K_v y K_a: límites de L, s·L y s²·L. ``None``: infinito."""
        return tuple(_limit(self._open.num, self._open.den, -n, self.w0) for n in range(3))

    @property
    def type(self) -> int:
        """Integradores de L, descontando ceros en el origen."""
        def order(p: Poly) -> int:
            return next(i for i, c in enumerate(reversed(p)) if c != 0)
        return max(0, order(self._open.den) - order(self._open.num))

    # -- tiempo --------------------------------------------------------------------------------------
    @cached_property
    def _live(self) -> tuple[Decimal, list[Decimal]]:
        """Hasta cuándo mirar y en qué instantes, en tiempo escalado.

        Ocho constantes de tiempo del polo más lento, con una rejilla más fina para cada polo más rápido: un polo lento y
        casi cancelado, como el de un PI, no puede esconder el pico. Si oscila más de ``CYCLES`` veces, solo se ven esas."""
        poles = [(z.re, abs(z.im)) for z in self.inventory.poles]
        worst = max(re for re, _im in poles)
        if self.verdict == "UNSTABLE" and worst > 0:
            spans = [5 / worst]
        elif self.stable:
            spans = sorted({(8 / -re).quantize(ONE.scaleb((8 / -re).adjusted() - 9)) for re, _im in poles}, reverse=True)
        else:
            spans = [40 / max(min((z.modulus() for z in self.inventory.poles if z.modulus() > Decimal("1e-15")), default=ONE), Decimal("1e-15"))]
        end, times = spans[0], {ZERO}
        fastest = max((im for re, im in poles if im and (not self.stable or 8 / -re > end / 50)), default=ZERO)
        if fastest and end * fastest > 2 * pi() * CYCLES:
            end = 2 * pi() * CYCLES / fastest
        for span in spans:
            span = min(span, end)
            turns = max((im for re, im in poles if not self.stable or 8 / -re >= span), default=ZERO) * span / (2 * pi())
            n = max(200, int(24 * turns) + 1)
            times |= {span * i / n for i in range(1, n + 1)}
        return end, sorted(times)

    @property
    def horizon(self) -> Decimal:
        return self._live[0] / self._w

    @property
    def rings(self) -> bool:
        """Oscila tanto que no se ha seguido hasta que se asienta."""
        return self.stable and self._live[0] < 7 / min(-z.re for z in self.inventory.poles)

    def step(self, which: str = "y") -> Step:
        """La respuesta al escalón unidad: ``y``, la salida; ``d``, la salida ante una perturbación a la entrada de G; ``u``, el mando."""
        num, den = self.outputs[which]
        if len(num) > len(den):
            raise ControlError(ControlStatus.INVALID, "deriva la referencia: con un escalón sale un impulso")
        times = self._live[1]
        modes = self._modes(num, den)
        values = tuple(sum((c.re * e[i].re - c.im * e[i].im for c, e in modes), ZERO) for i in range(len(times)))
        return Step(tuple(t / self._w for t in times), values, self.dc(which) if self.stable else None)

    def _modes(self, num: Poly, den: Poly) -> list[tuple[DecimalComplex, tuple[DecimalComplex, ...]]]:
        """Fracciones simples de la respuesta al escalón: (coeficiente, t^k·e^(pt)/k! en cada instante). Los modos son los mismos para las tres salidas."""
        h = _tf(num, den)
        ctx, out = make_context(), []
        for pole, power, c in _partial_coefficients(h.num, h.den.multiply(make_polynomial((1, 0)))):
            key = (pole.re, pole.im, power)
            if key not in self._seen:
                twin = self._seen.get((pole.re, -pole.im, power))
                self._seen[key] = tuple(v.conjugate() for v in twin) if twin else tuple(_complex_exp(pole, t, ctx) * DecimalComplex(_over_factorial(t, power - 1), ZERO) for t in self._live[1])
            out.append((c, self._seen[key]))
        return out

    @cached_property
    def _seen(self) -> dict:
        return {}

    @cached_property
    def response(self) -> Step:
        return self.step("y")

    @cached_property
    def measures(self) -> Measures:
        """Leídas de la curva, interpolando: sobreimpulso, pico, subida del 10 al 90 % y asentamiento al 2 %."""
        s = self.response
        if not s.final or self.rings:
            return Measures(None, None, None, None)
        y = [v / s.final for v in s.y]
        top = max(range(len(y)), key=y.__getitem__)
        over, when = max(ZERO, y[top] - 1), s.t[top]
        if over > Decimal("1e-5") and 0 < top < len(y) - 1:                # el máximo cae entre dos instantes
            num, den = self.outputs["y"]
            fine = tuple((s.t[top - 1] + (s.t[top + 1] - s.t[top - 1]) * i / 40) * self._w for i in range(41))
            values = step_response(_tf(num, den), fine).values
            best = max(range(41), key=lambda i: values[i] / s.final)
            over, when = values[best] / s.final - 1, fine[best] / self._w
        if over <= Decimal("1e-5"):
            over = ZERO

        def reach(level: Decimal) -> Decimal | None:
            for i in range(1, len(y)):
                if y[i] >= level > y[i - 1]:
                    return s.t[i - 1] + (s.t[i] - s.t[i - 1]) * (level - y[i - 1]) / (y[i] - y[i - 1])
            return ZERO if y[0] >= level else None
        low, high = reach(Decimal("0.1")), reach(Decimal("0.9"))
        out = [i for i, v in enumerate(y) if abs(v - 1) > Decimal("0.02")]
        settle = ZERO if not out else None
        if out and out[-1] < len(y) - 1:
            i = out[-1]
            a, b = abs(y[i] - 1), abs(y[i + 1] - 1)
            settle = s.t[i] + (s.t[i + 1] - s.t[i]) * (a - Decimal("0.02")) / (a - b)
        return Measures(over, when if over else None, None if low is None or high is None else high - low, settle)

    # -- lugar de las raíces -------------------------------------------------------------------------
    @cached_property
    def branches(self) -> tuple[tuple[tuple[Decimal, Decimal], ...], ...]:
        """Los polos del lazo cerrado al multiplicar L de 0,001 a 1000."""
        return tuple(tuple((re * self._w, im * self._w) for re, im in branch) for branch in track(self.loop))

    @cached_property
    def asymptotes(self) -> tuple[Decimal, tuple[Decimal, ...]] | None:
        n = len(self._open.den) - len(self._open.num)
        if n < 1:
            return None
        centre = (sum((p[0] for p in self.open_poles), ZERO) - sum((z[0] for z in self.open_zeros), ZERO)) / n
        turn = 0 if self._open.num[0] / self._open.den[0] < 0 else 180
        return centre, tuple(Decimal(turn + 360 * k) / n for k in range(n))

    @cached_property
    def breaks(self) -> tuple[tuple[Decimal, Decimal], ...]:
        """(σ, por cuánto se multiplica L) donde dos ramas se encuentran sobre el eje real."""
        try:
            return tuple((Decimal(s) * self._w, Decimal(k)) for s, k in breakaway_points(self.loop).points)
        except ControlError:                                               # con polos o ceros múltiples el paquete no los da
            return ()


def _limit(num: Poly, den: Poly, order: int, w0: Fraction) -> Decimal | None:
    """lím s→0 de ``num/den/s^order``; los polinomios están en ``p = s/w0``."""
    def low(p: Poly) -> tuple[int, Fraction]:
        return next(((i, c) for i, c in enumerate(reversed(p)) if c != 0), (10 ** 6, Fraction(0)))
    (i, a), (j, b) = low(num), low(den)
    power = i - j - order
    if power > 0 or not a:
        return ZERO
    if power < 0:
        return None
    value = a / b / w0 ** order
    return Decimal(value.numerator) / Decimal(value.denominator)


# -- ajuste ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Tuning:
    """Los datos del controlador hallados y cómo: ``steps`` son (qué, cuenta)."""

    values: dict[str, Decimal]
    steps: tuple[tuple[str, str], ...]


def _tan(x: Decimal) -> Decimal:
    ctx = make_context()
    return decimal_sin(x, ctx) / decimal_cos(x, ctx)


def _rad(deg: Decimal) -> Decimal:
    return deg * pi() / 180


def phase_at(loop: Loop, w: Decimal) -> Decimal:
    """La fase continua de L en ω, siguiendo la de la curva."""
    c = loop.curve
    i = min(range(len(c.w)), key=lambda k: abs(c.w[k] / w - 1))
    now = _wrapped_phase_deg(loop.at(w))
    return now + 360 * ((c.phase[i] - now) / 360).to_integral_value()


def where_phase(loop: Loop, target: Decimal) -> Decimal | None:
    """La primera ω en la que la fase baja hasta ``target``."""
    c = loop.curve
    for i in range(1, len(c.w)):
        if c.phase[i - 1] > target >= c.phase[i]:
            return loop._bisect(lambda w: phase_at(loop, w) - target, c.w[i - 1], c.w[i])
    return None


def controller(kind: str, v: dict[str, Decimal]) -> Ratio:
    """C(s). ``none``, ``P``, ``PI``, ``PID`` (ideal, con la derivada filtrada en N/T_d), ``lead``, ``lag``."""
    f = {k: Fraction(x) for k, x in v.items() if x is not None}
    one = Fraction(1)
    if kind == "none":
        return UNIT
    k = f["k"]
    if kind == "P":
        return Ratio((k,))
    if kind == "PI":
        return Ratio((k * f["ti"], k), (f["ti"], Fraction(0)))
    if kind == "PID":
        ti, td = f["ti"], f["td"]
        a = td / f["n"]
        return Ratio(tuple(k * c for c in (ti * a + ti * td, ti + a, one)), (ti * a, ti, Fraction(0)))
    if kind == "lead":                                                     # el máximo adelanto, en w
        return Ratio((k * f["t"], k), (f["alpha"] * f["t"], one))
    if kind == "lag":
        return Ratio((k * f["t"], k), (f["beta"] * f["t"], one))
    raise ControlError(ControlStatus.INVALID, "controlador desconocido")


def by_margin(kind: str, plant: Loop, margin: Decimal, w: Decimal | None = None, gain: Decimal | None = None, n: Decimal = Decimal(10)) -> Tuning:
    """Los datos de C para que el lazo cruce 0 dB con el margen de fase pedido. ``plant`` es G·H con C = 1.

    ``w``: el cruce pedido (PID y adelanto; en los demás lo fija la fase). ``gain``: la de continua del retraso."""
    if not 0 < margin < 180:
        raise ControlError(ControlStatus.INVALID, "el margen de fase tiene que estar entre 0 y 180°")

    def cross(loss: Decimal) -> Decimal:
        found = where_phase(plant, margin + loss - 180)
        if found is None:
            raise ControlError(ControlStatus.INVALID, f"la fase de la planta no pasa por {_plain(margin + loss - 180)}°: con este controlador no se puede fijar ese margen" + (". Di en qué ω_c quieres el cruce" if kind == "PI" else ""))
        return found
    if kind == "P":
        w = cross(ZERO)
        k = 1 / plant.at(w).modulus()
        return Tuning({"k": k}, (("Cruce", f"la fase de G·H vale {_plain(margin - 180)}° en ω_c = {_plain(w)} rad/s"), ("Ganancia", f"K = 1/|G·H(jω_c)| = {_plain(k)}")))
    if kind == "PI" and w is not None:
        size, need = plant.at(w).modulus(), margin - 180 - phase_at(plant, w)
        need -= 360 * (need / 360).to_integral_value()
        if not -89 < need < 0:
            raise ControlError(ControlStatus.INVALID, f"en ω_c = {_plain(w)} rad/s habría que girar {_plain(need)}°, y un PI da entre −89 y 0°. Prueba con otro cruce")
        tan = _tan(_rad(-need))
        ti = 1 / (w * tan)
        k = 1 / (size * (1 + tan * tan).sqrt())
        return Tuning({"k": k, "ti": ti}, (("Lo que falta", f"en ω_c = {_plain(w)} rad/s, C tiene que poner {_plain(need)}°"), ("Cero", f"T_i = 1/(ω_c·tan {_plain(-need)}°) = {_plain(ti)} s"), ("Ganancia", f"|C·G·H(jω_c)| = 1 con K_p = {_plain(k)}")))
    if kind in ("PI", "lag"):
        loss = Decimal("5.710593137499643")                                # atan(0,1): el cero, una década por debajo del cruce
        w = cross(loss)
        size = plant.at(w).modulus()
        if kind == "PI":
            ti, k = 10 / w, 1 / (size * Decimal("1.01").sqrt())
            return Tuning({"k": k, "ti": ti}, (("Cruce", f"fase de G·H = {_plain(margin + loss - 180)}° (5,7° de más por el integrador) en ω_c = {_plain(w)} rad/s"), ("Cero", f"T_i = 10/ω_c = {_plain(ti)} s"), ("Ganancia", f"|C·G·H(jω_c)| = 1 con K = {_plain(k)}")))
        k = gain or ONE
        beta = k * size
        if beta <= 1:
            raise ControlError(ControlStatus.INVALID, f"con K = {_plain(k)} el lazo ya cruza con más margen del pedido: no hace falta retraso")
        return Tuning({"k": k, "beta": beta, "t": 10 / w}, (("Cruce", f"fase de G·H = {_plain(margin + loss - 180)}° en ω_c = {_plain(w)} rad/s"), ("Atenuación", f"β = K·|G·H(jω_c)| = {_plain(beta)}"), ("Cero", f"T = 10/ω_c = {_plain(10 / w)} s")))
    if w is None:
        w = where_phase(plant, Decimal(-180)) or (plant.gain_crossings[-1].w if plant.gain_crossings else None)
        if w is None:
            raise ControlError(ControlStatus.INVALID, "hay que decir en qué frecuencia se quiere el cruce")
    size, phase = plant.at(w).modulus(), phase_at(plant, w)
    need = margin - 180 - phase
    need -= 360 * (need / 360).to_integral_value()
    said = ("Lo que falta", f"en ω_c = {_plain(w)} rad/s, G·H tiene {_plain(phase)}°: C tiene que poner {_plain(need)}°")
    ctx = make_context()
    if kind == "lead":
        if not 0 < need < 85:
            raise ControlError(ControlStatus.INVALID, f"en ω_c = {_plain(w)} rad/s haría falta un adelanto de {_plain(need)}°, y una red da entre 0 y 85°. Prueba con otro cruce")
        sin = decimal_sin(_rad(need), ctx)
        alpha = (1 - sin) / (1 + sin)
        t, k = 1 / (w * alpha.sqrt()), alpha.sqrt() / size
        return Tuning({"k": k, "alpha": alpha, "t": t}, (said, ("Relación", f"α = (1 − sen φ)/(1 + sen φ) = {_plain(alpha)}"), ("Cero y polo", f"T = 1/(ω_c·√α) = {_plain(t)} s"), ("Ganancia", f"K = √α/|G·H(jω_c)| = {_plain(k)}")))
    if kind != "PID":
        raise ControlError(ControlStatus.INVALID, "ese controlador no se ajusta por margen")
    if not -80 < need < 80:
        raise ControlError(ControlStatus.INVALID, f"en ω_c = {_plain(w)} rad/s el PID tendría que poner {_plain(need)}°, y llega a ±80°. Prueba con otro cruce")
    aim = need
    for _ in range(30):                                                    # el filtro de la derivada quita fase: se apunta más arriba hasta clavarla
        if not -88 < aim < 88:
            raise ControlError(ControlStatus.INVALID, f"con N = {_plain(n)} el filtro de la derivada no deja poner {_plain(need)}°. Prueba con otro cruce o con más N")
        tan = _tan(_rad(aim))
        td = (tan + (tan * tan + 1).sqrt()) / (2 * w)
        c = _value(controller("PID", {"k": ONE, "ti": 4 * td, "td": td, "n": n}), w)
        off = need - decimal_atan2(c.im, c.re, ctx) * 180 / pi()
        if abs(off) < Decimal("1e-12"):
            break
        aim += off
    k = 1 / (size * c.modulus())
    return Tuning({"k": k, "ti": 4 * td, "td": td}, (said, ("Tiempos", f"con T_i = 4·T_d, T_d = {_plain(td)} s y T_i = {_plain(4 * td)} s"), ("Ganancia", f"|C·G·H(jω_c)| = 1 con K_p = {_plain(k)}")))


def by_ziegler_nichols(kind: str, plant: Loop) -> Tuning:
    """La tabla de la ganancia última: K_u y T_u son los de la oscilación mantenida."""
    from academic_core.domain.circuits.control.pid import ziegler_nichols
    if not plant.phase_crossings:
        raise ControlError(ControlStatus.INVALID, "la fase de la planta no llega a −180°: no hay ganancia última y Ziegler-Nichols no se aplica")
    edge = min(plant.phase_crossings, key=lambda c: c.margin)
    if not any(lo < edge.margin / 2 and hi is not None and abs(hi / edge.margin - 1) < Decimal("1e-6") for lo, hi in plant.gain_range):
        raise ControlError(ControlStatus.INVALID, "la planta no pasa de estable a oscilar al subir la ganancia: Ziegler-Nichols no se aplica")
    tu = 2 * pi() / edge.w
    z = ziegler_nichols(edge.margin, tu, kind)
    values = {name: Decimal(text) for name, text in (("k", z.kp), ("ti", z.ti), ("td", z.td)) if text}
    table = {"P": "K_p = 0,5·K_u", "PI": "K_p = 0,45·K_u, T_i = T_u/1,2", "PID": "K_p = 0,6·K_u, T_i = T_u/2, T_d = T_u/8"}[kind]
    return Tuning(values, (("Ganancia última", f"el lazo oscila con K_u = {_plain(edge.margin)}, a ω_u = {_plain(edge.w)} rad/s: T_u = {_plain(tu)} s"), ("Tabla", table)))


def _value(r: Ratio, w: Decimal) -> DecimalComplex:
    return _tf(r.num, r.den).evaluate(DecimalComplex(ZERO, w))


def _plain(v: Decimal) -> str:
    text = f"{v:.5g}"
    if "e" in text:
        digits, exp = text.split("e")
        return f"{digits}·10{raised(int(exp))}".replace(".", ",").replace("-", "−")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",").replace("-", "−")


__all__ = ["Cross", "Curve", "Loop", "Measures", "Step", "Tuning", "by_margin", "by_ziegler_nichols", "controller", "db", "from_corners", "phase_at", "pi", "where_phase"]
