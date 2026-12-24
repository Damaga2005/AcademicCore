# SPDX-License-Identifier: MIT
"""El multímetro y el osciloscopio del Laboratorio virtual, sobre ``circuit_breadboard``.

Cada lectura lleva al lado la del papel: el circuito tal como está dibujado, con piezas y aparatos ideales. Los
números son del motor; aquí se redondean como los enseñaría la pantalla del aparato."""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

METER = (("vdc", "V⎓", "Tensión continua"), ("vac", "V~", "Tensión alterna"), ("adc", "A⎓", "Corriente continua"), ("aac", "A~", "Corriente alterna"),
         ("ohm", "Ω", "Resistencia"), ("cont", "♪", "Continuidad"), ("diode", "Diodo", "Prueba de diodo"), ("cap", "C", "Capacidad"))
_UNIT = {"vdc": "V", "vac": "V", "adc": "A", "aac": "A", "ohm": "Ω", "cont": "Ω", "diode": "V", "cap": "F"}
_PASSIVE = {"ohm": "R", "cont": "continuidad", "diode": "diodo", "cap": "C"}
# ±(% de la lectura + dígitos): valores típicos de un polímetro de mano de 4 cifras
_BOUND = {"vdc": ("0.5", 2), "vac": ("1", 3), "adc": ("1", 3), "aac": ("1.5", 3), "ohm": ("0.8", 2), "cont": ("0.8", 2), "diode": ("1", 2), "cap": ("2", 5)}
_FLOOR = {"V": Decimal("0.0001"), "A": Decimal("1e-7"), "Ω": Decimal("0.1"), "F": Decimal("1e-12")}   # el último dígito de la escala más baja
_TOP = {"V": Decimal(1000), "A": Decimal(10), "Ω": Decimal("4e7"), "F": Decimal("0.1")}               # por encima: «OL»


@dataclass
class Reading:
    """Una lectura. ``value`` es lo que enseña la pantalla; ``want``, lo del papel."""

    title: str = ""
    unit: str = ""
    shown: str = ""
    value: float | None = None
    want: float | None = None
    expected: str = ""
    off: str = ""                                            # desviación respecto al papel
    bound: str = ""                                          # ±(% + dígitos)
    note: str = ""
    ask: str = ""                                            # cómo se pide en Resolver, si se puede
    error: str = ""


def panel(v: Decimal, unit: str, res: Decimal) -> str:
    """Como sale en la pantalla: con los decimales que tiene el aparato en esa escala."""
    v = v.quantize(res) if res < 1 else (v / res).quantize(Decimal(1)) * res
    res = max(res, _resolution(v, unit))                     # 9999,6 redondea a 10 000: ya es la escala siguiente
    size = abs(v)
    e = max(-12, min(6, 3 * math.floor(size.adjusted() / 3))) if size else (0 if res >= Decimal("0.1") else 3 * math.floor((res.adjusted() + 3) / 3))
    places = max(0, e - res.adjusted())
    prefix = {-12: "p", -9: "n", -6: "µ", -3: "m", 0: "", 3: "k", 6: "M"}[e]
    return f"{v.scaleb(-e):.{places}f} {prefix}{unit}".replace("-", "−").replace(".", ",")


def _resolution(v: Decimal, unit: str) -> Decimal:
    return max(_FLOOR[unit], Decimal(1).scaleb(v.adjusted() - 3)) if v else _FLOOR[unit]


def percent(value, want) -> str:
    if not want:
        return ""
    p = (value - want) / abs(want) * 100
    if abs(p) < 0.005:
        return "0 %"
    return f"{p:+.{1 if abs(p) >= 10 else 2}f} %".replace("-", "−").replace(".", ",")


def _raw(text: str, setup: B.Setup, mode: str, red: str, black: str, part: str) -> tuple[Decimal | None, str]:
    """``(valor, nota)`` sin redondear; ``None`` si no hay lectura."""
    from academic_core.domain.circuits.lab import realismo
    if mode in _PASSIVE:
        from academic_core.domain.circuits.lab.multimetro_pasivo import FUNCIONES
        if part:
            text, red, black = B.loose(text, setup, part)
        else:
            text = B.real_text(text, setup)
        r = G.rig(text)
        got = FUNCIONES[_PASSIVE[mode]](G.load(r, []).circuit, red, black)
        if got.valor is None:
            return None, "OL" if "OL" in got.detalle else _why(mode, got.detalle)
        return got.valor, ("♪ Pita: hay continuidad" if got.pita else "No pita") if got.pita is not None else ""
    alternating = mode in ("vac", "aac")
    if mode in ("adc", "aac"):
        probes, meters = [f"I({part})"], [lambda rig: realismo.con_amperimetro(rig.circuit, rig.ref(part))[0]]
    else:
        probes = [f"V({n})" for n in (red, black) if n != "0"]
        meters = [lambda rig: realismo.con_voltimetro(rig.circuit, red, black)[0]]
    got = B.live(text, setup, probes, meters)
    ys = got.volts[probes[0]] if mode in ("adc", "aac") or red != "0" else [Decimal(0)] * len(next(iter(got.volts.values())))
    if mode in ("vdc", "vac") and black != "0":
        ys = [a - b for a, b in zip(ys, got.volts[f"V({black})"], strict=True)]
    mean, rms = B.mean_rms(got.ts, ys)
    if not alternating:
        return S._tidy(mean, rms), "Valor medio de la señal" if got.ts else ""
    # en alterna, un polímetro de verdadero valor eficaz quita antes la continua
    return max(Decimal(0), rms * rms - mean * mean).sqrt() if got.ts else Decimal(0), "Eficaz de la parte alterna, sin la continua" if got.ts else "No hay ninguna señal alterna"


def _why(mode: str, detail: str) -> str:
    if "unsupported" in detail:
        return "Con diodos o transistores en medio no hay una capacidad que leer: mide el condensador suelto"
    if "no es capacitiva" in detail:
        return "Entre esas puntas no se ve un condensador"
    if mode == "cap":
        return "No se puede medir la capacidad entre esas puntas"
    return detail


def _title(mode: str, red: str, black: str, part: str) -> str:
    symbol = next(s for m, s, _t in METER if m == mode)
    if part:
        return f"{symbol} · {part}" + (" suelta" if mode in _PASSIVE else "")
    return f"{symbol} · {red}" + ("" if black == "0" else f" – {black}")


def measure(text: str, setup: B.Setup, mode: str, red: str, black: str = "0", part: str = "") -> Reading:
    """La lectura del multímetro. En corriente, ``part`` es la pieza en serie; en Ω, C y diodo, la pieza suelta."""
    unit = _UNIT[mode]
    if mode in ("adc", "aac") and not part:
        return Reading(unit=unit, error="Elige en qué pieza se pone el amperímetro")
    if not part and red == black:
        return Reading(unit=unit, error="Las dos puntas están en el mismo nodo")
    out = Reading(_title(mode, red, black, part), unit)
    if not part or mode in ("adc", "aac"):
        out.ask = "" if mode in _PASSIVE else (f"I({part})" if part else f"V({red})" if black == "0" else f"V({red},{black})")
    if mode in ("vac", "aac"):
        out.ask = ""
    try:
        got, out.note = _raw(text, setup, mode, red, black, part)
        want, _n = _raw(text, setup.ideal(), mode, red, black, part)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return replace(out, error=S._say(exc))
    except Exception as exc:  # noqa: BLE001 — el motor avisa con sus propias clases; las paradas siguen
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        return replace(out, error=S._say(exc))
    out.expected = magnitud(want, unit) if want is not None and abs(want) <= _TOP[unit] else "OL" if mode in ("ohm", "cont", "diode") else "—"
    if want is not None and abs(want) <= _TOP[unit]:
        out.want = float(want)
    if got is None or abs(got) > _TOP[unit]:
        out.shown = "OL"
        out.note = "Fuera de escala o circuito abierto" if out.note in ("", "OL", "No pita") else out.note
        return out
    if setup.load:
        from academic_core.domain.circuits.lab.realismo import precision
        res = _resolution(got, unit)
        shown = got.quantize(res) if res < 1 else (got / res).quantize(Decimal(1)) * res
        pct, digits = _BOUND[mode]
        out.shown, out.value, out.bound = panel(got, unit, res), float(shown), "±" + magnitud(precision(shown, Decimal(pct), digits, res), unit, 2)
    else:
        out.shown, out.value = magnitud(got, unit), float(got)
    out.off = percent(out.value, out.want) if out.want is not None else ""
    return out


def explain(text: str, setup: B.Setup, mode: str, red: str, black: str = "0", part: str = "") -> list[dict]:
    """De dónde sale la diferencia con el papel: se añade una causa cada vez y se vuelve a resolver."""
    steps = [("Con todo ideal, como en el papel", setup.ideal())]
    passive = mode in _PASSIVE
    if not passive:
        waved = any(s["freq"] or s["shape"] == "written" and "(" in s["text"] for s in B.signals(text, setup))
        if setup.rout and waved:
            steps.append(("Con los 50 Ω del generador", replace(steps[-1][1], rout=True)))
        if setup.load:
            what = "el shunt de 0,1 Ω del amperímetro en serie" if mode in ("adc", "aac") else "los 10 MΩ del voltímetro entre las puntas"
            steps.append((f"Con {what}", replace(steps[-1][1], load=True)))
    if setup.parts:
        steps.append(("Con las piezas reales, dentro de su tolerancia", replace(steps[-1][1], parts=setup.parts, tolerance=setup.tolerance)))
    rows, first, last = [], None, None
    for name, s in steps:
        got, note = _raw(text, s, mode, red, black, part)
        change = "" if last is None or got is None or not first else percent(float(got - last) + float(first), float(first))
        rows.append({"name": name, "value": "OL" if got is None else magnitud(got, _UNIT[mode]), "change": change})
        first = first if first is not None else got
        last = got if got is not None else last
    if setup.fault:
        now = _raw(text, setup, mode, red, black, part)[0]
        far = (now is None) != (last is None) or now is not None and last is not None and abs(now - last) > abs(last) / 100
        rows.append({"name": "Lo que hay en la placa", "value": "OL" if now is None else magnitud(now, _UNIT[mode]),
                     "change": "no se explica con lo anterior: aquí se nota la avería" if far else "aquí la avería no se nota"})
    return rows


# --------------------------------------------------------------------------- osciloscopio

ACROSS, TALL = 10, 8                                         # divisiones de la pantalla
_STEPS = (1, 2, 5)


@dataclass
class Capture:
    """Lo que ven las dos sondas: un periodo que se repite, o un arranque."""

    ts: list[float] = field(default_factory=list)
    ys: dict[str, list[float]] = field(default_factory=dict)  # "1", "2"
    names: dict[str, str] = field(default_factory=dict)
    period: float = 0.0                                      # 0: disparo único o continua
    f0: float = 0.0
    single: bool = False
    measures: list[dict] = field(default_factory=list)
    phase: str = ""
    notes: list[str] = field(default_factory=list)
    error: str = ""


def capture(text: str, setup: B.Setup, one: str, two: str = "", probe: str = "x10", tdiv: str = "") -> Capture:
    """Las sondas ``one`` y ``two`` (nodos) con su carga. Sin señal y con C o L se ve el arranque."""
    from academic_core.domain.circuits.lab import realismo
    nodes = [n for n in (one, two) if n]
    try:
        meters = [lambda rig, n=n: _tip(rig, n, probe, realismo) for n in dict.fromkeys(nodes)]
        end = positive(tdiv, "la base de tiempos") * ACROSS if tdiv else None
        got = B.live(text, setup, list(dict.fromkeys(f"V({n})" for n in nodes)), meters, single=True, end=end)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return Capture(error=S._say(exc))
    except Exception as exc:  # noqa: BLE001 — como en ``measure``
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        return Capture(error=S._say(exc))
    out = Capture(single=got.single, names={str(k + 1): f"CH{k + 1} · {n}" for k, n in enumerate(nodes)})
    curves = []
    ts = got.ts or [Decimal(0), Decimal("0.001")]
    for k, n in enumerate(nodes):
        ys = got.volts[f"V({n})"] if got.ts else got.volts[f"V({n})"] * 2
        out.ys[str(k + 1)] = [float(y) for y in ys]
        # dos periodos: con uno no hay dos cruces de los que sacar la frecuencia
        twice = got.f0 is not None
        curves.append(S.Curve(out.names[str(k + 1)], ts + [t + ts[-1] for t in ts[1:]] if twice else ts, ys + ys[1:] if twice else ys, "V", k))
    out.ts = [float(t) for t in ts]
    out.measures = S._measures(curves, bool(got.f0)) if got.ts else \
        [{"name": c.name, "probe": c.probe, "cells": [{"label": "Media", "value": magnitud(c.y[0], "V")}]} for c in curves]
    if got.f0:
        out.period, out.f0 = float(1 / got.f0), float(got.f0)
        if len(nodes) == 2:
            out.phase = _phase(out)
    elif got.single:
        out.notes.append("Disparo único: la fuente se conecta en t = 0 y se ve cómo se llega al valor final.")
    else:
        out.notes.append("Continua: dos líneas quietas. Pon una señal en el generador para ver una onda.")
    return out


def _tip(rig, node: str, probe: str, realismo):
    """La punta en su nodo. Sus picofaradios solo se ponen si se van a ver: con una constante de tiempo mucho menor que
    un punto de la pantalla no cambian la traza, y en un arranque chocan con la fuente ideal que se conecta de golpe."""
    ohms, farads = realismo.SONDAS[probe]
    if rig.period:
        from academic_core.domain.circuits.circuits.dibujo import impedancia_entre
        from academic_core.domain.circuits.circuits.ondas_spice import sin_ondas
        try:
            re_, im_ = impedancia_entre(sin_ondas(rig.circuit), node, "0", f"{1 / rig.period:.9e} Hz")
            if (re_ * re_ + im_ * im_).sqrt() * farads > rig.period / 1000:
                return realismo.con_sonda(rig.circuit, node, "0", probe)[0]
        except Exception as exc:  # noqa: BLE001 — sin esa impedancia se cuenta solo su resistencia
            if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
                raise
    return realismo.con_voltimetro(rig.circuit, node, "0", ohms)[0]


def harmonic(ts: list[float], ys: list[float], f0: float) -> complex:
    """La componente a ``f0`` de un periodo (amplitud y fase respecto a un seno)."""
    total = 0j
    for a, b, ya, yb in zip(ts, ts[1:], ys, ys[1:], strict=False):
        w = 2j * math.pi * f0
        total += (ya * complex(math.cos(w.imag * a), -math.sin(w.imag * a)) + yb * complex(math.cos(w.imag * b), -math.sin(w.imag * b))) * (b - a) / 2
    return total * 2 * f0 * 1j


def _phase(c: Capture) -> str:
    import cmath
    a, b = (harmonic(c.ts, c.ys[k], c.f0) for k in "12")
    top = max(abs(a), abs(b))
    if min(abs(a), abs(b)) <= 1e-6 * top or not top:
        return ""
    degrees = math.degrees(cmath.phase(b / a))
    late = -degrees / 360 / c.f0
    if abs(degrees) < 0.05:
        return "CH2 en fase con CH1"
    return f"CH2 {'atrasa' if degrees < 0 else 'adelanta'} {abs(degrees):.1f}° ({magnitud(abs(late), 's', 3)})".replace(".", ",")


def nice(v: float) -> float:
    """El 1, 2 o 5 siguiente."""
    if v <= 0:
        return 1.0
    e = math.floor(math.log10(v))
    return next(m * 10.0 ** k for k in (e, e + 1) for m in _STEPS if m * 10.0 ** k >= v * (1 - 1e-9))


def turn(v: float, up: bool) -> float:
    """Un punto del mando 1-2-5 hacia arriba o hacia abajo."""
    here = nice(v)
    if up:
        return here if here > v * (1 + 1e-9) else nice(here * 1.01)
    e = math.floor(math.log10(v))
    return max(m * 10.0 ** k for k in (e - 1, e) for m in _STEPS if m * 10.0 ** k < v * (1 - 1e-9))


def _value(c: Capture, ys: list[float], t: float) -> float:
    if c.period:
        t = t % c.period
    elif t <= c.ts[0]:
        return ys[0]
    elif t >= c.ts[-1]:
        return ys[-1]
    k = min(max(1, bisect_right(c.ts, t)), len(c.ts) - 1)
    a, b = c.ts[k - 1], c.ts[k]
    return ys[k - 1] + (ys[k] - ys[k - 1]) * (t - a) / (b - a)


def _crossing(c: Capture, ys: list[float], level: float, rising: bool) -> float | None:
    for a, b, ya, yb in zip(c.ts, c.ts[1:], ys, ys[1:], strict=False):
        if (ya < level <= yb) if rising else (ya > level >= yb):
            return a + (b - a) * (level - ya) / (yb - ya)
    return None


def screen(c: Capture, knobs: dict) -> dict:
    """Lo que se dibuja, en divisiones: x de 0 a 10 y y de −4 a 4. Los mandos vacíos los pone el «autoset»."""
    if c.error or not c.ys:
        return {"traces": [], "error": c.error, "used": {}, "window": 0.0}
    mean = {k: sum((ya + yb) * (b - a) / 2 for a, b, ya, yb in zip(c.ts, c.ts[1:], ys, ys[1:], strict=False)) / (c.ts[-1] - c.ts[0]) for k, ys in c.ys.items()}
    alternating = {k: knobs.get(f"coupling{k}") == "ac" for k in c.ys}
    ys = {k: [y - mean[k] for y in v] if alternating[k] else v for k, v in c.ys.items()}
    sign = {"-": -1, "+": 1}.get(knobs.get("math", ""), 0) if len(ys) == 2 else 0
    if sign:
        ys["m"] = [a + sign * b for a, b in zip(ys["1"], ys["2"], strict=True)]
    tdiv = float(positive(knobs["tdiv"], "la base de tiempos")) if knobs.get("tdiv") else nice(2 * c.period / ACROSS if c.period else (c.ts[-1] - c.ts[0]) / ACROSS)
    window = tdiv * ACROSS
    if c.period and window / c.period > 500:
        raise RigError("en la pantalla caben más de 500 periodos: baja la base de tiempos")
    used, notes = {"tdiv": G.written(tdiv)}, []
    # disparo: en el centro de la pantalla
    source = knobs.get("source") if knobs.get("source") in ys else "1"
    lo, hi = min(ys[source]), max(ys[source])
    level = float(number(knobs["level"], "el nivel de disparo")) if knobs.get("level") else 0.0 if abs(lo + hi) < (hi - lo) / 50 else (lo + hi) / 2
    rising = knobs.get("slope") != "down"
    start = 0.0
    if c.period:
        cross = _crossing(c, ys[source], level, rising)
        if cross is None and hi - lo > 1e-9 * max(abs(lo), abs(hi), 1e-12):
            notes.append("Sin disparo: el nivel no corta la señal. En un osciloscopio la imagen correría sola.")
        start = (cross or 0.0) - window / 2
    used |= {"source": source, "level": G.written(level), "slope": "up" if rising else "down"}
    count = 1001 if not c.period or window / c.period <= 8 else 4001
    xs = {ACROSS * k / (count - 1) for k in range(count)}
    if c.period and window / c.period <= 8:                  # los puntos del motor, para no comerse un flanco
        first = math.floor(start / c.period)
        xs |= {x for n in range(first, first + 12) for t in c.ts if 0 <= (x := (t + n * c.period - start) / tdiv) <= ACROSS}
    elif not c.period:
        xs |= {x for t in c.ts if 0 <= (x := t / tdiv) <= ACROSS}
    xs = sorted(xs)
    traces, curves = [], []
    for k, values in ys.items():
        size = max(map(abs, values))
        vdiv = float(positive(knobs[f"vdiv{k}"], "voltios por división")) if knobs.get(f"vdiv{k}") else nice(size / 3.6) if size else 1.0
        pos = float(number(knobs[f"pos{k}"], "la posición")) if knobs.get(f"pos{k}") else 0.0
        real = [_value(c, values, start + x * tdiv) for x in xs]
        used |= {f"vdiv{k}": G.written(vdiv), f"pos{k}": f"{pos:g}"}
        name = c.names.get(k) or f"CH1 {'−' if sign < 0 else '+'} CH2"
        if max(abs(y / vdiv + pos) for y in real) > TALL / 2 + 1e-9:
            notes.append(f"{name.split(' ·')[0]} se sale de la pantalla: sube los voltios por división")
        traces.append({"id": k, "name": name, "scale": f"{magnitud(vdiv, 'V')}/div", "zero": pos,
                       "points": [v for x, y in zip(xs, real, strict=True) for v in (round(x, 4), round(max(-4.2, min(4.2, y / vdiv + pos)), 4))]})
        curves.append(S.Curve(name, [Decimal(repr(x * tdiv)) for x in xs], [Decimal(repr(y)) for y in real], "V", 2 if k == "m" else int(k) - 1))
    if len(ys) > 1 and any(alternating.values()):
        notes.append("Acoplo AC: al canal se le quita su valor medio.")
    out = {"traces": traces, "error": "", "used": used, "notes": notes, "time": f"{magnitud(tdiv, 's')}/div", "window": window,
           "level": level / float(number(used[f"vdiv{source}"])) + float(used[f"pos{source}"]) if c.period else None, "curves": curves}
    return out


def cursors(shot: dict, a: str, b: str) -> dict:
    """Lectura de los dos cursores, en segundos desde el borde izquierdo. Sin escribir nada, a un tercio y a dos."""
    w = shot["window"]
    a, b = a or G.written(w / 3), b or G.written(2 * w / 3)
    got = S.between(S.Run("tr", shot["curves"]), a, b)
    if not 0 <= got["a"] <= w or not 0 <= got["b"] <= w:
        raise RigError(f"los cursores van de 0 a {magnitud(w, 's')}")
    return got | {"textA": a, "textB": b, "xa": got["a"] / w, "xb": got["b"] / w}


def note_scope(text: str, setup: B.Setup, one: str, two: str = "", probe: str = "x10") -> list[Reading]:
    """Para el registro: pico a pico de cada canal (o el valor final de un arranque), con el del papel."""
    real, paper = capture(text, setup, one, two, probe), capture(text, setup.ideal(), one, two, probe)
    if real.error:
        return [Reading(error=real.error)]
    out = []
    for k, n in zip(real.ys, [n for n in (one, two) if n], strict=True):
        def size(c: Capture, k: str = k) -> float | None:
            if c.error:
                return None
            return max(c.ys[k]) - min(c.ys[k]) if c.period else c.ys[k][-1]
        v, want = size(real), size(paper)
        out.append(Reading(f"CH{k} · {n}, " + ("pico a pico" if real.period else "valor final"), "V", magnitud(v, "V", 3), v, want,
                           "—" if want is None else magnitud(want, "V"), "" if want is None else percent(v, want),
                           note=real.phase if k == "2" else f"{magnitud(real.f0, 'Hz')}" if real.period else ""))
    return out


__all__ = ["ACROSS", "METER", "TALL", "Capture", "Reading", "capture", "cursors", "explain", "harmonic", "measure", "nice", "note_scope", "panel", "percent",
           "screen", "turn"]
