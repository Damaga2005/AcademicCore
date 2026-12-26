# SPDX-License-Identifier: MIT
"""El circuito de Resolver montado de verdad: piezas con su tolerancia, el generador con su resistencia y, si se pide,
una avería escondida.

Se escribe otra netlist con los valores «reales» y la resuelve el motor de siempre; la de Resolver no se toca. Con la
misma semilla salen las mismas piezas, y cada una depende solo de su nombre: añadir otra no cambia las demás.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_rig import Rig, RigError, number, positive
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

TOLERANCE = {"R": "5", "C": "10", "L": "10"}
OPEN, SHORT = Decimal(10) ** 12, Decimal("0.001")            # Ω de una pieza rota y de un cruce
FAULTS = (("open", "Abierta o mal pinchada"), ("short", "En cortocircuito"), ("high", "Valor 10 veces mayor"), ("low", "Valor 10 veces menor"),
          ("reversed", "Puesta al revés"))
_KINDS = {"R": ("open", "short", "high", "low"), "C": ("open", "short", "high", "low"), "L": ("open", "short"), "D": ("open", "short", "reversed")}
WATTS = "0.25"


@dataclass
class Setup:
    """Lo elegido en el montaje. Los textos, tal como se escriben; vacío = lo normal."""

    signals: dict = field(default_factory=dict)              # fuente → {shape, amplitude, offset, freq, duty}
    tolerance: dict = field(default_factory=dict)            # R, C, L → %
    parts: int = 1                                           # qué juego de piezas; 0 = todas exactas
    rout: bool = True                                        # el generador, con sus 50 Ω
    load: bool = True                                        # los aparatos cargan el circuito
    watts: str = ""
    fault: dict = field(default_factory=dict)                # {ref, kind}

    @classmethod
    def of(cls, d: dict) -> Setup:
        """De lo guardado; lo que no se entienda, se deja como estaba de fábrica."""
        s = cls()
        if isinstance(d.get("signals"), dict):
            s.signals = {str(k): {str(a): str(b) for a, b in v.items()} for k, v in d["signals"].items() if isinstance(v, dict)}
        if isinstance(d.get("tolerance"), dict):
            s.tolerance = {k: str(v) for k, v in d["tolerance"].items() if k in TOLERANCE}
        if isinstance(d.get("parts"), int) and not isinstance(d["parts"], bool):
            s.parts = max(0, d["parts"])
        s.rout, s.load, s.watts = d.get("rout") is not False, d.get("load") is not False, str(d.get("watts", ""))
        f = d.get("fault")
        if isinstance(f, dict) and str(f.get("kind")) in dict(FAULTS) and f.get("ref"):
            s.fault = {"ref": str(f["ref"]), "kind": str(f["kind"])}
        return s

    def ideal(self) -> Setup:
        """El del papel: piezas exactas, generador y aparatos ideales, sin averías; con las mismas señales."""
        return Setup(signals=self.signals, parts=0, rout=False, load=False, watts=self.watts)

    def percent(self, kind: str) -> Decimal:
        t = number(self.tolerance.get(kind) or TOLERANCE[kind], f"tolerancia de {kind}")
        if not 0 <= t < 100:
            raise RigError("la tolerancia va de 0 a menos de 100 %")
        return t


# --------------------------------------------------------------------------- piezas

def factor(ref: str, percent: Decimal, seed: int) -> Decimal:
    """Por cuánto se multiplica el valor nominal: uniforme dentro de la tolerancia."""
    if not seed:
        return Decimal(1)
    u = random.Random(f"{seed}:{ref.upper()}").uniform(-1, 1)
    return 1 + percent / 100 * Decimal(f"{u:.6f}")


def _values(text: str, setup: Setup) -> tuple[list[K.Line], list[str]]:
    lines, extra, problems = K.read(text)
    if problems:
        raise RigError("; ".join(problems))
    probe = Rig(text, lines, extra, None, {})
    out = []
    for x in lines:
        v = probe.value(x) if x.kind in "RCL" else None
        if v is not None and v > 0:
            real = v * factor(x.ref, setup.percent(x.kind), setup.parts)
            x = replace(x, tail=" ".join([f"{real:.9e}", *x.tail.split()[1:]]))
        out.append(x)
    return out, extra


def break_part(lines: list[K.Line], ref: str, kind: str) -> list[K.Line]:
    """La avería. Una pieza abierta es 1 TΩ y un cruce 1 mΩ: ni un nodo al aire ni una malla de fuentes sin resistencia."""
    k = next((k for k, x in enumerate(lines) if x.ref.upper() == ref.upper()), None)
    if k is None or kind not in _KINDS.get(lines[k].kind, ()):
        raise RigError(f"{ref} no se puede averiar así")
    x, used = lines[k], {n.lower() for q in lines for n in q.nodes} | {q.ref.lower() for q in lines}

    def fresh(base: str) -> str:
        while base.lower() in used:
            base += "_"
        used.add(base.lower())
        return base
    out = list(lines)
    if kind == "reversed":
        out[k] = replace(x, nodes=x.nodes[::-1])
    elif kind in ("high", "low"):
        words = x.tail.split()
        v = Rig("", lines, [], None, {}).value(x) * (10 if kind == "high" else Decimal("0.1"))
        out[k] = replace(x, tail=" ".join([f"{v:.9e}", *words[1:]]))
    elif kind == "open" and x.kind == "C":                   # con 1 TΩ en serie, un capacímetro aún la leería entera
        out[k] = replace(x, tail=" ".join(["1e-18", *x.tail.split()[1:]]))
    elif kind == "short":
        out.append(K.Line(fresh("Raveria"), "R", list(x.nodes[:2]), str(SHORT)))
    else:
        mid = fresh("averia")
        out[k] = replace(x, nodes=[mid, *x.nodes[1:]])
        out.append(K.Line(fresh("Raveria"), "R", [x.nodes[0], mid], str(OPEN)))
    return out


def real_text(text: str, setup: Setup) -> str:
    """La netlist de lo que hay en la placa."""
    lines, extra = _values(text, setup)
    if setup.fault:
        lines = break_part(lines, setup.fault["ref"], setup.fault["kind"])
    return K.write(lines, extra)


def loose(text: str, setup: Setup, ref: str) -> tuple[str, str, str]:
    """``(netlist, punta roja, punta negra)`` de una pieza suelta, quitada del circuito."""
    lines, extra = K.read(real_text(text, setup))[:2]
    x = next((x for x in lines if x.ref.upper() == ref.upper()), None)
    if x is None or x.kind not in "RCLD":
        raise RigError(f"{ref} no se puede medir suelta")
    helper = [q for q in lines if q.ref.lower().startswith("raveria")] if setup.fault.get("ref", "").upper() == ref.upper() else []
    mine = [x, *helper]
    count = {n: sum(q.nodes.count(n) for q in mine) for q in mine for n in q.nodes}
    # la patilla negra a masa; con la pieza abierta el nodo de en medio no es una patilla
    ends = [n for q in mine for n in q.nodes if not n.lower().startswith("averia") and (count[n] == 1 or len(helper) == 1)]
    red = next((n for n in ends if n != x.nodes[1]), ends[0])
    if setup.fault.get("kind") == "reversed" and helper == [] and setup.fault.get("ref", "").upper() == ref.upper():
        x = mine[0] = replace(x, nodes=x.nodes[::-1])        # suelta, se coge del derecho
        red = x.nodes[0]
    black = x.nodes[1]
    ground = {red: "punta", black: "0"}
    return K.write([replace(q, nodes=[ground.get(n, "medio") for n in q.nodes]) for q in mine], extra), "punta", "0"


# --------------------------------------------------------------------------- alimentado

@dataclass
class Live:
    """El circuito real con sus fuentes: en continua, un punto; con señal, un periodo de régimen permanente."""

    rig: Rig
    ts: list                                                 # vacío en continua
    volts: dict                                              # sonda → valores (uno solo en continua)
    f0: Decimal | None
    freqs: list
    single: bool = False                                     # disparo único: un arranque, no algo que se repite


def _load(r: Rig, setup: Setup, probes: list[str], tails: dict, freqs: list, meters) -> G.Loaded:
    from academic_core.domain.circuits.lab import realismo
    rig = G.load(r, probes, tails, waves=bool(tails) or bool(freqs))
    if setup.rout and freqs:
        waves = {ref for ref in tails if "(" in tails[ref]} | {x.ref for x in r.sources if "(" in x.tail and x.ref not in tails}
        for x in r.sources:
            if x.ref in waves and x.kind == "V":
                rig.circuit, _c = realismo.con_rout(rig.circuit, rig.ref(x.ref))
    rig.period = 1 / min(freqs) if freqs else None
    if setup.load:
        for put in meters:
            rig.circuit = put(rig)
    return rig


def live(text: str, setup: Setup, probes: list[str], meters=(), single: bool = False, end: Decimal | None = None) -> Live:
    """Las sondas pedidas en el circuito real. ``meters``: funciones que añaden la carga de cada aparato.

    ``single``: si no hay señal, el transitorio al conectar en vez del valor final."""
    r = G.rig(real_text(text, setup))
    base = {"signals": setup.signals, **({"end": str(end)} if end else {})}
    _waves, tails, freqs, start, window, _slow, _swing = S._setup(r, probes, base)
    if freqs:
        from academic_core.application import circuit_real_opamp as A
        if A.wild(r):                                        # un Schmitt: con el op-amp ideal no hay solución
            r = A.moving(r, {})[0]
        period = 1 / min(freqs)
        if any((f * period) % 1 for f in freqs):
            raise RigError("las señales no tienen un periodo común: pon frecuencias que sean múltiplos")
        rig = _load(r, setup, probes, tails, freqs, meters)
        res = S._integrate(rig, probes, period, "steady", {}, max(freqs), period)
        t0 = res.puntos[0][0]
        return Live(r, [p[0] - t0 for p in res.puntos], {p: list(res.medidas["sondas"][rig.where[p]]) for p in probes}, min(freqs), freqs)
    if single and r.storage:
        rig = _load(r, setup, probes, tails, [], meters)
        res = S._integrate(rig, probes, window, start, S._initial(r, rig, start), None, None)
        return Live(r, [p[0] for p in res.puntos], {p: list(res.medidas["sondas"][rig.where[p]]) for p in probes}, None, [], True)
    rig = _load(r, setup, probes, tails, [], meters)
    got = dict(G.execute(rig.circuit, "OP", {}).puntos)
    return Live(r, [], {p: [Decimal(got.get(rig.where[p], 0))] for p in probes}, None, [])


def mean_rms(ts: list, ys: list) -> tuple[Decimal, Decimal]:
    """Valor medio y eficaz de un periodo (o el de continua)."""
    if not ts:
        return ys[0], abs(ys[0])
    from academic_core.domain.circuits.circuits.sim_medidas import mide_completo
    m = mide_completo(ts, ys)
    return m["media"], m["rms"]


# --------------------------------------------------------------------------- estado de la placa

def state(text: str, setup: Setup) -> dict:
    """Lo que se ve sin tocar nada: qué da cada fuente y qué resistencia se calienta de más. Los aparatos no cuentan."""
    r = G.rig(real_text(text, setup))
    limit = positive(setup.watts or WATTS, "la potencia de las resistencias")
    named = [x for x in r.lines if x.kind == "R" and not x.ref.lower().startswith("raveria") and x.ref not in r.names]
    probes = list(dict.fromkeys(f"V({n})" for x in named for n in x.nodes if not K.is_ground(n)))
    supplies = [x.ref for x in r.sources if x.kind == "V"]
    got = live(text, replace(setup, load=False), [*probes, *(f"I({s})" for s in supplies)])
    zero = [Decimal(0)] * max(1, len(got.ts))
    hot = []
    for x in named:
        a, b = (zero if K.is_ground(n) else got.volts[f"V({n})"] for n in x.nodes)
        rms = mean_rms(got.ts, [p - q for p, q in zip(a, b, strict=True)])[1]
        value = r.value(x)
        if value and rms * rms / value > limit:
            p = rms * rms / value
            hot.append({"ref": x.ref, "text": f"{x.ref} disipa {magnitud(p, 'W')}: se quema una de {magnitud(limit, 'W')}"})
    gives = []
    for s in supplies:
        mean, rms = mean_rms(got.ts, [-i for i in got.volts[f"I({s})"]])
        mean = S._tidy(mean, rms) if got.ts else mean
        gives.append({"ref": s, "text": f"{magnitud(mean, 'A')} de media · {magnitud(rms, 'A')} eficaces" if got.ts else magnitud(mean, "A")})
    return {"hot": hot, "supplies": gives}


def signals(text: str, setup: Setup) -> list[dict]:
    """La señal de cada fuente, como se enseña en el generador."""
    r = G.rig(text)
    waves = S._setup(r, [], {"signals": setup.signals})[0]
    return [S._signal_row(r, x, waves[x.ref]) for x in r.sources]


# --------------------------------------------------------------------------- averías

def suspects(text: str) -> list[dict]:
    """Qué se puede averiar y cómo: resistencias, condensadores, bobinas y diodos."""
    probe = Rig(text, K.read(text)[0], [], None, {})
    names = dict(FAULTS)
    return [{"ref": x.ref, "kinds": [{"id": k, "text": names[k]} for k in _KINDS[x.kind]]} for x in probe.lines
            if x.kind in _KINDS and (x.kind == "D" or probe.value(x))]


def _signature(text: str, setup: Setup) -> list[Decimal]:
    r = G.rig(text)
    got = live(text, replace(setup, load=False), [f"V({n})" for n in r.nodes])
    out = []
    for n in r.nodes:
        mean, rms = mean_rms(got.ts, got.volts[f"V({n})"])
        out += [mean, rms]
    return out


def _apart(a: list[Decimal], b: list[Decimal]) -> Decimal:
    """Cuánto cambia el nodo que más cambia, respecto a la mayor tensión del circuito."""
    top = max((abs(v) for v in (*a, *b)), default=Decimal(0))
    return max((abs(p - q) for p, q in zip(a, b, strict=True)), default=Decimal(0)) / top if top else Decimal(0)


def hide_fault(text: str, setup: Setup, seed: int) -> dict:
    """Una avería que se note midiendo: algún nodo cambia más de un 10 %."""
    healthy = replace(setup, fault={})
    sane = _signature(text, healthy)
    choices = [(s["ref"], k["id"]) for s in suspects(text) for k in s["kinds"]]
    random.Random(seed).shuffle(choices)
    for ref, kind in choices[:16]:
        try:
            if _apart(sane, _signature(text, replace(setup, fault={"ref": ref, "kind": kind}))) > Decimal("0.1"):
                return {"ref": ref, "kind": kind}
        except (ValueError, ArithmeticError):
            continue
        except Exception as exc:  # noqa: BLE001 — con esa avería el motor no da solución: se prueba otra
            if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
                raise
    raise RigError("en este circuito no hay ninguna avería que se note midiendo tensiones")


def judge(text: str, setup: Setup, ref: str, kind: str) -> dict:
    """¿Es esa la avería? Otra que dé las mismas tensiones no se puede distinguir sin sacar la pieza."""
    names = dict(FAULTS)
    if (setup.fault["ref"], setup.fault["kind"]) == (ref, kind):
        return {"right": True, "text": f"Es esa: {ref}, {names[kind].lower()}."}
    try:
        same = _apart(_signature(text, setup), _signature(text, replace(setup, fault={"ref": ref, "kind": kind}))) < Decimal("0.005")
    except Exception as exc:  # noqa: BLE001 — esa suposición no tiene solución: no puede ser
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        same = False
    if same:
        return {"right": False, "text": "Con esa avería saldrían las mismas tensiones, así que midiendo en la placa no se distinguen. No es esa: mide las piezas sueltas."}
    return {"right": False, "text": f"No: con {ref} {names[kind].lower()} las tensiones serían otras. Sigue midiendo."}


__all__ = ["FAULTS", "TOLERANCE", "WATTS", "Live", "Setup", "break_part", "factor", "hide_fault", "judge", "live", "loose", "mean_rms", "real_text",
           "signals", "state", "suspects"]
