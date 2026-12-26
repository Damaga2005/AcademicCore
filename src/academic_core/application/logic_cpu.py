# SPDX-License-Identifier: MIT
"""El procesador educativo (UI-11): el programa línea a línea, lo que hace cada instrucción y la práctica.

Ensambla y ejecuta ``domain.digital.cpu_educativa``; cada ejecución se repite con el otro intérprete del motor y, si no coinciden, no se enseña."""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.digital import cpu_educativa as K
from academic_core.errors import ValidationError

MAX_STEPS, MAX_LINES = 2000, 256
_NONE, _R, _RR, _RI, _I = "", "r", "rr", "ri", "i"
# nombre → (operandos, qué hace, banderas que cambia)
ISA = {
    "LDI": (_RI, "Rd ← n", "Z, y C = 0"), "MOV": (_RR, "Rd ← Rs", ""), "LD": (_RI, "Rd ← M[n]", "Z"), "ST": (_RI, "M[n] ← Rd", ""), "LDX": (_RR, "Rd ← M[Rs]", "Z"), "STX": (_RR, "M[Rs] ← Rd", ""),
    "ADD": (_RR, "Rd ← Rd + Rs", "Z y C (acarreo)"), "SUB": (_RR, "Rd ← Rd − Rs", "Z y C (1 si Rd < Rs)"), "AND": (_RR, "Rd ← Rd and Rs", "Z, y C = 0"), "OR": (_RR, "Rd ← Rd or Rs", "Z, y C = 0"), "XOR": (_RR, "Rd ← Rd xor Rs", "Z, y C = 0"),
    "NOT": (_R, "Rd ← not Rd", "Z, y C = 0"), "SHL": (_R, "Rd ← Rd · 2", "Z y C (el bit que sale)"), "SHR": (_R, "Rd ← Rd / 2", "Z y C (el bit que sale)"),
    "JMP": (_I, "PC ← n", ""), "JZ": (_I, "si Z = 1, PC ← n", ""), "JNZ": (_I, "si Z = 0, PC ← n", ""), "JC": (_I, "si C = 1, PC ← n", ""), "CALL": (_I, "M[SP] ← PC, SP ← SP − 1, PC ← n", ""), "RET": (_NONE, "SP ← SP + 1, PC ← M[SP]", ""), "NOP": (_NONE, "nada", ""), "HALT": (_NONE, "se para", ""),
}
_FORM = {_NONE: "", _R: " R0", _RR: " R0, R1", _RI: " R0, 5", _I: " etiqueta"}


@dataclass(frozen=True)
class Program:
    words: tuple[int, ...]
    lines: tuple[int, ...]                                  # línea del texto de cada instrucción, desde 1
    said: tuple[str, ...]                                   # la instrucción como se escribió
    labels: dict[str, int]
    cells: dict[int, int]                                   # lo que se pone en memoria antes de empezar


def number(text: str, where: str, top: int = 255) -> int:
    t = text.strip().lower()
    try:
        v = int(t, 0) if t[:2] in ("0x", "0b") else int(t)
    except ValueError as exc:
        raise ValidationError(f"{where}: «{text.strip()[:16]}» no es un número ni una etiqueta del programa.") from exc
    if not 0 <= v <= top:
        raise ValidationError(f"{where}: {text.strip()} tiene que estar entre 0 y {top}.")
    return v


def read(text: str) -> Program:
    found: list[tuple[int, str]] = []
    labels: dict[str, int] = {}
    cells: dict[int, int] = {}
    for k, raw in enumerate(text.splitlines(), 1):
        line, where = raw.split(";")[0].strip(), f"Línea {k}"
        if not line:
            continue
        data = re.match(r"M\s*\[([^\]]*)\]\s*=(.*)", line, re.I)
        if data:
            at = number(data[1], where)
            for i, x in enumerate(x for x in re.split(r"[\s,]+", data[2].strip()) if x):
                if at + i > 255:
                    raise ValidationError(f"{where}: la memoria acaba en 255.")
                cells[at + i] = number(x, where, 65535)
            continue
        while ":" in line:
            name, _c, line = (x.strip() for x in line.partition(":"))
            if not re.fullmatch(r"[A-Za-z_]\w*", name) or name.upper() in ISA or re.fullmatch(r"[Rr][0-3]", name):
                raise ValidationError(f"{where}: «{name[:16]}» no vale como etiqueta.")
            if name in labels:
                raise ValidationError(f"{where}: la etiqueta {name} ya está puesta.")
            labels[name] = len(found)
        if line:
            found.append((k, line))
    if not found:
        raise ValidationError("Escribe alguna instrucción. Por ejemplo: LDI R0, 5.")
    if len(found) > MAX_LINES:
        raise ValidationError(f"Caben {MAX_LINES} instrucciones.")
    clean = []
    for k, line in found:
        where = f"Línea {k}"
        name, *ops = line.replace(",", " ").split()
        name = name.upper()
        if name not in ISA:
            raise ValidationError(f"{where}: no existe la instrucción {name[:16]}.")
        form = ISA[name][0]
        if len(ops) != len(form):
            raise ValidationError(f"{where}: {name} se escribe {name}{_FORM[form]}.")
        done = []
        for what, op in zip(form, ops, strict=True):
            if what == "r":
                if not re.fullmatch(r"[Rr][0-3]", op):
                    raise ValidationError(f"{where}: ahí va un registro, de R0 a R3, y pone «{op[:16]}».")
                done.append(op.upper())
            else:
                done.append(str(labels[op] if op in labels else number(op, where)))
        clean.append(f"{name} {', '.join(done)}".strip())
    return Program(K.ensamblar("\n".join(clean)), tuple(k for k, _x in found), tuple(x for _k, x in found), labels, cells)


@dataclass(frozen=True)
class Step:
    pc: int
    word: int
    code: str                                               # sin etiquetas
    before: tuple[int, int, int, int]
    after: tuple[int, int, int, int]
    flags: tuple[int, int]                                  # Z y C, después
    was: tuple[int, int]
    sp: int
    wrote: tuple[int, int] | None                           # celda de memoria y lo que se le pone
    seen: tuple[int, int] | None                            # celda leída
    to: int


@dataclass(frozen=True)
class Run:
    steps: tuple[Step, ...]
    regs: tuple[int, int, int, int]
    cells: dict[int, int]                                   # las que no valen 0, al final
    end: str                                                # "halt", "out" (se sale del programa) o "cut"


def run(p: Program, cells: dict[int, int] | None = None) -> Run:
    start = p.cells | (cells or {})
    got = K.ejecutar_cpu(p.words, start, max_ciclos=MAX_STEPS)
    if (got.regs_final, got.memoria_final) != K.interpretar_isa_referencia(p.words, start, max_ciclos=MAX_STEPS):
        raise ValidationError("Los dos intérpretes no dan lo mismo con este programa, así que no se enseña el resultado.")
    names = K.desensamblar(p.words)
    mem = {k & 255: v for k, v in start.items()}
    regs, flags, sp, steps = (0, 0, 0, 0), (0, 0), 255, []
    for i, t in enumerate(got.traza):
        name, *ops = names[t.pc].replace(",", " ").split()
        rd = int(ops[0][1]) if ops and ops[0][0] == "R" else 0
        cell = regs[int(ops[1][1])] & 255 if name in ("LDX", "STX") else int(ops[-1]) if name in ("LD", "ST") else sp if name == "CALL" else t.sp if name == "RET" else None
        wrote = (cell, (t.pc + 1) & 255 if name == "CALL" else regs[rd]) if name in ("ST", "STX", "CALL") else None
        seen = (cell, mem.get(cell, 0)) if name in ("LD", "LDX", "RET") else None
        if wrote:
            mem[wrote[0]] = wrote[1]
        to = got.traza[i + 1].pc if i + 1 < len(got.traza) else t.pc if t.detenida else _next(name, ops, t, flags, seen)
        steps.append(Step(t.pc, t.ir, names[t.pc], regs, t.regs, (t.flag_z, t.flag_c), flags, t.sp, wrote, seen, to))
        regs, flags, sp = t.regs, (t.flag_z, t.flag_c), t.sp
    end = "cut" if not got.detenida else "halt" if got.traza and got.traza[-1].detenida else "out"
    return Run(tuple(steps), got.regs_final, dict(got.memoria_final), end)


def _next(name: str, ops: list[str], t: K.EstadoCicloCPU, flags: tuple[int, int], seen: tuple[int, int] | None) -> int:
    jumps = name in ("JMP", "CALL") or name == "JZ" and flags[0] or name == "JNZ" and not flags[0] or name == "JC" and flags[1]
    return seen[1] & 255 if name == "RET" else int(ops[0]) if jumps else (t.pc + 1) & 255


def told(s: Step) -> str:
    """Qué ha hecho la instrucción, con sus números."""
    name, *ops = s.code.replace(",", " ").split()
    d = int(ops[0][1]) if ops and ops[0][0] == "R" else 0
    a, r = s.before[d], s.after[d]
    b = s.before[int(ops[1][1])] if len(ops) > 1 and ops[1][0] == "R" else 0
    if name in ("ADD", "SUB"):
        whole = a + b if name == "ADD" else a - b
        more = "" if whole == r else f". No cabe en 16 bits: queda {r}" if name == "ADD" else f". Sale negativo: queda {r}, que es −{-whole} + 65536"
        return f"R{d} = {a} {'+' if name == 'ADD' else '−'} {b} = {str(whole).replace('-', '−')}{more}."
    if name in ("AND", "OR", "XOR"):
        return f"R{d} = {a} {name.lower()} {b} = {r}, bit a bit."
    if name in ("NOT", "SHL", "SHR"):
        return f"R{d} = " + {"NOT": f"not {a} = {r}: se cambian los 16 bits.", "SHL": f"{a} · 2 = {r}." if a * 2 == r else f"{a} · 2, sin el bit que sale = {r}.", "SHR": f"{a} / 2 = {r}" + (", sin decimales." if a % 2 else ".")}[name]
    if name == "LDI":
        return f"R{d} = {r}."
    if name == "MOV":
        return f"R{d} = R{ops[1][1]} = {r}."
    if s.wrote and name != "CALL":
        return f"La celda {s.wrote[0]} de la memoria pasa a valer {s.wrote[1]}."
    if s.seen and name != "RET":
        return f"R{d} = lo que hay en la celda {s.seen[0]} = {r}."
    if name == "CALL":
        return f"Guarda en la celda {s.wrote[0]} por dónde seguir al volver, {s.wrote[1]}, y salta a {s.to}."
    if name == "RET":
        return f"Lee en la celda {s.seen[0]} por dónde seguir: {s.to}."
    if name == "JMP":
        return f"Salta a {s.to}."
    if name in ("JZ", "JNZ", "JC"):
        f, v = ("C", s.was[1]) if name == "JC" else ("Z", s.was[0])
        return f"{f} = {v}: {'salta a ' + ops[0] if v != (name == 'JNZ') else 'no salta y sigue'}."
    return "Se para." if name == "HALT" else "No hace nada."


def split(word: int) -> str:
    b = format(word, "016b")
    return f"{b[:4]} {b[4:6]} {b[6:8]} {b[8:]}"


EXAMPLES = (
    ("Sumar una lista", "; suma los cinco números que hay desde la celda 16\nM[16] = 12, 7, 30, 1, 5\n      LDI R0, 0     ; la suma\n      LDI R1, 16    ; dónde mirar\n      LDI R2, 5     ; cuántos quedan\nbucle: LDX R3, R1\n      ADD R0, R3\n      LDI R3, 1\n      ADD R1, R3\n      SUB R2, R3\n      JNZ bucle\n      ST R0, 32\n      HALT"),
    ("Multiplicar sumando", "; R0 = M[16] · M[17]\nM[16] = 6, 7\n      LDI R0, 0\n      LD R1, 16\n      LD R2, 17\n      LDI R3, 1\nbucle: AND R2, R2    ; pone Z sin cambiar R2\n      JZ fin\n      ADD R0, R1\n      SUB R2, R3\n      JMP bucle\nfin:  HALT"),
    ("El mayor de dos", "; R0 = el mayor de M[16] y M[17]\nM[16] = 9, 14\n      LD R0, 16\n      LD R1, 17\n      MOV R2, R0\n      SUB R2, R1     ; C = 1 si el primero es menor\n      JC otro\n      HALT\notro: MOV R0, R1\n      HALT"),
    ("Una función con pila", "; dobla dos veces lo que hay en R0\n      LDI R0, 5\n      CALL doble\n      CALL doble\n      HALT\ndoble: ADD R0, R0\n      RET"),
    ("Contar unos", "; cuántos unos tiene M[16] en binario\nM[16] = 0b1011011\n      LD R1, 16\n      LDI R0, 0\n      LDI R2, 1\nbucle: AND R1, R1\n      JZ fin\n      SHR R1         ; el bit que sale va a C\n      JC uno\n      JMP bucle\nuno:  ADD R0, R2\n      JMP bucle\nfin:  HALT"),
)

__all__ = ["EXAMPLES", "ISA", "MAX_STEPS", "Program", "Run", "Step", "number", "read", "run", "split", "told"]
