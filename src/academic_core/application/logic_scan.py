# SPDX-License-Identifier: MIT
"""La cadena de scan (UI-11): en modo de prueba los biestables forman un registro de desplazamiento, y así se pone y se lee lo que guardan.

Con ella un circuito con biestables se prueba como si fuera de puertas (``logic_faults``). Aquí se añade la cadena y se cuentan los ciclos."""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import logic_faults as F
from academic_core.errors import ValidationError


@dataclass(frozen=True)
class Turn:
    """Lo que hay antes de un flanco de reloj."""

    test: int                                               # la prueba que se carga o se captura; −1, solo se vacía
    shift: bool
    si: int
    pins: str                                               # las entradas de verdad
    state: str
    so: int
    outs: str = ""                                          # al capturar, lo que tienen que dar las salidas


@dataclass(frozen=True)
class Plan:
    chain: tuple[str, ...]                                  # de SI a SO
    turns: tuple[Turn, ...]
    captured: tuple[str, ...]                               # lo que guarda cada prueba y sale luego por SO


def cycles(flips: int, tests: int) -> int:
    """Cargar y capturar cada prueba, y sacar la última. Mientras entra una sale la anterior."""
    return tests * (flips + 1) + flips


def plan(s: F.Study) -> Plan:
    c = s.circuit
    if not c.flips:
        raise ValidationError("Este circuito no tiene biestables: no hace falta cadena.")
    n, state, turns, kept = len(c.flips), "0" * len(c.flips), [], []
    at = len(c.pins)
    word = lambda m: "".join(str(o >> m & 1) for o in s.good)  # noqa: E731
    pins = "0" * at
    for k, m in enumerate(s.tests):
        pins, want = c.bits(m)[:at], c.bits(m)[at:]
        for b in reversed(want):                            # primero, lo que acaba más lejos
            turns.append(Turn(k, True, int(b), pins, state, int(state[-1])))
            state = b + state[:-1]
        outs = word(m)
        turns.append(Turn(k, False, 0, pins, state, int(state[-1]), outs[:len(outs) - n]))
        state = outs[len(outs) - n:]
        kept.append(state)
    for _ in range(n):
        turns.append(Turn(-1, True, 0, pins, state, int(state[-1])))
        state = "0" + state[:-1]
    return Plan(tuple(q for q, _x in c.flips), tuple(turns), tuple(kept))


def _free(c: F.Circuit) -> tuple[str, str, str]:
    taken = {*c.inputs, *(n for n, _k, _i in c.gates), *(o for o, _x in c.outs), c.clock.lstrip("↓")}
    return tuple(next(x for x in (w, f"{w}_test", f"{w}x") if x not in taken) for w in ("SE", "SI", "SO"))


def with_chain(c: F.Circuit) -> str:
    """El mismo circuito con la cadena: con SE = 1 cada biestable toma lo del anterior."""
    se, si, so = _free(c)
    out = [x for x in F.lines(c) if not any(x.startswith(f"{q} = D(") for q, _x in c.flips)]
    before = si
    for q, x in c.flips:
        own = "0" if c.consts.get(x) == 0 else f"{se}'" if c.consts.get(x) == 1 else f"{x}·{se}'"
        out.append(f"{q} = D({before}·{se}" + (f" + {own}" if own != "0" else "") + f", {c.clock})")
        before = q
    head = [se, si, c.clock.lstrip("↓"), *c.pins]
    return "\n".join([f"entradas: {', '.join(head)}", *out, f"{so} = {before}"])


def waves(c: F.Circuit, p: Plan) -> dict[str, str]:
    """Las entradas de todo el ensayo, en dos tramos por ciclo: antes del flanco y después."""
    se, si, _so = _free(c)
    out = {c.clock.lstrip("↓"): ("10" if c.clock.startswith("↓") else "01") * len(p.turns), se: "", si: ""} | dict.fromkeys(c.pins, "")
    for t in p.turns:
        out[se] += str(int(t.shift)) * 2
        out[si] += str(t.si) * 2
        for x, b in zip(c.pins, t.pins, strict=True):
            out[x] += b * 2
    return out


__all__ = ["Plan", "Turn", "cycles", "plan", "waves", "with_chain"]
