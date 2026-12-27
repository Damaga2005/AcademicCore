# SPDX-License-Identifier: MIT
"""«Simular y medir»: los análisis del banco sobre el circuito de Resolver.

Cada función recibe el circuito (``Rig``), las sondas y lo escrito en la pantalla (textos; vacío = que lo elija el
programa) y devuelve un ``Run`` con las curvas, las medidas y cómo se ha comprobado. Todo lo calcula ``corre``.
"""

from __future__ import annotations

import csv
import io
import math
import re
from bisect import bisect_right
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.application import circuit_rig as G
from academic_core.application.circuit_desk import pretty
from academic_core.application.circuit_rig import Rig, RigError, number, positive, written
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

KINDS = (("op", "Punto de trabajo"), ("dc", "Barrido DC"), ("ac", "Frecuencia (Bode)"), ("tr", "Transitorio"), ("mc", "Monte Carlo"),
         ("par", "Paramétrico"), ("gate", "Tabla de verdad"))
STEPS = 400
MAX_STEPS = 40_000
RINGS = 20                               # oscilaciones que caben en la ventana que se propone: con más no se ven y el cálculo pierde el compás
HARMONICS = 10


@dataclass
class Curve:
    name: str
    x: list
    y: list
    unit: str = "V"
    probe: int = 0                    # color: la posición de la sonda (o del valor, en una familia)
    phase: list = field(default_factory=list)


@dataclass
class Run:
    kind: str
    curves: list[Curve] = field(default_factory=list)
    data: dict = field(default_factory=dict)
    used: dict[str, str] = field(default_factory=dict)       # lo que ha elegido el programa, como se escribiría
    checked: str = ""
    notes: list[str] = field(default_factory=list)
    error: str = ""
    model: list[Curve] = field(default_factory=list)         # las curvas del modelo de clase, encima de las otras


def _unit(probe: str) -> str:
    return "V" if probe.startswith("V(") else "A"


def _say(exc: Exception) -> str:
    text = pretty(str(exc))
    if "difieren" in text or "discrepa" in text:
        return "El cálculo no sale igual con un paso más fino, así que no se enseña. Prueba con un tiempo más corto o una señal más lenta."
    if "transitorio" in text and ("diverged" in text or "paso interno" in text):
        return ("El cálculo se atasca en algún instante: suele pasar cuando algo cambia de golpe sin nada que lo frene. Pon un condensador pequeño donde "
                "salta la tensión, o capacidades en el modelo del transistor o del diodo (TT, CJO, CJE, CJC).")
    if "régimen permanente" in text and "es un cable" in text:
        return text.split(". Pide el transitorio")[0][:1].upper() + text.split(". Pide el transitorio")[0][1:] + ". Arranca desde reposo."
    if "Jacobian" in text or "initial DC solve" in text:
        return ("El circuito no tiene un arranque definido: hay un bucle de fuentes y condensadores, o un nodo al que solo llegan bobinas y fuentes de corriente. "
                "Pon en serie la resistencia que tendría de verdad, aunque sea pequeña.")
    if "sin camino KCL" in text:
        return ("Hay un bucle hecho solo de fuentes de tensión, y de bobinas, que en continua son un cable: o las tensiones se contradicen o la corriente no queda "
                "determinada. Pon en serie la resistencia que tendría de verdad.")
    if found := re.search(r"En el circuito: E-[A-Z-]+ en [^:]+: (.+)", text, re.S):
        return "El circuito no tiene una solución única: " + found[1]
    if found := re.search(r"node\(s\) with no path to the reference node '0': \[(.+?)\]", text):
        return f"No hay ningún camino hasta la masa (nodo 0) desde: {found[1].replace(chr(39), '')}. Une esa parte a la masa."
    if "decimal_log10 domain" in text:
        return "Esa sonda no se mueve de cero con la entrada elegida, así que no hay curva en dB. Elige otra sonda u otra entrada."
    if "barrido AC vac" in text:
        return "La entrada o la salida elegida no se mueve de cero (por ejemplo, la entrada − de un op-amp, que es una masa virtual). Elige otro nodo de entrada u otra sonda."
    if "sin cambio de signo" in text:
        return "Con ningún valor de ese intervalo se llega a lo pedido, o se llega más de una vez. Cambia el intervalo o el objetivo."
    return text


def simulate(text: str, kind: str, probes: list[str], asked: dict) -> Run:
    """El análisis ``kind``. Un problema del circuito o de lo escrito va en ``error``, en palabras."""
    try:
        r = G.rig(text)
        probes = [p for p in probes if r.is_probe(p)] or G.default_probes(r)
        run = {"op": _point, "dc": _sweep, "ac": _bode, "tr": _scope, "mc": _monte_carlo, "par": _family, "gate": _gate}[kind](r, probes, asked)
        run.notes += G.mega_notes(r.lines)
        if kind in ("op", "dc", "ac", "mc", "par") and not run.data.get("real") and any(x.kind == "O" for x in r.lines):
            from academic_core.application.circuit_real_opamp import WILD, wild
            if wild(r):
                run.notes.append(f"Estos números son los del op-amp ideal, y no se verían en el laboratorio. {WILD} El transitorio lo enseña.")
        return run
    except (ValueError, ArithmeticError, KeyError) as exc:
        return Run(kind, error=_say(exc))
    except Exception as exc:  # noqa: BLE001 — el motor avisa con sus propias clases; las paradas (plazo, cancelar) siguen
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        return Run(kind, error=_say(exc))


# --------------------------------------------------------------------------- punto de trabajo

def _point(r: Rig, _probes: list[str], asked: dict) -> Run:
    from academic_core.domain.circuits.circuits.tabla_operacion import tabla_operacion
    t = tabla_operacion(r.after)
    # corriente que sale de cada nodo por los elementos de dos terminales; con op-amps o transistores no están todas
    leaving: dict[str, object] = {}
    full = all(len(e.nodos) == 2 for e in t.elementos) and len(t.elementos) == len(r.lines)
    for e in t.elementos if full else ():
        for n, s in zip(e.nodos, (1, -1), strict=True):
            leaving[n] = leaving.get(n, 0) + s * e.i
    top = max((abs(e.i) for e in t.elementos), default=0)
    worst = max((abs(v) for v in leaving.values()), default=0)
    checks = [{"ok": bool(worst <= top * Decimal("1e-9") if not t.exacta else worst == 0), "text": "KCL",
               "tip": "En cada nodo, la suma de corrientes da cero"}] if full else []
    checks.append({"ok": t.desequilibrio < 1e-6, "text": "Σ P = 0", "tip": f"Se entregan {magnitud(t.entregada, 'W')} y se absorben {magnitud(t.absorbida, 'W')}"})
    rows = [{"ref": r.names.get(e.ref, e.ref), "nodes": " → ".join(e.nodos), "v": magnitud(e.v, "V"), "i": magnitud(e.i, "A"),
             "p": magnitud(e.p, "W"), "gives": bool(e.p < 0), "region": e.region} for e in t.elementos]
    run = Run("op", data={"volts": {n: magnitud(v, "V") for n, v in t.tensiones.items()}, "rows": rows, "checks": checks,
                          "raw": [(r.names.get(e.ref, e.ref), e.v, e.i, e.p) for e in t.elementos], "nodes": dict(t.tensiones)})
    run.checked = "Solución exacta, con fracciones" if t.exacta else "Newton con el modelo completo de cada dispositivo"
    if r.storage:
        run.notes.append("En continua, los condensadores están abiertos y las bobinas son un cable.")
    from academic_core.application import circuit_real_opamp as A
    run.data["amps"] = A.fits(r)
    if run.data["amps"] and asked.get("real"):
        run.data["real"], used = A.point(r, asked)
        run.used |= used
    return run


# --------------------------------------------------------------------------- puerta lógica

def _gate(r: Rig, probes: list[str], asked: dict) -> Run:
    from academic_core.application.circuit_gate import table
    d = table(r, probes, asked)
    return Run("gate", data=d["data"], used=d["used"], checked=d["checked"], notes=d["notes"])


def kinds(text: str) -> list[tuple[str, str]]:
    """Los análisis que pegan con ese circuito: la tabla de verdad, solo donde hay entradas y algo que conmute."""
    from academic_core.application.circuit_gate import fits
    try:
        gate = fits(G.rig(text))
    except (ValueError, ArithmeticError, KeyError):
        gate = False
    return [k for k in KINDS if k[0] != "gate" or gate]


# --------------------------------------------------------------------------- barrido en continua

NOISE = Decimal("1e-9")                                            # respecto a lo más alto de la curva: por debajo es el redondeo del motor


def _sweep(r: Rig, probes: list[str], asked: dict) -> Run:
    choices = [x.ref for x in r.sources] + [x.ref for x in r.parts if x.kind == "R"]
    if not choices:
        raise RigError("no hay ninguna fuente ni resistencia que barrer")
    ref = asked.get("what") if asked.get("what") in choices else choices[0]
    x, unit = r.line(ref), G.UNITS[r.line(ref).kind]
    now = r.value(x) or Decimal(0)
    same = asked.get("what") in ("", None, ref)
    passive = x.kind == "R"
    lo_text, hi_text = (asked.get("from", ""), asked.get("to", "")) if same else ("", "")
    lo = number(lo_text, "desde") if lo_text else now / 10 if passive else Decimal(0)
    hi = number(hi_text, "hasta") if hi_text else now * (10 if passive else Decimal("1.5")) or Decimal(1)
    if passive and min(lo, hi) <= 0:
        raise RigError("una resistencia se barre entre valores mayores que cero")
    if lo == hi:
        raise RigError("«desde» y «hasta» tienen que ser distintos")
    n = 81
    got = _dc_curves(r, probes, ref, min(lo, hi), max(lo, hi), n)
    run = Run("dc", got[0], {"unit": unit, "ref": ref, "choices": choices}, {"what": ref, "from": written(lo), "to": written(hi)}, got[1])
    if min(lo, hi) <= now <= max(lo, hi):
        run.data["now"] = [float(now), f"{ref} = {magnitud(now, unit)}"]
        rows = []
        for c in run.curves:
            here = at(c, now)
            step = (max(lo, hi) - min(lo, hi)) / (n - 1)
            a, b = max(min(lo, hi), now - step), min(max(lo, hi), now + step)
            slope = (at(c, b) - at(c, a)) / (b - a)
            floor = max(abs(Decimal(v)) for v in c.y) * NOISE
            here, slope = here if abs(here) > floor else Decimal(0), slope if abs(slope) * (max(lo, hi) - min(lo, hi)) > floor else Decimal(0)
            same_kind = c.unit == unit
            per = f"{_plain(slope)} {'' if same_kind else c.unit + '/' + unit}".strip()
            rows.append({"name": c.name, "probe": c.probe, "value": magnitud(here, c.unit), "note": f"pendiente {per}"})
        run.data["kpi"] = rows
    if r.storage:
        run.notes.append("Cada punto es un estado final: condensadores abiertos y bobinas en cortocircuito.")
    from academic_core.application import circuit_class_model as M
    run.data["classy"] = x.kind == "V" and M.fits(r.lines)
    run.data["zoned"] = x.kind == "V" and any(y.kind in "DQM" for y in r.lines) and all(y.kind not in "JS" for y in r.lines)
    if run.data["zoned"] and asked.get("zones"):
        run.used["zones"] = asked["zones"]
        try:
            run.data["zones"] = M.zones(r, ref, min(lo, hi), max(lo, hi), unit, asked)
            run.used |= run.data["zones"]["asked"]
        except RigError as exc:
            run.notes.append(str(exc))
    if run.data["classy"] and asked.get("model"):
        run.used["model"] = asked["model"]
        try:
            line = M.sweep(r, ref, probes, min(lo, hi), max(lo, hi), asked)
        except RigError as exc:                                  # la curva de verdad se sigue viendo
            run.notes.append(str(exc))
            run.data["model"] = {"fields": M.fields(r.lines), "tables": [], "kpi": [], "beta": ""}
            return run
        run.used |= line["asked"]
        run.notes += line["notes"]
        run.model = [Curve(f"{p}, modelo de clase", [a for a, _b in points], [b for _a, b in points], "V", k) for p, k, points in line["curves"]]
        run.data["model"] = {k: line[k] for k in ("fields", "tables", "kpi", "beta", "gate")}
        if asked.get("fan"):
            run.used["fan"] = asked["fan"]
    return run


def _dc_curves(r: Rig, probes: list[str], ref: str, lo: Decimal, hi: Decimal, n: int) -> tuple[list[Curve], str]:
    rig = G.load(r, probes)
    s = rig.signs[r.line(ref).ref]
    a, b = (lo, hi) if s > 0 else (-hi, -lo)
    step = (b - a) / (n - 1)
    where = list(dict.fromkeys(rig.where[p] for p in probes))
    res = G.execute(rig.circuit, "DC", {"barre": rig.ref(r.line(ref).ref), "desde": a, "hasta": b, "paso": step, "mira": where, "huecos": True})
    xs = [s * p[0] for p in res.puntos]
    out = []
    for k, p in enumerate(probes):
        ys = list(res.medidas["curvas"][rig.where[p]])
        out.append(Curve(p, xs if s > 0 else xs[::-1], ys if s > 0 else ys[::-1], _unit(p), k))
    missing = n - len(xs)
    said = "Los dos extremos se han vuelto a resolver por otro camino y coinciden"
    return out, said + (f". En {missing} de los {n} valores el circuito ideal no tiene una solución única: ahí la curva une los de al lado" if missing > 0 else "")


# --------------------------------------------------------------------------- frecuencia

def _exciter(r: Rig, node: str):
    """La fuente que alimenta ese nodo: atada a él y a masa; si no, la de alterna; si no, la primera."""
    from academic_core.application.circuit_sketch import is_ground
    from academic_core.application.circuit_values import source
    tied = [x for x in r.sources if node in x.nodes and any(is_ground(n) for n in x.nodes)]
    ac = [x for x in r.sources if "(" in x.tail or source(x.tail)[1] not in ("", "0")]
    found = tied + ac + r.sources
    if not found:
        raise RigError("no hay ninguna fuente que excite el circuito")
    return found[0]


def _band(asked: dict) -> tuple[Decimal, Decimal]:
    lo = positive(asked["from"], "la frecuencia inicial") if asked.get("from") else Decimal(1)
    hi = positive(asked["to"], "la frecuencia final") if asked.get("to") else Decimal(10) ** 8
    if hi <= lo:
        raise RigError("la frecuencia final tiene que ser mayor que la inicial")
    if hi / lo > Decimal(10) ** 14:
        raise RigError("como mucho, catorce décadas")
    return lo, hi


def _bode(r: Rig, probes: list[str], asked: dict) -> Run:
    entry = asked.get("entry") if asked.get("entry") in r.nodes else r.entry
    outs = [(k, p) for k, p in enumerate(probes) if p.startswith("I(") or p[2:-1] != entry]
    lo, hi = _band(asked)
    run = Run("ac", data={"entry": entry, "nodes": r.nodes, "sides": []}, used={"entry": entry, "from": written(lo), "to": written(hi)})
    if not outs:
        run.error = "Elige al menos una sonda distinta de la tensión de entrada"
        return run
    rig, x = G.load(r, [p for _k, p in outs if p.startswith("I(")]), _exciter(r, entry)
    n = min(1601, int(40 * math.log10(hi / lo)) + 1)
    kpi = []
    for k, p in outs:
        res = G.execute(rig.circuit, "AC", {"f1": lo, "f2": hi, "n": n, "fuente": rig.ref(x.ref), "entrada": entry, "salida": rig.where.get(p, p[2:-1]),
                                            "cortes": True})
        fs = [q[0] for q in res.puntos]
        phase = [v[1] for v in res.medidas["fase"]] if res.medidas.get("fase") else []
        run.curves.append(Curve(p, fs, [q[1] for q in res.puntos], "dB", k, phase))
        siemens = p.startswith("I(")                         # corriente partida por tensión: una admitancia
        c = res.medidas["cortes"]
        run.data.setdefault("cuts", []).extend(
            [float(c[side]), float(c["max_db"]) - 10 * math.log10(2), f"f_c = {magnitud(c[side], 'Hz')}", k] for side in ("inferior", "superior") if side in c)
        run.data["sides"] += [side for side in ("inferior", "superior") if side in c]
        words = [f"f_c {side} {magnitud(c[side], 'Hz')}" for side in ("inferior", "superior") if side in c] or ["sin corte en la banda"]
        if "ancho" in c:
            words.append(f"ancho {magnitud(c['ancho'], 'Hz')} · Q = {_short(c['f_max'] / c['ancho'])}")
        gain = 10 ** (float(c["max_db"]) / 20)
        # en una meseta el máximo cae en cualquier punto de ella: no se da una frecuencia que no dice nada
        flat = [f for f, db in zip(fs, run.curves[-1].y, strict=True) if db > c["max_db"] - Decimal("0.01")]
        peak = "" if len(flat) > 1 and flat[-1] > 3 * flat[0] else f" en {magnitud(c['f_max'], 'Hz')}"
        kpi.append({"name": p, "probe": k, "value": f"{_plain(c['max_db'], 2)} dB{'S' if siemens else ''} máx",
                    "note": " · ".join([f"{magnitud(gain, 'S')}{peak}" if siemens else f"×{_plain(gain)}{peak}", *words])})
    run.data["kpi"] = kpi
    run.checked = "Una frecuencia del medio se ha comprobado con otro sistema de ecuaciones"
    if any(p.startswith("I(") for p in probes):
        run.notes.append("Las corrientes salen partidas por la tensión de entrada: 0 dBS es 1 A por cada voltio.")
    if len(r.sources) > 1:
        run.notes.append(f"Solo excita {x.ref}; las demás fuentes de señal están a cero" + (", y las de continua fijan el punto de trabajo." if r.nonlinear else "."))
    if r.nonlinear:
        run.notes.append("Pequeña señal: cada diodo o transistor se cambia por su modelo lineal en el punto de trabajo.")
    from academic_core.application import circuit_real_opamp as A
    run.data["amps"] = A.fits(r)
    if run.data["amps"] and asked.get("real"):
        base = {"f1": lo, "f2": hi, "n": n, "fuente": rig.ref(x.ref), "entrada": entry, "cortes": True}
        run.data["real"], used, curves = A.bode(r, asked, rig, base, [(k, p, rig.where.get(p, p[2:-1])) for k, p in outs], run.curves)
        run.used |= used
        run.model = [Curve(f"{p}, con {used['amp']}", xs, ys, "dB", k) for p, k, xs, ys in curves]
    return run


# --------------------------------------------------------------------------- transitorio

def _times(circuit) -> tuple[float, float]:
    from academic_core.domain.circuits.circuits.modos_naturales import duracion
    try:
        slow, swing = duracion(circuit)
    except Exception:  # noqa: BLE001 — solo sirve para proponer una ventana
        return 0.0, 0.0
    # con un diodo o un transistor cortado en el punto de trabajo, el condensador se descarga por su fuga: meses. Eso no es lo que se quiere ver
    if any(c.type.upper() in "DQMJ" for c in circuit.components):
        total = {k: sum(float(c.value.to_base()) for c in circuit.components if c.type.upper() == k) for k in "RC"}
        if total["R"] and total["C"] and slow > 100 * total["R"] * total["C"]:
            slow = total["R"] * total["C"]
    return slow, swing


def _grows(circuit) -> bool:
    """¿Hay una oscilación que crece en torno al punto de trabajo?"""
    from academic_core.domain.circuits.circuits.modos_naturales import modos
    try:
        return any(z.real > 1e-6 * abs(z) and abs(z.imag) > 1e-6 * abs(z) for z in modos(circuit))
    except Exception:  # noqa: BLE001 — solo sirve para proponer una ventana
        return False


def _edge(circuit) -> float:
    """La subida o bajada más corta que lleva escrita una fuente PULSE; 0 si no hay."""
    from academic_core.domain.circuits.circuits.ondas_spice import onda
    out = []
    for c in circuit.components:
        text = str((c.parameters or {}).get("tran") or "")
        if text.upper().startswith("PULSE"):
            wave = onda(text, "V", Decimal(1), Decimal(0))
            out += [float(wave[k]) for k in ("tr", "tf") if wave[k]]
    return min(out, default=0.0)


def _switching(circuit) -> float:
    """Sin señal y con dos transistores o más, puede ser un astable: en el punto de trabajo están los dos saturados y sus tiempos
    no dicen nada del periodo, que es de R·C. La mitad del producto de todas las R por todas las C; 0 si no es el caso."""
    if sum(c.type.upper() in "QMJ" for c in circuit.components) < 2 or any((c.parameters or {}).get("wave") or (c.parameters or {}).get("tran")
                                                                       for c in circuit.components):
        return 0.0
    r, c = (sum(float(x.value.to_base()) for x in circuit.components if x.type.upper() == k) for k in "RC")
    return r * c / 2


def _initial(r: Rig, rig: G.Loaded, start: str) -> dict:
    """Tensión de cada C y corriente de cada L en t = 0: lo escrito con IC= manda; con ``op``, las del circuito de antes."""
    ic = {}
    if start == "op" and r.before is not None:
        parts = [x for x in r.lines if x.kind in "CL"]
        old = G.load(r, [f"I({x.ref})" for x in parts if x.kind == "L"], text=r.before)
        try:
            volts = dict(G.execute(old.circuit, "OP", {}).puntos)
        except Exception as exc:
            raise RigError("antes de t = 0 el circuito no tiene un estado definido (hay algo al aire): arranca de reposo o escribe IC= en "
                           "los condensadores y las bobinas") from exc
        for x in parts:
            ic[rig.ref(x.ref)] = volts.get(old.where.get(f"I({x.ref})", ""), Decimal(0)) if x.kind == "L" else \
                volts.get(x.nodes[0], Decimal(0)) - volts.get(x.nodes[1], Decimal(0))
    for x in r.lines:
        given = next((w[3:] for w in x.tail.split() if w.upper().startswith("IC=")), "") if x.kind in "CL" else ""
        if given:
            from academic_core.domain.circuits.circuits.spice import _valor_spice
            ic[rig.ref(x.ref)] = _valor_spice(given, "V" if x.kind == "C" else "A").to_base()
    return ic


def _setup(r: Rig, probes: list[str], asked: dict) -> tuple:
    """Las señales, el arranque y la ventana del osciloscopio."""
    bare = G.load(r, []).circuit if r.storage else None
    slow, swing = _times(bare) if bare is not None else (0.0, 0.0)
    signals = asked.get("signals") or {}
    seen = min(slow, swing) if swing and slow else slow      # si oscila mucho antes de calmarse, la señal va al ritmo de la oscilación
    waves = {x.ref: G.wave_of(r, x, signals.get(x.ref), seen) for x in r.sources}
    # una fuente sin «(» que se queda en continua no se toca; lo escrito en la netlist tampoco
    tails = {ref: w.text() for ref, w in waves.items() if w is not None and (w.shape != "dc" or signals.get(ref, {}).get("shape"))}
    freqs = [w.freq for w in waves.values() if w is not None and w.freq] + [f for x in r.sources if waves[x.ref] is None for f in _written_freq(x.tail)]
    start = asked.get("start") if asked.get("start") in ("rest", "op", "steady") else "op" if freqs or r.before is not None else "rest"
    if start == "steady" and not freqs:
        raise RigError("para el régimen permanente hace falta una fuente periódica")
    if freqs:
        # con una cuadrada en un circuito que oscila bastan dos periodos: cada escalón enseña lo mismo
        rings = swing and 5 / min(freqs) > RINGS * Decimal(repr(swing)) and any(w is not None and w.shape == "square" for w in waves.values())
        end = (2 if rings else 5) / min(freqs)
    else:
        end = Decimal(repr(G.round_nice(5 * max(slow, swing)) if not slow else 5 * slow)) if slow or swing else Decimal("0.001")
        if bare is not None and 5 * _switching(bare) > end:
            end = Decimal(repr(G.round_nice(5 * _switching(bare))))
        elif swing and end < RINGS * Decimal(repr(swing)) and _grows(bare):
            end = Decimal(repr(G.round_nice(RINGS * swing)))     # un oscilador: lo que interesa es cómo arranca y a qué amplitud llega
        if swing and end > RINGS * Decimal(repr(swing)):
            end = Decimal(repr(G.round_nice(RINGS * swing)))
    if asked.get("end"):
        end = positive(asked["end"], "el tiempo")
    return waves, tails, freqs, start, end, slow, swing


def _written_freq(tail: str) -> list[Decimal]:
    """La frecuencia de un ``SIN(vo va f …)`` o de un ``PULSE(… per)`` escrito en la netlist."""
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    m = re.search(r"\b(SIN|PULSE)\s*\(([^)]*)\)", tail, re.I)
    words = re.split(r"[\s,]+", m[2].strip()) if m else []
    k = 2 if m and m[1].upper() == "SIN" else 6
    if len(words) <= k:
        return []
    try:
        v = _valor_spice(words[k], "1").to_base()
    except ValueError:
        return []
    return [v if k == 2 else 1 / v] if v > 0 else []


def _seed(circuit) -> dict | None:
    """El punto de trabajo como arranque del régimen permanente: un amplificador llega antes que desde cero."""
    from academic_core.domain.circuits.circuits.ondas_spice import sin_ondas
    if not any(c.type.upper() in ("D", "Q", "M", "J") for c in circuit.components):
        return None
    try:
        volts = dict(G.execute(sin_ondas(circuit), "OP", {}).puntos)
    except Exception as exc:  # noqa: BLE001 — sin punto de trabajo, desde reposo
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        return None
    return {c.ref.upper(): volts.get(c.pins["1"], Decimal(0)) - volts.get(c.pins["2"], Decimal(0)) for c in circuit.components if c.type.upper() == "C"}


def _integrate(rig: G.Loaded, probes: list[str], end: Decimal, start: str, ic: dict, top: Decimal | None, period: Decimal | None, swing: float = 0.0,
               span: float = 0.0):
    """El transitorio con todas las sondas; si al partir el paso no sale lo mismo, se afina y se repite."""
    from academic_core.domain.circuits.circuits.ondas_spice import con_ondas
    where = list(dict.fromkeys(rig.where[p] for p in probes))
    steps = STEPS if not top else min(MAX_STEPS // 16, max(STEPS, int(end * top * 80)))
    if swing and period is None:                             # el trapecio se retrasa en cada oscilación: para perder 10⁻³ hacen falta ~150·n^1,5 pasos
        steps = min(MAX_STEPS // 4, max(steps, int(40 * (float(end) / swing) ** 1.5)))
    edge = min((x for x in (_edge(rig.circuit), span) if x), default=0.0)   # cuatro puntos por flanco, si caben: si no, sus picos no se ven
    if edge and 4 * float(end) / edge <= MAX_STEPS // 16:
        steps = max(steps, int(4 * float(end) / edge) + 1)
    params = {"tstop": end, "mira": where[:1], "sondas": where, "tolerancia": "pico"}
    if period is not None:
        # sin C ni L no hay estado que buscar: un periodo cualquiera ya es el régimen permanente
        params["tstop"] = period
        if any(c.type.upper() in ("C", "L") for c in rig.circuit.components):
            params |= {"estacionario": period, "semilla_disparo": _seed(rig.circuit)}
        else:
            params["inicio"] = "op"
    elif start == "op" and not ic:
        params["inicio"] = "op"
    else:
        params |= {"inicio": "op" if start == "op" else "reposo", "ic": {k: str(v) for k, v in ic.items()}}
    last = None
    tries = [(min(steps * finer, MAX_STEPS), "TR", True) for finer in (1, 4, 16)]
    tries.append((tries[-1][0], "BE", True))
    for count, method, fast in [*dict.fromkeys(tries), (tries[0][0], "TR", False)]:      # el exacto, al final: es mucho más lento
        h = params["tstop"] / count
        try:
            return G.execute(con_ondas(rig.circuit, params["tstop"], h), "TRAN", params | {"h": h, "metodo": method}, finer_first=fast)
        except Exception as exc:  # noqa: BLE001 — la oscilación numérica tiene su propia clase
            if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado") or not G.coarse(exc):
                raise
            last = exc
    raise last


def _scope(r: Rig, probes: list[str], asked: dict) -> Run:
    """Con op-amps, el ideal si el circuito tiene solución con él; si no (un comparador, un Schmitt, un astable), uno de verdad."""
    from academic_core.application import circuit_real_opamp as A
    if not any(x.kind == "O" for x in r.lines):
        return _record(r, probes, asked)
    if asked.get("real") or A.wild(r):
        run = _record(r, probes, asked, real=True)
        if not asked.get("real"):
            run.notes.insert(0, "Con el op-amp ideal este circuito no tiene solución: manda la realimentación a la entrada +. Se calcula con uno de verdad.")
        return run
    try:
        run = _record(r, probes, asked)
    except Exception as exc:
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        try:
            run = _record(r, probes, asked, real=True)
        except (ValueError, ArithmeticError):
            raise exc from None
        run.notes.insert(0, "Con el op-amp ideal no se encuentra solución (la salida tendría que irse al infinito, o saltar de golpe). Se calcula con uno de verdad.")
    run.data["amps"] = True
    return run


def _record(r: Rig, probes: list[str], asked: dict, real: bool = False) -> Run:
    from academic_core.application import circuit_opamp_swing as W
    from academic_core.application import circuit_real_opamp as A
    drawn, panel, extra, span = r, None, {}, 0.0
    waves, tails, freqs, start, end, slow, swing = _setup(r, probes, asked)
    if real:
        r, panel, extra = A.moving(drawn, asked)
        span = panel.pop("span")
        if not freqs and not slow and not swing and not asked.get("end") and drawn.storage:
            end = Decimal(repr(G.round_nice(5 * W.slowest(G.load(drawn, []).circuit)))) or end
    if freqs and end * max(freqs) > 2000:
        raise RigError(f"en {magnitud(end, 's')} caben {int(end * max(freqs))} periodos: acorta el tiempo")
    rig = G.load(r, probes, tails, waves=True)
    ic = _initial(drawn, rig, start) if start != "steady" else {}
    period = 1 / min(freqs) if start == "steady" else None
    if period is not None and any((f * period) % 1 for f in freqs):
        raise RigError("las señales no tienen un periodo común: el régimen permanente no se repite")
    try:
        res = _integrate(rig, probes, end, start, ic, max(freqs, default=None), period, swing, span)
    except (ValueError, ArithmeticError):
        if not real or freqs or asked.get("end"):
            raise
        end /= 10                                            # un astable mucho más rápido que sus R·C: en la ventana propuesta no caben tantos cambios
        res = _integrate(rig, probes, end, start, ic, None, None, swing, span)
    ts = [p[0] for p in res.puntos]
    run = Run("tr", used={"end": written(end), "start": start} | extra, checked="Repetido con la mitad de paso: sale lo mismo")
    if period is not None:                                   # dos periodos, para ver que se repite
        t0 = ts[0]
        ts = [t - t0 for t in ts]
        run.used["end"] = written(2 * period)
        run.notes.append("Régimen permanente: se busca el estado que se repite y se dibujan dos periodos.")
    for k, p in enumerate(probes):
        ys = list(res.medidas["sondas"][rig.where[p]])
        run.curves.append(Curve(p, ts + [t + period for t in ts[1:]], ys + ys[1:], _unit(p), k) if period is not None else Curve(p, ts, ys, _unit(p), k))
    run.data |= {"signals": [_signal_row(r, x, waves[x.ref]) for x in drawn.sources], "start": start, "measures": _measures(run.curves, bool(freqs)),
                 "last": [{"name": c.name, "probe": c.probe, "value": magnitud(_tidy(c.y[-1], max(map(abs, c.y))), c.unit)} for c in run.curves],
                 "end": magnitud(run.curves[0].x[-1], "s")}
    if panel is not None:
        run.data |= {"amps": True, "real": panel}
    own = None if freqs else next(filter(None, map(_rhythm, run.curves)), None)
    if freqs or own:
        run.data["harmonics"] = _harmonics(run.curves, min(freqs) if freqs else 1 / own[0])
    if slow:
        run.notes.append(f"Constante de tiempo más lenta ≈ {magnitud(slow, 's')}" + (" en torno al punto de trabajo." if r.nonlinear else "."))
    if swing:
        run.notes.append(f"Oscila por su cuenta con un periodo de unos {magnitud(swing, 's')}."
                         + (f" Se enseñan las primeras oscilaciones: tarda unos {magnitud(5 * slow, 's')} en calmarse." if slow and end < Decimal(repr(4 * slow)) and not asked.get("end") else ""))
    if not drawn.storage:
        run.notes.append("Sin condensadores ni bobinas: la respuesta es instantánea." if panel is None else "Sin condensadores ni bobinas: solo tarda lo que tarda el op-amp.")
    elif start == "rest" and not ic:
        run.notes.append("Condensadores descargados y bobinas sin corriente en t = 0.")
    elif start == "op":
        run.notes.append("En t = 0 los condensadores y las bobinas están como los dejó el circuito de antes." if r.before is not None
                         else "En t = 0 el circuito ya está en su punto de trabajo.")
    back = {rig.ref(x.ref).upper(): x for x in r.lines if x.kind in "CL"}
    for ref, (_was, now) in sorted((res.medidas.get("saltos") or {}).items()):
        if ref in back:
            x = back[ref]
            run.notes.append(f"{x.ref} pasa de golpe a {magnitud(now, 'V')} en t = 0: no hay ninguna resistencia que lo frene, y la corriente de ese instante es un pico que no se dibuja." if x.kind == "C" else
                             f"{x.ref} pasa de golpe a {magnitud(now, 'A')} en t = 0: está en serie con otra bobina o con una fuente de corriente, y ese pico de tensión no se dibuja.")
    if ic and any("IC=" in x.tail.upper() for x in r.lines):
        run.notes.append("Se respetan los valores iniciales escritos con IC=.")
    return run


def _signal_row(r: Rig, x, w: G.Wave | None) -> dict:
    unit = G.UNITS[x.kind]
    if w is None:
        return {"ref": x.ref, "shape": "written", "unit": unit, "text": x.tail, "amplitude": "", "offset": "", "freq": "", "duty": ""}
    periodic = w.shape != "dc"
    return {"ref": x.ref, "shape": w.shape, "unit": unit, "text": x.tail, "offset": written(w.offset), "amplitude": written(w.amplitude) if periodic else "",
            "freq": written(w.freq) if periodic else "", "duty": f"{float(w.duty * 100):g}" if w.shape == "square" else ""}


def _rhythm(c: Curve) -> tuple[Decimal, Decimal] | None:
    """El periodo y la parte del tiempo que pasa arriba, si la curva acaba repitiéndose sola (un oscilador, un astable)."""
    low, high = min(c.y), max(c.y)
    middle, up, down = (low + high) / 2, [], []
    if high - low <= Decimal("1e-9") * max(abs(high), abs(low), Decimal("1e-12")):
        return None
    for i in range(1, len(c.x)):
        a, b = c.y[i - 1] - middle, c.y[i] - middle
        if (a < 0) != (b < 0):
            (up if a < 0 else down).append(c.x[i - 1] + (c.x[i] - c.x[i - 1]) * a / (a - b))
    if len(up) < 3 or not down:
        return None
    last, before = up[-1] - up[-2], up[-2] - up[-3]
    if abs(last - before) > last / 50 or c.x[-1] - up[-1] > last * Decimal("1.1"):
        return None
    swing = [max(ys) - min(ys) for ys in ([y for x, y in zip(c.x, c.y, strict=True) if a <= x <= b] for a, b in ((up[-3], up[-2]), (up[-2], up[-1])))]
    if abs(swing[1] - swing[0]) > swing[1] / 50:               # se apaga, o todavía crece
        return None
    return last, (next(t for t in down if t > up[-2]) - up[-2]) / last


def _measures(curves: list[Curve], periodic: bool) -> list[dict]:
    from academic_core.domain.circuits.circuits.sim_medidas import mide_completo
    out = []
    for c in curves:
        m = mide_completo(c.x, c.y)
        u = c.unit
        top = max(abs(m["pico"]), abs(m["valle"]))
        cells = [(label, magnitud(_tidy(m[key], top), u)) for label, key in (("Pico a pico", "pico_a_pico"), ("Máximo", "pico"), ("Mínimo", "valle"),
                                                                            ("Media", "media"), ("Eficaz (RMS)", "rms"))]
        flat = m["pico_a_pico"] <= Decimal("1e-9") * max(top, Decimal("1e-12"))
        own = None if periodic else _rhythm(c)
        if periodic:
            cells += [("Frecuencia", "—" if flat or "frecuencia" not in m else magnitud(m["frecuencia"], "Hz")),
                      ("Ciclo útil", "—" if flat or "duty" not in m else f"{_short(m['duty'] * 100)} %")]
        elif own:
            cells += [("Frecuencia", magnitud(1 / own[0], "Hz")), ("Ciclo útil", f"{_short(_tidy(own[1] * 100, 1))} %")]
        else:
            # si acaba casi donde empezó no hay escalón: subida y sobreoscilación no significan nada
            step = abs(c.y[-1] - c.y[0]) > m["pico_a_pico"] / 20
            cells += [("Subida 10–90 %", "—" if flat or not step or "tr" not in m else magnitud(m["tr"], "s")),
                      ("Asentamiento 2 %", "—" if flat or not step or "tsettle" not in m else magnitud(m["tsettle"], "s")),
                      ("Sobreoscilación", "—" if flat or not step or "sobreoscilacion" not in m else f"{_short(_tidy(m['sobreoscilacion'], 1) * 100)} %")]
        out.append({"name": c.name, "probe": c.probe, "cells": [{"label": a, "value": b} for a, b in cells]})
    return out


def _harmonics(curves: list[Curve], f0: Decimal) -> list[dict]:
    """Los armónicos del último periodo entero. Una onda que aún no se repite no los tiene: se dice."""
    from academic_core.domain.circuits.circuits.simulacion import thd
    out, period, n = [], 1 / f0, 512
    for c in curves:
        end = c.x[-1]
        if end - c.x[0] < period * Decimal("0.999999"):
            continue
        ts = [end - period + period * k / n for k in range(n)]
        ys = [at(c, t) for t in ts]
        top = max(map(abs, ys))
        if max(ys) - min(ys) <= Decimal("1e-9") * max(top, Decimal("1e-12")):
            continue
        drift = abs(at(c, end) - at(c, end - period)) / (max(ys) - min(ys))
        h = thd([float(t - ts[0]) for t in ts], ys, float(f0), HARMONICS)
        out.append({"name": c.name, "probe": c.probe, "unit": c.unit, "f0": float(f0), "amplitudes": [h["armonicos"].get(k, 0.0) for k in range(1, HARMONICS + 1)],
                    "thd": f"{_short(round(h['thd'] * 100, 4))} %" if drift < Decimal("0.01") else "",
                    "fundamental": magnitud(h["armonicos"][1], c.unit)})
    return out


def at(c: Curve, x) -> Decimal:
    """El valor de la curva en ``x``, en línea recta entre dos puntos."""
    x = Decimal(str(x))
    if x <= c.x[0]:
        return Decimal(c.y[0])
    if x >= c.x[-1]:
        return Decimal(c.y[-1])
    k = bisect_right(c.x, x)
    a, b = c.x[k - 1], c.x[k]
    return Decimal(c.y[k - 1]) + (Decimal(c.y[k]) - Decimal(c.y[k - 1])) * (x - a) / (b - a)


def between(run: Run, a: str, b: str) -> dict:
    """Lectura de los cursores A y B del osciloscopio."""
    ta, tb = number(a, "cursor A"), number(b, "cursor B")
    top = {c.name: max(map(abs, c.y)) for c in run.curves}

    def read(c: Curve, v: Decimal) -> str:
        return magnitud(_tidy(v, top[c.name]), c.unit)
    rows = [{"name": c.name, "probe": c.probe, "a": read(c, at(c, ta)), "b": read(c, at(c, tb)), "delta": read(c, at(c, tb) - at(c, ta))} for c in run.curves]
    dt = abs(tb - ta)
    return {"a": float(ta), "b": float(tb), "dt": magnitud(dt, "s"), "f": magnitud(1 / dt, "Hz") if dt else "—", "rows": rows}


# --------------------------------------------------------------------------- lo que se mide en Monte Carlo, paramétrico y objetivo

def targets(r: Rig, probes: list[str]) -> list[dict]:
    out = [{"id": p, "text": p, "unit": _unit(p)} for p in probes]
    if r.storage and r.sources:
        pair = f"{r.entry} → {_far(r, probes)}"
        out += [{"id": "fc_low", "text": f"f_c inferior ({pair})", "unit": "Hz"}, {"id": "fc_high", "text": f"f_c superior ({pair})", "unit": "Hz"},
                {"id": "gain", "text": f"Ganancia máxima ({pair})", "unit": "dB"}]
    return out


def _far(r: Rig, probes: list[str]) -> str:
    return next((p[2:-1] for p in probes if p.startswith("V(") and p[2:-1] != r.entry), r.exit)


def _reading(r: Rig, probes: list[str], target: str) -> tuple[G.Loaded, dict, str]:
    """``(circuito, medida para el motor, unidad)``."""
    if target.startswith(("V(", "I(")):
        rig = G.load(r, [target])
        return rig, {"analisis": {"tipo": "OP", "params": {"motor": "rapido"}}, "clave": f"V({rig.where[target]})"}, _unit(target)
    key = {"fc_low": "cortes.inferior", "fc_high": "cortes.superior", "gain": "cortes.max_db"}[target]
    rig = G.load(r, [])
    x = _exciter(r, r.entry)
    params = {"f1": Decimal("0.01"), "f2": Decimal(10) ** 10, "n": 73, "fuente": rig.ref(x.ref), "entrada": r.entry, "salida": _far(r, probes),
              "cortes": True, "motor": "rapido"}
    return rig, {"analisis": {"tipo": "AC", "params": params}, "clave": key}, "dB" if target == "gain" else "Hz"


def _usual(r: Rig, probes: list[str], options: list[dict]) -> str:
    """Lo que interesa medir: la frecuencia de corte de un filtro lineal y, si no, la salida."""
    if r.storage and not r.nonlinear and "gain" in [o["id"] for o in options]:
        sides = _bode(r, [f"V({_far(r, probes)})"], {"from": "0.01", "to": "10G"}).data["sides"]
        if sides:
            return "fc_high" if "superior" in sides else "fc_low"
    return next((o["id"] for o in options if o["id"] == f"V({_far(r, probes)})"), options[0]["id"])


def _missing(exc: Exception, target: str) -> Exception:
    side = {"fc_low": "inferior", "fc_high": "superior"}.get(target)
    if side and "no está en el resultado" in str(exc):
        return RigError(f"este circuito no tiene frecuencia de corte {side} entre 10 mHz y 10 GHz")
    return exc


# --------------------------------------------------------------------------- Monte Carlo

def _monte_carlo(r: Rig, probes: list[str], asked: dict) -> Run:
    options = targets(r, probes)
    target = asked.get("target") if asked.get("target") in [o["id"] for o in options] else _usual(r, probes, options)
    tol = {"R": number(asked.get("tolR") or "5", "tolerancia de R"), "C": number(asked.get("tolC") or "10", "tolerancia de C"),
           "L": number(asked.get("tolL") or "10", "tolerancia de L")}
    if any(not 0 <= t < 100 for t in tol.values()):
        raise RigError("la tolerancia va de 0 a menos de 100 %")
    n = int(number(asked.get("n") or "300", "las muestras"))
    if not 20 <= n <= 5000:
        raise RigError("las muestras van de 20 a 5000")
    seed = int(asked.get("seed") or 1)
    law = "normal" if asked.get("law") == "normal" else "uniform"
    rig, reading, unit = _reading(r, probes, target)
    parts = [x for x in r.parts if x.kind in "RCL" and tol[x.kind]]
    run = Run("mc", data={"targets": options, "target": target, "law": law, "unit": unit, "kinds": sorted({x.kind for x in r.parts if x.kind in "RCL"}, key="RCL".index)},
              used={"target": target, "n": str(n), "law": law, **{f"tol{k}": f"{float(v):g}" for k, v in tol.items()}})
    if not parts:
        run.error = "No hay ninguna R, C o L con tolerancia que variar"
        return run
    spread = {}
    for x in parts:
        v, t = r.value(x), tol[x.kind] / 100
        spread[rig.ref(x.ref)] = {"tipo": "uniforme", "min": v * (1 - t), "max": v * (1 + t)} if law == "uniform" else \
            {"tipo": "normal", "nominal": v, "tol": t, "min": v * (1 - t), "max": v * (1 + t)}
    params = {"vars": spread, "n": n, "semilla": seed, "compara": True}
    params |= {"mira": [rig.where[target]], "motor": "rapido"} if target in rig.where else {"medida": reading}
    low, high = asked.get("low", ""), asked.get("high", "")
    if low or high:
        far = Decimal(10) ** 15
        params["limites"] = (number(low, "mínimo admisible") if low else -far, number(high, "máximo admisible") if high else far)
        if params["limites"][0] >= params["limites"][1]:
            raise RigError("el mínimo admisible tiene que ser menor que el máximo")
    try:
        m = _sampled(rig.circuit, params)
    except ValueError as exc:
        raise _missing(exc, target) from exc

    def show(v) -> str:
        return f"{_plain(v, 3)} dB" if unit == "dB" else magnitud(v, unit)
    nominal, sigma = m["y_nominal"], m["sigma"]
    if m["max"] - m["min"] <= Decimal("1e-9") * max(abs(nominal), Decimal("1e-12")):
        run.notes.append("El resultado no depende de esas piezas: con cualquier tolerancia sale lo mismo.")
    back = {rig.ref(x.ref): x.ref for x in parts}
    # reparto de la varianza a primer orden: (∂y/∂p · u_p)²
    half = {k: r.value(r.line(back[k])) * tol[r.line(back[k]).kind] / 100 for k in spread}
    share = {k: (Decimal(str(s)) * half[k]) ** 2 for k, s in m["sensibilidades"].items()}
    whole = sum(share.values())
    run.data |= {
        "bins": [[float(a), float(b), c] for a, b, c in zip(m["histograma"]["bordes"], m["histograma"]["bordes"][1:], m["histograma"]["cuentas"], strict=False)],
        "ends": [show(m["min"]), show((m["min"] + m["max"]) / 2), show(m["max"])], "nominal": float(nominal), "limits": [float(v) for v, t in zip(params.get("limites", ()), (low, high), strict=False) if t],
        "kpi": [{"name": "Nominal", "value": show(nominal), "note": ""}, {"name": "Media", "value": show(m["media"]), "note": f"{n} muestras"},
                {"name": "σ", "value": show(sigma), "note": f"{_short(sigma / abs(m['media']) * 100)} %" if m["media"] and unit != "dB" else ""},
                {"name": "Entre el 1 y el 99 %", "value": f"{show(m['p1'])} … {show(m['p99'])}", "note": ""},
                {"name": "Extremos", "value": f"{show(m['min'])} … {show(m['max'])}", "note": "los de las muestras"},
                {"name": "Peor caso", "value": f"{show(_worst(m)[0])} … {show(_worst(m)[1])}", "note": "todas las piezas en su límite"}],
        "share": [{"name": back[k], "part": float(v / whole), "text": f"{_short(v / whole * 100)} %"} for k, v in sorted(share.items(), key=lambda q: -q[1])] if whole else []}
    if "limites" in params:
        from academic_core.domain.circuits.circuits.histograma_mc import wilson
        few, many = wilson(round(m["rendimiento"] * n), n)               # con otra semilla saldría otro número: se dice entre cuáles
        run.data["kpi"].append({"name": "Cumplen", "value": f"{_plain(m['rendimiento'] * 100)} %",
                                "note": f"en la fábrica, entre el {_plain(few * 100, 3)} y el {_plain(many * 100, 3)} % (95 % de confianza)" + (f"; C_pk = {_short(m['cpk'])}" if low and high and "cpk" in m else "")})
    if whole:
        run.data["cloud"] = _cloud(spread, back, m["salidas"], n, seed, asked.get("versus", ""), run.data["share"][0]["name"], lambda ref: G.UNITS[r.line(ref).kind])
        run.used["versus"] = run.data["cloud"]["ref"]
    run.data["raw"] = m["histograma"]
    low_, high_ = _worst(m)
    slack = Decimal("1e-6") * max(abs(low_), abs(high_))
    if m["min"] < low_ - slack or m["max"] > high_ + slack:
        run.notes.append("Alguna muestra pasa del «peor caso»: con todas las piezas en su límite no sale lo peor, porque la respuesta sube y baja dentro de la "
                         "tolerancia. Fíate de los extremos de las muestras.")
    run.checked = "Con la misma semilla salen las mismas muestras; el nominal, resuelto aparte"
    run.notes.append("Tolerancia uniforme: cualquier valor dentro del margen vale igual." if law == "uniform"
                     else "Tolerancia normal: el margen son 3σ y no se sale de él.")
    return run


MOST_DOTS = 800
_LAST: list = []                                                            # la última tirada: cambiar de pieza en la nube no la repite


def _sampled(circuit, params: dict) -> dict:
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    key = (circuit.to_netlist(), repr(params))
    if _LAST and _LAST[0][0] == key:
        return _LAST[0][1]
    m = corre(circuit, Analisis("MC", params)).medidas
    _LAST[:] = [(key, m)]
    return m


def _cloud(spread: dict, back: dict, ys: list, n: int, seed: int, wanted: str, first: str, unit) -> dict:
    """Cada muestra, frente al valor que le tocó a una pieza; de salida, la que más manda."""
    from academic_core.domain.circuits.circuits.dispersion_mc import dispersion
    from academic_core.domain.circuits.circuits.sim_mc import plan
    names = sorted(back.values())
    ref = wanted if wanted in names else first
    mine = next(k for k, v in back.items() if v == ref)
    d = dispersion([row[mine] for row in plan(spread, n, seed)], ys)
    every = -(-n // MOST_DOTS)
    out = {"ref": ref, "choices": names, "unit": unit(ref), "dots": [(float(x), float(y)) for x, y in d.puntos[::every]], "line": [(float(x), float(y)) for x, y in d.recta], "text": ""}
    if d.r is not None:
        part = d.r2 * 100
        out["text"] = (f"Correlación r = {_plain(d.r, 2)}. " + ("Casi todo lo que cambia lo pone " + ref if part >= 90 else f"{ref} explica un {_plain(part, 2)} % de lo que cambia; lo demás, las otras piezas"
                       if part >= 2 else f"Lo que valga {ref} casi no se nota") + ".")
    return out


def _worst(m: dict) -> tuple:
    w = m["wca"]
    return w.get("exhaustivo") or (w["y_min"], w["y_max"])


# --------------------------------------------------------------------------- paramétrico y «¿qué valor necesito?»

def _drift(r: Rig, ppm: str) -> dict[str, tuple[Decimal, Decimal]]:
    """``{"R1": (tc1, tc2)}`` de cada resistencia: lo escrito como ``TC=a[,b]`` manda sobre los ppm/°C comunes."""
    common = number(ppm, "los ppm/°C") / 10 ** 6 if str(ppm).strip() else Decimal(0)
    out = {}
    for x in r.lines:
        if x.kind != "R":
            continue
        both = re.search(r"\bTC\s*=\s*([^\s,]+)(?:\s*,\s*(\S+))?", x.tail, re.I)
        one, two = (re.search(rf"\bTC{k}\s*=\s*(\S+)", x.tail, re.I) for k in (1, 2))
        words = both.groups() if both else (one and one[1], two and two[1])
        tc = tuple(number(w, f"el coeficiente de {x.ref}") if w else Decimal(0) for w in words) if any(words) else (common, Decimal(0))
        if any(tc):
            out[x.ref] = tc
    return out


def _family(r: Rig, probes: list[str], asked: dict) -> Run:
    choices = [x.ref for x in r.parts] + (["TEMP"] if r.nonlinear or any(x.kind == "R" for x in r.lines) else [])
    if not choices:
        raise RigError("no hay ningún elemento que variar")
    first = next((x.ref for x in r.parts if x.kind == "R"), choices[0])
    ref = asked.get("what") if asked.get("what") in choices else first
    heat = ref == "TEMP"
    unit = "°C" if heat else G.UNITS[r.line(ref).kind]
    now = Decimal(27) if heat else r.value(r.line(ref)) or Decimal(1)
    given = asked.get("values", "")
    values = [number(v, "los valores") for v in re.split(r"[;]\s*|,\s+|\s+(?=[−+\-\d])", given.strip()) if v] if given else \
        [Decimal(v) for v in (-20, 27, 85)] if heat else [now / 2, now, now * 2]
    if not 1 <= len(values) <= 12:
        raise RigError("de 1 a 12 valores, separados por espacios o punto y coma")
    if not heat and r.line(ref).kind in "RCL" and min(values) <= 0:
        raise RigError(f"{ref}: los valores tienen que ser mayores que cero")
    drift = _drift(r, asked.get("ppm", "")) if heat else {}
    linear = r.storage and bool(r.sources)
    views = [("op", "Punto de trabajo")] + ([("ac", "Frecuencia")] if linear else []) + ([("tr", "Tiempo")] if r.storage or r.nonlinear else [])
    view = asked.get("view") if asked.get("view") in [v for v, _t in views] else "ac" if linear and not r.nonlinear else "op"
    run = Run("par", data={"choices": choices, "ref": ref, "unit": unit, "views": [{"id": a, "text": b} for a, b in views], "view": view},
              used={"what": ref, "values": "  ".join(written(v) if not heat else f"{v:g}" for v in values), "view": view})

    def label(v: Decimal) -> str:
        return f"{v:g} °C" if heat else f"{ref} = {magnitud(v, unit)}"

    def steps(rig: G.Loaded) -> list[dict]:
        if heat:
            return [{"parametro": "TEMP", "valores": values, "modelo_t": {"tc": {rig.ref(k).upper(): v for k, v in drift.items()}}}]
        x = r.line(ref)
        return [{"parametro": rig.ref(x.ref), "valores": [rig.signs[x.ref] * v for v in values]}]
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    if view == "op":
        rig = G.load(r, probes)
        got = corre(rig.circuit, Analisis("PARAM", {"analisis": {"tipo": "OP", "params": {"motor": "rapido"}}, "pasos": steps(rig)})).medidas["curvas"]
        raw = [[dict(c["puntos"])[rig.where[p]] for p in probes] for c in got]
        run.data |= {"columns": [{"name": p, "probe": k} for k, p in enumerate(probes)],
                     "rows": [{"name": label(v), "cells": [magnitud(y, _unit(p)) for y, p in zip(row, probes, strict=True)]} for v, row in zip(values, raw, strict=True)],
                     "raw": [(v, *row) for v, row in zip(values, raw, strict=True)]}
        run.checked = "Cada valor se ha resuelto y comprobado por separado"
    elif view == "ac":
        lo, hi = _band(asked)
        rig, x, out = G.load(r, []), _exciter(r, r.entry), _far(r, probes)
        params = {"f1": lo, "f2": hi, "n": min(801, int(30 * math.log10(hi / lo)) + 1), "fuente": rig.ref(x.ref), "entrada": r.entry, "salida": out,
                  "cortes": True, "motor": "rapido"}
        got = corre(rig.circuit, Analisis("PARAM", {"analisis": {"tipo": "AC", "params": params}, "pasos": steps(rig)})).medidas["curvas"]
        rows = []
        for k, (v, c) in enumerate(zip(values, got, strict=True)):
            run.curves.append(Curve(label(v), [p[0] for p in c["puntos"]], [p[1] for p in c["puntos"]], "dB", k))
            cut = c["medidas"]["cortes"]
            rows.append({"name": label(v), "cells": [f"{_plain(cut['max_db'], 2)} dB", *(magnitud(cut[s], "Hz") if s in cut else "—" for s in ("inferior", "superior"))]})
        run.data |= {"title": f"|V({out}) / V({r.entry})| para cada valor", "rows": rows,
                     "columns": [{"name": t, "probe": -1} for t in ("Máximo", "f_c inferior", "f_c superior")]}
        run.used |= {"from": written(lo), "to": written(hi)}
        run.checked = "Cada curva, comprobada con otro sistema de ecuaciones en una frecuencia"
    else:
        out = next((p for p in probes if p != f"V({r.entry})"), probes[0])
        _waves, tails, freqs, start, end, _slow, _swing = _setup(r, probes, {**(asked.get("scope") or {}), "start": (asked.get("scope") or {}).get("start", "")})
        start = "op" if start == "steady" else start
        rig = G.load(r, [out], tails, waves=True)
        from academic_core.domain.circuits.circuits.sim_parametrico import aplica
        rows = []
        for k, v in enumerate(values):
            step = steps(rig)[0]
            c = aplica(rig.circuit, step["parametro"], step["valores"][k], step.get("modelo_t"))
            one = G.Loaded(c, rig.renamed, rig.signs, rig.where)
            res = _integrate(one, [out], end, start, _initial(r, rig, start), max(freqs, default=None), None)
            run.curves.append(Curve(label(v), [p[0] for p in res.puntos], [p[1] for p in res.puntos], _unit(out), k))
            rows.append({"name": label(v), "cells": [q["value"] for q in _measures([run.curves[-1]], bool(freqs))[0]["cells"] if q["label"] in ("Pico a pico", "Media", "Asentamiento 2 %")]})
        run.data |= {"title": f"{out} para cada valor", "rows": rows,
                     "columns": [{"name": t, "probe": -1} for t in ("Pico a pico", "Media", *(() if freqs else ("Asentamiento 2 %",)))]}
        run.checked = "Cada curva, repetida con la mitad de paso"
        run.notes.append("La señal y la ventana son las de «Transitorio».")
    if heat:
        run.used["ppm"] = f"{number(asked['ppm'], 'los ppm/°C'):g}" if str(asked.get("ppm", "")).strip() else "0"
        run.notes.append("La temperatura cambia Is, β y V_T de diodos y transistores" + (
            f", y {', '.join(drift)} según su coeficiente, contado desde 27 °C." if drift else
            ". Las resistencias se quedan igual: pon sus ppm/°C, o «TC=0.0039» detrás del valor en la netlist."))
    options = targets(r, probes)
    run.data |= {"targets": options, "goal": _usual(r, probes, options)}
    return run


def find_value(text: str, probes: list[str], ref: str, target: str, goal: str, lo: str = "", hi: str = "") -> dict:
    """El valor de ``ref`` con el que ``target`` vale ``goal``, y qué pasa con los normalizados de al lado."""
    from fractions import Fraction

    from academic_core.domain.circuits.circuits.sim_parametrico import aplica, medidor
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    from academic_core.domain.circuits.circuits.sintesis import valor_e
    try:
        r = G.rig(text)
        x = r.line(ref)
        options = {o["id"]: o for o in targets(r, probes)}
        if target not in options:
            raise RigError("elige qué quieres conseguir")
        rig, reading, unit = _reading(r, probes, target)
        now, passive = r.value(x), x.kind in "RCL"
        wanted = number(goal, "el objetivo")
        a = number(lo, "desde") if lo else now / 1000 if passive else -10 * (abs(now) or 1)
        b = number(hi, "hasta") if hi else now * 1000 if passive else 10 * (abs(now) or 1)
        if passive and a <= 0:
            raise RigError("«desde» tiene que ser mayor que cero")
        s, name = rig.signs[x.ref], rig.ref(x.ref)
        base = {"analisis": reading["analisis"], "medida": reading["clave"], "parametro": name, "objetivo": wanted}
        found = None
        # en R, C y L se busca década a década: en una escala de seis décadas un tanteo lineal no ve las pequeñas
        edges = [a * Decimal(10) ** k for k in range(int(math.log10(b / a)) + 1)] + [b] if passive else [a, b]
        edges = [e for k, e in enumerate(edges) if k == 0 or e > edges[k - 1]]
        measure = medidor(Analisis(**{"tipo": reading["analisis"]["tipo"], "params": reading["analisis"]["params"]}), reading["clave"])
        seen = {}

        def far(v: Decimal) -> Decimal | None:
            try:
                return measure(aplica(rig.circuit, name, s * v)) - wanted
            except ValueError as exc:
                seen["why"] = exc
                return None
        left = far(edges[0])
        for p, q in zip(edges, edges[1:], strict=False):
            right = far(q)
            if left is not None and right is not None and (left <= 0) != (right <= 0) or left == 0:
                ends = sorted((s * p, s * q))
                found = s * corre(rig.circuit, Analisis("OBJETIVO", {**base, "desde": ends[0], "hasta": ends[1]})).medidas["valor"]
                break
            left = right
        if found is None:
            if left is None and "why" in seen:
                raise _missing(seen["why"], target)
            raise RigError(f"entre {magnitud(a, G.UNITS[x.kind])} y {magnitud(b, G.UNITS[x.kind])} ningún valor de {ref} da {_quantity(wanted, unit)}")
        out = {"ref": ref, "value": magnitud(found, G.UNITS[x.kind]), "goal": _quantity(wanted, unit), "target": options[target]["text"], "error": "", "near": []}
        for series in ("E24", "E96") if passive else ():
            v = valor_e(Fraction(found), series)
            v = Decimal(v.numerator) / Decimal(v.denominator)
            out["near"].append({"series": series, "value": magnitud(v, G.UNITS[x.kind]), "result": _quantity(measure(aplica(rig.circuit, name, s * v)), unit), "write": written(v)})
        return out
    except (ValueError, ArithmeticError, KeyError) as exc:
        return {"error": _say(exc), "near": [], "ref": ref, "value": "", "goal": "", "target": ""}


def _quantity(v, unit: str) -> str:
    return f"{_plain(v, 3)} dB" if unit == "dB" else magnitud(v, unit)


def _short(v) -> str:
    v = float(v)
    return (f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}").replace("-", "−").replace(".", ",")


def _tidy(v, top):
    """Los restos de redondeo (10⁻¹⁷ V en una onda de 1 V) son un cero."""
    return v if abs(v) > Decimal("1e-9") * Decimal(top) else Decimal(0)


def _plain(v, digits: int | None = None) -> str:
    v = float(v)
    text = f"{v:.4g}" if digits is None else f"{v:.{digits}f}"
    return "0" if float(text) == 0 else text.replace("-", "−").replace(".", ",")


# --------------------------------------------------------------------------- medidas del laboratorio y ficheros

def read_measurements(text: str) -> list[Curve]:
    """Las columnas de un CSV de osciloscopio u hoja de cálculo: la primera es el eje X. Salta cabeceras."""
    sample = "\n".join(text.splitlines()[:40])
    sep = next((s for s in (";", "\t", ",") if s in sample), None)
    comma = sep != ","

    def cell(raw: str) -> Decimal | None:
        raw = raw.strip().strip('"')
        try:
            v = Decimal(raw.replace(",", ".") if comma else raw)
        except ArithmeticError:
            return None
        return v if v.is_finite() else None
    head, rows = [], []
    for row in csv.reader(io.StringIO(text), delimiter=sep) if sep else (x.split() for x in text.splitlines()):
        got = [cell(c) for c in row]
        while got and got[-1] is None and not row[len(got) - 1].strip():
            got.pop()
        if len(got) >= 2 and all(v is not None for v in got):
            if rows and len(got) != len(rows[0]):
                raise RigError("las filas de ese fichero no tienen todas las mismas columnas")
            rows.append(got)
        elif not rows:
            head = row
    if len(rows) < 2:
        raise RigError("no hay dos columnas de números que leer: la primera el tiempo (o la frecuencia) y detrás las medidas")
    if len(rows) > 200_000:
        raise RigError("ese fichero tiene más de 200 000 filas")
    if any(b[0] <= a[0] for a, b in zip(rows, rows[1:], strict=False)):
        rows = sorted({row[0]: row for row in rows}.values(), key=lambda q: q[0])
    names = [h.strip().strip('"') for h in head]
    return [Curve(f"Medido: {names[k] if len(names) == len(rows[0]) and names[k] else k}", [row[0] for row in rows], [row[k] for row in rows], "", k - 1)
            for k in range(1, min(len(rows[0]), G.MAX_PROBES + 1))]


def to_csv(run: Run) -> str:
    """Lo que hay en pantalla, con una columna por curva y los números con punto."""
    from academic_core.domain.circuits.circuits.sim_csv import celda_segura
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    if run.kind == "op":
        w.writerow(["nodo", "V"])
        w.writerows([celda_segura(n), _dot(v)] for n, v in run.data["nodes"].items())
        w.writerow([])
        w.writerow(["elemento", "V", "I (A)", "P (W)"])
        w.writerows([celda_segura(ref), _dot(v), _dot(i), _dot(p)] for ref, v, i, p in run.data["raw"])
    elif run.kind == "gate":
        w.writerow([*map(celda_segura, run.data["heads"])])
        w.writerows([celda_segura(x) for x in row] for row in run.data["rows"])
    elif run.kind == "mc":
        w.writerow([f"desde ({run.data['unit']})", f"hasta ({run.data['unit']})", "muestras"])
        w.writerows([repr(a), repr(b), n] for a, b, n in run.data["bins"])
    elif run.kind == "par" and not run.curves:
        w.writerow([celda_segura(f"{run.data['ref']} ({run.data['unit']})"), *(celda_segura(c["name"]) for c in run.data["columns"])])
        w.writerows([_dot(v) for v in row] for row in run.data["raw"])
    else:
        axis = {"dc": f"{run.data.get('ref')} ({run.data.get('unit')})", "ac": "f (Hz)", "tr": "t (s)"}.get(run.kind) or ("f (Hz)" if run.data["view"] == "ac" else "t (s)")
        shared = all(c.x == run.curves[0].x for c in run.curves)
        if shared:
            w.writerow([celda_segura(axis), *(celda_segura(f"{c.name} ({c.unit})") for c in run.curves), *(celda_segura(f"fase {c.name} (°)") for c in run.curves if c.phase)])
            for k, x in enumerate(run.curves[0].x):
                w.writerow([_dot(x), *(_dot(c.y[k]) for c in run.curves), *(_dot(c.phase[k]) for c in run.curves if c.phase)])
        else:
            w.writerow([celda_segura(axis), "curva", "valor"])
            w.writerows([_dot(x), celda_segura(c.name), _dot(y)] for c in run.curves for x, y in zip(c.x, c.y, strict=True))
    return out.getvalue()


def _dot(v) -> str:
    return f"{float(v):.10g}"


__all__ = ["KINDS", "Curve", "Run", "at", "between", "find_value", "kinds", "read_measurements", "simulate", "targets", "to_csv"]
