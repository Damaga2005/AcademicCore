# SPDX-License-Identifier: MIT
"""Cartas ASM: de un texto con una línea por camino a la máquina de estados, y de cualquier máquina a su carta dibujada (UI-11).

El modelo y la conversión son de ``domain.digital.seq.asm``. Aquí se lee el texto, se comprueba que cada caso tiene un camino y solo uno, y
se busca la carta con menos rombos. No importa ``logic_states``: es al revés."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from itertools import product

from academic_core.domain.digital.seq import asm as A
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

MAX_INPUTS, MAX_STATES = 4, 32
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_ARROW = re.compile(r"→|->|=>")

EXAMPLES = (
    ("Arrancar y esperar", "Reposo / Listo\n  s = 0 → Reposo\n  s = 1 → Trabaja / Carga\nTrabaja / Cuenta\n  z = 0 → Trabaja\n  z = 1 → Fin\nFin / Hecho\n  s = 1 → Fin\n  s = 0 → Reposo"),
    ("Control de un multiplicador", "Reposo / Listo\n  s = 0 → Reposo\n  s = 1 → Mira / Carga\nMira\n  q = 1 → Mueve / Suma\n  q = 0 → Mueve\nMueve / Desplaza\n  z = 0 → Mira\n  z = 1 → Reposo"),
)


# -- leer -------------------------------------------------------------------------------------
@dataclass
class _Block:
    name: str
    outs: list[str]
    paths: list[tuple[dict[str, int] | None, str, list[str]]] = field(default_factory=list)      # condición (None: «si no»), a dónde y qué salidas


def looks(text: str) -> bool:
    """¿Es una carta, y no una tabla ni ecuaciones?"""
    return "|" not in text and _ARROW.search(text) is not None


def _words(text: str, what: str) -> list[str]:
    out = [w for w in re.split(r"[\s,]+", text.strip()) if w and w != "-"]
    for w in out:
        if not _NAME.match(w):
            raise ValidationError(f"{what}: «{w[:16]}» no vale como nombre. Empieza por una letra y lleva letras y números.")
    return list(dict.fromkeys(out))


def read(text: str) -> F.FSM:
    heads: dict[str, list[str]] = {}
    start = ""
    blocks: list[_Block] = []
    for k, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        head = re.match(r"(entradas|salidas|inicial)\s*:(.*)", line, re.I)
        if head:
            if head[1].lower() == "inicial":
                start = head[2].strip()
            else:
                heads[head[1].lower()] = _words(head[2], f"Línea {k}")
            continue
        parts = _ARROW.split(line)
        if len(parts) > 2:
            raise ValidationError(f"Línea {k}: hay más de una flecha. Pon un camino en cada línea.")
        if len(parts) == 1:
            name, _s, outs = line.partition("/")
            if "=" in line or not re.fullmatch(r"[\w.'+-]+", name.strip()):
                raise ValidationError(f"Línea {k}: falta a dónde va. Por ejemplo: X = 1 → S1." if "=" in line else f"Línea {k}: «{name.strip()[:16]}» no vale como estado.")
            if name.strip() in (b.name for b in blocks):
                raise ValidationError(f"Línea {k}: el estado {name.strip()} ya está puesto.")
            blocks.append(_Block(name.strip(), _words(outs, f"Línea {k}")))
            continue
        if not blocks:
            raise ValidationError(f"Línea {k}: antes de los caminos va el nombre del estado.")
        to, _s, outs = parts[1].partition("/")
        if not to.strip():
            raise ValidationError(f"Línea {k}: falta a dónde va.")
        blocks[-1].paths.append((_when(parts[0], k), to.strip(), _words(outs, f"Línea {k}")))
    if not blocks:
        raise ValidationError("Escribe un estado y, debajo, a dónde va.")
    names = [b.name for b in blocks]
    seen_in = list(dict.fromkeys(x for b in blocks for c, _t, _o in b.paths for x in c or ()))
    seen_out = list(dict.fromkeys(x for b in blocks for outs in (b.outs, *(o for _c, _t, o in b.paths)) for x in outs))
    inputs, outputs = heads.get("entradas", seen_in), heads.get("salidas", seen_out)
    for seen, have, what in ((seen_in, inputs, "entradas"), (seen_out, outputs, "salidas")):
        odd = [x for x in seen if x not in have]
        if odd:
            raise ValidationError(f"{odd[0]} no está entre las {what}.")
    if set(inputs) & set(outputs):
        raise ValidationError(f"{sorted(set(inputs) & set(outputs))[0]} no puede ser entrada y salida a la vez.")
    if len(inputs) > MAX_INPUTS or len(blocks) > MAX_STATES:
        raise ValidationError(f"Aquí caben {MAX_INPUTS} entradas y {MAX_STATES} estados.")
    if start and start not in names:
        raise ValidationError(f"El estado inicial «{start}» no está en la carta.")
    return A.asm_a_fsm(A.CartaASM(tuple(inputs), tuple(outputs), start or names[0], tuple(_checked(b, names, inputs) for b in blocks)))


def _when(text: str, k: int) -> dict[str, int] | None:
    text = text.strip()
    if re.fullmatch(r"si no|sino|resto", text, re.I):
        return None
    out: dict[str, int] = {}
    left = re.sub(r"\b([A-Za-z]\w*)\s*=\s*([01])\b", lambda m: (out.__setitem__(m[1], int(m[2])) if out.get(m[1], int(m[2])) == int(m[2]) else out.__setitem__("", 0)) or "", text)
    if "" in out:
        raise ValidationError(f"Línea {k}: pide que una entrada valga 0 y 1 a la vez.")
    if re.sub(r"[\s,·]|\by\b", "", left):
        raise ValidationError(f"Línea {k}: no entiendo «{left.strip(' ,')[:24]}». Escribe X = 1, Y = 0 → S1.")
    return out


def _checked(b: _Block, names: list[str], inputs: list[str]) -> A.BloqueASM:
    for _c, to, _o in b.paths:
        if to not in names:
            raise ValidationError(f"{b.name} va a «{to}», y ese estado no está en la carta.")
    if not b.paths:
        raise ValidationError(f"Falta a dónde va {b.name}. Si va siempre al mismo sitio: → S1.")
    if sum(c is None for c, _t, _o in b.paths) > 1:
        raise ValidationError(f"{b.name} tiene más de un «si no».")
    for bits in product((0, 1), repeat=len(inputs)):
        v = dict(zip(inputs, bits, strict=True))
        fits = [(to, tuple(o)) for c, to, o in b.paths if c is not None and all(v[x] == y for x, y in c.items())]
        used = [x for x in inputs if any(x in (c or ()) for c, _t, _o in b.paths)]
        said = ", ".join(f"{x} = {v[x]}" for x in used)
        if len(fits) > 1:
            raise ValidationError(f"{b.name}: con {said} hay dos caminos." if said else f"{b.name}: hay dos caminos sin condición.")
        if not fits and not any(c is None for c, _t, _o in b.paths):
            raise ValidationError(f"{b.name}: falta a dónde va con {said}.")
    ordered = sorted(b.paths, key=lambda p: p[0] is None)
    return A.BloqueASM(b.name, tuple(b.outs), tuple(A.RamaASM(tuple((c or {}).items()), tuple(o), to) for c, to, o in ordered))


# -- la carta de una máquina ------------------------------------------------------------------
@dataclass(frozen=True)
class Node:
    """Un trozo de la carta: salidas condicionales y, luego, un rombo o el estado al que se va."""

    combs: frozenset[int]
    outs: tuple[str, ...]
    ask: str = ""
    zero: Node | None = None
    one: Node | None = None
    to: str = ""

    @property
    def size(self) -> tuple[int, int]:
        below = [n.size for n in (self.zero, self.one) if n]
        return sum(b[0] for b in below) + bool(self.ask), sum(b[1] for b in below) + bool(self.outs)


@dataclass(frozen=True)
class Block:
    name: str
    outs: tuple[str, ...]
    tree: Node


def blocks(m: F.FSM) -> tuple[Block, ...]:
    """La carta con menos rombos de cada estado. A igualdad, se pregunta antes por la primera entrada."""
    n = len(m.entradas)
    out = []
    for e in m.estados:
        gives = {c: (m.siguiente[(e, c)], frozenset(z for z, b in zip(m.salidas, m.salida[e] if m.tipo == "moore" else m.salida[(e, c)], strict=True) if b == "1")) for c in range(m.n_comb)}
        always = frozenset.intersection(*(o for _t, o in gives.values()))
        memo: dict[tuple, Node] = {}

        def grow(combs: tuple[int, ...], done: frozenset, gives=gives, memo=memo) -> Node:
            key = combs, done
            if key not in memo:
                here = frozenset.intersection(*(gives[c][1] for c in combs)) - done
                told = tuple(z for z in m.salidas if z in here)
                if len({(gives[c][0], gives[c][1]) for c in combs}) == 1:
                    memo[key] = Node(frozenset(combs), told, to=gives[combs[0]][0])
                else:
                    best = None
                    for k, x in enumerate(m.entradas):
                        halves = [tuple(c for c in combs if c >> (n - 1 - k) & 1 == b) for b in (0, 1)]
                        if all(halves):
                            node = Node(frozenset(combs), told, x, *(grow(h, done | here) for h in halves))
                            best = node if best is None or node.size < best.size else best
                    memo[key] = best
            return memo[key]

        out.append(Block(e, tuple(z for z in m.salidas if z in always), grow(tuple(range(m.n_comb)), always)))
    return tuple(out)


def written(m: F.FSM) -> str:
    """La carta como texto; ``read`` la vuelve a leer igual."""
    lines = [f"entradas: {' '.join(m.entradas) or '-'}", f"salidas: {' '.join(m.salidas) or '-'}", f"inicial: {m.inicial}"]
    for b in blocks(m):
        lines.append(b.name + (f" / {' '.join(b.outs)}" if b.outs else ""))

        def walk(node: Node, when: tuple[str, ...], outs: tuple[str, ...]) -> None:
            outs += node.outs
            if node.ask:
                walk(node.zero, (*when, f"{node.ask} = 0"), outs)
                walk(node.one, (*when, f"{node.ask} = 1"), outs)
            else:
                lines.append(f"  {', '.join(when)}{' ' if when else ''}→ {node.to}" + (f" / {' '.join(outs)}" if outs else ""))
        walk(b.tree, (), ())
    return "\n".join(lines)


def steady(m: F.FSM) -> bool:
    """Las salidas no dependen de la entrada, aunque esté escrita como Mealy."""
    return m.tipo == "moore" or all(not n.outs for b in blocks(m) for n in _nodes(b.tree))


def _nodes(n: Node | None) -> list[Node]:
    return [n, *_nodes(n.zero), *_nodes(n.one)] if n else []


def picture(m: F.FSM) -> list[dict]:
    """Un dibujo por estado. x va en columnas e y en pisos; ``combs`` dice con qué entradas se pasa por ahí."""
    out = []
    for b in blocks(m):
        shapes: list[dict] = [{"kind": "state", "x": 0.0, "y": 0, "text": " ".join(b.outs), "combs": sorted(b.tree.combs)}]
        lines: list[dict] = []
        used = 0

        def place(node: Node, y: int, shapes=shapes, lines=lines) -> tuple[float, list[dict]]:
            """Coloca lo de abajo; devuelve su columna y lo primero que se ve."""
            nonlocal used
            top = y + bool(node.outs)
            combs = sorted(node.combs)
            if node.ask:
                a, first_a = place(node.zero, top + 1)
                c, first_c = place(node.one, top + 1)
                x = (a + c) / 2
                shapes.append({"kind": "ask", "x": x, "y": top, "text": node.ask, "combs": combs})
                for col, below, side, half in ((a, first_a, "0", node.zero), (c, first_c, "1", node.one)):
                    lines.append({"from": [x, top], "to": [col, below], "text": side, "combs": sorted(half.combs)})
            else:
                x = used + 0.5
                used += 1
                shapes.append({"kind": "go", "x": x, "y": top, "text": node.to, "combs": combs})
            if node.outs:
                shapes.append({"kind": "out", "x": x, "y": y, "text": " ".join(node.outs), "combs": combs})
                lines.append({"from": [x, y], "to": [x, top], "text": "", "combs": combs})
            return x, y
        x, _y = place(b.tree, 1)
        shapes[0]["x"] = x
        lines.append({"from": [x, 0], "to": [x, 1], "text": "", "combs": sorted(b.tree.combs)})
        out.append({"name": b.name, "start": b.name == m.inicial, "wide": used, "tall": 1 + max(s["y"] for s in shapes), "shapes": shapes, "lines": lines, "said": _aloud(b)})
    return out


def _aloud(b: Block) -> str:
    def walk(n: Node) -> str:
        gives = f"sale {' y '.join(n.outs)}; " if n.outs else ""
        return gives + (f"si {n.ask} = 0, {walk(n.zero)}; si {n.ask} = 1, {walk(n.one)}" if n.ask else f"va a {n.to}")
    return f"Estado {b.name}{', con ' + ' y '.join(b.outs) if b.outs else ''}: {walk(b.tree)}."


# -- para practicar ---------------------------------------------------------------------------
def drill(r: random.Random) -> F.FSM:
    """Una carta pequeña con alguna salida condicional, en la que se llega a todos los estados."""
    while True:
        names = [f"S{k}" for k in range(r.choice((3, 3, 4)))]
        lines = ["entradas: X Y" if r.random() < 0.6 else "entradas: X", "salidas: P R"]
        two = "Y" in lines[0]
        for e in names:
            lines.append(e + r.choice((" / P", "", "", " / R")))
            free = [z for z in ("P", "R") if not lines[-1].endswith(z)]
            leaf = lambda free=free: f"→ {r.choice(names)}" + (f" / {r.choice(free)}" if r.random() < 0.35 else "")  # noqa: E731
            shape = r.random()
            if two and shape < 0.45:
                a, b = r.sample(("X", "Y"), 2)
                k = r.randrange(2)
                lines += [f"  {a} = {k} {leaf()}", f"  {a} = {1 - k}, {b} = 0 {leaf()}", f"  {a} = {1 - k}, {b} = 1 {leaf()}"]
            elif shape < 0.9:
                a = r.choice(("X", "Y")) if two else "X"
                lines += [f"  {a} = 0 {leaf()}", f"  {a} = 1 {leaf()}"]
            else:
                lines.append(f"  {leaf()}")
        m = read("\n".join(lines))
        asked = {n.ask for b in blocks(m) for n in _nodes(b.tree)}
        if m.tipo == "mealy" and not steady(m) and set(m.entradas) <= asked and len(F.alcanzables(m)) == len(names) == len(F.minimizar(m).reducida.estados) and all(any(z in t for t in written(m).split("\n")[3:]) for z in m.salidas):
            return m


__all__ = ["Block", "EXAMPLES", "Node", "blocks", "drill", "looks", "picture", "read", "steady", "written"]
