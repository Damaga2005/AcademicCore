# SPDX-License-Identifier: MIT
"""Segmentación (UI-11): contra un procesador hecho ciclo a ciclo con sus registros entre etapas, y contra ejercicios publicados."""

from __future__ import annotations

import random
from dataclasses import replace
from decimal import Decimal
from itertools import product

import pytest

from academic_core.application import logic_pipeline as P
from academic_core.errors import ValidationError

OPS = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "addi": lambda a, b: a + b, "and": lambda a, b: a & b, "or": lambda a, b: a | b}
MACHINES = [P.Machine(f, s, w, g, late) for f, s, w, g, late in product((True, False), (True, False), ("ID", "EX", "MEM"), ("wait", "no", "yes", "slot"), (True, False))]


def _clocked(p: P.Program, m: P.Machine):
    """Un procesador de cinco etapas con lo que lleva cada registro entre etapas: el dato sale de donde esté, y si no está en ningún sitio, espera."""
    regs, cells, cycle, pc = dict(p.regs), dict(p.cells), 0, 0
    IF = ID = EX = MEM = WB = None                          # noqa: N806
    done, trace = [], []
    freeze = 0                                              # con «esperar», mientras el salto no se resuelve no se busca
    held = None                                             # el salto cuyo hueco está pendiente: adónde ir después
    size = len(p.code)

    def value(i, r, now):
        """Lo que ve en este ciclo quien está en ``now``, buscando de la más reciente a la más vieja; None si todavía no está hecho."""
        for name, x in now:
            if x is not None and x["c"].to == r and r != "0":
                return x.get(name)
        return regs.get(r, 0)
    while True:
        cycle += 1
        assert cycle < 9000
        # avanzar
        WB, MEM, EX = MEM, EX, None                         # noqa: N806
        if WB is not None and m.same and WB["c"].to not in ("", "0"):       # se escribe en la primera mitad
            regs[WB["c"].to] = WB["out"]
        move = ID is not None and ID["ready"]
        if move:
            EX, ID = ID, None                               # noqa: N806
        if ID is None and IF is not None:
            ID, IF = IF, None                               # noqa: N806
        if IF is None and pc < size and not freeze:
            IF = {"c": p.code[pc], "at": pc, "fetch": cycle}    # noqa: N806
            pc += 1
        if not any((IF, ID, EX, MEM, WB)):
            break
        # operar
        for x, stage in ((EX, "EX"), (MEM, "MEM"), (ID, "ID")):
            if x is None:
                continue
            c = x["c"]
            if stage == "ID":
                x.setdefault("read", 0)
                ready = True
                x["v"] = {}
                for n, r in enumerate(c.reads):
                    if m.forward:
                        near = ((k, y) for k, y in (("ex", EX), ("mem", MEM), ("wb", WB)))
                        # ¿estará a tiempo? En ID se mira qué lleva cada una delante
                        ahead = next(((k, y) for k, y in near if y is not None and y["c"].to == r and r != "0"), None)
                        when = 0 if c.branch and m.where == "ID" else 2 if c.name == "sw" and n == 0 and m.late else 1
                        if ahead:
                            k, y = ahead
                            left = {"ex": 0, "mem": -1, "wb": -2}[k] + (1 if y["c"].name == "lw" else 0)     # ciclos que faltan, este incluido, para que acabe
                            ready &= left < when
                    else:
                        ready &= not any(y is not None and y["c"].to == r and r != "0" for y in ((EX, MEM) if m.same else (EX, MEM, WB)))
                x["ready"] = ready
                if ready:
                    x["read"] = cycle
                    x["src"] = {}
                    for r in c.reads:
                        y = next((y for y in (EX, MEM, WB) if y is not None and y["c"].to == r and r != "0"), None)
                        x["src"][r] = y if y is not None else regs.get(r, 0)
        look = lambda x, r: (y["out"] if isinstance(y := x["src"][r], dict) else y)  # noqa: E731
        if EX is not None:
            c = EX["c"]
            if c.name in OPS:
                a = [look(EX, r) for r in c.reads]
                EX["out"] = OPS[c.name](a[0] if a else 0, a[1] if len(a) > 1 else c.imm)
            elif c.name in ("lw", "sw"):
                EX["dir"] = look(EX, c.reads[-1]) + c.imm
        if MEM is not None:
            c = MEM["c"]
            if c.name == "lw":
                MEM["out"] = cells.get(MEM["dir"], 0)
            elif c.name == "sw":
                cells[MEM["dir"]] = look(MEM, c.reads[0])
        # saltos: primero lo que decide el más viejo
        for x, stage in ((MEM, "MEM"), (EX, "EX"), (ID, "ID")):
            if x is None or not any(x is y for y in (MEM, EX, ID)):     # o lo acaba de anular otro
                continue
            c = x["c"]
            if not (c.branch or c.name == "j") or x.get("known"):
                continue
            if stage == "ID" and x["ready"] and x["read"] == cycle:
                if m.guess == "wait":
                    freeze, IF, pc = x, None, x["at"] + 1   # noqa: N806
                if m.guess == "yes" and c.branch and m.where != "ID":
                    x["bet"] = True
                    IF, pc = None, c.jump                   # noqa: N806
            at = "ID" if c.name == "j" else m.where
            if stage != at or stage == "ID" and not (x["ready"] and x["read"] == cycle):
                continue
            x["known"] = True
            taken = c.name == "j" or {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b}[c.name](*(look(x, r) for r in c.reads))
            if m.guess == "wait":
                freeze = 0
                pc = c.jump if taken else x["at"] + 1
                continue
            right = c.jump if taken else x["at"] + 1
            went = x.get("bet", False)
            if taken != went:
                # se anula todo lo que venía detrás, menos el hueco
                spare = x["at"] + 1 if m.guess == "slot" and x["at"] + 1 < size else None
                keep = [y for y in (IF, ID, EX) if y is not None and y is not x and y["at"] == spare and y["fetch"] > x["fetch"]]
                IF = IF if any(IF is y for y in keep) else None     # noqa: N806
                if ID is not x:
                    ID = ID if any(ID is y for y in keep) else None  # noqa: N806
                if EX is not x and stage == "MEM":
                    EX = EX if any(EX is y for y in keep) else None  # noqa: N806
                if spare is not None and not keep:
                    held = right
                    pc = spare
                else:
                    pc = right
        if held is not None and IF is not None and IF["fetch"] == cycle and cycle > 0 and IF["at"] + 1 == pc:
            pc, held = held, None
        if WB is not None:
            if not m.same and WB["c"].to not in ("", "0"):
                regs[WB["c"].to] = WB["out"]
            done.append((WB["at"], WB["fetch"], WB["read"], cycle))
        trace.append(cycle)
    return done, regs, cells


def _program(r) -> P.Program:
    """Al azar, con saltos solo hacia delante y un bucle de tres vueltas a veces."""
    regs = ["$t0", "$t1", "$t2", "$0"]
    n = r.randint(6, 12)
    lines, free = [], False
    for k in range(n):
        kind = r.choice(("add", "sub", "addi", "lw", "sw", "beq", "bne", "j") if free and k < n - 2 else ("add", "sub", "addi", "lw", "sw"))
        a, b, c = (r.choice(regs) for _ in range(3))
        free = kind not in ("beq", "bne", "j")              # detrás de un salto no va otro: con hueco no se puede
        to = f"e{r.randint(k + 1, n)}"
        lines.append(f"e{k}: " + {"add": f"add {a}, {b}, {c}", "sub": f"sub {a}, {b}, {c}", "addi": f"addi {a}, {b}, {r.randint(-3, 3)}", "lw": f"lw {a}, {4 * r.randint(0, 3)}({b})", "sw": f"sw {a}, {4 * r.randint(0, 3)}({b})", "beq": f"beq {a}, {b}, {to}", "bne": f"bne {a}, {b}, {to}", "j": f"j {to}"}[kind])
    if r.random() < 0.4:
        lines = ["$s0 = 3", *lines, f"e{n}: addi $s0, $s0, -1", f"bne $s0, $0, e{r.randint(0, 2)}", "add $t0, $t1, $t2", "add $t1, $t0, $t2"]
    else:
        lines += [f"e{n}: add $t0, $t1, $t2"]
    return P.read("\n".join(["$t0 = 4", "$t1 = 8", "$t2 = 12", "M[0] = 4, 8, 12, 16, 20, 24, 28", *lines]))


def test_against_a_clocked_processor():
    r = random.Random(4)
    n = 0
    for _ in range(60):
        p = _program(r)
        for m in MACHINES:
            got = P.run(p, m)
            done, regs, cells = _clocked(p, m)
            # el diagrama pone la espera antes de ID, como KFUPM; el procesador espera ya dentro, y la siguiente se busca antes
            done = [(at, max(f, done[k - 1][2] if k else 1), d, w) for k, (at, f, d, w) in enumerate(done)]
            assert [(x.at, x.fetch, x.read, x.last) for x in got.rows] == done, (m, [c.text for c in p.code])
            assert {k: v for k, v in got.regs.items() if v} == {k: v for k, v in regs.items() if v and k != "0"}
            assert {k: v for k, v in got.cells.items() if v} == {k: v for k, v in cells.items() if v}
            assert got.cycles == len(got.rows) + 4 + got.data + got.control         # lo perdido lo explica todo
            n += 1
    assert n == 60 * 96


def test_results_do_not_depend_on_the_processor():
    """Adelantar o esperar no cambia lo que hace el programa (MIT 6.5900, M5.3.A); el hueco de retardo, sí (M5.3.B)."""
    p = P.read(P.EXAMPLES[1][1])
    assert len({(tuple(sorted(r.regs.items())), tuple(sorted(r.cells.items()))) for m in MACHINES if m.guess != "slot" for r in [P.run(p, m)]}) == 1
    p = P.read(P.EXAMPLES[3][1])
    assert P.run(p, P.Machine()).regs["t1"] == 5 and P.run(p, P.Machine(guess="slot")).regs["t1"] == 9


def test_what_is_told():
    r = P.run(P.read(P.EXAMPLES[0][1]), P.Machine())
    assert [w for x in r.rows for w in x.waits] == [P.Wait(1, "t0", 1)]
    assert [(k, *(getattr(v, f) for f in ("reg", "of", "out", "into"))) for k, x in enumerate(r.rows) for v in x.moves] == [(1, "t1", 0, "EX/MEM", "EX"), (2, "t0", 1, "MEM/WB", "EX"), (3, "t2", 2, "EX/MEM", "EX"), (4, "t3", 3, "MEM/WB", "MEM")]
    assert "".join(r.rows[2].stage(c)[:1] or " " for c in range(1, 10)) == "  I·IEMW "
    n = P.depends(P.read("add $t0, $t1, $t2\nadd $t1, $t0, $t0\nadd $t0, $t1, $0"))
    assert [(x.kind, x.reg, x.first, x.then) for x in n] == [("RAW", "t0", 0, 1), ("WAR", "t1", 0, 1), ("RAW", "t1", 1, 2), ("WAR", "t0", 1, 2), ("WAW", "t0", 0, 2)]


@pytest.mark.parametrize("text, says", [("", "alguna instrucción"), ("suma $t0", "no está la instrucción suma"), ("add $t0, $t1", "se escribe add"), ("lw $t0, $t1", "se escribe lw"), ("add 5, $t1, $t2", "no es"), ("beq $t0, $t1, x", "no está la etiqueta x"), ("a: nop\na: nop", "ya está puesta"), ("x: j x", "Acaba el bucle"), ("R0 = 3\nnop", "siempre vale 0"), ("nop\n" * 65, "Caben 64"), ("add $t0, $t1, pepe", "va un registro")])
def test_wrong_programs(text, says):
    if text.startswith("add 5"):
        P.read(text)                                        # «5» a secas es el registro 5
        return
    with pytest.raises(ValidationError, match="(?i)" + says):
        P.run(P.read(text), P.Machine())


# -- ejercicios publicados ----------------------------------------------------------------------
KF = "R4 = {}\nI1: LD R1, 0(R2)\nDADDI R1, R1, 1\nSD R1, 0(R2)\n{}"
KF_B = KF.format(3, "DADDI R2, R2, 8\nDADDI R4, R4, -1\nBNE R4, R0, I1")
KF_C = KF.format(3, "DADDI R4, R4, -1\nBNE R4, R0, I1\nDADDI R2, R2, 8")


def _chart(r, n):
    return [" " * (x.fetch - 1) + "".join({"IF": "F", "ID": "D", "EX": "X", "MEM": "M", "WB": "W", "·": "s"}[x.stage(c)] for c in range(x.fetch, x.last + 1)) for x in r.rows[:n]]


def test_kfupm_1a():
    """KFUPM COE 501, Problem Set 4, 1a: dependencias verdaderas."""
    assert [(n.reg, n.first + 1, n.then + 1) for n in P.depends(P.read(KF_B)) if n.kind == "RAW"] == [("r1", 1, 2), ("r1", 2, 3), ("r4", 5, 6)]


def test_kfupm_1b():
    """Sin adelantar, y un salto que salta anula dos: el diagrama y 17 ciclos por vuelta."""
    p = P.read(KF_B + "\nnop\nnop")                         # «next1» y «next2»
    r = P.run(p, P.Machine(forward=False, same=False, where="EX", guess="no"))
    assert _chart(r, 7) == ["FDXMW", " FsssDXMW", "     FsssDXMW", "         FDXMW", "          FDXMW", "           FsssDXMW", " " * 17 + "FDXMW"]
    assert P.lap(p, r) == (17, 6) and [(x.fetch, x.last) for x in r.lost[:2]] == [(16, 18), (17, 18)]


def test_kfupm_1c():
    """Con adelantamiento y hueco de retardo: 8 ciclos por vuelta."""
    p = P.read(KF_C)
    r = P.run(p, P.Machine(forward=True, where="EX", guess="slot"))
    assert _chart(r, 7) == ["FDXMW", " FsDXMW", "   FDXMW", "    FDXMW", "     FDXMW", "      FDXMW", "        FDXMW"] and P.lap(p, r) == (8, 6)


D = Decimal


@pytest.mark.parametrize("mix, answer", [
    (P.Mix(D(0), D(20), D(70), D(2), D(3), D(1)), "1.31"), (P.Mix(D(0), D(20), D(70), D(6), D(3), D(3)), "1.93"),     # KFUPM 2a y 2b
    (P.Mix(D("0.2"), D(20), D(5), D(2)), "1.22"), (P.Mix(D("0.375"), D(20), D(5), D(6)), "1.435"),                  # KFUPM 3b
    (P.Mix(D("0.375"), D(20), D(5), D(5)), "1.425")])                                                               # NKU 2b
def test_mean_cpi(mix, answer):
    assert P.mean(mix) == D(answer)


def test_mit_m51():
    """MIT 6.5900, PSet 5: tras un LW se espera 1 (M5.1.A); sin adelantar, 3, 2 y 1 según lo cerca que esté (M5.1.C)."""
    assert P.run(P.read("LW R1, 0(R2)\nADD R3, R5, R1"), P.Machine()).data == 1
    for between, stalls in ((0, 3), (1, 2), (2, 1), (3, 0)):
        text = "\n".join(["ADD R1, R2, R3", *["NOP"] * between, "ADD R4, R1, R5"])
        assert P.run(P.read(text), P.Machine(forward=False, same=False)).data == stalls


def test_uiuc_discussion_8():
    """UIUC CS232, discusión 8: 3 ciclos si el salto se sabe en MEM; en ID, 1, y 1 o 2 más detrás de una suma o de un LW. Un j pierde 1."""
    def lost(text, where):
        r = P.run(P.read(text + "\nx: nop"), P.Machine(where=where))
        return r.data, r.control
    assert lost("beq $t0, $t1, x\nnop\nnop\nnop\nnop", "MEM") == (0, 3) and lost("beq $t0, $t1, x\nnop", "ID") == (0, 1)
    assert lost("add $t0, $0, $0\nbeq $t0, $t1, x\nnop", "ID") == (1, 1) and lost("lw $t0, 0($t1)\nbeq $t0, $t1, x\nnop", "ID") == (2, 1)
    r = P.run(P.read("j x\nadd $t0, $t0, $t0\nx: nop"), P.Machine())
    assert (r.lost[0].fetch, r.lost[0].last, r.rows[1].fetch, r.rows[1].last) == (2, 3, 3, 7)


def test_wrong_mixes():
    for bad in (P.Mix(data=D(-1)), P.Mix(branch=D(90), jump=D(20)), P.Mix(clock=D(0)), replace(P.Mix(), wrong=D(101))):
        with pytest.raises(ValidationError):
            P.mean(bad)


# -- practicar ------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["stalls", "cycles", "cpi", "order"])
def test_exercises(kind):
    """Las esperas se vuelven a contar con el procesador ciclo a ciclo, y el CPI, leyendo el enunciado."""
    import re

    from academic_core.application import logic_pipeline_drill as T
    for seed in range(30):
        t = T.task(kind, seed)
        if kind in ("stalls", "cycles"):
            p = P.read(t.code)
            done, _r, _c = _clocked(p, P.Machine(forward="con adelantamiento" in t.text))
            assert int(t.answer) == (done[-1][3] if kind == "cycles" else done[-1][3] - 4 - len(p.code))
        elif kind == "cpi":
            n = [D(x.replace(",", ".")) for x in re.findall(r"\d+(?:,\d+)?", t.text)]
            assert D(t.answer.replace(",", ".")) == 1 + n[0] / 100 * n[1] / 100 * n[2] + (n[3] if len(n) > 3 else 0)
        else:
            p = P.read(t.answer)
            assert _clocked(p, P.Machine())[0][-1][3] == 4 + 7 and _clocked(P.read(t.code), P.Machine())[0][-1][3] == 4 + 7 + 2
            assert T.judge(t.code, t)[1].endswith("todavía espera.")
            assert "Falta «lw" in T.judge(t.code.split("\n", 1)[1], t)[1]
            assert "Sobra «nop»" in T.judge(t.code + "\nnop", t)[1]
            a, b, *rest = t.code.split("\n")
            assert "Ya no hace lo mismo" in T.judge("\n".join([rest[0], a, b, *rest[1:]]), t)[1]
        assert T.judge(t.answer, t)[0]
        for wrong, said in t.slips:
            assert T.judge(wrong, t) == (False, said)
        for bad in ("", "¿?"):
            with pytest.raises(ValidationError):
                T.judge(bad, t)
