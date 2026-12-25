# SPDX-License-Identifier: MIT
"""UI-12, «Transformar»: el circuito redibujado según el análisis, cambio a cambio.

Las sustituciones y los números los da ``dibujo.pasos`` (y, para lo que se comprueba con cada resultado, el
mismo motor que usa Resolver). Aquí se cuentan con los nombres que escribió la persona, se prepara qué se
dibuja en el sitio de cada pieza y se pregunta antes de enseñarlo.
"""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_desk import answer, pretty
from academic_core.application.circuit_rig import Rig, RigError
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero

MODES = {
    "continua": ("Continua", "Régimen permanente de continua: condensadores abiertos y bobinas en corto"),
    "transitorio": ("Transitorio (t = 0⁺)", "El instante justo después de cambiar algo: cada C y cada L se comporta como una fuente con lo que tenía"),
    "pequena_senal": ("Pequeña señal", "Primero el punto de trabajo; después, el circuito que ve una señal pequeña"),
    "media_banda": ("Media banda", "Condensadores en corto, bobinas abiertas y la continua a tierra"),
    "fasores": ("Fasores", "Una sola frecuencia: cada pieza es una impedancia"),
    "laplace_simbolico": ("Laplace", "El circuito en s: s·L, 1/(s·C) y las condiciones iniciales como fuentes"),
    "thevenin": ("Thévenin y Norton", "Todo lo que hay detrás de dos bornes, visto como una fuente y una resistencia"),
    "dos_puertos": ("Dos puertos", "La red vista desde fuera: cuatro números entre la entrada y la salida"),
    "diodo_tramos": ("Diodo por tramos", "Se supone el estado de cada diodo, se resuelve y se comprueba si la suposición se cumple"),
    "bjt_clase": ("Modelo de clase", "Con V_BE = 0,7 V y β: se supone cómo está cada transistor, se resuelve y se comprueba"),
}
#: lo que se contesta en «Antes de verlo»
ANSWERS = {"open": "Se queda abierto", "short": "Se convierte en un cable", "source": "Se cambia por una fuente",
           "model": "Se cambia por su modelo lineal", "same": "Se queda igual"}
_TRY = {"C": ("open", "short", "source"), "L": ("short", "open", "source"), "V": ("short", "open", "same"), "I": ("open", "short", "same"),
        "D": ("model", "open", "short"), "Q": ("model", "open", "same"), "M": ("model", "open", "same"), "J": ("model", "open", "same")}
_KIND = {"R": "resistencia", "C": "condensador", "L": "bobina", "V": "fuente de tensión", "I": "fuente de corriente", "D": "diodo",
         "Q": "transistor bipolar", "M": "MOSFET", "J": "JFET"}
STATES = ("ON", "OFF", "Vγ")
TWO_PORT = {
    "z": ("Impedancias (z)", ("Ω", "Ω", "Ω", "Ω"), ("V₁ = z₁₁·I₁ + z₁₂·I₂", "V₂ = z₂₁·I₁ + z₂₂·I₂")),
    "y": ("Admitancias (y)", ("S", "S", "S", "S"), ("I₁ = y₁₁·V₁ + y₁₂·V₂", "I₂ = y₂₁·V₁ + y₂₂·V₂")),
    "h": ("Híbridos (h)", ("Ω", "", "", "S"), ("V₁ = h₁₁·I₁ + h₁₂·V₂", "I₂ = h₂₁·I₁ + h₂₂·V₂")),
    "g": ("Híbridos inversos (g)", ("S", "", "", "Ω"), ("I₁ = g₁₁·V₁ + g₁₂·I₂", "V₂ = g₂₁·V₁ + g₂₂·I₂")),
    "abcd": ("Transmisión (ABCD)", ("", "Ω", "S", ""), ("V₁ = A·V₂ − B·I₂", "I₁ = C·V₂ − D·I₂")),
}


@dataclass
class Step:
    title: str
    why: str = ""
    ref: str = ""                                            # la pieza que cambia, como se llama en el dibujo
    was: str = ""
    becomes: str = ""
    rule: str = ""                                           # la regla del motor (TR-DC-1…)
    subs: dict = field(default_factory=dict)                 # pieza → lo que hay en su sitio, acumulado
    volts: dict = field(default_factory=dict)
    ask: dict = field(default_factory=dict)                  # {"text", "options", "right"}


@dataclass
class Story:
    mode: str
    steps: list[Step] = field(default_factory=list)
    asked: dict = field(default_factory=dict)
    choices: dict = field(default_factory=dict)              # qué se puede elegir en este modo
    result: dict = field(default_factory=dict)               # kpi, tables, formulas
    lines: list[K.Line] = field(default_factory=list)        # el circuito que queda, para redibujarlo y abrirlo en Resolver
    extra: list[str] = field(default_factory=list)
    labels: dict = field(default_factory=dict)               # Rpi_Q1 → «rπ (Q1)»
    notes: list[str] = field(default_factory=list)
    checked: str = ""
    error: str = ""

    @property
    def text(self) -> str:
        return K.write(self.lines, self.extra) if self.lines else ""


def modes(r: Rig) -> list[dict]:
    """Los modos que tienen sentido en este circuito."""
    alive = any(x.kind in "VI" and "ac" in x.tail.lower().split() for x in r.lines)
    only_diodes = any(x.kind == "D" for x in r.lines) and not any(x.kind in "QMJ" for x in r.lines)
    on = {"continua": r.storage, "transitorio": r.storage, "pequena_senal": r.nonlinear and alive, "media_banda": alive and (r.storage or r.nonlinear),
          "fasores": not r.nonlinear or alive, "laplace_simbolico": r.storage and not r.nonlinear, "thevenin": not r.nonlinear,
          "dos_puertos": len(r.nodes) > 1 and (not r.nonlinear or alive), "diodo_tramos": only_diodes,
          "bjt_clase": any(x.kind == "Q" for x in r.lines) and not any(x.kind in "MJ" for x in r.lines)}
    on["continua"] = on["continua"] or not any(on.values())          # un circuito de MOS en continua: al menos, resuelto
    return [{"id": k, "text": MODES[k][0]} for k in MODES if on[k]]


def first_mode(r: Rig) -> str:
    found = [m["id"] for m in modes(r)]
    return next((m for m in ("media_banda", "diodo_tramos", "continua") if m in found and (m != "media_banda" or r.nonlinear)), found[0])


def transform(text: str, mode: str, asked: dict) -> Story:
    """La transformación entera. Un fallo no se lanza: va en ``error``, con los pasos que sí han salido."""
    try:
        r = G.rig(text)
        if mode not in MODES:
            raise RigError("ese modo no existe")
        return _MAKE[mode](_Teller(r, mode, asked))
    except (ValueError, ArithmeticError, KeyError, LookupError) as exc:
        return Story(mode, error=pretty(str(exc).strip("'\"")) or "no se ha podido transformar este circuito")


# --------------------------------------------------------------------------- contar los pasos del motor

class _Teller:
    """Los pasos del motor con los nombres del dibujo."""

    def __init__(self, r: Rig, mode: str, asked: dict) -> None:
        self.r, self.asked = r, asked
        self.rig = G.load(r, [])
        self.back = {v.upper(): k for k, v in self.rig.renamed.items()}
        self.kinds = {x.ref.upper(): x.kind for x in r.lines}
        self.written = {x.ref.upper(): x.ref for x in r.lines}
        self.story = Story(mode)
        self.subs: dict[str, dict] = {}
        self.names: dict[str, str] = {}                      # R9101 → Rpi_Q1
        if r.before is not None:
            self._switches()
        self.story.steps.append(Step("El circuito de partida", "Tal como está en Resolver." if r.before is None else
                                     "Tal como queda después de t = 0, con los interruptores en su sitio.", subs=dict(self.subs)))

    def _switches(self) -> None:
        for x in K.read(self.r.text)[0]:
            if x.kind == "S":
                closed = x.tail.lower().split()[-1:] == ["cerrado"]
                self.subs[x.ref] = {"kind": "short" if closed else "open", "name": x.ref, "value": "cerrado" if closed else "abierto"}

    def ref(self, engine: str) -> str:
        """El nombre del dibujo de una pieza del motor."""
        name = self.back.get(engine.upper(), engine)
        name = self.written.get(name.upper(), self.names.get(engine.upper(), name))
        return self.r.names.get(name, name)

    def kind(self, engine: str) -> str:
        return self.kinds.get(self.back.get(engine.upper(), engine).upper(), engine[:1].upper())

    def add(self, title: str, why: str = "", *, ref: str = "", was: str = "", becomes: str = "", rule: str = "", sub: dict | None = None,
            quiz: str = "", volts: dict | None = None) -> Step:
        if sub is not None:
            self.subs = {**self.subs, ref: sub}
        s = Step(title, why, ref, was, becomes, rule, dict(self.subs), volts or {})
        if quiz:
            kind = self.kinds.get(ref.upper(), "R")
            options = [quiz, *(o for o in _TRY.get(kind, ("open", "short", "same")) if o != quiz)][:3]
            options.sort(key=list(ANSWERS).index)
            s.ask = {"text": f"¿Qué le pasa a {ref} ({_KIND.get(kind, 'pieza')})?", "options": [ANSWERS[o] for o in options], "right": options.index(quiz)}
        self.story.steps.append(s)
        return s

    # -- los pasos de sustitución que comparten varios modos ------------------------------------------
    def tell(self, **kw):
        """Ejecuta el modo del motor y cuenta cada sustitución. Devuelve los datos del resultado y su circuito."""
        from academic_core.domain.circuits.circuits import dibujo as B
        found = B.pasos(self.rig.circuit, self.story.mode, **kw)
        for p in found:
            if p.sustitucion is not None:
                self._one(p)
        last = found[-1]
        if last.titulo == "No aplicable":
            raise _Stopped(self._said(last.motivo))
        self.final(last.circuito)
        return last.datos

    def _said(self, text: str) -> str:
        text = re.sub(r"\b[A-Z]\d{4}\b", lambda m: self.ref(m[0]), text)
        for a, b in (("sin fuente de alterna que lo excite: marca la fuente con su magnitud de fasor",
                      "ninguna fuente tiene alterna: escribe, por ejemplo, «AC 1» en la de entrada"),
                     ("(ganancia 0)", "y la salida vale 0"), ("la banda ha colapsado", "no queda circuito a media banda")):
            text = text.replace(a, b)
        if loose := re.search(r"terminal '([^']*)' is not a net of circuit", text):
            return (f"sin la fuente que alimenta el puerto, a {_gnd(loose[1])} no llega ninguna pieza: el puerto queda al aire por ese lado. "
                    "Elige otros bornes")
        return pretty(text)

    def value(self, circuit, engine: str) -> Decimal:
        return Decimal(next(c.value.to_base() for c in circuit.components if c.ref.upper() == engine.upper()))

    def name(self, engine: str, spice: str, shown: str) -> str:
        self.names[engine.upper()] = spice
        self.story.labels[spice] = shown
        return shown

    def _one(self, p) -> None:
        s, rule = p.sustitucion, p.sustitucion.regla
        ref, kind, circuit = self.ref(s.ref), self.kind(s.ref), p.circuito
        if ref in self.r.names.values():                     # un interruptor cerrado es ya un cable
            return
        was = _KIND.get(kind, s.antes)
        if rule.startswith("TR-SS-7"):
            self._joined(s, circuit)
        elif s.despues in ("cortocircuito", "tierra AC") or rule == "TR-DC-2":
            if rule == "TR-DC-2":
                self.name(s.destinos[0], f"V_{ref}", f"{ref} (cable)")
                why = "En continua la corriente no cambia, y una bobina con corriente constante no tiene tensión."
            else:
                why = {"V": "Una fuente de continua mantiene su tensión fija: para la señal ese punto no se mueve, como masa.",
                       "C": "A estas frecuencias su impedancia, 1/(ωC), es despreciable."}.get(kind, s.motivo)
            text = "a tierra" if kind == "V" and "0" in self.r.line(ref).nodes else "cable"
            self.add(f"{ref}: un cable", why, ref=ref, was=was, becomes="un cable" if text == "cable" else "a tierra para la señal",
                     rule=rule, sub={"kind": "short", "value": text}, quiz="short")
        elif s.despues == "abierto":
            why = {"C": "Cargado y con tensión constante, por un condensador no pasa corriente." if rule == "TR-DC-1" else
                        "Es tan pequeño que a estas frecuencias casi no deja pasar.",
                   "L": "A estas frecuencias su impedancia, ωL, es enorme.",
                   "I": "Una fuente de corriente continua no aporta nada a la señal."}.get(kind, s.motivo)
            self.add(f"{ref}: abierto", why, ref=ref, was=was, becomes="abierto", rule=rule, sub={"kind": "open", "value": "abierto"}, quiz="open")
        elif s.despues == "sin efecto":
            self.add(f"{ref}: ya no hace nada", "Sus dos extremos han quedado unidos por un cable: no tiene tensión ni corriente de señal.", ref=ref,
                     was=was, becomes="fuera del circuito", rule=rule, sub={"kind": "open", "value": "sin efecto"})
        elif rule.startswith("TR-TR"):
            v = self.value(circuit, s.destinos[0])
            unit, held = ("V", "La tensión de un condensador no puede saltar") if kind == "C" else ("A", "La corriente de una bobina no puede saltar")
            shown = self.name(s.destinos[0], ("V_" if kind == "C" else "I_") + ref, f"{'v' if kind == 'C' else 'i'}({ref})")
            amount = magnitud(v, unit)
            sub = {"kind": "open", "name": ref, "value": "0 A"} if kind == "L" and v == 0 else \
                {"kind": "two", "as": "V" if kind == "C" else "I", "name": shown, "value": amount}
            self.add(f"{ref}: una fuente de {amount}", f"{held}: en t = 0⁺ vale lo mismo que en t = 0⁻.", ref=ref, was=was,
                     becomes=f"una fuente de {amount}", rule=rule, sub=sub, quiz="source")
        elif rule == "TR-SS-5-D":
            rd = magnitud(self.value(circuit, s.destinos[0]), "Ω")
            self.name(s.destinos[0], f"Rd_{ref}", f"rd ({ref})")
            now = Decimal(re.search(r"ID0 = (\S+)", s.motivo)[1])
            self.add(f"{ref}: rd = {rd}", f"Alrededor de su punto de trabajo la curva es casi una recta: rd = n·VT / ID, con ID = {magnitud(now, 'A')}.",
                     ref=ref, was=was, becomes=f"una resistencia rd = {rd}", rule=rule,
                     sub={"kind": "two", "as": "R", "name": f"rd ({ref})", "value": rd}, quiz="model")
        elif rule.startswith("TR-SS-5"):
            self._transistor(s, ref, kind, was, circuit, rule)
        elif rule == "TR-F-1":
            if kind in "RCL":
                z = s.despues.replace("Z = ", "")
                self.add(f"{ref}: {z}", s.motivo[0].upper() + s.motivo[1:] + ".", ref=ref, was=was, becomes=f"Z = {z}", rule=rule,
                         sub={"kind": "two", "as": kind, "name": ref, "value": z})
            else:
                value = s.despues.replace("fasor ", "").replace(".", ",")
                if kind == "I":                              # el motor la guarda con el signo contrario al de la netlist
                    value = value[1:] if value[0] in "−-" else value if value[0] == "0" else f"−{value}"
                self.add(f"{ref}: {value}", s.motivo[0].upper() + s.motivo[1:] + ".", ref=ref, was=was, becomes=f"su fasor, {value}", rule=rule,
                         sub={"kind": "two", "as": kind, "name": ref, "value": value, "tail": "ac"})
        elif rule == "TR-S-1":
            self._in_s(s, ref, kind, was)

    def _joined(self, s, circuit) -> None:
        a, b = re.split("[∥+]", s.ref)
        a, b = (self.story.labels.get(self.ref(x), self.ref(x)) for x in (a, b))
        parallel = s.regla.endswith("P")
        shown = f"{a} ∥ {b}" if parallel else f"{a} + {b}"
        n = sum(1 for k in self.names.values() if k.startswith("Req")) + 1
        self.name(s.destinos[0], f"Req{n}", shown)
        value = magnitud(self.value(circuit, s.destinos[0]), "Ω")
        self.add(f"{shown} = {value}", "Están unidas por los dos extremos: se reparten la corriente." if parallel else
                 "Van una detrás de otra, sin nada entre medias: llevan la misma corriente.", ref=shown, was="dos resistencias",
                 becomes=f"una de {value}", rule=s.regla)

    def _transistor(self, s, ref: str, kind: str, was: str, circuit, rule: str) -> None:
        made = {d[0].upper() + str(i): d for i, d in enumerate(s.destinos)}
        source = next(d for d in s.destinos if d[0].upper() == "G")
        gm = self.value(circuit, source)
        rs = [d for d in made.values() if d[0].upper() == "R"]
        t_form = rule.endswith("-T")
        form = "T" if t_form else "pi" if kind == "Q" else "gate"
        self.name(source, f"Gm_{ref}", f"gm·v ({ref})")
        gain = {"T": "gm·vbe", "pi": "gm·vπ", "gate": "gm·vgs"}[form]
        sub = {"kind": "model", "form": form, "gain": gain, "gm": magnitud(gm, "S")}
        said = [f"gm = {magnitud(gm, 'S')}"]
        if kind == "Q":
            first = rs.pop(0)
            sub["r"] = magnitud(self.value(circuit, first), "Ω")
            self.name(first, f"{'Re' if t_form else 'Rpi'}_{ref}", f"{'re' if t_form else 'rπ'} ({ref})")
            said.append(f"{'re' if t_form else 'rπ'} = {sub['r']}")
        if rs:
            ro = magnitud(self.value(circuit, rs[0]), "Ω")
            self.name(rs[0], f"Ro_{ref}", f"ro ({ref})")
            sub["gm"] += f" ∥ ro = {ro}"
            said.append(f"ro = {ro}")
        why = {"Q": "Alrededor del punto de trabajo, la corriente de colector sigue a la tensión base-emisor: gm = IC / VT"
                    + (" y re = VT / IE." if t_form else " y rπ = β / gm."),
               "M": "Alrededor del punto de trabajo, la corriente de drenador sigue a la tensión puerta-fuente; por la puerta no entra corriente.",
               "J": "Alrededor del punto de trabajo, la corriente de drenador sigue a la tensión puerta-fuente; por la puerta no entra corriente."}[kind]
        self.add(f"{ref}: su modelo de pequeña señal", why, ref=ref, was=was, becomes=" · ".join(said), rule=rule, sub=sub, quiz="model")

    def _in_s(self, s, ref: str, kind: str, was: str) -> None:
        shown = _symbolic(self._said(s.despues.split(", con amperímetro")[0]))
        shown = re.sub(r"\s*\(c\.i\. como fuente\)", "", shown)
        why = {"C": "La transformada de i = C·dv/dt deja una impedancia 1/(s·C) y, si estaba cargado, una fuente que depende de su tensión inicial.",
               "L": "La transformada de v = L·di/dt deja una impedancia s·L y, si llevaba corriente, una fuente que depende de su corriente inicial.",
               "V": "Una fuente que se enciende en t = 0 es un escalón, y su transformada es el valor entre s.",
               "I": "Una fuente que se enciende en t = 0 es un escalón, y su transformada es el valor entre s."}[kind]
        self.add(f"{ref}: {shown}", why, ref=ref, was=was, becomes=shown, rule=s.regla,
                 sub={"kind": "two", "as": "R" if kind in "CL" else kind, "name": ref, "value": shown})

    # -- el circuito que queda ------------------------------------------------------------------------
    def final(self, circuit) -> None:
        """El circuito del motor escrito como netlist, con nombres que se entienden."""
        from academic_core.domain.circuits.circuits.spice import genera_spice
        try:
            lines, extra, problems = K.read(genera_spice(circuit))
        except Exception:  # noqa: BLE001 — sin netlist no hay redibujado, pero los pasos valen
            return
        if problems or not lines:
            return
        old = {x.ref.upper(): x for x in self.r.lines}
        out = []
        for x in lines:
            name = {v: k for k, v in self.r.names.items()}.get(self.ref(x.ref), self.ref(x.ref))
            same = old.get(name.upper())
            value = next(c.value for c in circuit.components if c.ref.upper() == x.ref.upper())
            if same is not None and same.kind == x.kind and not (x.kind in "VI" and value is not None and value.value == 0
                                                                 and "ac" not in same.tail.lower().split()):
                x.tail = same.tail
            elif x.kind == "G" and value is not None:        # el motor la guarda con el signo contrario
                x.nodes, x.tail = x.nodes[::-1], " ".join([*x.tail.split()[:2], G.written(value.to_base(), 8)])
            elif x.kind == "F" and value is not None:        # también con el signo contrario; la fuente que la manda aquí se llama de otra forma
                gain = value.to_base()
                x.nodes, x.tail = x.nodes[::-1] if gain > 0 else x.nodes, f"{self.ref(x.tail.split()[0])} {G.written(abs(gain), 8)}"
            elif x.kind in "RCLVI" and value is not None:
                x.tail = G.written(value.to_base(), 8)
                x.nodes = x.nodes[::-1] if x.kind == "I" and same is None and value.value < 0 else x.nodes
            x.ref = name
            out.append(x)
        order = {x.ref.upper(): i for i, x in enumerate(self.r.lines)}
        out.sort(key=lambda x: next((order[k] for k in (x.ref.upper(), x.ref.upper().partition("_")[2]) if k in order), len(order)))
        used = {w for x in out for w in x.tail.split()[:1]}
        self.story.lines = out
        self.story.extra = [e for e in self.r.extra if not e.lower().startswith(".model") or e.split()[1] in used]


class _Stopped(RigError):
    pass


def _story(make):
    """Si el motor se para a medias, se enseñan los pasos que han salido y el motivo."""
    def run(t: _Teller) -> Story:
        try:
            make(t)
        except (ValueError, ArithmeticError, LookupError) as exc:
            t.story.error = pretty(str(exc).strip("'\""))
            t.story.lines = []
            t.story.checked = ""
        return t.story
    return run


def _symbolic(text: str) -> str:
    return text.replace("*", "·").replace("(0-)", "(0⁻)").replace("-", "−")


def _kpi(name: str, value: str, note: str = "") -> dict:
    return {"name": name, "value": value, "note": note}


def _rows_of(text: str) -> dict:
    """Cada elemento resuelto en continua: ``{nombre: (V, I, P)}`` y las tensiones de los nodos."""
    run = S.simulate(text, "op", [], {})
    if run.error:
        raise RigError(run.error)
    return {"rows": _written_rows(text, run), "volts": _no_ground(run.data["volts"])}


def _no_ground(volts: dict) -> dict:
    return {n: v for n, v in volts.items() if not K.is_ground(n)}


def _dec(v) -> Decimal:
    return Decimal(v.numerator) / Decimal(v.denominator) if isinstance(v, Fraction) else Decimal(v)


def _written_rows(text: str, run) -> dict:
    """El motor pasa los nombres a mayúsculas: aquí vuelven a ser los que se escribieron."""
    names = {x.ref.upper(): x.ref for x in K.read(text)[0]}
    return {names.get(ref.upper(), ref): tuple(map(_dec, row)) for ref, *row in run.data["raw"]}


# --------------------------------------------------------------------------- los modos

def _dc(t: _Teller) -> None:
    t.tell()
    found = _rows_of(t.r.after)
    t.story.steps.append(Step("Lo que queda, resuelto", "Con todo quieto solo quedan resistencias y fuentes.", subs=dict(t.subs), volts=found["volts"]))
    rows = []
    for x in t.r.lines:
        if x.kind in "CL" and x.ref in found["rows"]:
            v, i, _p = found["rows"][x.ref]
            c = t.r.value(x)
            energy = magnitud(_dec(c) * (v if x.kind == "C" else i) ** 2 / 2, "J") if c is not None else "—"
            rows.append([x.ref, magnitud(v, "V"), magnitud(i, "A"), energy])
    t.story.result = {"tables": [{"title": "Cómo queda cada C y cada L", "heads": ["", "Tensión", "Corriente", "Energía"], "rows": rows}]} if rows else {}
    t.story.checked = "Las tensiones salen del punto de trabajo del motor, no del dibujo"


def _instant(t: _Teller) -> None:
    r, asked = t.r, t.asked.get("initial") or {}
    start = {k.upper(): v for k, v in S._initial(r, t.rig, "op").items()}
    parts = [x for x in r.lines if x.kind in "CL"]
    values = {}
    for x in parts:
        given = asked.get(x.ref, "")
        values[x.ref] = G.number(given, f"{x.ref} en t = 0") if given else Decimal(start.get(t.rig.ref(x.ref).upper(), 0))
    t.story.choices = {"initial": [{"ref": x.ref, "unit": "V" if x.kind == "C" else "A"} for x in parts]}
    t.story.asked = {"initial": {k: G.written(v) for k, v in values.items()}}
    t.tell(condiciones={t.rig.ref(k): f"{v:f} {'V' if r.line(k).kind == 'C' else 'A'}" for k, v in values.items()})
    lines = [K.Line(("V_" if x.kind == "C" else "I_") + x.ref, "V" if x.kind == "C" else "I", x.nodes, f"{values[x.ref]:f}") if x.kind in "CL" else x
             for x in r.lines]
    if r.before is None and not any(asked.values()) and not any(values.values()):
        t.story.notes.append("Sin interruptor ni valores iniciales se parte de todo descargado. Escribe otros si no es así.")
    now = _rows_of(K.write(lines, r.extra))
    t.story.lines, t.story.extra = [x for x in lines if not (x.kind == "I" and x.ref.startswith("I_") and values.get(x.ref[2:]) == 0)], r.extra
    t.story.steps.append(Step("El instante 0⁺, resuelto", "Ya no hay condensadores ni bobinas: es un circuito de continua.", subs=dict(t.subs), volts=now["volts"]))
    end, notes = None, t.story.notes
    try:
        end = _rows_of(r.after)
    except RigError:
        notes.append("Al final no hay un valor fijo: algo queda al aire en continua.")
    rows, most = [], [max((abs(row[k]) for row in now["rows"].values()), default=0) for k in (0, 1)]
    now["rows"] = {k: (S._tidy(row[0], most[0]), S._tidy(row[1], most[1]), row[2]) for k, row in now["rows"].items()}
    for x in r.lines:
        key = ("V_" if x.kind == "C" else "I_") + x.ref if x.kind in "CL" else x.ref
        shown = r.names.get(x.ref, x.ref)
        if key not in now["rows"] and shown not in now["rows"]:
            continue
        v, i, _p = now["rows"].get(key) or now["rows"][shown]
        late = (end["rows"].get(x.ref) or end["rows"].get(shown)) if end else None
        rows.append([shown, magnitud(v, "V"), magnitud(i, "A"), *(("—", "—") if late is None else (magnitud(late[0], "V"), magnitud(late[1], "A")))])
    slopes = []
    for x in parts:
        row, c = now["rows"].get(("V_" if x.kind == "C" else "I_") + x.ref), r.value(x)
        if row and c:
            slopes.append(_kpi(f"d{'v' if x.kind == 'C' else 'i'}({x.ref})/dt en 0⁺", magnitud(row[1 if x.kind == "C" else 0] / _dec(c), "V/s" if x.kind == "C" else "A/s"),
                               "i / C" if x.kind == "C" else "v / L"))
    slow, swing = S._times(t.rig.circuit)
    if slow:
        slopes.append(_kpi("Constante de tiempo más lenta", magnitud(slow, "s"), "en unas 5 ya está en el valor final"))
    if swing:
        notes.append(f"Oscila mientras se asienta, con un periodo de unos {magnitud(swing, 's')}.")
    t.story.result = {"kpi": slopes, "tables": [{"title": "Al empezar y al final", "heads": ["", "V en 0⁺", "I en 0⁺", "V al final", "I al final"], "rows": rows}]}
    t.story.checked = "El instante 0⁺ y el final los resuelve el motor por separado"


_REGION = {"saturation": "saturación", "triode": "óhmica", "linear": "óhmica", "ohmic": "óhmica", "cutoff": "corte"}


def _q_table(data: dict, t: _Teller) -> dict | None:
    rows = []
    for kind, found in (data.get("punto_q") or {}).items():
        for ref, q in found.items():
            v, i = ("Vce0", "Ic0") if kind == "bjt" else ("Vd0", "Id0") if kind == "diodo" else ("Vds0", "Id0")
            extra = f"rπ = {magnitud(q['rpi'], 'Ω')}" if kind == "bjt" else f"rd = {magnitud(q['rd'], 'Ω')}" if kind == "diodo" else _REGION.get(str(q.get("region", "")), str(q.get("region", "")))
            rows.append([t.ref(ref), magnitud(q[v], "V"), magnitud(q[i], "A"), magnitud(q["gm"], "S") if "gm" in q else "—", extra])
    return {"title": "Punto de trabajo del que sale", "heads": ["", "VCE, VDS o VD", "IC o ID", "gm", ""], "rows": rows} if rows else None


def _model_options(t: _Teller) -> dict:
    """Las opciones del modelo del transistor y de juntar resistencias, con lo que admite el circuito."""
    bjts = [x.ref for x in t.r.lines if x.kind == "Q"]
    t.story.choices |= {"bjt": bool(bjts), "join": True}
    early = t.asked.get("early", "")
    kw = {"simplificar": t.asked.get("join") == "1", "conserva": (t.r.entry, t.r.exit)}
    if bjts:
        kw["modelo_bjt"] = "T" if t.asked.get("model") == "T" else "pi"
        if early:
            va = G.positive(early, "la tensión de Early")
            kw["va"] = {t.rig.ref(b): f"{va:f} V" for b in bjts}
            t.story.notes.append("ro = VA / IC se añade al final: el punto de trabajo se calcula sin efecto Early.")
    t.story.asked |= {"model": kw.get("modelo_bjt", ""), "early": early, "join": "1" if kw["simplificar"] else ""}
    return kw


def _gains(t: _Teller, at: str, joined: dict | None = None) -> list[dict]:
    """Ganancia y resistencias del circuito que queda, por el mismo camino que en Resolver."""
    r, out = t.r, []
    alive = {n for x in t.story.lines for n in x.nodes}
    source = next((x for x in t.story.lines if x.kind in "VI" and "ac" in x.tail.lower().split()), None)
    if source is None:
        return out
    entry = next((n for n in source.nodes if not K.is_ground(n)), r.entry)
    leave = (joined or {}).get(r.exit, r.exit)               # un cable puede haberlo unido a otro nodo
    leave = leave if leave in alive and leave != entry and not K.is_ground(leave) else ""
    asks = [("Impedancia de entrada", f"Zin({entry})@{at}", "la que ve la fuente")]
    if leave:
        asks = [("Ganancia de tensión", f"Av({entry},{leave})@{at}", f"V({leave}) / V({entry})"), *asks, ("Impedancia de salida", f"Zout({leave})@{at}", f"vista desde {leave}, sin carga")]
    for name, ask, note in asks:
        a = answer(t.story.text, ask)
        if not a.error:
            value, _sep, _at = re.sub(r"^.*? = ", "", a.text).partition(" a ")
            out.append(_kpi(name, re.sub(r"^0 (.*?)∠ 0°", r"0 \1", value).strip(), note))
    return out


def _small(t: _Teller) -> None:
    data = t.tell(**_model_options(t))
    t.story.steps.append(Step("El circuito que ve la señal", "Solo quedan resistencias, fuentes controladas y los condensadores y bobinas que hubiera.", subs=dict(t.subs)))
    table = _q_table(data, t)
    freq = t.asked.get("f", "") or "1k"
    G.positive(freq, "la frecuencia")
    t.story.choices["f"], t.story.asked["f"] = True, freq
    t.story.result = {"kpi": _gains(t, f"{G.number(freq):f}Hz"), "tables": [table] if table else []}
    t.story.checked = "Coincide con la pequeña señal que calcula el motor sobre el circuito completo"


def _band(t: _Teller) -> None:
    caps = [x.ref for x in t.r.lines if x.kind == "C"]
    opened = [c for c in t.asked.get("open") or [] if c in caps]
    kw = _model_options(t) if t.r.nonlinear else {"simplificar": t.asked.get("join") == "1", "conserva": (t.r.entry, t.r.exit)}
    t.story.choices |= {"caps": caps, "join": True}
    t.story.asked |= {"open": opened, "join": "1" if kw["simplificar"] else ""}
    data = t.tell(**kw, abiertos=[t.rig.ref(c) for c in opened])
    t.story.steps.append(Step("El circuito a media banda", "Sin condensadores ni bobinas: la ganancia no depende de la frecuencia.", subs=dict(t.subs)))
    t.story.result = {"kpi": _gains(t, "1kHz", data.get("unidos"))}
    t.story.notes.append("Vale entre los cortes de baja y de alta frecuencia. Míralos en «Simular y medir», en Frecuencia.")
    if len(caps) > 1 and not opened:
        t.story.notes.append("Si alguno de los condensadores es de los pequeños, de los que solo cuentan en alta frecuencia, márcalo como abierto.")
    t.story.checked = "Coincide con el circuito completo al hacer enormes los condensadores y bobinas"


def polar(z: tuple, unit: str) -> str:
    re_, im = (float(x) for x in z)
    if not re_ and not im:
        return f"0 {unit}"
    size = math.hypot(re_, im)
    angle = math.degrees(math.atan2(im, re_)) if size > 1e-15 else 0.0
    return f"{magnitud(size if size > 1e-15 else 0, unit)} ∠ {numero(round(angle, 2) or 0.0, 4)}°"


def _phasors(t: _Teller) -> None:
    f = t.asked.get("f", "") or "1k"
    hz = G.positive(f, "la frecuencia")
    t.story.choices, t.story.asked = {"f": True}, {"f": f}
    data = t.tell(f=f"{hz:f} Hz")
    t.story.lines = []                                       # es el mismo circuito: no hay otro que abrir
    nodes = data.get("nodos")
    if not nodes:
        t.story.notes.append("No se pueden dar los fasores de los nodos: " + t._said(data.get("sin_nodos", "")))
        return
    named = {n: z for n, z in nodes.items() if not K.is_ground(n)}
    t.story.steps.append(Step("El circuito fasorial, resuelto", "Se resuelve como uno de continua, pero con números complejos.", subs=dict(t.subs),
                              volts={n: polar(z, "V") for n, z in named.items()}))
    rows, arrows = [], []
    for x in t.r.lines:
        z = data["impedancias"].get(t.rig.ref(x.ref))
        if z is None:
            continue
        a, b = (complex(*map(float, nodes.get(n, (0, 0)))) for n in x.nodes)
        v, zc = a - b, complex(*map(float, z))
        i = v / zc
        rows.append([x.ref, t.subs[x.ref]["value"], polar((v.real, v.imag), "V"), polar((i.real, i.imag), "A")])
        arrows.append({"name": f"V({x.ref})", "re": v.real, "im": v.imag, "unit": "V"})
    for ref, (mag, deg) in data["fuentes"].items():
        if mag and t.kind(ref) == "V":
            rad = math.radians(float(deg))
            arrows.insert(0, {"name": t.ref(ref), "re": float(mag) * math.cos(rad), "im": float(mag) * math.sin(rad), "unit": "V"})
    t.story.result = {"tables": [{"title": "Cada pieza", "heads": ["", "Impedancia", "Tensión", "Corriente"], "rows": rows}], "phasors": arrows}
    t.story.notes.append("Amplitudes de pico. Un ángulo positivo adelanta.")
    t.story.checked = "Los fasores de los nodos los resuelve el motor de alterna"


def _laplace(t: _Teller) -> None:
    r, asked = t.r, t.asked.get("initial") or {}
    parts = [x for x in r.lines if x.kind in "CL"]
    given = {x.ref: G.number(asked[x.ref], f"{x.ref} en t = 0") for x in parts if asked.get(x.ref)}
    if not given and r.before is not None:
        given = {k: v for k, v in ((x.ref, Decimal(S._initial(r, t.rig, "op").get(t.rig.ref(x.ref), 0))) for x in parts) if v}
    t.story.choices = {"initial": [{"ref": x.ref, "unit": "V" if x.kind == "C" else "A"} for x in parts]}
    t.story.asked = {"initial": {x.ref: G.written(given.get(x.ref, 0)) for x in parts}}
    t.tell(condiciones={t.rig.ref(k): f"{v:f} {'V' if r.line(k).kind == 'C' else 'A'}" for k, v in given.items()})
    t.story.lines = []                                       # sus valores son expresiones: no hay netlist
    t.story.steps.append(Step("El circuito en s", "Se resuelve con las mismas leyes de siempre; las incógnitas son funciones de s.", subs=dict(t.subs)))
    kpi = []
    if r.exit != r.entry:
        for letters in (True, False):
            a = answer(r.text, f"H({r.entry},{r.exit})", letters=letters)
            if not a.error:
                kpi.append(_kpi(f"V({r.exit}) / V({r.entry})", re.sub(r"= 0\s*/.*", "= 0", a.text), "con letras" if letters else "con los valores del circuito"))
    t.story.result = {"kpi": kpi}
    t.story.checked = "Cada expresión, evaluada en varios valores de s, da el circuito que resuelve el motor"


def _gnd(node: str) -> str:
    return "masa" if K.is_ground(node) else node


def _port(t: _Teller, key: str, usual: str) -> str:
    value = t.asked.get(key, "")
    return value if value in (*t.r.nodes, "0") else usual


def _thevenin(t: _Teller) -> None:
    r = t.r
    a, b = _port(t, "a", r.exit), _port(t, "b", "0")
    f = t.asked.get("f", "") if r.storage else ""
    t.story.choices, t.story.asked = {"nodes": [*r.nodes, "0"], "port": True}, {"a": a, "b": b, "f": f}
    if r.storage:
        t.story.choices["f"] = t.story.choices["dc"] = True
    if a == b:
        raise RigError("los dos bornes son el mismo nodo: elige otro")
    if f:
        _thevenin_ac(t, a, b, f)
        return
    t.story.choices["load"], t.story.asked["load"] = True, t.asked.get("load", "")
    for x in r.lines if r.storage else ():
        if x.kind in "CL":
            short = x.kind == "L"
            t.add(f"{x.ref}: {'un cable' if short else 'abierto'}", "En continua, una bobina con corriente constante no tiene tensión." if short else
                  "En continua, por un condensador ya cargado no pasa corriente.", ref=x.ref, was=_KIND[x.kind], becomes="un cable" if short else "abierto",
                  rule="TR-DC-2" if short else "TR-DC-1", sub={"kind": "short" if short else "open", "value": "cable" if short else "abierto"}, quiz="short" if short else "open")
    if r.storage:                                            # el equivalente en continua es el de la red sin C y con cada L hecha un cable
        from academic_core.domain.circuits.circuits.bobinas_en_continua import corto_en_continua, reparte
        if why := corto_en_continua(t.rig.circuit):
            raise RigError(t._said(why))
        spare = {t.ref(x.ref) for x, _way in reparte(t.rig.circuit)[1]}      # en paralelo con otra bobina: un cable basta
        still = [K.Line(f"V_{x.ref}", "V", x.nodes, "0") if x.kind == "L" else x for x in r.lines if x.kind != "C" and x.ref not in spare]
        r = G.rig(K.write(still, r.extra))
        r.names = {**t.r.names, **{f"V_{x.ref}": x.ref for x in t.r.lines if x.kind == "L"}}
        t.rig = G.load(r, [])
        t.story.notes.append("Es el equivalente en continua. Pon una frecuencia para tener el de alterna, con su impedancia.")
        if a not in r.nodes or b not in (*r.nodes, "0"):
            raise RigError("en continua ese borne queda al aire: elige otro o pon una frecuencia")
    from academic_core.domain.circuits.circuits import dibujo as B
    tr = B.transformacion(t.rig.circuit, "thevenin", polo_a=a, polo_b=b)
    if not tr.aplicable:
        raise RigError(t._said(tr.motivo_no))
    vth, rth = tr.datos["vth"], tr.datos["rth"]
    t.add(f"El puerto {a}–{_gnd(b)}, al aire", f"Sin nada conectado, la tensión entre {_gnd(a)} y {_gnd(b)} es Vth = {magnitud(vth, 'V')}.", ref=f"Vth = {magnitud(vth, 'V')}",
          rule="TR-TH-1", volts=_rows_of(r.after)["volts"])
    for x in r.sources:
        short = x.kind == "V"
        t.add(f"{x.ref}: {'un cable' if short else 'abierto'}", "Para ver solo la resistencia se apagan las fuentes independientes: 0 V es un cable." if short else
              "Para ver solo la resistencia se apagan las fuentes independientes: 0 A es un circuito abierto.", ref=x.ref, was=_KIND[x.kind],
              becomes="un cable" if short else "abierto", rule="TR-TH-2", sub={"kind": "short" if short else "open", "value": "0 V" if short else "0 A"},
              quiz="short" if short else "open")
    if any(x.kind in "EGFHO" for x in r.lines):
        t.story.notes.append("Las fuentes controladas no se apagan: Rth sale poniendo una fuente de prueba en el puerto.")
    t.add(f"Rth = {magnitud(rth, 'Ω')}", f"Es la resistencia que se ve desde {_gnd(a)} y {_gnd(b)} con las fuentes apagadas.", ref=f"Rth = {magnitud(rth, 'Ω')}", rule="TR-TH-2")
    source, series = K.Line("Vth", "V", ["th" if rth else a, b], G.written(vth, 8)), K.Line("Rth", "R", ["th", a], G.written(rth, 8))
    while series.nodes[0] in r.nodes and rth:
        series.nodes[0] += "_"
        source.nodes[0] = series.nodes[0]
    t.story.lines = [source, series] if rth else [source]
    kpi = [_kpi("Vth", magnitud(vth, "V"), "tensión en vacío"), _kpi("Rth", magnitud(rth, "Ω"), "con las fuentes apagadas")]
    if rth:
        kpi += [_kpi("In (Norton)", magnitud(vth / rth, "A"), f"en cortocircuito, de {_gnd(a)} a {_gnd(b)}")]
        if rth > 0:
            kpi += [_kpi("Potencia máxima", magnitud(vth * vth / (4 * rth), "W"), f"con una carga de {magnitud(rth, 'Ω')}")]
    t.story.result = {"kpi": kpi}
    if K.is_ground(b) or K.is_ground(a):
        load = t.asked.get("load", "")
        ohms = G.positive(load, "la carga") if load else rth if rth > 0 else Decimal(1000)
        t.story.asked["load"] = load or G.written(ohms)
        extra = K.Line("Rcarga", "R", [a, b], f"{ohms:f}")
        rows = []
        exact = [K.Line("Vth", "V", source.nodes, f"{vth:f}"), *([K.Line("Rth", "R", series.nodes, f"{rth:f}")] if rth else [])]
        for name, lines in (("Circuito completo", r.lines), ("Equivalente", exact)):
            v, i, p = _rows_of(K.write([*lines, extra], r.extra))["rows"]["Rcarga"]
            rows.append([name, magnitud(v, "V"), magnitud(i, "A"), magnitud(p, "W")])
        t.story.result["tables"] = [{"title": f"Con una carga de {magnitud(ohms, 'Ω')}", "heads": ["", "Tensión", "Corriente", "Potencia"], "rows": rows}]
    t.story.checked = f"Con {tr.datos['cargas']} cargas distintas, el equivalente y el circuito completo dan lo mismo"


def _thevenin_ac(t: _Teller, a: str, b: str, f: str) -> None:
    """El equivalente a una frecuencia: Vth y Zth son números complejos."""
    from academic_core.domain.circuits.circuits import dibujo as B
    r, hz = t.r, G.positive(f, "la frecuencia")
    ph = B.transformacion(t.rig.circuit, "fasores", f=f"{hz:f} Hz")
    if not ph.aplicable or "nodos" not in ph.datos:
        raise RigError(t._said(ph.motivo_no or ph.datos.get("sin_nodos", "")))
    for s in ph.sustituciones:
        ref, kind = t.ref(s.ref), t.kind(s.ref)
        if kind in "CL" and s.regla == "TR-F-1":
            z = s.despues.replace("Z = ", "")
            t.add(f"{ref}: {z}", s.motivo[0].upper() + s.motivo[1:] + ".", ref=ref, was=_KIND[kind], becomes=f"Z = {z}", rule=s.regla,
                  sub={"kind": "two", "as": kind, "name": ref, "value": z})
    nodes = {**ph.datos["nodos"], "0": (0, 0)}
    vth = tuple(Decimal(p) - Decimal(q) for p, q in zip(nodes[a], nodes.get(b, (0, 0)), strict=True))
    t.add(f"El puerto {a}–{_gnd(b)}, al aire", f"Sin nada conectado, la tensión entre {_gnd(a)} y {_gnd(b)} es Vth = {polar(vth, 'V')}.", ref=f"Vth = {polar(vth, 'V')}", rule="TR-TH-1",
          volts={n: polar(z, "V") for n, z in nodes.items() if not K.is_ground(n)})
    for x in r.sources:
        short = x.kind == "V"
        t.add(f"{x.ref}: {'un cable' if short else 'abierto'}", "Para ver solo la impedancia se apagan las fuentes independientes.", ref=x.ref, was=_KIND[x.kind],
              becomes="un cable" if short else "abierto", rule="TR-TH-2", sub={"kind": "short" if short else "open", "value": "0 V" if short else "0 A"},
              quiz="short" if short else "open")
    if not any("ac" in x.tail.lower().split() for x in r.sources):
        t.story.notes.append("Ninguna fuente dice su alterna: se ha tomado su valor como amplitud.")
    zth = B.impedancia_entre(t.rig.circuit, a, b, f"{hz:f} Hz")
    t.add(f"Zth = {_complex(zth, 'Ω')}", f"Es la impedancia que se ve desde {_gnd(a)} y {_gnd(b)} con las fuentes apagadas.", ref=f"Zth = {_complex(zth, 'Ω')}", rule="TR-TH-2")
    v, z = complex(*map(float, vth)), complex(*map(float, zth))
    kpi = [_kpi("Vth", polar(vth, "V"), "de pico, en vacío"), _kpi("Zth", _complex(zth, "Ω"), polar(zth, "Ω"))]
    if abs(z):
        i = v / z
        kpi.append(_kpi("In (Norton)", polar((i.real, i.imag), "A"), f"en cortocircuito, de {_gnd(a)} a {_gnd(b)}"))
    if z.real > 1e-12 * abs(z) and abs(z):
        kpi.append(_kpi("Potencia máxima", magnitud(abs(v) ** 2 / (8 * z.real), "W"), f"media, con una carga de {_complex((zth[0], -zth[1]), 'Ω')}"))
    t.story.result = {"kpi": kpi}
    x, w = float(zth[1]), 2 * math.pi * float(hz)
    if z.real >= 0 and abs(z):                               # a esta frecuencia, una R y un C (o una L) en serie son esa impedancia
        free = lambda n: n if n not in r.nodes else free(n + "_")  # noqa: E731
        parts = [("Rth", "R", z.real)] if z.real > 1e-9 * abs(z) else []
        if abs(x) > 1e-9 * abs(z):
            parts.append(("Lth", "L", x / w) if x > 0 else ("Cth", "C", -1 / (x * w)))
        at = [free("th")] + [free(f"th{k}") for k in range(1, len(parts))] + [a]
        angle = math.degrees(math.atan2(v.imag, v.real))
        t.story.lines = [K.Line("Vth", "V", [at[0], b], f"0 AC {G.written(abs(v), 8)} {angle:.6g}"),
                         *(K.Line(ref, kind, [at[k], at[k + 1]], G.written(value, 8)) for k, (ref, kind, value) in enumerate(parts))]
        t.story.notes.append(f"El equivalente dibujado solo vale a {magnitud(hz, 'Hz')}: a otra frecuencia Zth es otra.")
    t.story.checked = "Vth y Zth salen de dos resoluciones distintas del motor de alterna"


def _complex(z: tuple, unit: str) -> str:
    re_, im = (Decimal(x) for x in z)
    top = max(abs(re_), abs(im))
    if top == 0:
        return f"0 {unit}".strip()
    re_, im = (Decimal(0) if abs(x) < top * Decimal("1e-9") else x for x in (re_, im))
    if im == 0:
        return magnitud(re_, unit)
    j = ("−j" if im < 0 else "j") + magnitud(abs(im), unit)
    return j if re_ == 0 else f"{magnitud(re_, unit)} {'−' if im < 0 else '+'} j{magnitud(abs(im), unit)}"


def _two_port(t: _Teller) -> None:
    r = t.r
    a1, b1, a2, b2 = _port(t, "a1", r.entry), _port(t, "b1", "0"), _port(t, "a2", r.exit if r.exit != r.entry else r.nodes[-1]), _port(t, "b2", "0")
    f, family = t.asked.get("f", "") or "1k", t.asked.get("family", "")
    hz = G.positive(f, "la frecuencia")
    t.story.choices = {"nodes": [*r.nodes, "0"], "ports": True, "f": True, "families": [{"id": k, "text": v[0]} for k, v in TWO_PORT.items()]}
    t.story.asked = {"a1": a1, "b1": b1, "a2": a2, "b2": b2, "f": f, "family": family}
    from academic_core.domain.circuits.circuits import dibujo as B
    tr = None                                                # sin elegir: la primera familia que existe entera
    for name in [family] if family in TWO_PORT else ["h", "z", "g", "y", "abcd"] if r.nonlinear else ["z", "h", "g", "y", "abcd"]:
        found = B.transformacion(t.rig.circuit, "dos_puertos", a1=a1, b1=b1, a2=a2, b2=b2, f=f"{hz:f} Hz", parametros=name)
        if tr is None or len(found.datos.get("partes", ())) == 4:
            tr, family = found, name
        if len(found.datos.get("partes", ())) == 4:
            break
    t.story.asked["family"] = family
    if not tr.aplicable:
        raise RigError(t._said(tr.motivo_no))
    out = {t.ref(x) for x in tr.datos["sin_fuentes"]}
    for x in r.sources:
        if x.ref in out:
            t.add(f"{x.ref}: fuera", "Está conectada justo a un puerto: es quien lo alimenta, no parte de la red.", ref=x.ref, was=_KIND[x.kind],
                  becomes="fuera de la red", rule="TR-2P-1", sub={"kind": "open", "value": "fuera"})
        else:
            short = x.kind == "V"
            t.add(f"{x.ref}: {'un cable' if short else 'abierto'}", "Los cuatro números describen la red sin sus fuentes independientes.", ref=x.ref, was=_KIND[x.kind],
                  becomes="un cable" if short else "abierto", rule="TR-2P-1", sub={"kind": "short" if short else "open", "value": "0 V" if short else "0 A"},
                  quiz="short" if short else "open")
    if r.nonlinear:
        t.story.notes.append("Los transistores y diodos entran por su modelo de pequeña señal en el punto de trabajo.")
    t.add("Los cuatro parámetros", f"Se alimenta cada puerto por separado y se mide en los dos, a {magnitud(hz, 'Hz')}. Con eso, la red queda descrita desde fuera.", rule="TR-2P-2")
    title, units, formulas = TWO_PORT[family]
    parts, names = tr.datos["partes"], ("A", "B", "C", "D") if family == "abcd" else tuple(f"{family}{n}" for n in ("₁₁", "₁₂", "₂₁", "₂₂"))
    keys = ("a11", "a12", "a21", "a22")
    kpi = [_kpi(n, _complex(parts[k], u) if k in parts else "no existe", f"en módulo y fase, {polar(parts[k], u)}" if k in parts and parts[k][1] else "")
           for n, k, u in zip(names, keys, units, strict=True)]
    t.story.result = {"kpi": kpi, "square": True, "formulas": list(formulas), "title": title}
    if not all(k in parts for k in keys):
        t.story.notes.append("Esta red no tiene todos los parámetros de esta familia. Prueba con otra.")
    else:
        p = [complex(*map(float, parts[k])) for k in keys]
        top = max(map(abs, p)) or 1
        same = {"z": abs(p[1] - p[2]) <= 1e-9 * top, "y": abs(p[1] - p[2]) <= 1e-9 * top, "h": abs(p[1] + p[2]) <= 1e-9 * max(abs(p[1]), abs(p[2]), 1e-30),
                "g": abs(p[1] + p[2]) <= 1e-9 * max(abs(p[1]), abs(p[2]), 1e-30), "abcd": abs(p[0] * p[3] - p[1] * p[2] - 1) <= 1e-9 * max(1, abs(p[0] * p[3]))}[family]
        t.story.notes.append("Es recíproca: da lo mismo alimentar un puerto y medir en el otro que al revés." if same else
                             "No es recíproca: no se comporta igual en los dos sentidos.")
    t.story.notes.append("Las corrientes entran por los dos puertos.")


def _diodes(t: _Teller) -> None:
    r = t.r
    diodes = [x for x in r.lines if x.kind == "D"]
    asked = {k: v for k, v in (t.asked.get("states") or {}).items() if v in STATES}
    on = "ON" if t.asked.get("ideal", "1") == "1" else "Vγ"
    found = None
    if len(diodes) <= 6 and not all(x.ref in asked for x in diodes):
        for guess in itertools.product((on, "OFF"), repeat=len(diodes)):
            states = {x.ref: g for x, g in zip(diodes, guess, strict=True)} | asked
            try:
                if all(v["ok"] for v in _judge(r, states)[0]):
                    found = states
                    break
            except RigError:
                continue
    states = found or {x.ref: asked.get(x.ref, on) for x in diodes}
    t.story.choices = {"states": [x.ref for x in diodes], "ideal": True}
    t.story.asked = {"states": states, "chosen": asked, "ideal": "1" if on == "ON" else "0"}
    for x in diodes:
        state = states[x.ref]
        sub, text, why = {
            "ON": ({"kind": "short", "value": "conduce"}, "un cable", "Se supone que conduce: un diodo ideal en conducción no tiene tensión."),
            "OFF": ({"kind": "open", "value": "cortado"}, "abierto", "Se supone cortado: no deja pasar corriente."),
            "Vγ": ({"kind": "two", "as": "V", "name": f"Vγ ({x.ref})", "value": "0,7 V"}, "una fuente de 0,7 V", "Se supone que conduce: en conducción cae siempre casi lo mismo.")}[state]
        t.add(f"{x.ref}: {text}", why, ref=x.ref, was="diodo", becomes=text, rule="TR-PW-2", sub=sub)
    verdicts, lines, volts = _judge(r, states)
    from academic_core.domain.circuits.circuits import dibujo as B
    tr = B.transformacion(t.rig.circuit, "diodo_tramos", estados={t.rig.ref(k): v for k, v in states.items()})
    if not tr.aplicable:
        raise RigError(t._said(tr.motivo_no))
    t.story.lines, t.story.extra = lines, [e for e in r.extra if not e.lower().startswith(".model")]
    t.story.labels = {f"V_{k}": f"{k} (cable)" if v == "ON" else f"Vγ ({k})" for k, v in states.items() if v != "OFF"}
    good = all(v["ok"] for v in verdicts)
    t.story.steps.append(Step("Se resuelve y se comprueba", "La suposición se cumple en todos los diodos." if good else
                              "Algún diodo no hace lo que se había supuesto: hay que cambiar su estado y repetir.", subs=dict(t.subs), volts=volts))
    t.story.result = {"tables": [{"title": "¿Se cumple lo supuesto?", "heads": ["", "Supuesto", "Sale", "Tiene que ser", ""],
                                  "rows": [[v["ref"], v["state"], v["found"], v["need"], "✓ se cumple" if v["ok"] else "✗ no se cumple"] for v in verdicts]}], "ok": good}
    if found and not asked:
        t.story.notes.append("El estado de cada diodo se ha elegido probando combinaciones hasta dar con una que se cumple.")
    try:
        real = _rows_of(r.after)["rows"]
        t.story.result["tables"].append({"title": "Con el modelo exponencial del diodo", "heads": ["", "Tensión", "Corriente"],
                                         "rows": [[x.ref, magnitud(real[x.ref][0], "V"), magnitud(real[x.ref][1], "A")] for x in diodes if x.ref in real]})
    except RigError:
        pass
    t.story.checked = "Corriente de cada diodo supuesto en conducción y tensión de cada uno cortado, calculadas por el motor" if good else ""


def _judge(r: Rig, states: dict) -> tuple[list[dict], list[K.Line], dict]:
    """Resuelve con los diodos supuestos y mira si cada uno puede estar así."""
    lines = [K.Line(f"V_{x.ref}", "V", x.nodes, "0" if states[x.ref] == "ON" else "0.7") if x.kind == "D" and states[x.ref] != "OFF" else x
             for x in r.lines if x.kind != "D" or states[x.ref] != "OFF"]
    if not lines:
        raise RigError("no queda circuito")
    run = S.simulate(K.write(lines, r.extra), "op", [], {})
    if run.error:
        raise RigError(run.error)
    rows, nodes = _written_rows(K.write(lines, r.extra), run), run.data["nodes"]
    out = []
    for x in (x for x in r.lines if x.kind == "D"):
        state = states[x.ref]
        if state == "OFF":
            if any(n not in nodes and not K.is_ground(n) for n in x.nodes):
                raise RigError(f"con {x.ref} cortado queda una parte del circuito al aire")
            v = nodes.get(x.nodes[0], 0) - nodes.get(x.nodes[1], 0)
            limit = 0 if all(s != "Vγ" for s in states.values()) else Decimal("0.7")
            out.append({"ref": x.ref, "state": "cortado", "found": f"V = {magnitud(v, 'V')}", "need": "V < 0,7 V" if limit else "V ≤ 0", "ok": v <= limit})
        else:
            i = rows[f"V_{x.ref}"][1]
            out.append({"ref": x.ref, "state": "conduce", "found": f"I = {magnitud(i, 'A')}", "need": "I > 0", "ok": i > 0})
    return out, lines, _no_ground(run.data["volts"])


def _class_model(t: _Teller) -> None:
    from academic_core.application.circuit_class_model import tell
    tell(t)


_MAKE = {"continua": _story(_dc), "transitorio": _story(_instant), "pequena_senal": _story(_small), "media_banda": _story(_band),
         "fasores": _story(_phasors), "laplace_simbolico": _story(_laplace), "thevenin": _story(_thevenin), "dos_puertos": _story(_two_port),
         "diodo_tramos": _story(_diodes), "bjt_clase": _story(_class_model)}

__all__ = ["ANSWERS", "MODES", "STATES", "TWO_PORT", "Step", "Story", "first_mode", "modes", "polar", "transform"]
