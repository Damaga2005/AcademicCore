# SPDX-License-Identifier: MIT
"""Ejercicios del procesador educativo (UI-11): seguir un programa, pasar a binario y al revés, y escribir programas.

Los programas que se escriben se corrigen ejecutándolos con datos fijos y al azar: acertarlos todos no demuestra que valgan para cualquiera,
y así se dice."""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application import logic_cpu as C
from academic_core.domain.digital import cpu_educativa as K
from academic_core.errors import ValidationError

TASKS = (("follow", "Seguir un programa"), ("encode", "Pasar a binario"), ("decode", "Leer una palabra"), ("write", "Escribir un programa"))


@dataclass(frozen=True)
class Goal:
    """Un programa que se pide: con estos datos en memoria, esto en R0."""

    text: str
    cells: Callable[[random.Random], dict[int, int]]
    want: Callable[[dict[int, int]], int]
    fixed: tuple[dict[int, int], ...]
    solution: str


def _two(top: int = 300) -> Callable[[random.Random], dict[int, int]]:
    return lambda r: {16: r.randrange(top), 17: r.randrange(top)}


GOALS = (
    Goal("Deja en R0 la suma de las celdas 16 y 17.", _two(), lambda m: m[16] + m[17], ({16: 0, 17: 0}, {16: 5, 17: 8}), "LD R0, 16\nLD R1, 17\nADD R0, R1\nHALT"),
    Goal("Deja en R0 el triple de la celda 16.", lambda r: {16: r.randrange(9000)}, lambda m: 3 * m[16], ({16: 0}, {16: 7}), "LD R0, 16\nLD R1, 16\nADD R0, R1\nADD R0, R1\nHALT"),
    Goal("Deja en R0 el mayor de las celdas 16 y 17.", _two(), lambda m: max(m[16], m[17]), ({16: 4, 17: 4}, {16: 9, 17: 2}, {16: 2, 17: 9}, {16: 0, 17: 1}), "LD R0, 16\nLD R1, 17\nMOV R2, R0\nSUB R2, R1\nJC otro\nHALT\notro: MOV R0, R1\nHALT"),
    Goal("Deja en R0 la diferencia entre las celdas 16 y 17, siempre positiva.", _two(), lambda m: abs(m[16] - m[17]), ({16: 4, 17: 4}, {16: 9, 17: 2}, {16: 2, 17: 9}), "LD R0, 16\nLD R1, 17\nSUB R0, R1\nJC al\nHALT\nal: LD R0, 16\nSUB R1, R0\nMOV R0, R1\nHALT"),
    Goal("Deja en R0 el producto de las celdas 16 y 17. Pueden valer 0.", lambda r: {16: r.randrange(40), 17: r.randrange(40)}, lambda m: m[16] * m[17], ({16: 0, 17: 5}, {16: 5, 17: 0}, {16: 6, 17: 7}), C.EXAMPLES[1][1].split("\n", 2)[2]),
    Goal("Deja en R0 la suma de las celdas 16 a 21.", lambda r: {k: r.randrange(900) for k in range(16, 22)}, lambda m: sum(m.values()), (dict.fromkeys(range(16, 22), 1), dict(zip(range(16, 22), range(6), strict=True))), "LDI R0, 0\nLDI R1, 16\nLDI R2, 6\nb: LDX R3, R1\nADD R0, R3\nLDI R3, 1\nADD R1, R3\nSUB R2, R3\nJNZ b\nHALT"),
    Goal("Deja en R0 un 1 si la celda 16 es impar, y un 0 si es par.", lambda r: {16: r.randrange(65536)}, lambda m: m[16] % 2, ({16: 0}, {16: 1}, {16: 6}), "LD R0, 16\nLDI R1, 1\nAND R0, R1\nHALT"),
    Goal("Deja en R0 cuántos unos tiene la celda 16 en binario.", lambda r: {16: r.randrange(65536)}, lambda m: m[16].bit_count(), ({16: 0}, {16: 1}, {16: 65535}), C.EXAMPLES[4][1].split("\n", 2)[2]),
    Goal("Deja en R0 la celda 16 dividida entre 4, sin decimales.", lambda r: {16: r.randrange(65536)}, lambda m: m[16] // 4, ({16: 3}, {16: 100}), "LD R0, 16\nSHR R0\nSHR R0\nHALT"),
)


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    steps: tuple[str, ...]
    traps: tuple[tuple[str, str], ...]
    goal: Goal | None = None


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"cpu-{kind}-{seed}")
    while True:
        t = {"follow": _follow, "encode": _encode, "decode": _decode, "write": lambda _r: _write(seed)}[kind](r)
        if t is not None:
            seen, good = {t.answer}, []
            for v, why in t.traps:
                if v not in seen:
                    seen.add(v)
                    good.append((v, why))
            return Task(t.kind, t.text, t.given, t.answer, t.steps, tuple(good), t.goal)


def _write(seed: int) -> Task:
    g = GOALS[seed % len(GOALS)]
    return Task("write", g.text + " Acaba con HALT.", (), "", tuple(g.solution.splitlines()), (), g)


def _follow(r: random.Random) -> Task | None:
    a, b, n = r.randint(2, 20), r.randint(2, 20), r.randint(2, 5)
    text = r.choice((
        [f"LDI R0, {a}", f"LDI R1, {b}", "MOV R2, R0", "ADD R0, R1", "SUB R2, R1", "JC fin", "ADD R0, R2", "fin: HALT"],
        [f"LDI R0, {a}", f"LDI R1, {n}", "LDI R2, 1", "bucle: SHL R0", "SUB R1, R2", "JNZ bucle", "HALT"],
        ["LDI R0, 0", f"LDI R1, {n}", "LDI R2, 1", "bucle: ADD R0, R1", "SUB R1, R2", "JNZ bucle", "HALT"],
        [f"LDI R0, {a}", "CALL f", "CALL f", "HALT", f"f: LDI R1, {b}", "ADD R0, R1", "RET"],
        [f"LDI R0, {a}", f"LDI R1, {b}", "XOR R0, R1", "SHR R0", "JZ fin", "ADD R0, R1", "fin: HALT"],
        [f"LDI R0, {a}", "ST R0, 40", "SHL R0", "LD R1, 40", "SUB R1, R0", "JZ fin", "ADD R0, R0", "fin: HALT"],
    ))
    p = C.read("\n".join(text))
    run = C.run(p)
    hist = [s.after[0] for s in run.steps]
    # como si ningún salto saltara: de arriba abajo, una vez
    line = [x for x in text if x.split(": ")[-1].split()[0] not in ("JMP", "JZ", "JNZ", "JC", "CALL", "RET")]
    straight = C.run(C.read("\n".join(x for x in line if "HALT" not in x) + "\nHALT")).regs[0]
    changes = [v for k, v in enumerate(hist) if k == 0 or v != hist[k - 1]]
    steps = tuple(f"{s.code}: {C.told(s)}" for s in run.steps)
    return Task("follow", "¿Cuánto vale R0 cuando se para este programa? En decimal.", tuple(text), str(run.regs[0]), steps, ((str(straight), "Eso sale leyendo el programa de arriba abajo una sola vez. Mira a dónde llevan los saltos."), *(((str(changes[-2]), "Te falta el último cambio de R0."),) if len(changes) > 1 else ()), (str(run.regs[1]), "Ese es R1.")))


def _one(r: random.Random) -> str:
    name = r.choice([n for n in C.ISA if n not in ("NOP", "HALT", "RET")])
    d, s = r.sample(range(4), 2)
    return f"{name} " + {"r": f"R{d}", "rr": f"R{d}, R{s}", "ri": f"R{d}, {r.randint(3, 200)}", "i": f"{r.randint(3, 200)}"}[C.ISA[name][0]]


def _bits(code: str) -> str:
    return format(K.ensamblar(code)[0], "016b")


def _fields(code: str) -> tuple[str, ...]:
    b = _bits(code)
    return f"Operación: {b[:4]}", f"Rd: {b[4:6]}", f"Rs: {b[6:8]}", f"Número: {b[8:]}, {int(b[8:], 2)}", f"Todo junto: {C.split(int(b, 2))}, que es 0x{int(b, 2):04X}."


FORMAT = "4 bits de operación, 2 de Rd, 2 de Rs y 8 de número. Lo que no se usa va a 0."
SPECIAL = "JNZ y JC son operación 0000 con Rd = 01 y 10. LDX, STX y MOV son operación 1111 con número 2, 3 y 4."


def _encode(r: random.Random) -> Task:
    code = _one(r)
    b = _bits(code)
    traps = [(b[:4] + b[6:8] + b[4:6] + b[8:], "Rd va antes que Rs: el primero que se escribe es el que cambia."), (b[:4] + "00" + b[6:], "Te falta Rd, en los bits 11 y 10."), (b[:6] + "00" + b[8:], "Te falta Rs, en los bits 9 y 8.")]
    name = code.split()[0]
    return Task("encode", f"Escribe en binario, con 16 bits, la palabra de {code}. Operación {b[:4]}.", (FORMAT, *((SPECIAL,) if name in ("JNZ", "JC", "LDX", "STX", "MOV") else ())), b, _fields(code), tuple(traps))


def _decode(r: random.Random) -> Task:
    code = _one(r)
    b = _bits(code)
    names = "; ".join(f"{n} {op:04b}" for n, op in K.OPCODES.items() if n not in ("NOP", "HALT"))
    parts = code.replace(",", "").split()
    traps = [(f"{parts[0]} {parts[2]}, {parts[1]}", "Están cambiados: el primero es Rd, en los bits 11 y 10.")] if C.ISA[parts[0]][0] == "rr" else []
    return Task("decode", f"¿Qué instrucción es {C.split(int(b, 2))}? El número, en decimal.", (names + ".", SPECIAL), code, _fields(code), tuple(traps))


def judge(text: str, t: Task) -> tuple[bool, str]:
    if t.goal is not None:
        return _grade(text, t.goal)
    said = " ".join(text.replace(",", " , ").upper().split()).replace(" ,", ",")
    if not said:
        raise ValidationError("Escribe tu respuesta.")
    if t.kind == "encode":
        said = said.replace(" ", "").replace("_", "")
        said = format(int(said, 16), "016b") if re.fullmatch(r"0X[0-9A-F]{1,4}", said) else said
        if not re.fullmatch("[01]{16}", said):
            raise ValidationError("Van 16 ceros y unos, o cuatro cifras hexadecimales con 0x.")
    elif t.kind == "decode":
        p = C.read(said)
        said = K.desensamblar(p.words[:1])[0]
    else:
        said = str(C.number(said, "Tu respuesta", 65535))
    return (True, "Correcto.") if said == t.answer else (False, next((why for v, why in t.traps if v == said), "No es eso."))


def _grade(text: str, g: Goal) -> tuple[bool, str]:
    p = C.read(text)
    r = random.Random(17)
    cases = [*g.fixed, *(g.cells(r) for _ in range(30))]
    for m in cases:
        got = C.run(C.Program(p.words, p.lines, p.said, p.labels, {}), m)
        told = ", ".join(f"M[{k}] = {v}" for k, v in m.items())
        if got.end == "cut":
            return False, f"Con {told} no se para en {C.MAX_STEPS} instrucciones."
        if got.regs[0] != g.want(m):
            return False, f"Con {told} deja R0 = {got.regs[0]} y tenía que ser {g.want(m)}."
        if got.end == "out":
            return False, "Da lo que se pide, pero se sale del programa: falta HALT."
    return True, f"Correcto en los {len(cases)} casos probados, con {len(p.words)} instrucciones."


__all__ = ["GOALS", "Goal", "TASKS", "Task", "judge", "task"]
