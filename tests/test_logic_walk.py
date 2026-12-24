# SPDX-License-Identifier: MIT
"""Recorrer la tabla de páginas (UI-11): contra tablas hechas aparte y contra un examen publicado."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_walk as W
from academic_core.application import logic_walk_drill as T
from academic_core.errors import ValidationError

# -- publicado: CS 162 (Berkeley), segundo parcial, 4 de abril de 2019, problema 5, con sus soluciones
# https://people.eecs.berkeley.edu/~kubitron/courses/cs162-S19/sp19/static/exams/sp19-mt2-solutions.pdf
# SHA-256 ee65a390a9aeec36b4b36bd4b3e49133cf6ae444e8f402e977a06597dd9b3a72
MEMORY = """\
00000000 0E 0F 10 11 12 13 14 15 16 17 18 19 1A 1B 1C 1D
00000010 1E 1F 20 21 22 23 24 25 26 27 28 29 2A 2B 2C 2D
00001010 40 41 42 43 44 45 46 47 48 49 4A 4B 4C 4D 4E 4F
00001020 40 03 41 01 30 01 31 03 00 03 00 00 00 00 00 00
00001030 00 11 22 33 44 55 66 77 88 99 AA BB CC DD EE FF
00001040 10 01 11 02 31 03 13 04 14 01 15 03 16 01 17 00
00002030 10 01 11 00 12 03 67 03 11 03 00 00 00 00 00 00
00002040 02 20 03 30 04 40 05 50 01 60 03 70 08 80 09 90
00002050 10 00 31 01 10 03 31 01 12 03 30 00 10 00 10 01
00004000 00 00 11 01 11 01 33 03 34 01 35 00 43 38 32 79
00004010 50 28 84 19 71 69 39 93 75 10 58 20 97 49 44 59
00004020 23 03 20 03 00 01 62 08 99 86 28 03 48 25 34 21
00100000 00 00 10 65 00 00 20 67 00 00 30 00 00 00 40 07
00100010 00 00 50 03 00 00 00 00 00 00 20 67 00 00 00 00
00102000 00 00 20 01 00 00 00 00 00 00 30 03 00 00 40 07
00103000 11 22 00 05 55 66 77 88 99 AA BB CC DD EE FF 00
00103010 22 33 44 55 66 77 88 99 AA BB CC DD EE FF 00 67
001FE000 04 15 00 00 48 59 70 7B 8C 9D AE BF D0 E1 F2 03
001FE010 10 15 00 67 10 15 10 67 10 15 20 67 10 15 30 67
001FF000 00 00 20 00 00 00 10 65 00 00 10 67 00 00 20 65
001FF010 00 00 20 67 00 00 30 67 00 00 40 65 00 00 50 07
001FFFF0 00 00 00 00 00 00 00 00 10 00 00 67 00 00 40 65
00200000 00 1F F0 07 00 10 10 07 00 10 20 07 00 10 30 07
00200010 00 10 20 07 00 10 50 07 00 10 60 07 00 10 70 07
00200020 00 10 00 07 00 00 00 00 00 00 00 00 00 00 00 00
00200FF0 00 00 00 00 00 00 00 00 00 1F E0 07 00 1F F0 07
"""
EXAM = W.Machine("x86", "big", "0x00200000", MEMORY)


def test_cs162_5a_and_5d():
    assert sum(b for _n, b in W.most(W.format_of("x86"))) == 4_198_400
    got = [([f"{p:X}" for p in w.parts], f"{w.levels[0].entry:08X}", f"{w.levels[1].table:08X}", f"{w.levels[1].entry:08X}", f"{w.real:08X}") for w in W.study(EXAM, "0x00001047, 0x00C07665, 0xFFFFF555")]
    assert got == [(["0", "1"], "001FF007", "001FF000", "00001065", "00001047"), (["3", "7"], "00103007", "00103000", "EEFF0067", "EEFF0665"), (["3FF", "3FF"], "001FF007", "001FF000", "00004065", "00004555")]


@pytest.mark.parametrize("asked, error, value", [
    ("L 0x00001047", "", 0x04), ("E 0x00C07665", "", None), ("E 0x00C005FF", "readonly", None), ("L 0x00003042", "", 0x03),
    ("C 0x02006047", "", 0x50), ("L 0xFF80078F", "invalid", None), ("L 0xFFFFF005", "", 0x01), ("E 0xFFFFF006", "readonly", None)])
def test_cs162_5e(asked, error, value):
    w = W.study(EXAM, asked)[0]
    assert w.error == error and (value is None or w.value == value)


# -- tablas hechas aparte, con un modelo de los permisos escrito a mano
def _bytes(value, size, order):
    out = [value >> 8 * k & 255 for k in range(size)]
    return out if order == "little" else out[::-1]


def _tables(f, r, order):
    """Memoria con unas cuantas páginas; de cada una, sus bits en cada nivel."""
    memory, used, nodes, pages = {}, set(), {}, {}

    def fresh():
        while True:
            t = r.randrange(1, 1 << min(f.frame[1], 20))
            if t not in used:
                used.add(t)
                return t

    def put(table, index, entry):
        for k, b in enumerate(_bytes(entry, f.entry, order)):
            memory[(table << f.low) + index * f.entry + k] = b
    root = fresh() if f.key != "tiny" else 1
    used.add(root)
    for _ in range(12 if f.key != "tiny" else 5):
        path = tuple(r.randrange(1 << b) if r.random() < 0.5 else r.randrange(min(3, 1 << b)) for b in f.split)
        table, bits = root, []
        for k, index in enumerate(path[:-1]):
            at = path[:k + 1]
            if at not in nodes:
                nodes[at] = (fresh(), r.choice((7, 7, 7, 3, 5)) if f.style == "x86" else 1 if f.style == "riscv" else 0x80)
                put(table, index, nodes[at][0] << f.frame[0] | nodes[at][1])
            bits.append(nodes[at][1])
            table = nodes[at][0]
        if path in pages:
            continue
        last = r.choice((1, 3, 5, 7, 7, 6)) if f.style == "x86" else r.choice((0x3, 0x7, 0x9, 0xB, 0xF, 0x13, 0x17, 0x1B, 0x1F, 0x19, 0x5, 0x0)) if f.style == "riscv" else r.choice((0x80, 0x80, 0))
        if f.key == "x64" and r.random() < 0.4:
            last |= 1 << 63
        frame = fresh()
        put(table, path[-1], frame << f.frame[0] | last)
        pages[path] = (frame, [*bits, last])
    return root << f.low, memory, pages


def _may(f, bits, op, system):
    if f.style == "plain":
        return bits[-1] & 0x80 != 0
    if f.style == "x86":
        return all(b & 1 for b in bits) and (system or all(b & 4 for b in bits)) and (op not in "EC" or all(b & 2 for b in bits)) and (op != "X" or not any(b >> 63 & 1 for b in bits))
    b = bits[-1]
    return b & 1 == 1 and b & 6 != 4 and bool(b & 0xA) and bool(b & 16) != system and {"L": b & 2, "E": b & 4, "X": b & 8, "C": b & 2 and b & 4}[op] != 0


@pytest.mark.parametrize("f", W.FORMATS, ids=lambda f: f.key)
def test_against_tables_made_apart(f):
    fine = wrong = 0
    for seed in range(60):
        r = random.Random(f"{f.key}{seed}")
        order = r.choice(("little", "big"))
        root, memory, pages = _tables(f, r, order)
        text = "\n".join(f"{a:X}: {b:02X}" for a, b in memory.items())
        for path, (frame, bits) in pages.items():
            low, page = r.randrange(1 << f.low), 0
            for b, i in zip(f.split, path):
                page = page << b | i
            a = page << f.low | low
            if f.signed and a >> f.virtual - 1:
                a |= (1 << 64) - (1 << f.virtual)
            for op in W.OPS:
                system = r.random() < 0.5
                w = W.study(W.Machine(f.key, order, hex(root), text, system), f"{op} {hex(a)}")[0]
                may = _may(f, bits, op, system)
                assert (not w.error) is may, (f.key, path, [hex(b) for b in bits], op, system, w.why)
                assert not may or w.real == frame * (1 << f.low) + low
                fine, wrong = fine + may, wrong + (not may)
    assert fine > 80 and wrong > 80


def test_big_pages():
    """x86: PS = 1 en el primer nivel, 4 MB. RISC-V: una entrada con R en un nivel de antes."""
    m = W.Machine("x86", "little", "0x1000", "1004: 00C00087")
    w = W.study(m, "0x00712345")[0]
    assert (w.real, w.size, len(w.levels)) == (0x00F12345, 4 << 20, 1)
    assert W.study(W.Machine("x86", "little", "0x1000", "1004: 00C01087"), "0x00712345")[0].real == 0x00F12345      # el bit 12 es de la caché
    assert W.study(W.Machine("x86", "little", "0x1000", "1004: 00C02087"), "0x00712345")[0].error == "reserved"
    w = W.study(W.Machine("sv39", "little", "0x1000", "1000: 00000000200000DF"), "X 0x12345678")[0]
    assert (w.real, w.size) == (0x80000000 + 0x12345678, 1 << 30)
    assert W.study(W.Machine("sv39", "little", "0x1000", "1000: 00000000200004DF"), "0x0")[0].error == "reserved"
    # en x86 de 64 bits el primer nivel no puede ser una página
    assert W.study(W.Machine("x64", "little", "0x1000", "1000: 0000000000002087\n2000: 0000000000000000"), "0x0")[0].error == "invalid"


def test_the_marks():
    m = W.Machine("x86", "little", "0x1000", "1000: 00002007\n2000: 00003007 00003027 00003067")
    assert [w.marks for w in W.study(m, "0x0, E 0x0, E 0x1000, E 0x2000")] == [("A",), ("A", "D"), ("D",), ()]


@pytest.mark.parametrize("m, asked, says", [
    (W.Machine(memory="1000 0"), "0x0", "bytes de 2 cifras"), (W.Machine(memory="1000 zz"), "0x0", "hexadecimal"), (W.Machine(memory="1000"), "0x0", "tras la dirección"),
    (W.Machine(memory="1000 00\n1000 01"), "0x0", "dos veces"), (W.Machine(root="0x1004"), "0x0", "múltiplo"), (W.Machine(root="hola"), "0x0", "no es una dirección"), (W.Machine(fmt="z"), "0x0", "formato"),
    (W.Machine(), "", "Escribe de 1"), (W.Machine(), "0x100000000", "no cabe"), (W.Machine(), "Z 0x0", "no se entiende"), (W.Machine(memory="1000 " + "00 " * 17000), "0x0", "Caben")])
def test_wrong(m, asked, says):
    with pytest.raises(ValidationError, match=says):
        W.study(m, asked)


def test_what_is_not_given_is_said():
    w = W.study(W.Machine(memory="1000: 07 20 00 00"), "0x0")[0]
    assert w.error == "unknown" and "0x2000" in w.why and W.told(W.format_of("x86"), w)[-1] == w.why
    assert W.read_memory("+0 +1 +2\n….\n0x10: 0A # nota", "little") == {16: 10}


@pytest.mark.parametrize("kind", [k for k, _t in T.TASKS])
def test_exercises(kind):
    answers = set()
    for seed in range(40):
        t = T.task(kind, seed)
        assert t == T.task(kind, seed) and t.steps and T.judge(t.answer, t)[0]
        answers.add(t.answer)
        if kind == "can":
            assert [k for k, _n in T.CHOICES if T.judge(k, t)[0]] == [t.answer]
        else:
            assert not t.walk.error and t.answer not in dict(t.traps)
            for x, why in t.traps:
                assert T.judge(x, t) == (False, why)
    assert len(answers) == (4 if kind == "can" else 40)
    with pytest.raises(ValidationError):
        T.judge("nada", T.task(kind, 0))
