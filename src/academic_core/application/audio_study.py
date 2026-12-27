# SPDX-License-Identifier: MIT
"""«Escuchar»: un barrido, un tono, unas teclas de teléfono o un WAV, muestreados y vistos en tiempo y frecuencia."""

from __future__ import annotations

import math
import struct
import wave
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

from academic_core.application.discrete_system import Line, num
from academic_core.application.listen import HIGH, LOW, RATE
from academic_core.application.multiplex_study import bad, number
from academic_core.domain.signals import sound_map as M
from academic_core.domain.signals.audio_wav_io import load_wav_bytes, write_wav_bytes
from academic_core.domain.signals.dft_model import FIRST_ZERO
from academic_core.domain.signals.dtmf import DTMF_KEYPAD
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.sampling_rules import fold
from academic_core.domain.signals.windows import WindowKind

SIZES = (64, 128, 256, 512, 1024, 2048, 4096)
WINDOWS = (("hann", "Hann", WindowKind.HANN), ("hamming", "Hamming", WindowKind.HAMMING), ("blackman", "Blackman", WindowKind.BLACKMAN), ("rect", "Rectangular", WindowKind.RECTANGULAR))
RANGES = ("40", "60", "80", "100")
#: Cada uno: desde, hasta, segundos, f_m.
SWEEPS = (("plain", "Sin plegarse", "100", "3900", "1", "8000"), ("folds", "Se pliega dos veces", "100", "12000", "3", "8000"), ("back", "Hacia abajo", "3500", "200", "2", "8000"))
#: Frecuencia, f_m.
TONES = (("low", "1 kHz", "1000", "8000"), ("alias", "7 kHz: suena a 1 kHz", "7000", "8000"), ("phone", "440 Hz", "440", "8000"))
#: Teclas, ms de cada una, ms de pausa, dB de señal a ruido, f_m.
KEYS = (("dial", "Un número", "934 012 345", "80", "60", "", "8000"), ("noise", "Con ruido", "112", "120", "80", "10", "8000"), ("stuck", "Sin pausas", "1223", "100", "0", "", "8000"))
MOST_SECONDS, MOST_BYTES = 30, 80_000_000
COLUMNS, ROWS = 900, 512
LEVEL = 0.6


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    heads: list[str] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    x: np.ndarray | None = None                                             # las muestras
    rate: float = 0.0
    before: np.ndarray | None = None                                        # sin muestrear, a listen.RATE
    map: M.SoundMap | None = None
    kind: WindowKind = WindowKind.HANN
    W: int = 256
    wave: list[Line] = field(default_factory=list)
    code: str = ""
    error: str = ""


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _hz(f: float) -> str:
    return f"{num(round(f / 1000, 4))} kHz" if abs(f) >= 1000 else f"{num(round(f, 2))} Hz"


def _time(s: float) -> str:
    return f"{num(float(f'{s:.4g}'))} s" if s >= 1 else f"{num(float(f'{1000 * s:.4g}'))} ms"


def _need(text: str, what: str, lo: float, hi: float, unit: str = "") -> float:
    v = number(text, what)
    if v is None:
        raise bad(f"Falta {what[0].lower()}{what[1:]}" if what[1:2].islower() else f"Falta {what}")
    if not lo <= v <= hi:
        raise bad(f"{what} va de {num(lo)} a {num(hi)}{' ' + unit if unit else ''}")
    return float(v)


def _guarded(fn):
    def run(*args) -> Study:
        try:
            return fn(*args)
        except SignalsError as e:
            return Study(error=e.message)
    run.__name__ = fn.__name__
    return run


# --------------------------------------------------------------------------- #
# Lo que es común: ventana, espectrograma y resolución
# --------------------------------------------------------------------------- #

def _finish(out: Study, x: np.ndarray, rate: float, size: str, window: str) -> Study:
    W = int(size) if size in map(str, SIZES) else 256
    if len(x) < W:
        raise bad(f"El sonido tiene {len(x)} muestras: elige una ventana más corta que {W}")
    kind = next((w for i, _n, w in WINDOWS if i == window), WindowKind.HANN)
    out.x, out.rate, out.kind, out.W = x, rate, kind, W
    out.map = M.sound_map(x, rate, W, max(1, W // 4, math.ceil((len(x) - W) / COLUMNS)), kind)
    lobe = 2 * FIRST_ZERO[kind] * rate / W
    out.steps.append(_row("Lo que distingue el dibujo", f"Cada columna son {W} muestras, {_time(W / rate)}, y una raya mide {_hz(lobe)} de ancho. Una ventana más larga afina la frecuencia y emborrona el tiempo; una más corta, al revés."))
    step = max(1, len(x) // 1200)
    n = len(x) // step
    peaks = x[:n * step].reshape(n, step)                                   # de cada trozo, el mínimo y el máximo: así no se pierde nada
    t = np.arange(n) * step / rate
    if step == 1:
        out.wave = [Line("x[n]", "x", t.tolist(), peaks[:, 0].tolist())]
    else:
        out.wave = [Line("x[n]", "x", np.repeat(t, 2).tolist(), np.stack([peaks.min(axis=1), peaks.max(axis=1)], axis=1).ravel().tolist())]
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    return out


def _tail(rate: float, W: str) -> str:
    return f"\nfrom scipy.signal import spectrogram\nf, t, S = spectrogram(x, fm, window='hann', nperseg={W}, noverlap={3 * int(W) // 4}, mode='magnitude')"


# --------------------------------------------------------------------------- #
# Barrido y tono
# --------------------------------------------------------------------------- #

def _seen(f: float, rate: float) -> float:
    return float(fold(abs(f), rate).seen) * rate


@_guarded
def sweep(lo: str, hi: str, seconds: str, fm: str, size: str = "256", window: str = "hann") -> Study:
    a, b = _need(lo, "La frecuencia del principio", 1, HIGH, "Hz"), _need(hi, "La del final", 1, HIGH, "Hz")
    T, rate = _need(seconds, "La duración", 0.05, MOST_SECONDS, "s"), _need(fm, "f_m", 100, 192000, "Hz")
    if a == b:
        raise bad("Las dos frecuencias son iguales: eso es un tono")
    mu = (b - a) / T
    out = Study(heads=["t", "f", "Suena a"])

    def f(t):
        return a + mu * t

    def phase(t):
        return 2 * np.pi * (a * t + mu * t * t / 2)
    x = LEVEL * np.cos(phase(np.arange(round(T * rate)) / rate))
    out.before = LEVEL * np.cos(phase(np.arange(round(T * RATE)) / RATE))
    half = rate / 2
    low, high = min(a, b), max(a, b)
    turns = [half * k for k in range(math.ceil(low / half), math.floor(high / half) + 1) if low < half * k < high]
    for v in sorted({a, b, *turns}, key=lambda v: (v - a) / mu):
        out.table.append([_time((v - a) / mu), _hz(v), _hz(_seen(v, rate))])
    if len(out.table) > 14:
        out.table = [*out.table[:13], out.table[-1]]
        out.notes.append(f"Rebota {len(turns)} veces; la tabla enseña las primeras y el final.")
    folded = high > half
    best = min(SIZES, key=lambda W: abs(math.log(W * math.sqrt(abs(mu)) / rate)))
    out.kpi = [{"name": "Cambia", "value": f"{_hz(mu)}/s", "note": "lo que sube cada segundo" if mu > 0 else "lo que baja cada segundo"},
               {"name": "f_m/2", "value": _hz(half), "note": "por encima se pliega"},
               {"name": "Se pliega", "value": "no" if not folded else "desde el principio" if a > half else f"desde {_time((half - a) / mu)}", "note": f"{len(turns)} rebotes" if len(turns) != 1 else "1 rebote"},
               {"name": "Muestras", "value": str(len(x)), "note": _time(T)}]
    out.steps = [_row("La señal", f"x(t) = cos(2π({num(a)}t {'+' if mu > 0 else '−'} {num(abs(mu) / 2)}t²)): la frecuencia es la derivada de la fase entre 2π, f(t) = {num(a)} {'+' if mu > 0 else '−'} {num(abs(mu))}t."),
                 _row("Lo que se oye", "No pasa de f_m/2: se oye tal cual y sale una recta." if not folded else f"Al llegar a f_m/2 = {_hz(half)} rebota: se oye |f − k·f_m|, con el k que deja el resultado entre 0 y f_m/2."),
                 _row("Qué ventana va mejor", f"La raya sale más fina con W ≈ f_m/√(Hz por segundo) = {num(float(f'{rate / math.sqrt(abs(mu)):.3g}'))}: de las que hay, {best}.")]
    out = _finish(out, x, rate, size, window)
    clear = 1.5 * FIRST_ZERO[out.kind] * rate / out.W + abs(mu) * out.W / rate
    # lejos de los rebotes, donde la raya es una sola
    pairs = [(got, _seen(f(t), rate)) for got, t in zip(M.ridge(out.map), out.map.times, strict=True)]
    pairs = [(got, want) for got, want in pairs if clear < want < half - clear]
    if pairs:
        worst = max(abs(got - want) for got, want in pairs)
        out.checks.append({"text": "La raya del espectrograma va por donde dice la fórmula", "ok": worst < rate / out.W + abs(mu) * out.W / rate / 2, "detail": f"En {len(pairs)} tramos lejos de los rebotes, como mucho a {_hz(worst)}."})
        if not out.checks[-1]["ok"]:
            out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    out.code = f"import numpy as np\nfm = {rate:g}\nt = np.arange({len(x)})/fm\nx = np.cos(2*np.pi*({a:g}*t + {mu / 2:g}*t**2))" + _tail(rate, str(out.W))
    return out


@_guarded
def tone(freq: str, fm: str, size: str = "256", window: str = "hann") -> Study:
    f, rate = _need(freq, "La frecuencia", 1, HIGH, "Hz"), _need(fm, "f_m", 100, 192000, "Hz")
    heard = _seen(f, rate)
    out = Study(heads=["Suenan igual", "Sale de"])
    t = np.arange(round(rate)) / rate
    x = LEVEL * np.cos(2 * np.pi * f * t)
    out.before = LEVEL * np.cos(2 * np.pi * f * np.arange(RATE) / RATE)
    k = round(f / rate)
    twins: dict[float, str] = {}
    for n in range(4):
        for sign in (-1, 1):
            v = n * rate + sign * heard
            if v > 0 and v not in twins:
                twins[v] = "la que se oye" if n == 0 else f"{'' if n == 1 else n}f_m" + (f" {'−' if sign < 0 else '+'} {_hz(heard)}" if heard else "")
    out.table = [[_hz(v) + (" (la tuya)" if abs(v - f) < 1e-6 and f != heard else ""), why] for v, why in sorted(twins.items())]
    out.kpi = [{"name": "Suena a", "value": _hz(heard), "note": "la misma" if heard == f else "se ha plegado"},
               {"name": "f_m/2", "value": _hz(rate / 2), "note": "por encima se pliega"},
               {"name": "F = f/f_m", "value": num(Fraction(f / rate).limit_denominator(10 ** 6)), "note": "0,5 es el límite"},
               {"name": "Para oírla bien", "value": f"f_m > {_hz(2 * f)}", "note": "más del doble"}]
    out.steps = [_row("Lo que se oye", f"{num(f)} Hz es menor que f_m/2: las muestras son de ese tono." if f < rate / 2 else f"|f − k·f_m| con k = {k}: |{num(f)} − {num(k * rate)}| = {num(heard)} Hz." if f != rate / 2 else "Justo en f_m/2 solo hay dos muestras por periodo: la amplitud depende de la fase, así que no se puede dar por buena."),
                 _row("Por qué", f"Las muestras de {num(f)} Hz y de {num(heard)} Hz son iguales una a una: después de muestrear ya no hay forma de distinguirlas. El filtro va antes." if heard != f else "Todos los tonos de la tabla darían estas mismas muestras; se oye el que está por debajo de f_m/2.")]
    if heard < LOW:
        out.notes.append(f"Queda en {_hz(heard)}: por debajo de {num(LOW)} Hz no se oye.")
    same = float(np.max(np.abs(x - LEVEL * np.cos(2 * np.pi * heard * t))))
    out.checks.append({"text": f"Las muestras son iguales que las de {_hz(heard)}", "ok": same < 1e-6, "detail": f"Diferencia mayor: {num(float(f'{same:.1g}'))}."})
    out.code = f"import numpy as np\nfm = {rate:g}\nn = np.arange({len(x)})\nx = np.cos(2*np.pi*{f:g}*n/fm)" + _tail(rate, size if size in map(str, SIZES) else "256")
    return _finish(out, x, rate, size, window)


# --------------------------------------------------------------------------- #
# Teclas y grabaciones
# --------------------------------------------------------------------------- #

def _keys_table(out: Study, keys: list[M.Key]) -> None:
    out.heads = ["Tecla", "De", "A", "Fila", "Columna", "Alta/baja"]
    out.table = [[k.key, _time(k.start), _time(k.end), f"{num(k.low)} Hz", f"{num(k.high)} Hz", f"{num(round(k.twist, 1))} dB"] for k in keys[:40]]


@_guarded
def keys(text: str, each: str, gap: str, snr: str, fm: str, size: str = "256", window: str = "hann") -> Study:
    typed = "".join(text.upper().split())
    if not typed:
        raise bad("Escribe las teclas: 0 a 9, *, # y A a D")
    if wrong := [c for c in typed if c not in DTMF_KEYPAD]:
        raise bad(f"«{wrong[0]}» no está en el teclado: valen 0 a 9, *, # y A a D")
    if len(typed) > 40:
        raise bad("Como mucho 40 teclas")
    on, rate = _need(each, "Lo que dura cada tecla", 20, 2000, "ms"), _need(fm, "f_m", 3400, 192000, "Hz")
    quiet = number(gap, "La pausa", zero=True, empty=Fraction(0))
    if quiet > 2000:
        raise bad("La pausa va de 0 a 2000 ms")
    if len(typed) * (on + float(quiet)) > 1000 * MOST_SECONDS:
        raise bad(f"Eso dura más de {MOST_SECONDS} s")
    N, Z = round(on / 1000 * rate), round(float(quiet) / 1000 * rate)
    n = np.arange(N)
    parts = []
    for c in typed:
        parts += [LEVEL / 2 * (np.cos(2 * np.pi * DTMF_KEYPAD[c][0] * n / rate) + np.cos(2 * np.pi * DTMF_KEYPAD[c][1] * n / rate)), np.zeros(Z)]
    x = np.concatenate(parts)
    text = snr.strip().replace("−", "-")
    noise = number(text.lstrip("-"), "La señal a ruido", zero=True)
    noise = -noise if noise and text.startswith("-") else noise
    if noise is not None:
        if not -20 <= noise <= 80:
            raise bad("La señal a ruido va de −20 a 80 dB")
        x = x + np.random.default_rng(2026).normal(0, LEVEL / 2 * 10 ** (-float(noise) / 20), len(x))     # la potencia de los dos tonos es (LEVEL/2)²
    out = Study()
    found = M.find_keys(x, rate)
    read = "".join(k.key for k in found)
    _keys_table(out, found)
    out.kpi = [{"name": "Teclas reconocidas", "value": read or "ninguna", "note": "todas bien" if read == typed else f"se marcó {typed}"},
               {"name": "Cada tecla", "value": _time(on / 1000), "note": f"pausa {_time(float(quiet) / 1000)}" if quiet else "sin pausa"},
               {"name": "Dura", "value": _time(len(x) / rate), "note": f"{len(typed)} teclas"}]
    out.steps = [_row("Una tecla, dos tonos", "La fila da el tono grave (697, 770, 852 o 941 Hz) y la columna el agudo (1209, 1336, 1477 o 1633 Hz). " + "; ".join(f"{c}: {num(DTMF_KEYPAD[c][0])} y {num(DTMF_KEYPAD[c][1])}" for c in dict.fromkeys(typed[:12])) + "."),
                 _row("Cómo se reconoce", "En tramos de 25 ms se mide cuánto hay de cada uno de los ocho tonos (Goertzel). Vale si una pareja lleva más de la mitad de la potencia y sus dos tonos no se llevan más de 6 dB."),
                 _row("Cuánto tiene que durar", f"Los tonos vecinos más juntos se llevan 73 Hz: con menos de 1/73 s ≈ 14 ms no se separan. Aquí cada tecla dura {_time(on / 1000)}."),
                 _row("Las rayas verticales", "Son los cortes bruscos al empezar y acabar cada tecla: un salto lleva todas las frecuencias.")]
    if read != typed:
        twice = not quiet and any(a == b for a, b in zip(typed, typed[1:], strict=False))
        out.notes.append(f"Se reconoce {read or 'nada'} y se marcó {typed}. " + ("Sin pausa, dos teclas iguales seguidas suenan como una." if twice and noise is None else "Con tanto ruido, o con teclas tan cortas, no se leen todas." if noise is not None or on < 40 else ""))
    out.code = f"import numpy as np\nfm = {rate:g}\nn = np.arange({N})\npares = {{{', '.join(f'{c!r}: ({DTMF_KEYPAD[c][0]:g}, {DTMF_KEYPAD[c][1]:g})' for c in dict.fromkeys(typed))}}}\nx = np.concatenate([np.r_[(np.cos(2*np.pi*pares[c][0]*n/fm) + np.cos(2*np.pi*pares[c][1]*n/fm))/2, np.zeros({Z})] for c in '{typed}'])" + _tail(rate, size if size in map(str, SIZES) else "256")
    return _finish(out, x, rate, size, window)


@_guarded
def recording(path: str, fm: str = "", size: str = "256", window: str = "hann") -> Study:
    """Un WAV del disco; con ``fm``, cogiendo muestras a ese ritmo sin filtrar antes."""
    if not path:
        raise bad("Elige un archivo WAV")
    try:
        if Path(path).stat().st_size > MOST_BYTES:
            raise bad("El archivo pasa de 80 MB")
        values, rate = load_wav_bytes(Path(path).read_bytes())
    except OSError:
        raise bad("No se ha podido abrir el archivo") from None
    except (wave.Error, EOFError, struct.error, ValueError, SignalsError):
        raise bad("Ese archivo no es un WAV sin comprimir (PCM)") from None
    if not values or rate <= 0:
        raise bad("El archivo no tiene sonido")
    x = np.array(values)
    out = Study()
    whole = len(x) / rate
    if whole > MOST_SECONDS:
        x = x[:round(MOST_SECONDS * rate)]
        out.notes.append(f"Dura {_time(whole)}: se usan los primeros {MOST_SECONDS} s.")
    if not np.any(x):
        raise bad("La grabación está en silencio")
    top = float(np.max(np.abs(x)))
    own = float(rate)
    asked = number(fm, "f_m")
    if asked is not None:
        if not 100 <= asked <= rate:
            raise bad(f"f_m va de 100 a {rate} Hz, que es la del archivo")
        M_ = max(1, round(rate / float(asked)))
        own = rate / M_
        out.before = M.resample(x, rate, RATE)
        kept = float(np.sum(np.abs(np.fft.rfft(x)[: int(len(x) / M_ / 2) + 1]) ** 2) / np.sum(np.abs(np.fft.rfft(x)) ** 2))
        x = x[::M_]
        if M_ > 1:
            out.steps.append(_row("Con menos muestras", f"Se coge 1 de cada {M_}: f_m = {_hz(own)}, y lo que pasaba de {_hz(own / 2)} se pliega. Ahí había un {num(round(100 * (1 - kept), 2))} % de la energía."))
        if abs(own - float(asked)) > 0.005 * float(asked):
            out.notes.append(f"Solo se puede coger una de cada varias muestras: la f_m más cercana es {_hz(own)}.")
    rms = float(np.sqrt(np.mean(x * x)))
    found = M.find_keys(x, own)
    out.kpi = [{"name": "f_m", "value": _hz(own), "note": Path(path).name[:40]}, {"name": "Dura", "value": _time(len(x) / own), "note": f"{len(x)} muestras"},
               {"name": "Pico", "value": f"{num(round(20 * math.log10(top), 1))} dB", "note": "0 dB es el tope del archivo"}, {"name": "Valor eficaz", "value": f"{num(round(20 * math.log10(rms), 1))} dB" if rms else "0", "note": f"el pico está {num(round(20 * math.log10(top / rms), 1))} dB por encima" if rms else ""}]
    if top >= 0.999:
        out.notes.append("Llega al tope del archivo: puede estar recortado.")
    if found:
        _keys_table(out, found)
        out.kpi.append({"name": "Teclas", "value": "".join(k.key for k in found)[:24], "note": "tonos de teléfono reconocidos"})
    return _finish(out, x, own, size, window)


# --------------------------------------------------------------------------- #
# Un instante, y el sonido
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Moment:
    at: float
    line: Line
    peaks: list[list[str]]                                                  # frecuencia y nivel


def moment(s: Study, share: float) -> Moment:
    """El espectro del tramo que hay en ``share`` (0, el principio; 1, el final)."""
    m = s.map
    i = min(len(m.times) - 1, max(0, round(share * (len(m.times) - 1))))
    row = m.level[i]
    lift = row.copy()                                                       # en los extremos no hay pareja: para comparar, los dos por igual
    lift[0] += 6.02
    if s.W % 2 == 0:
        lift[-1] += 6.02
    top, last = float(lift.max()), len(row) - 1
    ks = [k for k in range(last + 1) if lift[k] > max(top - 40, M.FLOOR + 20) and (k == 0 or lift[k] >= lift[k - 1] - (0.01 if k == last else 0)) and (k == last or lift[k] > lift[k + 1])]
    lone: list[int] = []
    for k in sorted(ks, key=lambda k: -lift[k]):                            # sin los lóbulos de al lado de uno más fuerte
        if all(abs(k - q) > 2 * FIRST_ZERO[s.kind] for q in lone):
            lone.append(k)
    peaks = []
    for k in lone[:6]:
        a, b, c = (row[k - 1], row[k], row[k + 1]) if 0 < k < last else (row[k],) * 3
        shift = 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0.0
        peaks.append([_hz(float((k + shift) * m.freqs[1])), f"{num(round(float(b - 0.25 * (a - c) * shift), 1))} dB"])
    return Moment(float(m.times[i]), Line("|X(f)|", "curve", m.freqs.tolist(), np.maximum(row, -100).tolist()), peaks)


def picture(s: Study) -> np.ndarray:
    """[frecuencia, tiempo] en dB bajo el máximo, con la frecuencia más alta arriba. Donde caen varias en un punto, manda la mayor."""
    level = s.map.level - s.map.level.max()
    k = level.shape[1]
    if k > ROWS:
        edges = np.arange(ROWS) * k // ROWS
        level = np.maximum.reduceat(level, edges, axis=1)
    return level.T[::-1]


def sound(s: Study, before: bool = False) -> bytes:
    """El WAV a 48 kHz, con el mismo volumen antes y después."""
    y = s.before if before else M.resample(s.x, s.rate, RATE) if s.x is not None else None
    if y is None or not len(y):
        return b""
    t = np.arange(len(y)) / RATE
    fade = np.clip(np.minimum(t, t[-1] - t) / 0.01, 0, 1)                   # sin chasquidos
    top = max(LEVEL, float(np.max(np.abs(y))))
    return write_wav_bytes((0.6 * y * fade / top).tolist(), sample_rate=RATE, normalize=False)


__all__ = ["KEYS", "RANGES", "SIZES", "SWEEPS", "TONES", "WINDOWS", "Moment", "Study", "keys", "moment", "picture", "recording", "sound", "sweep", "tone"]
