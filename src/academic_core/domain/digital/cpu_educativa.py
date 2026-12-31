# SPDX-License-Identifier: MIT
"""DL-21 (§22.5, decisión D13): CPU educativa de 16 bits, ensamblador/desensamblador,
ejecución ciclo a ciclo e intérprete independiente de referencia del mismo ISA.

Formato de instrucción (16 bits):
``[15:12] opcode (4 bits) | [11:10] rd (2 bits) | [9:8] rs (2 bits) | [7:0] imm/addr (8 bits)``
Registros: ``R0..R3`` (16 bits), ``PC`` (8 bits), ``SP`` (8 bits, pila en 0xFF hacia abajo),
banderas ``Z`` (cero) y ``C`` (acarreo).

En los huecos de ``NOP`` y ``HALT`` van cinco más: ``JNZ`` y ``JC`` (opcode 0 con rd = 1 y 2, y la dirección en imm8) y ``LDX Rd, Rs``
(Rd = MEM[Rs]), ``STX Rd, Rs`` (MEM[Rs] = Rd) y ``MOV Rd, Rs`` (opcode F con imm8 = 2, 3 y 4). ``MOV`` y ``STX`` no tocan las banderas.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.cpu_edu.t01': 'INVALID_CPU: registro inválido: {p0}',
    'dl.cpu_edu.t02': 'INVALID_CPU: inmediato fuera de 0..255: {p0}',
    'dl.cpu_edu.t03': 'INVALID_CPU: instrucción desconocida: {p0}',
    'dl.cpu_edu.t04': 'INVALID_CPU: valor o n_bytes fuera de rango',
}
registrar(TEXTOS)


OPCODES: dict[str, int] = {
    "NOP": 0x0,
    "LDI": 0x1,   # Rd = imm8
    "LD": 0x2,    # Rd = MEM[imm8]
    "ST": 0x3,    # MEM[imm8] = Rd
    "ADD": 0x4,   # Rd = Rd + Rs
    "SUB": 0x5,   # Rd = Rd - Rs
    "AND": 0x6,   # Rd = Rd & Rs
    "OR": 0x7,    # Rd = Rd | Rs
    "XOR": 0x8,   # Rd = Rd ^ Rs
    "NOT": 0x9,   # Rd = ~Rd & 0xFFFF
    "SHL": 0xA,   # Rd = (Rd << 1) & 0xFFFF
    "SHR": 0xB,   # Rd = Rd >> 1
    "JMP": 0xC,   # PC = imm8
    "JZ": 0xD,    # if Z: PC = imm8
    "CALL": 0xE,  # push PC; PC = imm8
    "HALT": 0xF,  # si imm8==1 -> RET (pop PC), si imm8==0 -> HALT
}
_POR_OPCODE = {v: k for k, v in OPCODES.items()}
_SALTOS = {"JNZ": 1, "JC": 2}      # opcode 0, en rd
_CON_RS = {"LDX": 2, "STX": 3, "MOV": 4}   # opcode F, en imm8


def _reg_num(tok: str) -> int:
    t = tok.strip().upper()
    if t not in ("R0", "R1", "R2", "R3"):
        raise ValidationError(_m("dl.cpu_edu.t01", p0=repr(tok)))
    return int(t[1])


def _imm8(tok: str, etiquetas: Mapping[str, int]) -> int:
    t = tok.strip()
    if t in etiquetas:
        return etiquetas[t]
    val = int(t, 0)
    if not (0 <= val <= 255):
        raise ValidationError(_m("dl.cpu_edu.t02", p0=repr(tok)))
    return val


def ensamblar(codigo: str) -> tuple[int, ...]:
    """Ensambla código fuente con etiquetas opcionales (``LOOP:``) a palabras de 16 bits."""
    lineas_limpias: list[str] = []
    etiquetas: dict[str, int] = {}
    for raw in codigo.splitlines():
        sin_com = raw.split(";", 1)[0].strip()
        if not sin_com:
            continue
        if ":" in sin_com:
            etiq, resto = sin_com.split(":", 1)
            etiquetas[etiq.strip()] = len(lineas_limpias)
            sin_com = resto.strip()
            if not sin_com:
                continue
        lineas_limpias.append(sin_com)

    palabras: list[int] = []
    for ln in lineas_limpias:
        partes = [p.strip() for p in ln.replace(",", " ").split() if p.strip()]
        mnem = partes[0].upper()
        if mnem == "RET":
            palabras.append((OPCODES["HALT"] << 12) | 1)
            continue
        if mnem in _SALTOS:
            palabras.append(_SALTOS[mnem] << 10 | _imm8(partes[1], etiquetas))
            continue
        if mnem in _CON_RS:
            palabras.append(OPCODES["HALT"] << 12 | _reg_num(partes[1]) << 10 | _reg_num(partes[2]) << 8 | _CON_RS[mnem])
            continue
        if mnem not in OPCODES:
            raise ValidationError(_m("dl.cpu_edu.t03", p0=repr(mnem)))
        op = OPCODES[mnem]
        rd = rs = imm = 0
        if mnem in ("NOP", "HALT"):
            pass
        elif mnem in ("NOT", "SHL", "SHR"):
            rd = _reg_num(partes[1])
        elif mnem in ("LDI", "LD", "ST"):
            rd = _reg_num(partes[1])
            imm = _imm8(partes[2], etiquetas)
        elif mnem in ("ADD", "SUB", "AND", "OR", "XOR"):
            rd = _reg_num(partes[1])
            rs = _reg_num(partes[2])
        elif mnem in ("JMP", "JZ", "CALL"):
            imm = _imm8(partes[1], etiquetas)
        palabras.append((op << 12) | (rd << 10) | (rs << 8) | imm)
    return tuple(palabras)


def desensamblar(palabras: Sequence[int]) -> tuple[str, ...]:
    """Desensambla una secuencia de palabras de 16 bits a mnemónicos legibles."""
    out: list[str] = []
    for w in palabras:
        op = (w >> 12) & 0xF
        rd = (w >> 10) & 0x3
        rs = (w >> 8) & 0x3
        imm = w & 0xFF
        mnem = _POR_OPCODE[op]
        salto = next((k for k, v in _SALTOS.items() if mnem == "NOP" and v == rd), "")
        con_rs = next((k for k, v in _CON_RS.items() if mnem == "HALT" and v == imm), "")
        if salto:
            out.append(f"{salto} {imm}")
        elif con_rs:
            out.append(f"{con_rs} R{rd}, R{rs}")
        elif mnem == "HALT" and imm == 1:
            out.append("RET")
        elif mnem in ("NOP", "HALT"):
            out.append(mnem)
        elif mnem in ("NOT", "SHL", "SHR"):
            out.append(f"{mnem} R{rd}")
        elif mnem in ("LDI", "LD", "ST"):
            out.append(f"{mnem} R{rd}, {imm}")
        elif mnem in ("ADD", "SUB", "AND", "OR", "XOR"):
            out.append(f"{mnem} R{rd}, R{rs}")
        elif mnem in ("JMP", "JZ", "CALL"):
            out.append(f"{mnem} {imm}")
    return tuple(out)


@dataclass(frozen=True)
class EstadoCicloCPU:
    ciclo: int
    pc: int
    ir: int
    regs: tuple[int, int, int, int]
    sp: int
    flag_z: int
    flag_c: int
    detenida: bool


@dataclass(frozen=True)
class ResultadoCPU:
    traza: tuple[EstadoCicloCPU, ...]
    regs_final: tuple[int, int, int, int]
    memoria_final: tuple[tuple[int, int], ...]
    detenida: bool


def ejecutar_cpu(
    programa: Sequence[int],
    memoria_inicial: Mapping[int, int] | None = None,
    *,
    max_ciclos: int = 256,
) -> ResultadoCPU:
    """Simulador ciclo a ciclo del camino de datos (fetch → decode → execute → writeback)."""
    regs = [0, 0, 0, 0]
    mem = [0] * 256
    if memoria_inicial:
        for k, v in memoria_inicial.items():
            mem[k & 0xFF] = v & 0xFFFF
    pc = 0
    sp = 0xFF
    fz = 0
    fc = 0
    traza: list[EstadoCicloCPU] = []
    halt = False

    for ciclo in range(max_ciclos):
        if pc >= len(programa):
            halt = True
            break
        ir = programa[pc] & 0xFFFF
        pc_next = (pc + 1) & 0xFF
        op = (ir >> 12) & 0xF
        rd = (ir >> 10) & 0x3
        rs = (ir >> 8) & 0x3
        imm = ir & 0xFF

        if op == 0x0:  # NOP, JNZ, JC
            if rd == 1 and not fz or rd == 2 and fc:
                pc_next = imm
        elif op == 0x1:  # LDI
            regs[rd] = imm
            fz = 1 if regs[rd] == 0 else 0
            fc = 0
        elif op == 0x2:  # LD
            regs[rd] = mem[imm]
            fz = 1 if regs[rd] == 0 else 0
        elif op == 0x3:  # ST
            mem[imm] = regs[rd]
        elif op == 0x4:  # ADD
            s = regs[rd] + regs[rs]
            fc = 1 if s > 0xFFFF else 0
            regs[rd] = s & 0xFFFF
            fz = 1 if regs[rd] == 0 else 0
        elif op == 0x5:  # SUB
            d = regs[rd] - regs[rs]
            fc = 1 if d < 0 else 0
            regs[rd] = d & 0xFFFF
            fz = 1 if regs[rd] == 0 else 0
        elif op == 0x6:  # AND
            regs[rd] &= regs[rs]
            fz = 1 if regs[rd] == 0 else 0
            fc = 0
        elif op == 0x7:  # OR
            regs[rd] |= regs[rs]
            fz = 1 if regs[rd] == 0 else 0
            fc = 0
        elif op == 0x8:  # XOR
            regs[rd] ^= regs[rs]
            fz = 1 if regs[rd] == 0 else 0
            fc = 0
        elif op == 0x9:  # NOT
            regs[rd] = (~regs[rd]) & 0xFFFF
            fz = 1 if regs[rd] == 0 else 0
            fc = 0
        elif op == 0xA:  # SHL
            fc = (regs[rd] >> 15) & 1
            regs[rd] = (regs[rd] << 1) & 0xFFFF
            fz = 1 if regs[rd] == 0 else 0
        elif op == 0xB:  # SHR
            fc = regs[rd] & 1
            regs[rd] >>= 1
            fz = 1 if regs[rd] == 0 else 0
        elif op == 0xC:  # JMP
            pc_next = imm
        elif op == 0xD:  # JZ
            if fz:
                pc_next = imm
        elif op == 0xE:  # CALL
            mem[sp] = pc_next
            sp = (sp - 1) & 0xFF
            pc_next = imm
        elif op == 0xF:
            if imm == 1:  # RET
                sp = (sp + 1) & 0xFF
                pc_next = mem[sp] & 0xFF
            elif imm == 2:  # LDX
                regs[rd] = mem[regs[rs] & 0xFF]
                fz = 1 if regs[rd] == 0 else 0
            elif imm == 3:  # STX
                mem[regs[rs] & 0xFF] = regs[rd]
            elif imm == 4:  # MOV
                regs[rd] = regs[rs]
            else:  # HALT
                halt = True
                traza.append(EstadoCicloCPU(ciclo, pc, ir, tuple(regs), sp, fz, fc, True))
                break

        traza.append(EstadoCicloCPU(ciclo, pc, ir, tuple(regs), sp, fz, fc, False))
        pc = pc_next

    mem_no_cero = tuple((i, v) for i, v in enumerate(mem) if v != 0)
    return ResultadoCPU(tuple(traza), tuple(regs), mem_no_cero, halt)


def interpretar_isa_referencia(
    programa: Sequence[int],
    memoria_inicial: Mapping[int, int] | None = None,
    *,
    max_ciclos: int = 256,
) -> tuple[tuple[int, int, int, int], tuple[tuple[int, int], ...]]:
    """Intérprete independiente del ISA (criterio §22.11 #7) basado en desensamblado textual."""
    instrucciones = desensamblar(programa)
    r = {"R0": 0, "R1": 0, "R2": 0, "R3": 0}
    mem = {k & 0xFF: v & 0xFFFF for k, v in (memoria_inicial or {}).items()}
    pc = 0
    sp = 0xFF
    z = c = 0
    for _ in range(max_ciclos):
        if pc >= len(instrucciones):
            break
        toks = instrucciones[pc].replace(",", " ").split()
        mn = toks[0]
        pc += 1
        if mn == "HALT":
            break
        elif mn == "NOP":
            continue
        elif mn == "LDI":
            r[toks[1]] = int(toks[2])
            z, c = int(r[toks[1]] == 0), 0
        elif mn == "LD":
            r[toks[1]] = mem.get(int(toks[2]), 0)
            z = int(r[toks[1]] == 0)
        elif mn == "ST":
            mem[int(toks[2])] = r[toks[1]]
        elif mn == "ADD":
            c = (r[toks[1]] + r[toks[2]]) >> 16
            r[toks[1]] = (r[toks[1]] + r[toks[2]]) & 0xFFFF
            z = int(r[toks[1]] == 0)
        elif mn == "SUB":
            c = int(r[toks[1]] < r[toks[2]])
            r[toks[1]] = (r[toks[1]] - r[toks[2]]) & 0xFFFF
            z = int(r[toks[1]] == 0)
        elif mn == "AND":
            r[toks[1]] &= r[toks[2]]
            z, c = int(r[toks[1]] == 0), 0
        elif mn == "OR":
            r[toks[1]] |= r[toks[2]]
            z, c = int(r[toks[1]] == 0), 0
        elif mn == "XOR":
            r[toks[1]] ^= r[toks[2]]
            z, c = int(r[toks[1]] == 0), 0
        elif mn == "NOT":
            r[toks[1]] = (~r[toks[1]]) & 0xFFFF
            z, c = int(r[toks[1]] == 0), 0
        elif mn == "SHL":
            c = int(r[toks[1]] >= 0x8000)
            r[toks[1]] = (r[toks[1]] << 1) & 0xFFFF
            z = int(r[toks[1]] == 0)
        elif mn == "SHR":
            c = r[toks[1]] % 2
            r[toks[1]] >>= 1
            z = int(r[toks[1]] == 0)
        elif mn == "JMP":
            pc = int(toks[1])
        elif mn == "JZ":
            if z:
                pc = int(toks[1])
        elif mn == "JNZ":
            pc = pc if z else int(toks[1])
        elif mn == "JC":
            pc = int(toks[1]) if c else pc
        elif mn == "LDX":
            r[toks[1]] = mem.get(r[toks[2]] % 256, 0)
            z = int(r[toks[1]] == 0)
        elif mn == "STX":
            mem[r[toks[2]] % 256] = r[toks[1]]
        elif mn == "MOV":
            r[toks[1]] = r[toks[2]]
        elif mn == "CALL":
            mem[sp] = pc
            sp = (sp - 1) & 0xFF
            pc = int(toks[1])
        elif mn == "RET":
            sp = (sp + 1) & 0xFF
            pc = mem.get(sp, 0) & 0xFF
    mem_no_cero = tuple(sorted((k, v) for k, v in mem.items() if v != 0))
    return (r["R0"], r["R1"], r["R2"], r["R3"]), mem_no_cero


def visualizar_endianness(valor: int, n_bytes: int = 4) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Devuelve ``(big_endian, little_endian)`` como tuplas de bytes."""
    if n_bytes < 1 or n_bytes > 8 or valor < 0 or valor >= (1 << (8 * n_bytes)):
        raise ValidationError(_m("dl.cpu_edu.t04"))
    be = tuple(valor.to_bytes(n_bytes, "big"))
    le = tuple(valor.to_bytes(n_bytes, "little"))
    return be, le
