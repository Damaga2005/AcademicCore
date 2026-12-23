# SPDX-License-Identifier: MIT
"""Registros: qué hace cada combinación de control, las ecuaciones de sus biestables, qué guarda en cada ciclo y por dónde da la vuelta si se realimenta (UI-11).

El diseño y la simulación son de ``domain.digital.seq.registros_diseno``. Aquí se preparan los ciclos, se leen los números y se busca cuándo se repite."""

from __future__ import annotations

import itertools
import random
import re
from dataclasses import dataclass, field

from academic_core.application.logic_drawing import from_text
from academic_core.application.logic_states import FLIPS, failure
from academic_core.domain.digital.boolean import to_text
from academic_core.domain.digital.boolean.expr import evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import registros_diseno as RD
from academic_core.errors import ValidationError

BITS = tuple(range(2, RD.MAX_BITS + 1))
MAX_STEPS = 32
OPS = (("conservar", "Guarda"), ("cargar", "Carga"), ("derecha", "A la derecha"), ("izquierda", "A la izquierda"), ("rotar_derecha", "Gira a la derecha"), ("rotar_izquierda", "Gira a la izquierda"),
       ("borrar", "Todo a 0"), ("poner", "Todo a 1"), ("complementar", "Invierte"))
CONTROLS = ((), ("S",), ("S1", "S0"), ("S2", "S1", "S0"))
_NAME = dict(OPS)


@dataclass(frozen=True)
class Step:
    """Un ciclo: qué se pide y qué hay en las entradas cuando llega el flanco."""

    comb: str = ""
    right: str = "0"
    left: str = "0"
    word: str = ""
    clear: bool = False


@dataclass
class Plan:
    bits: int = 4
    ops: tuple[str, ...] = ("conservar", "derecha", "izquierda", "cargar")       # una por combinación; «» si no se da
    flip: str = "D"
    right: str = ""                                         # de dónde sale R: «» si viene de fuera
    left: str = ""
    start: str = "0000"
    steps: tuple[Step, ...] = field(default_factory=tuple)

    @property
    def controls(self) -> tuple[str, ...]:
        return CONTROLS[len(self.ops).bit_length() - 1]

    def combs(self) -> list[str]:
        n = len(self.controls)
        return [format(k, f"0{n}b") if n else "" for k in range(len(self.ops))]

    def op(self, comb: str) -> str:
        return self.ops[int(comb or "0", 2)]


def word(value: str, bits: int, what: str) -> str:
    """Un dato escrito en binario, o con 0x en hexadecimal, o con 0d en decimal."""
    text = value.replace(" ", "").replace("_", "").lower()
    try:
        if text.startswith("0x"):
            v = int(text[2:], 16)
        elif text.startswith("0d"):
            v = int(text[2:])
        else:
            if not text or set(text) - {"0", "1"}:
                raise ValueError
            v = int(text, 2)
    except ValueError as exc:
        raise ValidationError(f"{what}: escribe {bits} ceros y unos, o el número con 0x (hexadecimal) o 0d (decimal).") from exc
    if text.isdigit() and not text.startswith("0d") and len(text) != bits:
        raise ValidationError(f"{what}: hacen falta {bits} bits y hay {len(text)}.")
    if not 0 <= v < 1 << bits:
        raise ValidationError(f"{what}: {value.strip()} no cabe en {bits} bits.")
    return format(v, f"0{bits}b")


def _fed(text: str, bits: int, what: str):
    """La realimentación: una función de los biestables."""
    if not text.strip():
        return None
    e = parse_expr(text)
    bad = [v for v in variables(e) if v not in {f"Q{k}" for k in range(bits)}]
    if bad:
        raise ValidationError(f"{what}: aquí solo entran Q{bits - 1} … Q0, y pone {bad[0]}.")
    return e


@dataclass(frozen=True)
class Turn:
    """Lo que pasa en un flanco."""

    before: str
    after: str
    op: str
    right: str
    left: str
    word: str
    clear: bool
    out: str                                                # el bit que se va, si se desplaza


@dataclass(frozen=True)
class Loop:
    """Por dónde pasa si se repite siempre la misma operación."""

    comb: str
    op: str
    lead: tuple[str, ...]                                   # antes de entrar en el ciclo
    cycle: tuple[str, ...]
    all: tuple[tuple[str, ...], ...]                        # todos los ciclos que hay


@dataclass(frozen=True)
class Study:
    plan: Plan
    design: RD.DisenoRegistro
    turns: tuple[Turn, ...]
    loops: tuple[Loop, ...]
    rivals: tuple[tuple[str, int, int], ...]                # biestable → literales y productos


def study(plan: Plan) -> Study:
    if plan.bits not in BITS:
        raise ValidationError(f"Aquí caben de {BITS[0]} a {BITS[-1]} bits.")
    ops = {c: plan.op(c) for c in plan.combs() if plan.op(c)}
    if not ops:
        raise ValidationError("Di qué hace el registro con alguna combinación.")
    design = RD.disenar_registro(plan.bits, ops, plan.controls, plan.flip)
    right, left = _fed(plan.right, plan.bits, "R"), _fed(plan.left, plan.bits, "L")
    at = word(plan.start, plan.bits, "Valor inicial")
    turns = []
    for k, s in enumerate(plan.steps, 1):
        if s.comb not in ops and not s.clear:
            raise ValidationError(f"Ciclo {k}: no se ha dicho qué hace con {' '.join(plan.controls)} = {s.comb}.")
        need = plan.op(s.comb) == "cargar" and not s.clear
        data = word(s.word, plan.bits, f"Ciclo {k}") if need else ""
        t = _turn(design, plan, at, s, right, left, data)
        turns.append(t)
        at = t.after
    return Study(plan, design, tuple(turns), _loops(design, plan, ops, right, left), _rivals(plan, ops))


def _turn(design, plan: Plan, at: str, s: Step, right, left, data: str) -> Turn:
    now = {f"Q{plan.bits - 1 - i}": int(c) for i, c in enumerate(at)}
    r = str(evaluate(right, now)) if right is not None else s.right
    li = str(evaluate(left, now)) if left is not None else s.left
    given = {**dict(zip(plan.controls, map(int, s.comb), strict=True)), "R": int(r), "L": int(li)}
    if data:
        given["I"] = data
    op = plan.op(s.comb)
    after = RD.simular_registro(design, [{**given, "borrado": int(s.clear)}], at)[0].codigo
    gone = "" if s.clear else at[-1] if op == "derecha" else at[0] if op == "izquierda" else ""
    return Turn(at, after, "" if s.clear else op, r, li, data, s.clear, gone)


def _loops(design, plan: Plan, ops: dict, right, left) -> tuple[Loop, ...]:
    """Las operaciones que no necesitan nada de fuera, repetidas sin parar."""
    out = []
    n = plan.bits
    every = [format(v, f"0{n}b") for v in range(1 << n)]
    for comb, op in ops.items():
        if op not in ("rotar_derecha", "rotar_izquierda", "complementar") and not (op == "derecha" and right is not None or op == "izquierda" and left is not None):
            continue
        go = {q: _turn(design, plan, q, Step(comb), right, left, "").after for q in every}
        cycles, seen = [], set()
        for q in every:
            path, at = {}, q
            while at not in path and at not in seen:
                path[at] = len(path)
                at = go[at]
            if at in path:
                cycles.append(tuple(list(path)[path[at]:]))
            seen |= set(path)
        path, at = [], word(plan.start, n, "Valor inicial")
        while at not in path:
            path.append(at)
            at = go[at]
        k = path.index(at)
        out.append(Loop(comb, op, tuple(path[:k]), tuple(path[k:]), tuple(sorted(cycles, key=lambda c: (-len(c), c)))))
    return tuple(out)


def _rivals(plan: Plan, ops: dict) -> tuple[tuple[str, int, int], ...]:
    out = []
    for f in FLIPS:
        lit, ter = RD.disenar_registro(plan.bits, ops, plan.controls, f).coste
        out.append((f, lit, ter))
    return tuple(out)


# -- los números ------------------------------------------------------------------------------
def values(code: str) -> tuple[str, str, str]:
    """Sin signo, en complemento a 2 y en hexadecimal."""
    n, v = len(code), int(code, 2)
    return str(v), str(v - (1 << n) if code[0] == "1" else v).replace("-", "−"), format(v, f"0{(n + 3) // 4}X")


def meaning(t: Turn, plan: Plan) -> str:
    """Lo que ha pasado, dicho con números cuando desplazar es multiplicar o dividir: entran ceros, o se repite el signo."""
    a, b, n = int(t.before, 2), int(t.after, 2), len(t.before)
    if t.clear:
        return "Se borra sin esperar al reloj."
    if t.op == "izquierda" and t.left == "0" and not plan.left.strip():
        return f"{a} × 2 = {2 * a}" + ("." if b == 2 * a else f", que no cabe en {n} bits: queda {b}.")
    if t.op == "derecha" and t.right == "0" and not plan.right.strip():
        return f"{a} ÷ 2 = {b}" + (" y sobra 1." if a % 2 else ".")
    if t.op == "derecha" and plan.right.strip() == f"Q{n - 1}":
        s = [int(x, 2) - (1 << n) for x in (t.before, t.after)]
        return f"Con signo, {s[0]} ÷ 2 = {s[1]}".replace("-", "−") + (", redondeando hacia abajo." if a % 2 else ".")
    return {"cargar": f"Entra {t.word} de golpe.", "conservar": "No cambia.", "complementar": "Cada bit, al revés."}.get(t.op, "")


# -- preparar ciclos --------------------------------------------------------------------------
def feed(plan: Plan, text: str, side: str) -> tuple[Step, ...]:
    """Los ciclos que meten un dato bit a bit: por la derecha entra antes el de menos peso; por la izquierda, el de más."""
    op = "derecha" if side == "right" else "izquierda"
    comb = next((c for c in plan.combs() if plan.op(c) == op), None)
    if comb is None:
        raise ValidationError(f"Este registro no desplaza {'a la derecha' if side == 'right' else 'a la izquierda'}.")
    if plan.right.strip() if side == "right" else plan.left.strip():
        raise ValidationError("La entrada en serie está realimentada: no se puede meter nada de fuera.")
    data = word(text, plan.bits, "Dato")
    return tuple(Step(comb, right=b) if side == "right" else Step(comb, left=b) for b in (reversed(data) if side == "right" else data))


def text(plan: Plan, design: RD.DisenoRegistro) -> str:
    """El registro como texto del logigrama, con el valor inicial en los biestables."""
    start = word(plan.start, plan.bits, "Valor inicial")
    lines = []
    for k in range(plan.bits - 1, -1, -1):
        pins = [_said(design.ecuaciones[f]) for f, _p, kk in design.funciones if kk == k]
        lines.append(f"Q{k} = {plan.flip}({', '.join(pins)}, CLK{', ini=1' if start[plan.bits - 1 - k] == '1' else ''})")
    used = design.entradas_usadas()
    return "\n".join([*lines, *(f"{x} = {e}" for x, e in (("R", plan.right), ("L", plan.left)) if e.strip() and x in used)])


def _said(e) -> str:
    return re.sub(r"([A-Z]\d*'?|\))(?=[A-Z(])", r"\1·", to_text(e))


def equations(s: Study) -> list[tuple[str, str]]:
    return [(f, _said(s.design.ecuaciones[f])) for f, _p, _k in s.design.funciones]


def drawn(s: Study):
    return from_text(text(s.plan, s.design))


# -- lo que se dibuja -------------------------------------------------------------------------
def moves(t: Turn) -> dict:
    """El registro antes y después del flanco, y de dónde viene cada bit."""
    n = len(t.before)
    names = [f"Q{k}" for k in range(n - 1, -1, -1)]
    src = {"conservar": lambda i: i, "complementar": lambda i: i, "derecha": lambda i: i - 1, "izquierda": lambda i: i + 1, "rotar_derecha": lambda i: (i - 1) % n, "rotar_izquierda": lambda i: (i + 1) % n}.get(t.op)
    links = [[src(i), i] for i in range(n)] if src else []
    return {"names": names, "before": list(t.before), "after": list(t.after), "links": [x for x in links if 0 <= x[0] < n], "flip": t.op == "complementar",
            "left": f"R = {t.right}" if t.op == "derecha" else "", "right": f"L = {t.left}" if t.op == "izquierda" else "",
            "gone": n - 1 if t.op == "derecha" else 0 if t.op == "izquierda" else -1, "top": list(t.word) if t.word else [], "set": "Borrado" if t.clear else {"borrar": "Todo a 0", "poner": "Todo a 1"}.get(t.op, "")}


def waves(s: Study) -> dict:
    """Un ciclo por paso. El registro cambia en el flanco de subida, a mitad de cada ciclo."""
    p, turns = s.plan, s.turns
    n = len(turns)
    if not n:
        return {}

    def runs(vals: list[str], off: float = 0.0, first: str | None = None) -> list[list]:
        out: list[list] = [[0, off, first]] if first is not None else []
        for k, v in enumerate(vals):
            a, b = k + off, min(n, k + 1 + off)
            if out and out[-1][2] == v:
                out[-1][1] = b
            else:
                out.append([a, b, v])
        return out
    rows = [{"name": "CLK", "tone": "dim", "bus": False, "runs": [x for k in range(n) for x in ([k, k + 0.5, "0"], [k + 0.5, k + 1, "1"])]}]
    for j, c in enumerate(p.controls):
        rows.append({"name": c, "tone": "dim", "bus": False, "runs": runs([st.comb[j] for st in p.steps])})
    used = s.design.entradas_usadas()
    if "R" in used:
        rows.append({"name": "R", "tone": "input", "bus": False, "runs": runs([t.right for t in turns])})
    if "L" in used:
        rows.append({"name": "L", "tone": "input", "bus": False, "runs": runs([t.left for t in turns])})
    if any(t.word for t in turns):
        rows.append({"name": "I", "tone": "input", "bus": True, "runs": runs([t.word or "—" for t in turns])})
    if any(t.clear for t in turns):
        rows.append({"name": "Borrado", "tone": "dim", "bus": False, "runs": runs([str(int(t.clear)) for t in turns])})
    when = lambda row: [[a if k == 0 else a, b, v] for k, (a, b, v) in enumerate(row)]  # noqa: E731
    rows.append({"name": "Q", "tone": "output", "bus": True, "runs": when(_held([t.after for t in turns], turns, turns[0].before, n))})
    for i in range(p.bits):
        rows.append({"name": f"Q{p.bits - 1 - i}", "tone": "output", "bus": False, "runs": _held([t.after[i] for t in turns], turns, turns[0].before[i], n)})
    return {"rows": rows, "start": 0, "end": n, "step": 1, "total": n, "lines": [k + 0.5 for k in range(n)], "ticks": [[k + 0.5, str(k + 1)] for k in range(n) if n <= 16 or k % 4 == 3], "marks": []}


def _held(vals: list[str], turns, first: str, n: int) -> list[list]:
    """El valor cambia con el flanco; con el borrado, en cuanto se activa."""
    out: list[list] = [[0, 0, first]]
    for k, v in enumerate(vals):
        at = k if turns[k].clear else k + 0.5
        if v != out[-1][2]:
            out[-1][1] = at
            out.append([at, at, v])
    out[-1][1] = n
    return [r for r in out if r[1] > r[0]]


# -- ejemplos ---------------------------------------------------------------------------------
def _hold(comb: str, times: int, **kw) -> tuple[Step, ...]:
    return tuple(Step(comb, **kw) for _ in range(times))


EXAMPLES = (
    ("Universal", Plan(4, ("conservar", "derecha", "izquierda", "cargar"), start="0000", steps=(Step("11", word="0110"), Step("10"), Step("00"), Step("01"), Step("01", right="1"), Step("01")))),
    ("Guardar un dato", Plan(4, ("conservar", "cargar"), start="0000", steps=(Step("1", word="1010"), Step("0"), Step("0"), Step("1", word="0111"), Step("0")))),
    ("De serie a paralelo", Plan(4, ("derecha",), start="0000", steps=(Step("", "1"), Step("", "1"), Step("", "0"), Step("", "1")))),
    ("De paralelo a serie", Plan(4, ("derecha", "cargar"), start="0000", steps=(Step("1", word="1011"), *_hold("0", 4)))),
    ("Contador en anillo", Plan(4, ("rotar_derecha",), start="1000", steps=_hold("", 5))),
    ("Contador Johnson", Plan(4, ("derecha",), right="Q0'", start="0000", steps=_hold("", 9))),
    ("Números al azar (LFSR)", Plan(4, ("derecha",), right="Q1 ⊕ Q0", start="1000", steps=_hold("", 16))),
    ("Dividir con signo", Plan(6, ("derecha", "cargar"), right="Q5", start="000000", steps=(Step("1", word="101100"), *_hold("0", 3)))),
)


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("after", "Qué queda guardado"), ("order", "En qué orden entran"), ("equation", "La ecuación de un bit"), ("cycle", "Cuándo se repite"), ("number", "Desplazar es multiplicar"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    plan: Plan
    answer: str
    steps: tuple[str, ...]
    traps: tuple[tuple[str, str], ...]


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"registers-{kind}-{seed}")
    t = {"after": _after, "order": _order, "equation": _equation, "cycle": _cycle, "number": _number}[kind](r)
    seen, traps = {t.answer}, []
    for v, why in t.traps:
        if v not in seen and not (kind == "equation" and any(same(v, x) for x in seen)):
            seen.add(v)
            traps.append((v, why))
    return Task(t.kind, t.text, t.given, t.plan, t.answer, t.steps, tuple(traps))


def _code(r: random.Random, n: int) -> str:
    return format(r.randrange(1, (1 << n) - 1), f"0{n}b")


def _after(r) -> Task:
    n = r.choice((4, 4, 5))
    right = r.random() < 0.5
    op = "derecha" if right else "izquierda"
    start, bits = _code(r, n), r.choice(("01", "10", "001", "010", "011", "100", "101", "110"))
    plan = Plan(n, (op,), start=start, steps=tuple(Step("", right=b) if right else Step("", left=b) for b in bits))
    s = study(plan)
    k = len(bits)
    other = bits[::-1] + start[:n - k] if not right else start[k:] + bits
    less = s.turns[-2].after
    flat = bits + start[:n - k] if right else start[k:] + bits[::-1]
    return Task("after", f"Un registro de {n} bits guarda {start} (Q{n - 1} … Q0) y desplaza hacia {'Q0' if right else f'Q{n - 1}'}. Por {'R' if right else 'L'} entran, uno en cada ciclo, {', '.join(bits)}. ¿Qué guarda al final?", (), plan, s.turns[-1].after,
                tuple(f"Ciclo {i}: {t.before} → {t.after}" for i, t in enumerate(s.turns, 1)),
                ((other, f"Has desplazado hacia el otro lado. Hacia {'Q0 es hacia la derecha' if right else f'Q{n - 1} es hacia la izquierda'}."), (flat, "El primero que entra es el que más avanza: el último se queda en la orilla."), (less, "Falta un ciclo."), (start, "Cada flanco mueve todos los bits un sitio.")))


def _order(r) -> Task:
    n = r.choice((4, 4, 5))
    right = r.random() < 0.5
    while (want := _code(r, n)) == want[::-1]:
        pass
    plan = Plan(n, ("derecha" if right else "izquierda",), start="0" * n)
    plan.steps = feed(plan, want, "right" if right else "left")
    sent = "".join(s.right if right else s.left for s in plan.steps)
    return Task("order", f"Un registro de {n} bits desplaza hacia {'Q0; los bits entran por Q' + str(n - 1) if right else f'Q{n - 1}; los bits entran por Q0'}. ¿En qué orden hay que meter los bits para que acabe guardando {want} (Q{n - 1} … Q0)? Escribe antes el primero que entra.", (), plan, sent,
                (f"El primero que entra acaba en {'Q0' if right else f'Q{n - 1}'}, el más lejano.", f"Así que se empieza por {'el de menos peso' if right else 'el de más peso'}: {', '.join(sent)}."), ((sent[::-1], "Al revés: el primero que entra acaba en el otro extremo."),))


_SMALL = {"conservar": "guarda", "cargar": "carga I", "derecha": "desplaza hacia Q0 (entra R)", "izquierda": "desplaza hacia el de más peso (entra L)", "borrar": "se pone a 0", "poner": "se pone a 1", "complementar": "invierte cada bit", "rotar_derecha": "gira hacia Q0", "rotar_izquierda": "gira hacia el de más peso"}


def _equation(r) -> Task:
    two = r.random() < 0.6
    n = 4
    ops = tuple(r.sample(("conservar", "cargar", "derecha", "izquierda", "complementar", "borrar", "poner"), 4)) if two else tuple(r.sample(("conservar", "cargar", "derecha", "izquierda", "complementar"), 2))
    k = r.choice((1, 2)) if r.random() < 0.7 else r.choice((0, 3))
    plan = Plan(n, ops, start="0000", steps=())
    s = study(plan)
    answer = _said(s.design.ecuaciones[f"D{k}"])
    c = plan.controls

    def built(table: tuple[str, ...], flip_sides: bool = False) -> str:
        def one(op: str) -> str:
            up, down = ("R" if k == n - 1 else f"Q{k + 1}"), ("L" if k == 0 else f"Q{k - 1}")
            if flip_sides:
                up, down = down, up
            return {"conservar": f"Q{k}", "complementar": f"Q{k}'", "cargar": f"I{k}", "derecha": up, "izquierda": down, "borrar": "0", "poner": "1"}[op]
        parts = []
        for comb, op in zip(plan.combs(), table, strict=True):
            v = one(op)
            if v != "0":
                gate = "·".join(x + ("" if b == "1" else "'") for x, b in zip(c, comb, strict=True))
                parts.append(gate if v == "1" else f"{gate}·{v}")
        return " + ".join(parts) or "0"
    line = built(ops)
    turned = tuple(reversed(ops)) if not two else (ops[0], ops[2], ops[1], ops[3])
    return Task("equation", f"Registro de 4 bits con biestables D. ¿Cuál es la ecuación de D{k}? Vale cualquier forma equivalente.", tuple(f"{' '.join(c)} = {comb}: {_SMALL[op]}" for comb, op in zip(plan.combs(), ops, strict=True)), plan, answer,
                (f"Cada operación pone su dato cuando le toca: D{k} = {line}", f"Simplificada: D{k} = {answer}"),
                ((built(ops, True), "Has cogido el vecino del otro lado."), (built(turned), "Has cambiado dos combinaciones de control entre sí."), (f"Q{k}", "Eso es solo guardar.")))


def _cycle(r) -> Task:
    n = r.choice((3, 4, 5))
    kind = r.choice(("ring", "johnson", "lfsr", "lfsr"))
    if kind == "ring":
        start = "1" + "0" * (n - 1)
        plan, said = Plan(n, ("rotar_derecha",), start=start), "Q0 vuelve a entrar por el otro extremo"
    elif kind == "johnson":
        plan, said = Plan(n, ("derecha",), right="Q0'", start="0" * n), f"Q0 vuelve a entrar negado por Q{n - 1}"
    else:
        tap = r.randint(1, n - 1)
        plan, said = Plan(n, ("derecha",), right=f"Q{tap} ⊕ Q0", start="1" + "0" * (n - 1)), f"por Q{n - 1} entra Q{tap} XOR Q0"
    plan.steps = _hold("", 1)
    loop = study(plan).loops[0]
    return Task("cycle", f"Un registro de {n} bits desplaza hacia Q0, y {said}. Empieza en {plan.start} (Q{n - 1} … Q0). ¿Cada cuántos ciclos vuelve a ese valor?", (), plan, str(len(loop.cycle)),
                (" → ".join([*loop.cycle, loop.cycle[0]]), f"Son {len(loop.cycle)} ciclos."),
                ((str(2 ** n), "Eso son todos los valores posibles, y no pasa por todos."), (str(2 ** n - 1), "Eso es lo más que puede dar. Con esta realimentación no llega: escríbelos uno a uno."), (str(n), "Al dar la primera vuelta los bits no están como al principio."), (str(2 * n), "Eso sería si entrara Q0 negado.")))


def _number(r) -> Task:
    n = r.choice((5, 6))
    left = r.random() < 0.6
    k = r.randint(1, 2)
    signed = not left and r.random() < 0.5
    v = r.randrange(1 << (n - 1), 1 << n) if signed or r.random() < 0.6 else r.randrange(3, 1 << (n - 1))
    code = format(v, f"0{n}b")
    plan = Plan(n, ("izquierda" if left else "derecha",), right=f"Q{n - 1}" if signed else "", start=code, steps=_hold("", k))
    s = study(plan)
    end = s.turns[-1].after
    show = values(end)[1 if signed else 0]
    base = values(code)[1 if signed else 0]
    if left:
        traps = ((str(v << k), f"No cabe en {n} bits: lo que sale por la izquierda se pierde."), (str(v >> k), "Hacia el bit de más peso se multiplica."))
    elif signed:
        traps = ((str(int(end, 2)), "El número va con signo: el primer bit vale negativo."), (str(v >> k), "El signo se conserva: por la izquierda entra otra vez el bit de signo."), (str(-(-int(base.replace("−", "-")) // (1 << k))).replace("-", "−"), "Desplazar redondea hacia abajo, no hacia el cero."))
    else:
        traps = ((str((v << k) % (1 << n)), "Hacia Q0 se divide."), (str(-(-v // (1 << k))), "Lo que sale por la derecha se pierde: redondea hacia abajo."))
    what = f"en complemento a 2, y por Q{n - 1} vuelve a entrar Q{n - 1}" if signed else "sin signo, y entran ceros"
    return Task("number", f"Un registro de {n} bits guarda {code} ({base}, {what}). Se desplaza {k} {'vez' if k == 1 else 'veces'} hacia {f'Q{n - 1}' if left else 'Q0'}. ¿Qué número queda, en decimal?", (), plan, show,
                (*(f"{t.before} → {t.after}" for t in s.turns), f"{end} es {show}."), traps)


def same(a: str, b: str) -> bool:
    x, y = parse_expr(a), parse_expr(b)
    names = sorted({*variables(x), *variables(y)})
    if len(names) > 12:
        raise ValidationError("Hay demasiadas variables para comprobarlo.")
    return all(evaluate(x, env) == evaluate(y, env) for bits in itertools.product((0, 1), repeat=len(names)) for env in [dict(zip(names, bits, strict=True))])


def judge(text: str, t: Task) -> tuple[bool, str]:
    if not text.strip():
        raise ValidationError("Escribe tu respuesta.")
    if t.kind == "equation":
        mine = text.split("=", 1)[-1]
        allowed = {*t.plan.controls, "R", "L", *(f"{x}{k}" for x in "QI" for k in range(t.plan.bits))}
        odd = [v for v in variables(parse_expr(mine)) if v not in allowed]
        if odd:
            raise ValidationError(f"{odd[0]} no es una señal de este registro.")
        if same(mine, t.answer):
            return True, "Correcto."
        return False, next((why for v, why in t.traps if same(mine, v)), "No es equivalente.")
    mine = re.sub(r"[\s,]+", "", text).replace("-", "−")
    if t.kind in ("after", "order") and not re.fullmatch(rf"[01]{{{t.plan.bits}}}", mine):
        raise ValidationError(f"Escribe {t.plan.bits} bits.")
    if t.kind in ("cycle", "number") and not re.fullmatch(r"−?\d+", mine):
        raise ValidationError("Escribe un número entero.")
    if mine == t.answer:
        return True, "Correcto."
    return False, next((why for v, why in t.traps if v.replace("-", "−") == mine), "No es eso.")


__all__ = ["BITS", "CONTROLS", "EXAMPLES", "FLIPS", "MAX_STEPS", "OPS", "TASKS", "Loop", "Plan", "Step", "Study", "Task", "Turn", "drawn", "equations", "failure", "feed", "judge", "meaning", "moves", "same", "study", "task", "text", "values", "waves", "word"]
