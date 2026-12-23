# SPDX-License-Identifier: MIT
"""El procesador educativo (UI-11). El motor trae dos intérpretes; aquí hay un tercero, que lee los bits, y los programas se comparan con Python."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_cpu as C
from academic_core.application import logic_cpu_drill as P
from academic_core.application.logic_states import failure
from academic_core.domain.digital import cpu_educativa as K
from academic_core.errors import ValidationError


def _bits(words, cells, limit):
    """Solo con los bits de cada palabra y una tabla de operaciones."""
    r, m, z, c, pc, sp, n = [0] * 4, dict(cells), 0, 0, 0, 255, 0
    while pc < len(words) and n < limit:
        n += 1
        w = f"{words[pc]:016b}"
        op, d, s, imm = int(w[:4], 2), int(w[4:6], 2), int(w[6:8], 2), int(w[8:], 2)
        pc = (pc + 1) % 256
        a, b = r[d], r[s]
        new = None
        if op == 0:
            pc = imm if d == 1 and z == 0 or d == 2 and c == 1 else pc
        elif op == 1:
            new, c = imm, 0
        elif op == 2:
            new = m.get(imm, 0)
        elif op == 3:
            m[imm] = a
        elif op in (4, 5):
            c, new = divmod(a + b, 65536) if op == 4 else (int(b > a), (a - b) % 65536)
        elif op in (6, 7, 8, 9):
            new, c = {6: a & b, 7: a | b, 8: a ^ b, 9: 65535 - a}[op], 0
        elif op == 10:
            c, new = divmod(a * 2, 65536)
        elif op == 11:
            new, c = divmod(a, 2)
        elif op == 12 or op == 13 and z:
            pc = imm
        elif op == 14:
            m[sp], sp, pc = pc, (sp - 1) % 256, imm
        elif op == 15:
            if imm == 1:
                sp = (sp + 1) % 256
                pc = m.get(sp, 0) % 256
            elif imm == 2:
                new = m.get(b % 256, 0)
            elif imm == 3:
                m[b % 256] = a
            elif imm == 4:
                r[d] = b
            else:
                return tuple(r), {k: v for k, v in m.items() if v}, n, "halt"
        if new is not None:
            r[d], z = new, int(new == 0)
    return tuple(r), {k: v for k, v in m.items() if v}, n, "cut" if n == limit and pc < len(words) else "out"


def _program(r: random.Random) -> str:
    n = r.randint(4, 25)
    lines = []
    for _ in range(n):
        name = r.choice([x for x in C.ISA if x != "HALT"])
        reg = lambda: f"R{r.randrange(4)}"  # noqa: E731
        lines.append(name + " " + {"": "", "r": reg(), "rr": f"{reg()}, {reg()}", "ri": f"{reg()}, {r.choice((r.randrange(256), r.randrange(4), 250 + r.randrange(6)))}", "i": str(r.randrange(n + 1))}[C.ISA[name][0]])
    return "\n".join([f"M[{r.randrange(200)}] = {', '.join(str(r.randrange(65536)) for _ in range(6))}", *lines, "HALT"])


def test_three_interpreters_agree():
    r = random.Random(8)
    ends = {"halt": 0, "cut": 0, "out": 0}
    used = set()
    for _ in range(600):
        p = C.read(_program(r))
        run = C.run(p)
        regs, cells, n, end = _bits(p.words, p.cells, C.MAX_STEPS)
        assert (run.regs, run.cells, len(run.steps), run.end) == (regs, cells, n, end)
        mem, at = dict(p.cells), 0
        for s in run.steps:                                 # lo que se cuenta de cada paso encaja con el siguiente
            assert s.pc == at
            if s.seen:
                assert mem.get(s.seen[0], 0) == s.seen[1]
            if s.wrote:
                mem[s.wrote[0]] = s.wrote[1]
            at = s.to
            used.add(s.code.split()[0])
            assert C.told(s)
        assert {k: v for k, v in mem.items() if v} == run.cells
        ends[run.end] += 1
    assert min(ends["halt"], ends["cut"]) > 20 and used == set(C.ISA)


def test_words_go_and_come_back():
    r = random.Random(5)
    for _ in range(300):
        p = C.read(_program(r))
        assert K.ensamblar("\n".join(K.desensamblar(p.words))) == p.words
    assert [f"{K.ensamblar(x)[0]:04X}" for x in ("LDI R2, 0x2A", "ADD R1, R3", "JNZ 7", "JC 7", "LDX R3, R1", "STX R3, R1", "MOV R3, R1", "RET", "HALT", "NOP")] == ["182A", "4700", "0407", "0807", "FD02", "FD03", "FD04", "F001", "F000", "0000"]


def test_examples():
    end = [C.run(C.read(t)) for _n, t in C.EXAMPLES]
    assert [r.end for r in end] == ["halt"] * 5
    assert [r.regs[0] for r in end] == [55, 42, 14, 20, 5] and end[0].cells[32] == 55


def test_told():
    run = C.run(C.read("LDI R0, 5\nLDI R1, 9\nSUB R0, R1\nJC x\nx: ADD R0, R1\nCALL f\nJZ x\nHALT\nf: SHR R1\nRET"))
    said = [C.told(s) for s in run.steps]
    assert said[2] == "R0 = 5 − 9 = −4. Sale negativo: queda 65532, que es −4 + 65536."
    assert said[3] == "C = 1: salta a 4." and said[4] == "R0 = 65532 + 9 = 65541. No cabe en 16 bits: queda 5."
    assert said[5] == "Guarda en la celda 255 por dónde seguir al volver, 6, y salta a 8." and said[6] == "R1 = 9 / 2 = 4, sin decimales." and said[7] == "Lee en la celda 255 por dónde seguir: 6."
    assert said[8] == "Z = 0: no salta y sigue." and said[9] == "Se para."


@pytest.mark.parametrize("text, says", [
    ("", "Escribe alguna instrucción"), ("MUL R0, R1", "no existe la instrucción MUL"), ("LDI R0", "LDI se escribe LDI R0, 5"), ("LDI R4, 5", "de R0 a R3"), ("LDI R0, 300", "entre 0 y 255"), ("ADD R0, 5", "de R0 a R3"), ("JMP nada", "ni una etiqueta"),
    ("a: NOP\na: NOP", "ya está puesta"), ("ADD: NOP", "no vale como etiqueta"), ("M[300] = 1\nHALT", "entre 0 y 255"), ("M[254] = 1, 2, 3\nHALT", "acaba en 255"), ("M[1] = 70000\nHALT", "65535"), ("\n".join(["NOP"] * 257), "Caben 256"), ("HALT 3", "HALT se escribe HALT."),
])
def test_wrong_programs(text, says):
    with pytest.raises(ValidationError) as e:
        C.read(text)
    assert says in failure(e.value)


def test_goals():
    """Las soluciones propuestas valen, también con otros datos; las respuestas a medias, no, y se da el caso."""
    r = random.Random(77)
    for i, g in enumerate(P.GOALS):
        t = P.task("write", i)
        assert P.judge(g.solution, t)[0], g.text
        p = C.read(g.solution)
        for _ in range(60):
            m = g.cells(r)
            assert _bits(p.words, m, C.MAX_STEPS)[0][0] == g.want(m), g.text
        good, why = P.judge("LD R0, 16\nHALT", t)
        assert not good and why.startswith("Con M[16] = ")
    most = P.task("write", 2)
    assert P.judge("LD R0, 16\nLD R1, 17\nMOV R2, R0\nSUB R2, R1\nJC otro\nJMP fin\notro: MOV R0, R1\nfin: NOP", most) == (False, "Da lo que se pide, pero se sale del programa: falta HALT.")
    assert "no se para" in P.judge("x: JMP x", most)[1]
    # los datos que ponga quien contesta no cuentan
    assert not P.judge("M[16] = 9\nM[17] = 2\nLDI R0, 9\nHALT", most)[0]


@pytest.mark.parametrize("kind", ["follow", "encode", "decode"])
def test_exercises(kind):
    for seed in range(80):
        t = P.task(kind, seed)
        assert P.judge(t.answer, t) == (True, "Correcto.")
        for v, why in t.traps:
            assert P.judge(v, t) == (False, why)
        if kind == "follow":
            assert t.answer == str(_bits(C.read("\n".join(t.given)).words, {}, 999)[0][0])
        elif kind == "encode":
            assert P.judge(f"0x{int(t.answer, 2):04X}", t)[0] and P.judge(" ".join(t.answer), t)[0]
        else:
            assert P.judge(t.answer.lower().replace(", ", ","), t)[0]
    with pytest.raises(ValidationError):
        P.judge("", P.task(kind, 0))
