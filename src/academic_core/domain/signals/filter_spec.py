# SPDX-License-Identifier: MIT
"""De una plantilla a un filtro digital, FIR o IIR, con la longitud o el orden más pequeños que la cumplen, y comprobado.

Vale para paso bajo, alto, banda y banda eliminada. Las cuentas de cada técnica son de ``fir_design``,
``fir_parks_mcclellan`` e ``iir_prototypes``; aquí se elige el tamaño, se colocan las bandas y se mide el resultado."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.fir_design import design_fir_frequency_sampling, design_fir_window, estimate_firpm_order
from academic_core.domain.signals.fir_parks_mcclellan import design_fir_parks_mcclellan_bands
from academic_core.domain.signals.iir_design import IIRFamily, estimate_butterworth_order, estimate_cauer_order, estimate_chebyshev1_order
from academic_core.domain.signals.iir_prototypes import design_iir_digital, estimate_chebyshev2_order
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind

KINDS = ("lowpass", "highpass", "bandpass", "bandstop")
LONGEST, MOST_MINIMAX = 2001, 301
MOST_ORDER = 40
#: Lo que se perdona al comprobar, en dB: el error de las funciones elípticas ronda 1e-5.
SLACK = 1e-4
#: Anchura de la transición por L, para empezar a buscar.
_SPREAD = {WindowKind.RECTANGULAR: 0.9, WindowKind.TRIANGULAR: 3.0, WindowKind.HANN: 3.1, WindowKind.HAMMING: 3.3, WindowKind.BLACKMAN: 5.5}
_GRID = np.linspace(0, 0.5, 8193)
_LOBES = (1 - np.cos(np.linspace(0, np.pi, 401))) / 2


def _bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


@dataclass(frozen=True)
class Spec:
    kind: str
    keep: tuple[float, ...]                                # bordes de paso, en F
    stop: tuple[float, ...]                                # bordes atenuados
    rp: float                                              # dB entre el máximo y el mínimo de la banda de paso
    rs: float                                              # dB del máximo de paso al máximo atenuado

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise _bad("No conozco ese tipo de filtro")
        edges = 1 if self.kind in KINDS[:2] else 2
        if len(self.keep) != edges or len(self.stop) != edges:
            raise _bad("Hace falta un borde de paso y uno atenuado" if edges == 1 else "Hacen falta dos bordes de paso y dos atenuados, separados por punto y coma")
        if not all(0 < f < 0.5 for f in (*self.keep, *self.stop)):
            raise _bad("Todos los bordes tienen que quedar entre 0 y f_m/2")
        order = {"lowpass": self.keep + self.stop, "highpass": self.stop + self.keep, "bandpass": (self.stop[0], *self.keep, self.stop[-1]), "bandstop": (self.keep[0], *self.stop, self.keep[-1])}[self.kind]
        if any(b - a < 1e-6 for a, b in zip(order, order[1:], strict=False)):
            raise _bad({"lowpass": "En un paso bajo, la banda de paso acaba antes de la atenuada", "highpass": "En un paso alto, la banda atenuada acaba antes de la de paso",
                        "bandpass": "En un paso banda, los bordes atenuados quedan por fuera de los de paso", "bandstop": "En una banda eliminada, los bordes atenuados quedan por dentro de los de paso"}[self.kind])
        if not 0 < self.rp < self.rs:
            raise _bad("La atenuación tiene que ser mayor que el rizado de paso, y los dos positivos")
        if self.rs > 150 or self.rp < 1e-3:
            raise _bad("Hasta 150 dB de atenuación y desde 0,001 dB de rizado")

    @property
    def bands(self) -> list[tuple[float, float, bool]]:
        """(desde, hasta, si pasa), de menor a mayor F."""
        k, s = self.keep, self.stop
        return {"lowpass": [(0, k[0], True), (s[0], 0.5, False)], "highpass": [(0, s[0], False), (k[0], 0.5, True)],
                "bandpass": [(0, s[0], False), (k[0], k[-1], True), (s[-1], 0.5, False)], "bandstop": [(0, k[0], True), (s[0], s[-1], False), (k[-1], 0.5, True)]}[self.kind]

    @property
    def gap(self) -> float:
        """La transición más estrecha."""
        return min(abs(a - b) for a, b in zip(self.keep, self.stop, strict=True))

    @property
    def deltas(self) -> tuple[float, float]:
        """Rizados lineales con la banda de paso entre 1 − δp y 1 + δp."""
        t = 10 ** (-self.rp / 20)
        dp = (1 - t) / (1 + t)
        return dp, (1 + dp) * 10 ** (-self.rs / 20)


@dataclass(frozen=True)
class Design:
    b: tuple[float, ...]                                   # solo en FIR
    sections: tuple[tuple[tuple[float, float, float], tuple[float, float, float]], ...]
    poles: tuple[complex, ...]
    zeros: tuple[complex, ...]

    @property
    def order(self) -> int:
        return len(self.b) - 1 if self.b else len(self.poles)

    def response(self, F) -> np.ndarray:
        F = np.atleast_1d(np.asarray(F, dtype=float))
        z = np.exp(-2j * np.pi * F)
        if self.b:
            return np.polynomial.polynomial.polyval(z, np.array(self.b))
        out = np.ones(len(F), dtype=complex)
        with np.errstate(divide="ignore", invalid="ignore"):       # un polo justo en el círculo, al redondear
            for b, a in self.sections:
                out *= (b[0] + z * (b[1] + z * b[2])) / (a[0] + z * (a[1] + z * a[2]))
        return out

    def delay(self, F) -> np.ndarray:
        """Retardo de grupo en muestras, −dφ/dω, con la derivada exacta."""
        F = np.atleast_1d(np.asarray(F, dtype=float))
        z = np.exp(-2j * np.pi * F)

        def part(c) -> np.ndarray:
            c = np.array(c, dtype=float)
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.real(np.polynomial.polynomial.polyval(z, c * np.arange(len(c))) / np.polynomial.polynomial.polyval(z, c))
        if self.b:
            same = np.array(self.b)
            if np.max(np.abs(np.abs(same) - np.abs(same[::-1]))) < 1e-12 * np.max(np.abs(same)):
                return np.full(len(F), (len(same) - 1) / 2)
            return part(self.b)
        out = np.zeros(len(F))
        for b, a in self.sections:
            on_circle = abs(b[0] - b[2]) < 1e-12 * max(map(abs, b)) or b[2] == 0 and abs(b[0]) == abs(b[1])     # ceros en |z| = 1: fase recta
            out += (1.0 if b[2] else 0.5) if on_circle else part(b)
            out -= part(a)
        return out

    def impulse(self, count: int) -> np.ndarray:
        if self.b:
            return np.array(self.b)
        y = np.zeros(count)
        y[0] = 1
        for b, a in self.sections:
            d1 = d2 = 0.0
            for n, v in enumerate(y):
                out = b[0] * v + d1
                d1, d2 = b[1] * v - a[1] * out + d2, b[2] * v - a[2] * out
                y[n] = out
        return y


@dataclass(frozen=True)
class Measured:
    ripple: float                                          # dB
    attenuation: float
    outside: float                                         # cuánto sube la transición por encima de la banda de paso, en dB
    meets: bool


def measure(d: Design, spec: Spec) -> Measured:
    # En cada banda, más puntos hacia los bordes: ahí se aprieta el rizado. Y en todas, los bordes mismos.
    fine = np.concatenate([lo + (hi - lo) * _LOBES for lo, hi, _p in spec.bands])
    F = np.concatenate([_GRID, fine])
    size = np.abs(np.concatenate([np.fft.rfft(d.b, 2 * (len(_GRID) - 1)) if d.b else d.response(_GRID), d.response(fine)]))
    kept = np.zeros(len(F), dtype=bool)
    lost = np.zeros(len(F), dtype=bool)
    for lo, hi, passes in spec.bands:
        inside = (F >= lo) & (F <= hi)
        kept |= inside & passes
        lost |= inside & (not passes)
    top, low, leak = float(size[kept].max()), float(size[kept].min()), float(size[lost].max())
    if not np.all(np.isfinite(size)) or low <= 0:
        return Measured(math.inf, 0.0, 0.0, False)
    ripple, attenuation = 20 * math.log10(top / low), 20 * math.log10(top / leak) if leak else math.inf
    return Measured(ripple, attenuation, max(0.0, 20 * math.log10(float(size.max()) / top)), ripple <= spec.rp + SLACK and attenuation >= spec.rs - SLACK)


# --------------------------------------------------------------------------- #
# FIR
# --------------------------------------------------------------------------- #

def _fir(b) -> Design:
    return Design(tuple(map(float, b)), (), (), ())


def _odd(spec: Spec) -> bool:
    """Si en F = 1/2 tiene que pasar, L par no vale: ahí hay un cero obligado."""
    return spec.kind in ("highpass", "bandstop")


def kaiser_beta(spec: Spec) -> float:
    A = -20 * math.log10(min(spec.deltas))
    return 0.1102 * (A - 8.7) if A > 50 else 0.5842 * (A - 21) ** 0.4 + 0.07886 * (A - 21) if A > 21 else 0.0


def by_window(spec: Spec, window: WindowKind, L: int) -> Design:
    """Los paso bajo ideales con el corte en medio de cada transición, por la ventana."""
    beta = kaiser_beta(spec)
    if _odd(spec) and L % 2 == 0:
        raise _bad("Con L par hay un cero obligado en F = 1/2: aquí hace falta L impar")
    cuts = [(a + b) / 2 for a, b in zip(spec.keep, spec.stop, strict=True)]
    low = [np.array(design_fir_window(c, L, window, beta=beta).h) for c in cuts]
    h = low[0] if len(low) == 1 else low[1] - low[0]
    if _odd(spec):
        h = -h
        h[L // 2] += 1
    return _fir(h)


def by_minimax(spec: Spec, L: int) -> Design:
    if _odd(spec) and L % 2 == 0:
        raise _bad("Con L par hay un cero obligado en F = 1/2: aquí hace falta L impar")
    dp, da = spec.deltas
    return _fir(design_fir_parks_mcclellan_bands([(lo, hi, 1.0 if p else 0.0, 1 / dp if p else 1 / da) for lo, hi, p in spec.bands], L).h)


def by_samples(spec: Spec, L: int) -> Design:
    if spec.kind not in KINDS[:2]:
        raise _bad("El muestreo en frecuencia solo está para paso bajo y paso alto")
    return _fir(design_fir_frequency_sampling((spec.keep[0] + spec.stop[0]) / 2, L, FilterType.LOWPASS if spec.kind == "lowpass" else FilterType.HIGHPASS).h)


def guessed_length(spec: Spec, window: WindowKind | None) -> int:
    """Con ``None``, la de Parks-McClellan (fórmula de Herrmann)."""
    if window is None:
        return estimate_firpm_order(FilterTemplate.from_db(FilterType.LOWPASS, 0.1, 0.1 + min(spec.gap, 0.39), spec.rp, spec.rs))[1]
    if window == WindowKind.KAISER:
        return math.ceil(max(-20 * math.log10(min(spec.deltas)) - 7.95, 13.3) / (14.36 * spec.gap)) + 1
    return math.ceil(_SPREAD[window] / spec.gap)


def shortest(spec: Spec, make: Callable[[int], Design], guess: int, most: int) -> Design | None:
    """La L más corta que cumple, buscando alrededor de ``guess``; ``None`` si no la hay hasta ``most``."""
    step = 2 if _odd(spec) else 1
    L = min(max(3, guess | 1 if step == 2 else guess), most - 1 + most % 2 if step == 2 else most)
    found = None
    if not measure(d := make(L), spec).meets:
        jump = step
        while found is None:                               # hacia arriba, cada vez más deprisa
            if L >= most:
                return None
            L = min(L + jump, most if step == 1 or most % 2 else most - 1)
            if L == (most if step == 1 or most % 2 else most - 1) and not measure(make(L), spec).meets:
                return None
            if measure(d := make(L), spec).meets:
                found = d
            jump = max(step, 2 * round(L * 0.02))
    else:
        found = d
    misses = 0
    while L > 3 + step and misses < 4:                     # y hacia abajo, sin fiarse de un solo fallo
        L -= step
        if measure(d := make(L), spec).meets:
            found, misses = d, 0
        else:
            misses += 1
    return found


# --------------------------------------------------------------------------- #
# IIR
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Warped:
    """La plantilla llevada al prototipo analógico paso bajo, con el borde de paso en 1."""

    keep: tuple[float, ...]                                # Ω = tan(πF)
    stop: tuple[float, ...]
    ratio: float                                           # Ω del primer borde atenuado, el que manda
    centre: float                                          # Ω₀² en las de banda
    width: float


def warp(spec: Spec, move: bool = False) -> Warped:
    """Con ``move``, en las de banda se elige el centro que deja la transición más ancha.

    Un filtro de banda sale simétrico alrededor de Ω₀; si la plantilla no lo es, ajustarlo a los bordes de paso desperdicia
    un lado. Moviendo Ω₀ (y exigiendo algo más en un borde de paso) a veces basta un orden menor."""
    k, s = (tuple(math.tan(math.pi * f) for f in edges) for edges in (spec.keep, spec.stop))
    if spec.kind == "lowpass":
        return Warped(k, s, s[0] / k[0], 0, 0)
    if spec.kind == "highpass":
        return Warped(k, s, k[0] / s[0], 0, 0)
    inner = spec.kind == "bandstop"

    def at(centre: float) -> Warped:
        width = centre / k[0] - k[0] if (centre >= k[0] * k[1]) != inner else k[1] - centre / k[1]
        ratios = [abs((w * w - centre) / (w * width)) for w in s]
        return Warped(k, s, min(1 / r if r else math.inf for r in ratios) if inner else min(ratios), centre, width)
    here, there = k[0] * k[1], s[0] * s[1]
    if not move:
        return at(here)
    return max((at(here * (there / here) ** (i / 200)) for i in range(201)), key=lambda w: w.ratio)


def _at(ratio: float) -> float:
    return math.atan(ratio) / math.pi


def least_order(spec: Spec, family: IIRFamily, move: bool = True) -> int:
    """El del prototipo; en las de banda, el filtro tiene el doble."""
    w = warp(spec, move)
    if w.ratio <= 1 + 1e-9:
        raise _bad("La transición es demasiado estrecha")
    t = FilterTemplate.from_db(FilterType.LOWPASS, 0.25, _at(min(w.ratio, 1e6)), spec.rp, spec.rs)
    return {IIRFamily.BUTTERWORTH: estimate_butterworth_order, IIRFamily.CHEBYSHEV_I: estimate_chebyshev1_order, IIRFamily.CHEBYSHEV_II: estimate_chebyshev2_order, IIRFamily.CAUER_ELLIPTIC: estimate_cauer_order}[family](t)


def moved(spec: Spec, family: IIRFamily, order: int) -> bool:
    """Si con ese orden solo se llega moviendo el centro de la banda."""
    return spec.kind not in KINDS[:2] and order < least_order(spec, family, False)


def by_family(spec: Spec, family: IIRFamily, order: int) -> Design:
    """Butterworth se ajusta al borde de paso; Chebyshev II, al atenuado, y las otras dos, al de paso con su rizado exacto."""
    if order < 1:
        raise _bad("El orden empieza en 1")
    w = warp(spec, moved(spec, family, order))
    one = spec.kind in KINDS[:2]
    if one:
        edges: float | tuple[float, float] = spec.stop[0] if family == IIRFamily.CHEBYSHEV_II else spec.keep[0]
    else:
        c = w.ratio if family == IIRFamily.CHEBYSHEV_II else (10 ** (spec.rp / 10) - 1) ** (-1 / (2 * order)) if family == IIRFamily.BUTTERWORTH else 1.0
        half = w.width * c / 2 if spec.kind == "bandpass" else w.width / c / 2
        root = math.sqrt(half * half + w.centre)
        edges = (_at(root - half), _at(root + half))
    r = design_iir_digital(family, order, spec.kind, edges, spec.rp, spec.rs)
    raw = Design((), tuple((s.b, s.a) for s in r.sos), tuple(r.poles), tuple(r.zeros))
    better = Design((), _paired(raw.poles, raw.zeros), raw.poles, raw.zeros)
    F = np.linspace(spec.bands[0][0], spec.bands[0][1], 9)[1:-1] if spec.bands[0][2] else np.linspace(*spec.bands[1][:2], 9)[1:-1]
    gain = float(np.median(np.real(raw.response(F) / better.response(F))))          # donde pasa, que es donde se miden bien las dos
    (b, a), *rest = better.sections
    return Design((), ((tuple(gain * v for v in b), a), *rest), raw.poles, raw.zeros)


def _paired(poles: tuple[complex, ...], zeros: tuple[complex, ...]) -> tuple:
    """Secciones con cada par de polos junto a los ceros que tiene más cerca, y la más resonante al final.

    Si no, una sección puede ganar 10⁴ y la siguiente quitarlo, y ahí se pierden cifras."""
    near = 1e-9
    pairs = [(p, p.conjugate()) for p in poles if p.imag > near]
    alone = sorted((p.real for p in poles if abs(p.imag) <= near), key=abs, reverse=True)
    pairs += [(complex(a), complex(b)) for a, b in zip(alone[::2], alone[1::2], strict=False)]
    pairs.sort(key=lambda pq: -abs(pq[0]))
    round_ = [z for z in zeros if z.imag > near]
    flat = [z.real for z in zeros if abs(z.imag) <= near]
    out = []
    for p, q in pairs:
        z = min(round_, key=lambda z: abs(z - p), default=None)
        r = min(flat, key=lambda r: abs(r - p), default=None)
        if z is not None and (len(flat) < 2 or abs(z - p) <= abs(r - p)):
            round_.remove(z)
            b = (1.0, -2 * z.real, abs(z) ** 2)
        elif len(flat) >= 2:
            flat.remove(r)
            other = min(flat, key=lambda v: abs(v - p))
            flat.remove(other)
            b = (1.0, -(r + other), r * other)
        else:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Los polos y los ceros no se emparejan")
        out.append((b, (1.0, -(p + q).real, (p * q).real)))
    if len(alone) % 2:
        out.append(((1.0, -flat.pop(), 0.0), (1.0, -alone[-1], 0.0)))
    if flat or round_:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Los polos y los ceros no se emparejan")
    return tuple(reversed(out))


# --------------------------------------------------------------------------- #
# Con pocos bits
# --------------------------------------------------------------------------- #

def scaled(d: Design) -> Design:
    """Las secciones con el máximo de |H| de cada una en 1, y la última con lo que falte: así ningún coeficiente es minúsculo."""
    rest, out = 1.0, []
    for b, a in d.sections:
        top = float(np.max(np.abs(Design((), ((b, a),), (), ()).response(_GRID))))
        out.append([tuple(v / top for v in b), a])
        rest *= top
    if out:                                                # el resto se reparte a partes iguales
        share = abs(rest) ** (1 / len(out))
        out = [[tuple(v * share for v in b), a] for b, a in out]
    return Design(d.b, tuple((b, a) for b, a in out), d.poles, d.zeros)


def rounded(d: Design, bits: int) -> Design:
    """Los coeficientes en coma fija de ``bits``: los a con un bit entero (|a₁| < 2) y los b de cada sección con los que necesiten."""
    if not 4 <= bits <= 32:
        raise _bad("De 4 a 32 bits")

    def fix(v: float, whole: int) -> float:
        scale = 2.0 ** (bits - 1 - whole)
        return max(-(2.0 ** (bits - 1)), min(2.0 ** (bits - 1) - 1, round(v * scale))) / scale
    if d.b:
        whole = max(0, math.ceil(math.log2(max(map(abs, d.b)) + 1e-300)))
        return _fir([fix(v, whole) for v in d.b])
    out, poles = [], []
    for b, a in scaled(d).sections:
        whole = math.ceil(math.log2(max(map(abs, b)) + 1e-300))
        nb, na = tuple(fix(v, whole) for v in b), (1.0, fix(a[1], 1), fix(a[2], 1))
        out.append((nb, na))
        poles += [complex(p) for p in (np.roots(na) if na[2] else np.roots(na[:2]))]
    return Design((), tuple(out), tuple(poles), d.zeros)


__all__ = ["KINDS", "LONGEST", "MOST_MINIMAX", "MOST_ORDER", "SLACK", "Design", "Measured", "Spec", "Warped", "by_family", "by_minimax", "by_samples", "by_window", "guessed_length", "kaiser_beta", "least_order", "measure", "moved", "rounded", "scaled", "shortest", "warp"]
