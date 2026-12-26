# SPDX-License-Identifier: MIT
"""«Diseñar un filtro»: de una plantilla al filtro digital más pequeño que la cumple, con todas las técnicas a la vez.

El tamaño y las medidas son de ``domain.signals.filter_spec``. Aquí se redactan los pasos y se comprueba cada diseño por
otro camino: su FFT, la fórmula analógica de la familia o el teorema de alternancia."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from academic_core.application.discrete_system import Line, num
from academic_core.application.multiplex_study import bad, number
from academic_core.domain.signals import filter_spec as S
from academic_core.domain.signals.biquad_sos import BiquadCascade, BiquadSection, CodeGenerator
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.iir_design import IIRFamily, _elliptic_k
from academic_core.domain.signals.windows import WindowKind

KINDS = (("lowpass", "Paso bajo"), ("highpass", "Paso alto"), ("bandpass", "Paso banda"), ("bandstop", "Banda eliminada"))
FAMILIES = {"butter": IIRFamily.BUTTERWORTH, "cheby1": IIRFamily.CHEBYSHEV_I, "cheby2": IIRFamily.CHEBYSHEV_II, "ellip": IIRFamily.CAUER_ELLIPTIC}
WINDOWS = {"kaiser": WindowKind.KAISER, "hamming": WindowKind.HAMMING, "hann": WindowKind.HANN, "blackman": WindowKind.BLACKMAN, "triang": WindowKind.TRIANGULAR, "rect": WindowKind.RECTANGULAR}
METHODS = (("ellip", "Cauer (elíptico)"), ("cheby1", "Chebyshev I"), ("cheby2", "Chebyshev II"), ("butter", "Butterworth"), ("minimax", "Parks-McClellan"), ("kaiser", "Ventana de Kaiser"),
           ("hamming", "Ventana de Hamming"), ("hann", "Ventana de Hann"), ("blackman", "Ventana de Blackman"), ("triang", "Ventana triangular"), ("rect", "Ventana rectangular"), ("samples", "Muestreo en frecuencia"))
VIEWS = (("db", "|H| en dB"), ("pass", "Banda de paso"), ("size", "|H|"), ("delay", "Retardo de grupo"), ("impulse", "h[n]"))
BITS = (("", "Sin redondear"), ("24", "24 bits"), ("16", "16 bits"), ("12", "12 bits"), ("10", "10 bits"), ("8", "8 bits"))
CODES = (("python", "Python"), ("matlab", "MATLAB"), ("c", "C"), ("cmsis", "CMSIS-DSP"))
FIELDS = ("kind", "keep", "stop", "rp", "rs", "fm", "method", "size", "bits", "tones")
#: id, nombre y los campos, en el orden de ``FIELDS``.
EXAMPLES = (("iir", "Paso bajo de clase", "lowpass", "3000", "4000", "3", "40", "12000", "ellip", "", "", "1000; 5000"),
            ("fir", "FIR estrecho", "lowpass", "0,3", "0,3333", "1", "60", "", "minimax", "", "", ""),
            ("voice", "Voz de teléfono", "bandpass", "300; 3400", "150; 3800", "1", "40", "16000", "cheby1", "", "16", "100; 1000; 5000"),
            ("hum", "Quitar 50 Hz", "bandstop", "45; 55,5", "49; 51", "1", "30", "1000", "butter", "", "", "50; 100"),
            ("rumble", "Quitar graves", "highpass", "80", "30", "1", "40", "44100", "butter", "", "16", "20; 440"))
_FALL = {"rect": 21, "triang": 27, "hann": 44, "hamming": 53, "blackman": 74}


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    compare: list[dict] = field(default_factory=list)                       # {id, cells, ok}
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)
    times: list[list[float]] = field(default_factory=list)                  # raíces repetidas: x, y, veces
    band: float = 0.5
    limits: dict[str, tuple[float, float]] = field(default_factory=dict)    # el eje vertical, por gráfica
    zoom: tuple[float, float] = (0.0, 0.5)                                  # el horizontal de la banda de paso
    coefficients: list[list[str]] = field(default_factory=list)
    heads: list[str] = field(default_factory=list)
    bits: list[list[str]] = field(default_factory=list)
    tones: list[list[str]] = field(default_factory=list)
    code: dict[str, str] = field(default_factory=dict)
    error: str = ""


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _db(v: float) -> str:
    return "∞" if math.isinf(v) else f"{num(round(v, 2 if v >= 1 else 4))} dB"


def _list(text: str, what: str) -> tuple[float, ...]:
    """Uno o varios números. Se separan con punto y coma: la coma es el decimal."""
    return tuple(float(number(t, what) or 0) for t in text.split(";") if t.strip())


def _spec(kind: str, keep: str, stop: str, rp: str, rs: str, rate: float) -> S.Spec:
    edges = [tuple(f / rate for f in _list(t, w)) for t, w in ((keep, "El borde de paso"), (stop, "El borde atenuado"))]
    ripple, loss = number(rp, "El rizado"), number(rs, "La atenuación")
    if ripple is None or loss is None:
        raise bad("Faltan los decibelios de la plantilla")
    return S.Spec(kind, *(tuple(sorted(e)) for e in edges), float(ripple), float(loss))


# --------------------------------------------------------------------------- #
# Un diseño por técnica
# --------------------------------------------------------------------------- #

def _maker(spec: S.Spec, method: str) -> Callable[[int], S.Design]:
    """De un tamaño (orden del prototipo en IIR, L en FIR) al filtro."""
    if method in FAMILIES:
        return lambda n: S.by_family(spec, FAMILIES[method], n)
    if method == "minimax":
        return lambda n: S.by_minimax(spec, n)
    if method == "samples":
        return lambda n: S.by_samples(spec, n)
    return lambda n: S.by_window(spec, WINDOWS[method], n)


@lru_cache(maxsize=256)
def _smallest(spec: S.Spec, method: str) -> S.Design | None:
    if method in FAMILIES:
        n = S.least_order(spec, FAMILIES[method])
        return S.by_family(spec, FAMILIES[method], n) if n <= S.MOST_ORDER else None
    if method == "samples":
        if spec.kind not in ("lowpass", "highpass"):
            return None
        guess, most = math.ceil(1 / spec.gap), min(S.LONGEST, math.ceil(8 / spec.gap))
    else:
        guess = S.guessed_length(spec, None if method == "minimax" else WINDOWS[method])
        most = S.MOST_MINIMAX if method == "minimax" else S.LONGEST
        if method in _FALL and _FALL[method] < spec.rs - 6 and method != "triang":      # el lóbulo de la ventana no baja más por larga que sea
            return None
    if guess > 1.2 * most:
        return None
    return S.shortest(spec, _maker(spec, method), guess, min(most, 3 * guess + 60))


def _cost(d: S.Design) -> int:
    """Multiplicaciones por muestra: con la simetría en FIR, y en secciones de segundo orden en IIR."""
    if d.b:
        return (len(d.b) + 1) // 2
    return sum(5 if a[2] or b[2] else 3 for b, a in d.sections)


def _inside(spec: S.Spec, count: int = 400) -> np.ndarray:
    return np.concatenate([np.linspace(lo, hi, count) for lo, hi, passes in spec.bands if passes])


def _late(d: S.Design, spec: S.Spec) -> float:
    return float(np.max(d.delay(_inside(spec))))


def _time(samples: float, fm: float | None) -> str:
    t = f"{num(round(samples, 2))} muestras"
    return f"{t} ({num(float(f'{1000 * samples / fm:.3g}'))} ms)" if fm else t


def _size(d: S.Design) -> str:
    return f"L = {len(d.b)}" if d.b else f"orden {d.order}"


def _compare(spec: S.Spec, fm: float | None) -> list[dict]:
    rows = []
    for name, title in METHODS:
        d = _smallest(spec, name)
        if d is None:
            rows.append({"id": name, "ok": False, "cells": [title, "no llega", "", "", "", ""]})
            continue
        m = S.measure(d, spec)
        rows.append({"id": name, "ok": m.meets, "cells": [title, _size(d), _db(m.ripple), _db(m.attenuation), str(_cost(d)), _time(_late(d, spec), fm).replace(" muestras", "")]})
    return rows


# --------------------------------------------------------------------------- #
# Los pasos
# --------------------------------------------------------------------------- #

def _iir_steps(spec: S.Spec, method: str, n: int, least: int) -> list[dict]:
    family = FAMILIES[method]
    shifted = S.moved(spec, family, n)
    w = S.warp(spec, shifted)
    edges = [(f"Ω_{letter}{'₁₂'[i] if len(edge) == 2 else ''}", v) for letter, edge in (("p", w.keep), ("a", w.stop)) for i, v in enumerate(edge)]
    out = [_row("Predistorsión", "Ω = tan(πF): " + ", ".join(f"{name} = {num(v)}" for name, v in edges) + ". Así el cambio s → z no mueve los bordes.")]
    if w.width:
        out.append(_row("Paso bajo equivalente", f"Centro Ω₀ = {num(math.sqrt(w.centre))}, ancho B = {num(w.width)}. El borde atenuado que manda queda en Ω_r = {num(w.ratio)}, con el de paso en 1."
                        + (" El centro se ha movido hacia la banda atenuada: con el de los bordes de paso haría falta un orden más." if shifted else "")))
    else:
        out.append(_row("Paso bajo equivalente", f"Con el borde de paso en 1, el atenuado queda en Ω_r = {'Ω_a/Ω_p' if spec.kind == 'lowpass' else 'Ω_p/Ω_a'} = {num(w.ratio)}"))
    ep, ea = 10 ** (spec.rp / 10) - 1, 10 ** (spec.rs / 10) - 1
    out.append(_row("Lo que pide la plantilla", f"ε² = 10^(α_p/10) − 1 = {num(ep)}, y en la atenuada 10^(α_a/10) − 1 = {num(ea)}"))
    if method == "butter":
        exact, formula = math.log10(ea / ep) / (2 * math.log10(w.ratio)), f"log({num(ea)}/{num(ep)}) / (2·log {num(w.ratio)})"
    elif method == "ellip":
        k, k1 = 1 / w.ratio, math.sqrt(ep / ea)
        exact = _elliptic_k(k) * _elliptic_k(math.sqrt(1 - k1 * k1)) / (_elliptic_k(math.sqrt(1 - k * k)) * _elliptic_k(k1))
        formula = f"K(k)·K(k₁′) / (K(k′)·K(k₁)), con k = 1/Ω_r = {num(k)} y k₁ = {num(k1)}"
    else:
        exact, formula = math.acosh(math.sqrt(ea / ep)) / math.acosh(w.ratio), f"arccosh √({num(ea)}/{num(ep)}) / arccosh {num(w.ratio)}"
    text = f"N ≥ {formula} = {num(exact)} → N = {least}"
    if n != least:
        text += f". Has pedido {n}"
    out.append(_row("Orden", text + (f". Al pasar a banda se dobla: {2 * n}" if w.width else "")))
    out.append(_row("De s a z", "s = (1 − z⁻¹)/(1 + z⁻¹). El semiplano izquierdo cae dentro del círculo unidad, así que sale estable; los ceros del infinito acaban en z = −1" + (" y z = 1." if spec.kind == "bandpass" else "." if spec.kind != "bandstop" else ", y los de una banda eliminada, dentro de la banda atenuada.")))
    out.append(_row("Dónde sobra", {"butter": "Es lo más plano posible donde pasa y se ajusta justo al borde de paso; lo que sobra se queda en la banda atenuada.", "cheby1": "El rizado se reparte por igual en la banda de paso; lo que sobra se queda en la atenuada.",
                                    "cheby2": "El rizado se reparte por igual en la banda atenuada; la de paso queda plana.", "ellip": "Hay rizado por igual en las dos bandas; por eso necesita el orden más bajo."}[method]))
    return out


def _fir_steps(spec: S.Spec, method: str, L: int, least: int | None, d: S.Design) -> list[dict]:
    dp, da = spec.deltas
    out = [_row("De dB a tolerancias", f"δ_p = (1 − 10^(−α_p/20))/(1 + 10^(−α_p/20)) = {num(dp)}, δ_a = (1 + δ_p)·10^(−α_a/20) = {num(da)}"), _row("Transición", f"ΔF = {num(spec.gap)}" + (", la más estrecha de las dos" if len(spec.keep) == 2 else ""))]
    cuts = [(a + b) / 2 for a, b in zip(spec.keep, spec.stop, strict=True)]
    if method == "minimax":
        out.append(_row("Longitud estimada", f"M ≈ (−10·log(δ_p·δ_a) − 13)/(14,6·ΔF) − 1 → L ≈ {S.guessed_length(spec, None)}. Es una aproximación: aquí se prueba hasta dar con la más corta que cumple."))
        out.append(_row("Reparto del error", f"Peso {num(1 / dp)} en la banda de paso y {num(1 / da)} en la atenuada, uno partido por cada tolerancia. El algoritmo de Remez deja el rizado igual en cada banda."))
    elif method == "samples":
        out.append(_row("Muestras de H", f"Se fija H(k/L) = 1 donde pasa y 0 donde no, con el corte en F = {num(cuts[0])}, y se hace la IDFT. Entre muestra y muestra no se controla nada: por eso atenúa poco."))
    else:
        out.append(_row("Corte", "En medio de cada transición: F_c = " + " y ".join(num(c) for c in cuts)))
        ideal = {"lowpass": "2F_c·sinc(2F_c·k)", "highpass": "δ[k] − 2F_c·sinc(2F_c·k)", "bandpass": "2F₂·sinc(2F₂·k) − 2F₁·sinc(2F₁·k)", "bandstop": "δ[k] − 2F₂·sinc(2F₂·k) + 2F₁·sinc(2F₁·k)"}[spec.kind]
        out.append(_row("Respuesta ideal por la ventana", f"h[n] = w[n]·({ideal}), con k = n − {num((L - 1) / 2)} y sinc(x) = sen(πx)/(πx)"))
        if method == "kaiser":
            out.append(_row("Forma de la ventana", f"A = −20·log(menor δ) = {num(-20 * math.log10(min(dp, da)))} dB → β = {num(S.kaiser_beta(spec))}, y L ≈ (A − 7,95)/(14,36·ΔF) + 1 = {S.guessed_length(spec, WindowKind.KAISER)}"))
        else:
            out.append(_row("Lo que da la ventana", f"La atenuación depende de la ventana, unos {_FALL[method]} dB, y no de L; L solo estrecha la transición."))
    out.append(_row("Longitud", f"L = {L}" + ("" if least == L else f". La más corta que cumple es {least}" if least else "") + f". Retardo constante de (L − 1)/2 = {num((L - 1) / 2)} muestras: la fase es lineal"))
    kind = {(True, 1): "I: sin ceros obligados", (True, 0): "II: cero obligado en F = 1/2, no vale para paso alto ni banda eliminada"}[True, L % 2]
    out.append(_row("Tipo", f"h[n] simétrica con L {'impar' if L % 2 else 'par'}: tipo {kind}"))
    return out


# --------------------------------------------------------------------------- #
# Comprobaciones por otro camino
# --------------------------------------------------------------------------- #

def _formula(spec: S.Spec, method: str, n: int, F: np.ndarray) -> np.ndarray:
    """|H| de la familia escrita con su fórmula analógica, sin polos ni secciones."""
    w = S.warp(spec, S.moved(spec, FAMILIES[method], n))
    O = np.tan(np.pi * F)                                  # noqa: E741
    with np.errstate(divide="ignore", invalid="ignore"):
        x = {"lowpass": O / w.keep[0], "highpass": w.keep[0] / O}[spec.kind] if not w.width else np.abs((O * O - w.centre) / (O * w.width))
        x = 1 / x if spec.kind == "bandstop" else x
        ep, ea = 10 ** (spec.rp / 10) - 1, 10 ** (spec.rs / 10) - 1

        def cheb(v):
            return np.where(v <= 1, np.cos(n * np.arccos(np.minimum(v, 1))), np.cosh(n * np.arccosh(np.maximum(v, 1))))
        if method == "butter":
            return 1 / np.sqrt(1 + ep * x ** (2 * n))
        if method == "cheby1":
            return 1 / np.sqrt(1 + ep * cheb(x) ** 2)
        edge = w.ratio if w.width else {"lowpass": w.stop[0] / w.keep[0], "highpass": w.keep[0] / w.stop[0]}[spec.kind]
        t = cheb(edge / x)
        return np.where(np.isinf(x), 0 if n % 2 else 1 / math.sqrt(1 + ea), np.abs(t) / np.sqrt(ea + t ** 2))


def _checks(spec: S.Spec, method: str, n: int, d: S.Design, m: S.Measured) -> list[dict]:
    out = []
    size = 4096 if d.b else 1 << 15
    h = d.impulse(size)
    if d.b or abs(h[-200:]).max() < 1e-9 * abs(h).max():
        H = np.fft.rfft(h, max(size, len(h)))
        gap = float(np.max(np.abs(H - d.response(np.arange(len(H)) / (2 * (len(H) - 1))))))
        out.append({"ok": gap < 1e-6, "text": "La FFT de h[n] da la misma H(F)", "detail": f"Diferencia máxima {num(gap)}"})
    if not d.b:
        far = max(map(abs, d.poles))
        out.append({"ok": far < 1, "text": "Todos los polos están dentro del círculo unidad", "detail": f"El más alejado, a {num(round(far, 6))}"})
        if method != "ellip":
            F = np.linspace(0.001, 0.499, 997)
            gap = float(np.max(np.abs(np.abs(d.response(F)) - _formula(spec, method, n, F))))
            out.append({"ok": gap < 1e-6, "text": "|H(F)| coincide con la fórmula de la familia en Ω = tan(πF)", "detail": f"Diferencia máxima {num(gap)} en 997 frecuencias"})
    else:
        b = np.array(d.b)
        out.append({"ok": bool(np.max(np.abs(b - b[::-1])) < 1e-9), "text": "h[n] es simétrica: fase lineal", "detail": f"|h[n] − h[L−1−n]| ≤ {num(float(np.max(np.abs(b - b[::-1]))))}"})
        if method == "minimax":
            turns, need = _turns(spec, b), (len(b) + 1) // 2 + 1 if len(b) % 2 else len(b) // 2 + 1
            out.append({"ok": turns >= need, "text": "El error alterna de signo las veces que pide el teorema", "detail": f"{turns} extremos iguales, y hacen falta {need}: ningún otro filtro de esta longitud y fase lineal lo hace mejor"})
    return out


def _turns(spec: S.Spec, b: np.ndarray) -> int:
    """Extremos alternados del error ponderado que llegan al máximo (con un 2 % de margen)."""
    L, (dp, da) = len(b), spec.deltas
    errors = []
    for lo, hi, passes in spec.bands:
        F = np.linspace(lo, hi, 40 * L)
        A = np.real(np.exp(1j * np.pi * F * (L - 1)) * np.polynomial.polynomial.polyval(np.exp(-2j * np.pi * F), b))
        errors.append((A - 1) / dp if passes else A / da)
    e = np.concatenate(errors)
    signs = np.sign(e[np.abs(e) >= 0.98 * np.max(np.abs(e))])
    return 1 + int(np.sum(signs[1:] != signs[:-1]))


# --------------------------------------------------------------------------- #
# Tablas, gráficas y código
# --------------------------------------------------------------------------- #

def _plots(out: Study, spec: S.Spec, d: S.Design, low: S.Design | None, rate: float) -> None:
    edges = np.array([*spec.keep, *spec.stop])
    F = np.unique(np.concatenate([np.linspace(0, 0.5, 1600), edges, *(np.linspace(max(0, e - spec.gap), min(0.5, e + spec.gap), 80) for e in edges)]))
    keep = _inside(spec)
    H = np.abs(d.response(F))
    top = float(np.abs(d.response(keep)).max())
    floor = -20.0 * math.ceil((spec.rs + 25) / 20)
    pairs = [("H(F)", "size", H)] + ([("Redondeado", "rounded", np.abs(low.response(F)))] if low else [])

    def db(v):
        """Desde el máximo de la banda de paso, como se cuenta en la plantilla."""
        level = np.maximum(20 * np.log10(np.maximum(v / top, 1e-300)), floor)
        return np.where(np.abs(level) < 1e-9, 0, level)
    limit, tight = [], []
    for lo, hi, passes in spec.bands:
        level = -spec.rp if passes else -spec.rs
        limit.append(Line("" if limit else "Plantilla", "limit", [lo * rate, hi * rate], [level, level]))
        if passes:
            tight += [Line("" if tight or v else "Plantilla", "limit", [lo * rate, hi * rate], [v, v]) for v in (0.0, -spec.rp)]
    x = (F * rate).tolist()
    out.plots["db"] = [Line(n, r, x, db(v).tolist()) for n, r, v in pairs] + limit
    out.limits["db"] = (floor, 20.0 * math.ceil(max(0.0, 20 * math.log10(max(float(v.max()) for _n, _r, v in pairs) / top) - 0.1) / 20))
    out.plots["pass"] = [Line(n, r, x, np.clip(db(v), -1.6 * spec.rp, 0.6 * spec.rp).tolist()) for n, r, v in pairs] + tight
    out.limits["pass"] = (-1.5 * spec.rp, 0.5 * spec.rp)
    passes = [(lo, hi) for lo, hi, p in spec.bands if p]
    out.zoom = (max(0.0, passes[0][0] - spec.gap) * rate, min(0.5, passes[-1][1] + spec.gap) * rate)
    out.plots["size"] = [Line(n, r, x, v.tolist()) for n, r, v in pairs]
    late = d.delay(F)
    late = np.where(np.isfinite(late), late, np.nan)
    good = np.isfinite(late)
    out.plots["delay"] = [Line("Retardo", "delay", (F * rate)[good].tolist(), late[good].tolist())]
    h = d.impulse(4000)
    count = len(h) if d.b else 1 + int(np.max(np.nonzero(np.abs(h) > 1e-3 * np.abs(h).max())[0]))
    out.plots["impulse"] = [Line("h[n]", "h", list(range(min(count, 400))), h[:400][:count].tolist())]
    if not d.b or len(d.b) <= 61:
        zeros = [complex(z) for z in (np.roots(d.b) if d.b else d.zeros)]
        angle = np.linspace(0, 2 * np.pi, 181)
        out.plots["roots"] = [Line("|z| = 1", "circle", np.cos(angle).tolist(), np.sin(angle).tolist())] + [Line(n, r, [p.real for p in v], [p.imag for p in v]) for n, r, v in (("Ceros", "zero", zeros), ("Polos", "pole", d.poles)) if len(v)]
        done: list[list] = []
        for z in zeros:
            same = next((s for s in done if abs(s[0] - z) < 1e-3), None)
            if same:
                same[1] += 1
            else:
                done.append([z, 1])
        out.times = [[z.real, z.imag, n] for z, n in done if n > 1]


def _code(d: S.Design) -> dict[str, str]:
    if not d.b:
        cascade = BiquadCascade(1.0, [BiquadSection(*b, a[1], a[2]) for b, a in S.scaled(d).sections])
        return {"python": CodeGenerator.generate_python_scipy(cascade), "matlab": CodeGenerator.generate_matlab(cascade), "c": CodeGenerator.generate_c_standalone(cascade, "filtro"), "cmsis": CodeGenerator.generate_c_cmsis_dsp(cascade, "filtro")}
    L = len(d.b)

    def rows(end: str, form: str) -> str:
        return "\n".join("    " + " ".join(f"{v:{form}}{end}" for v in d.b[i:i + 5]) for i in range(0, L, 5))
    c = rows("f,", "+.8e")
    return {"python": f"import numpy as np\nfrom scipy import signal\n\nh = np.array([\n{rows(',', '.12g')}\n])\ny = signal.lfilter(h, 1.0, x)\n", "matlab": "h = [ ...\n" + rows("", ".12g").replace("\n", " ...\n") + " ];\ny = filter(h, 1, x);\nfreqz(h, 1);\n",
            "c": f"#define L {L}\nstatic const float h[L] = {{\n{c}\n}};\n\nfloat filtro(float x) {{\n    static float z[L];\n    static int i = 0;\n    float y = 0.0f;\n    int k, j;\n    z[i] = x;\n    for (k = 0, j = i; k < L; k++) {{\n        y += h[k] * z[j];\n        j = j ? j - 1 : L - 1;\n    }}\n    i = (i + 1) % L;\n    return y;\n}}\n",
            "cmsis": f"#include \"arm_math.h\"\n\n#define L {L}\n#define BLOCK 32\n/* CMSIS los pide del último al primero; como h es simétrica, da igual. */\nstatic const float32_t h[L] = {{\n{c}\n}};\nstatic float32_t state[L + BLOCK - 1];\nstatic arm_fir_instance_f32 fir;\n\nvoid filtro_init(void) {{ arm_fir_init_f32(&fir, L, h, state, BLOCK); }}\nvoid filtro(const float32_t *in, float32_t *out) {{ arm_fir_f32(&fir, in, out, BLOCK); }}\n"}


def _tones(d: S.Design, text: str, rate: float, fm: float | None) -> list[list[str]]:
    rows = []
    for f in _list(text, "Cada tono")[:12]:
        F = f / rate
        if F > 0.5:
            raise bad(f"El tono {num(f)} pasa de f_m/2")
        H = complex(d.response(F)[0])
        size = abs(H)
        late = float(d.delay(F)[0])
        rows.append([f"{num(f)} Hz" if fm else num(f), num(size) if size > 1e-9 else "0", "−∞" if size <= 1e-9 else _signed(20 * math.log10(size)), f"{num(round(math.degrees(np.angle(H)), 1))}°" if size > 1e-9 else "", _time(late, fm) if size > 1e-9 and math.isfinite(late) else ""])
    return rows


def _signed(v: float) -> str:
    v = round(v, 2)
    return f"{num(v)} dB" if v else "0 dB"


def study(kind: str, keep: str, stop: str, rp: str, rs: str, fm: str = "", method: str = "ellip", size: str = "", bits: str = "", tones: str = "") -> Study:
    out = Study()
    try:
        rate_text = number(fm, "f_m")
        rate = float(rate_text) if rate_text else 1.0
        hertz = rate if rate_text else None
        spec = _spec(kind, keep, stop, rp, rs, rate)
        out.band = rate / 2
        out.compare = _compare(spec, hertz)
        _one(out, spec, method, size, bits, tones, rate, hertz)
    except SignalsError as e:
        out.error = e.message
    return out


def _one(out: Study, spec: S.Spec, method: str, size: str, bits: str, tones: str, rate: float, fm: float | None) -> None:
    title = dict(METHODS)[method]
    small = _smallest(spec, method)
    iir = method in FAMILIES
    double = 2 if iir and len(spec.keep) == 2 else 1
    if size.strip():
        if not re.fullmatch(r"\d{1,4}", size.strip()):
            raise bad("El orden tiene que ser un entero" if iir else "L tiene que ser un entero")
        n = int(size)
        most = S.MOST_ORDER if iir else S.MOST_MINIMAX if method == "minimax" else S.LONGEST
        if iir and n % double:
            raise bad("En las de banda, el orden es par: el doble que el del paso bajo de partida")
        n //= double
        if not (1 if iir else 3) <= n <= most:
            raise bad(f"El orden va de {double} a {double * most}" if iir else f"L va de 3 a {most}")
        d = _maker(spec, method)(n)
    elif small is None:
        why = "Esa técnica solo está para paso bajo y paso alto." if method == "samples" and len(spec.keep) == 2 else f"Pediría un orden mayor que {S.MOST_ORDER}." if iir else f"Con esta ventana no se baja de unos {_FALL[method]} dB, por larga que sea." if method in _FALL and _FALL[method] < spec.rs else "No cumple con las longitudes que se prueban aquí."
        raise bad(f"{title}: {why[0].lower()}{why[1:]} Elige otra técnica de la tabla o escribe tú el tamaño")
    else:
        d = small
        n = d.order // double if iir else len(d.b)
    m = S.measure(d, spec)
    low = S.rounded(d, int(bits)) if bits else None
    late = _late(d, spec)
    out.kpi = [{"name": "Orden" if iir else "Longitud L", "value": str(d.order if iir else len(d.b)), "note": "el menor que cumple" if small and len(small.b) == len(d.b) and small.order == d.order else "escrito por ti"}, {"name": "Rizado de paso", "value": _db(m.ripple), "note": f"se piden {_db(spec.rp)}"}, {"name": "Atenuación", "value": _db(m.attenuation), "note": f"se piden {_db(spec.rs)}"},
               {"name": "Multiplicaciones", "value": str(_cost(d)), "note": "por muestra"}, {"name": "Retardo máximo", "value": _time(late, None), "note": (_time(late, fm).partition("(")[2].rstrip(")") + ", " if fm else "") + ("constante" if d.b else "en la banda de paso")}]
    if not m.meets:
        out.notes.append("No cumple la plantilla: " + " y ".join(t for bad_, t in ((m.ripple > spec.rp + S.SLACK, f"el rizado es de {_db(m.ripple)} y se piden {_db(spec.rp)}"), (m.attenuation < spec.rs - S.SLACK, f"atenúa {_db(m.attenuation)} y se piden {_db(spec.rs)}")) if bad_) + ".")
    if m.outside > 0.1:
        out.notes.append(f"En la transición la ganancia sube {_db(m.outside)} por encima de la banda de paso. La plantilla no lo prohíbe, pero ahí amplifica.")
    out.steps = _iir_steps(spec, method, n, small.order // double if small else S.least_order(spec, FAMILIES[method])) if iir else _fir_steps(spec, method, n, len(small.b) if small else None, d)
    out.checks = _checks(spec, method, n, d, m)
    if not all(c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    for count, _name in BITS[1:]:
        q = S.rounded(d, int(count))
        stable = all(abs(p) < 1 for p in q.poles)
        r = S.measure(q, spec)
        out.bits.append([count, _db(r.ripple) if stable else "", _db(r.attenuation) if stable else "", "inestable" if not stable else "sí" if r.meets else f"por {_db(max(r.ripple - spec.rp, spec.rs - r.attenuation))}"])
    if low is not None and any(abs(p) >= 1 for p in low.poles):
        out.notes.append(f"Con {bits} bits un polo se sale del círculo unidad: el filtro oscila.")
        low = None
    if iir:
        out.heads = ["Sección", "b₀", "b₁", "b₂", "a₁", "a₂"]
        out.coefficients = [[str(i), *(f"{v:.6g}".replace("-", "−").replace(".", ",") for v in (*b, a[1], a[2]))] for i, (b, a) in enumerate(S.scaled(d).sections, 1)]
    else:
        L = len(d.b)
        out.heads = ["n", "h[n]"]
        out.coefficients = [[f"{i} y {L - 1 - i}" if 2 * i != L - 1 else str(i), f"{d.b[i]:.6g}".replace("-", "−").replace(".", ",")] for i in range(min((L + 1) // 2, 200))]
    _plots(out, spec, d, low, rate)
    out.code = _code(d)
    out.tones = _tones(d, tones, rate, fm)


__all__ = ["BITS", "CODES", "EXAMPLES", "FIELDS", "KINDS", "METHODS", "VIEWS", "Study", "study"]
