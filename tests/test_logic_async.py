# SPDX-License-Identifier: MIT
"""UI-11, «Asíncronos». Lo esperado sale de seguir los cambios al azar o uno a uno sin el motor, de cuentas a mano o de soluciones
publicadas (regla 11: las fuentes están en ``docs/labs/DIGITAL_DL14_MATRIX.md``)."""

from __future__ import annotations

import random
import re
from itertools import combinations, product

import pytest

from academic_core.application import logic_async as L
from academic_core.application.logic_drawing import from_text
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import fundamental as F
from academic_core.errors import ValidationError


# -- soluciones publicadas ---------------------------------------------------------------------
def _cells(board, names=None):
    """{fila: casillas} como en la figura."""
    return {r["name"].split()[0] if names is None else names(r["name"]): [c["text"] for c in r["cells"]] for r in board["rows"]}


def _grid(text):
    c = L.circuit(text)
    return L.grid(c.ex, F.analizar(c.ex))


def _stable(text):
    return {(r["name"], h) for g in [_grid(text)] for r in g["rows"] for h, c in zip(g["heads"], r["cells"], strict=True) if c["stable"]}


def _same(got: str, want: str) -> bool:
    names = sorted(set(L.variables(parse_expr(got))) | set(L.variables(parse_expr(want))))
    rows = [dict(zip(names, b, strict=True)) for b in product((0, 1), repeat=len(names))]
    return all(L.evaluate(parse_expr(got), r) == L.evaluate(parse_expr(want), r) for r in rows)


def _terms(e) -> set[str]:
    return {t.strip().replace("·", "") for t in L.said(e).split("+")}


_MANO = "S1 = x1·y2\nR1 = x1'·x2'\nS2 = x1·x2\nR2 = x2'·y1"


def test_waterloo_220_transition_table():
    """E&CE 223, págs. 220-221 (variables y2 y1, entradas x2 x1). La pantalla ordena y1 y2: se leen los códigos al revés."""
    got = _cells(_grid("entradas: x2, x1\ny2 = x2'x1y2 + x2x1y1 + x2x1'y1'\ny1 = x2'x1 + x2y1"))
    assert {k[::-1]: [c[::-1] for c in v] for k, v in got.items()} == {"00": ["00", "01", "00", "10"], "01": ["00", "01", "11", "01"], "11": ["00", "11", "11", "01"], "10": ["00", "11", "00", "10"]}


def test_waterloo_225_oscillates():
    c = L.circuit("y = x1'x2 + x2y'")
    a = F.analizar(c.ex)
    assert _cells(L.grid(c.ex, a)) == {"0": ["0", "1", "1", "0"], "1": ["0", "1", "0", "0"]} and a.columnas_sin_estable == (0b11,)


def test_mano_nor_latches():
    """Waterloo, págs. 228-229, y NCU 9-22: S y R nunca a la vez, la tabla, los estados quietos y la carrera crítica."""
    c = L.circuit(_MANO)
    assert c.latches and not c.forbidden
    assert _same(L.said(c.ex.ecuaciones[0]), "x1y2 + x1y1 + x2y1") and _same(L.said(c.ex.ecuaciones[1]), "x1x2 + x2y2 + y1'y2")
    assert _cells(_grid(_MANO)) == {"00": ["00", "00", "01", "00"], "01": ["01", "01", "11", "11"], "11": ["00", "11", "11", "10"], "10": ["00", "10", "11", "10"]}
    assert _stable(_MANO) == {("00", "00"), ("00", "01"), ("00", "10"), ("01", "00"), ("01", "01"), ("11", "01"), ("11", "11"), ("10", "01"), ("10", "10")}
    assert [(t["from"], t["ins"], t["to"]) for t in L.troubles(c.ex, F.analizar(c.ex)) if t["kind"] == "critica"] == [("11", "01 → 00", "00 o 01")]


def test_ncu_910_mano():
    text = "y1 = x·y1 + x'·y2\ny2 = x·y1' + x'·y2"
    assert _cells(_grid(text)) == {"00": ["00", "01"], "01": ["11", "01"], "11": ["11", "10"], "10": ["00", "10"]}
    assert _stable(text) == {("00", "0"), ("01", "1"), ("11", "0"), ("10", "1")}


def test_kth_nor_latch():
    """KTH F12, págs. 5-9 (columnas SR = 00, 01, 11, 10 en la pantalla)."""
    text = "entradas: S, R\ny = (R + (S + y)')'"
    assert _cells(_grid(text)) == {"0": ["0", "0", "0", "1"], "1": ["1", "0", "0", "1"]}
    assert _stable(text) == {("0", "00"), ("0", "01"), ("0", "11"), ("1", "00"), ("1", "10")}


def test_kth_o7_116():
    """KTH, ejercicio 11.6: tabla de excitación (filas Y1Y0; columnas IC = 00, 01, 11, 10)."""
    got = _cells(_grid("entradas: I, C\nY1 = Y1Y0I' + Y1Y0'I + Y0I'C' + Y0'IC' + Y1C\nY0 = Y0Y1 + Y0C' + Y1C\nQ = Y0"))
    assert {k[::-1]: [c[::-1] for c in v] for k, v in got.items()} == {"00": ["00", "00", "00", "10"], "01": ["11", "00", "00", "01"], "11": ["11", "11", "11", "01"], "10": ["00", "11", "11", "10"]}


def test_waterloo_234_d_latch():
    """Waterloo, págs. 233-235, y NCU 9-28 a 9-30: seis filas en dos, (a c d) y (b e f), y Y = DG + G'y."""
    d = L.design(L.read(L.TABLES[0][1]).table(), clean=False)
    assert {frozenset(g) for g in d.names.values()} == {frozenset("acd"), frozenset("bef")}
    assert d.given.bits == 1 and _same(L.said(d.ex.ecuaciones[0]), "DG + G'y1") and L.said(d.ex.ecuaciones[0]).count("+") == 1 and d.works


def test_waterloo_241_and_ncu_934_merge():
    t = L.read("entradas: X\nsalidas: z\na | d,0 b,0\nb | e,0 a,0\nc | g,0 f,1\nd | a,1 d,0\ne | a,1 d,0\nf | c,0 b,0\ng | a,1 e,0").table()
    r = F.reducir(t)
    assert {frozenset(c) for c in r.clases} == {frozenset("ab"), frozenset("c"), frozenset("deg"), frozenset("f")}
    good = {(row["name"], h) for g in [L.stairs(t, r)] for row in g["rows"] for h, c in zip(g["heads"], row["cells"]) if c["tone"] == "good"}
    assert good == {("b", "a"), ("e", "d"), ("g", "d"), ("g", "e")}
    t = L.read("entradas: x\nsalidas: z\na | c,0 b,1\nb | d,0 a,1\nc | a,1 d,0\nd | b,1 d,0").table()
    assert {frozenset(c) for c in F.reducir(t).clases} == {frozenset("ab"), frozenset("cd")}


def test_kth_f12_parity():
    """KTH F12, págs. 22-33: códigos 00 01 11 10 y ecuaciones sin riesgos (Y2, Y1 de la solución son y1, y2 aquí)."""
    d = L.design(L.read("entradas: x\nsalidas: z\nA | A B | 0\nB | C B | 1\nC | C D | 1\nD | A D | 0").table())
    assert {e: L.bits(v, 2) for e, v in d.given.codigos.items()} == {"A": "00", "B": "01", "C": "11", "D": "10"} and d.given.ciclos == 0
    terms = [_terms(e) for e in (*d.ex.ecuaciones, d.eqs.salidas[0].expr)]
    assert terms == [{"x'y2", "y1y2", "xy1"}, {"xy1'", "y1'y2", "x'y2"}, {"y2"}]


def test_kth_f12_detour():
    """KTH F12, págs. 29-30 (Brown y Vranesic, fig. 9.21a): el estado de paso 11."""
    t = "entradas: r2 r1\nsalidas: g2 g1\nA | A B - C | 00\nB | A B B C | 01\nC | A B C C | 10"
    d = L.design(L.read(t).table(), codes="00 01 10")
    assert _cells(L.code_grid(d.given)) == {"00": ["00", "01", "-", "10"], "01": ["00", "01", "01", "11"], "11": ["-", "01", "-", "10"], "10": ["00", "11", "10", "10"]}
    assert d.works and "de paso" in L.code_grid(d.given)["rows"][2]["name"]


_SR = "entradas: S R\nsalidas: Q N\na | a d - b | 10\nb | a - e b | 10\nc | c d - b | 01\nd | c d e - | 01\ne | - f e b | 10\nf | a f e - | 10"


def test_kth_f13_sr_latch():
    """KTH F13, transp. 44-49: tres estados (ab)(cd)(ef), y con a = 00, e = 01, c = 10 la tabla y las ecuaciones."""
    r = F.reducir(L.read(_SR).table())
    assert len(r.clases) == 3 and {frozenset("ab"), frozenset("cd"), frozenset("ef")} in [{frozenset(c) for c in k} for k in r.cubiertas]
    small = L.read("entradas: S R\nsalidas: Q N\na | a c e a | 10\nc | c c e a | 01\ne | a e e a | 10").table()
    d = L.design(small, reduce=False, codes="00 10 01", clean=False)
    assert _cells(L.code_grid(d.given)) == {"00": ["00", "10", "01", "00"], "01": ["00", "01", "01", "00"], "11": ["-", "-", "01", "-"], "10": ["10", "10", "11", "00"]}
    assert [_terms(e) for e in (*d.ex.ecuaciones, d.eqs.salidas[0].expr)] == [{"S'y1", "RS'y2'", "Ry1y2'"}, {"Ry2", "RS"}, {"y1'"}]
    assert d.late == ()                                     # transp. 50: «idiotsäker», aguanta cualquier retardo


def test_ucsd_recogniser():
    """UCSD, transp. 20-38: solo A y B se juntan; con D = 10, C = 00, F = 11 el paso por 01.

    Discrepancia catalogada (UCSD-38-transicion): en C con ab = 01 la fuente imprime 10, y su propia tabla dice que C se queda (00)."""
    t = L.read("entradas: a b\nsalidas: u\nA | A,0 B,0 -,- F,0\nB | A,0 B,0 C,- -,-\nC | A,- C,1 C,1 F,-\nF | A,0 F,0 F,0 F,0").table()
    assert set(F.reducir(t).pares) == {("A", "B")}
    d = L.design(t, codes="10 00 11")
    assert _cells(L.flow_grid(d.used)) == {"A": ["A,0", "A,0", "C,-", "F,0"], "C": ["A,-", "C,1", "C,1", "F,-"], "F": ["A,0", "F,0", "F,0", "F,0"]}
    assert _cells(L.code_grid(d.given)) == {"00": ["10", "00", "00", "01"], "01": ["-", "-", "-", "11"], "11": ["10", "11", "11", "11"], "10": ["10", "10", "00", "11"]}


def test_kth_o7_115_double_edge():
    """KTH, ejercicio 11.5: ocho estados en cuatro y su tabla con A = 10, B = 01, E = 00, F = 11."""
    text = "entradas: C D\nsalidas: Q\nA | A C - E | 0\nB | B D - E | 1\nC | A C H - | 0\nD | B D H - | 1\nE | A - G E | 0\nF | A - H F | 1\nG | - D G E | 0\nH | - D H F | 1"
    r = F.reducir(L.read(text).table())
    assert len(r.clases) == 4 and {frozenset("AC"), frozenset("BD"), frozenset("EG"), frozenset("FH")} in [{frozenset(c) for c in k} for k in r.cubiertas]
    small = L.read("entradas: C D\nsalidas: Q\nA | A A F E | 0\nB | B B F E | 1\nE | A B E E | 0\nF | A B F F | 1").table()
    assert L.design(small, reduce=False).given.ciclos == 0
    d = L.design(small, reduce=False, codes="10 01 00 11")
    assert _cells(L.code_grid(d.given)) == {"00": ["10", "01", "00", "00"], "01": ["01", "01", "11", "00"], "11": ["10", "01", "11", "11"], "10": ["10", "10", "11", "00"]}
    assert L.said(d.eqs.salidas[0].expr) == "y2"


def test_verona_essential_hazard():
    """Verona L4, transp. 18: «Essential Hazard Example», Y0 = xy1' + x'y0, Y1 = xy1 + x'y0; sin retardo en los lazos puede acabar mal."""
    d = L.design(L.read("entradas: x\nsalidas: z\nA | A,0 B,0\nB | C,0 B,0\nC | C,0 D,0\nD | A,1 D,1").table(), codes="00 01 11 10", clean=False)
    assert _same(L.said(d.ex.ecuaciones[0]), "xy1 + x'y2") and _same(L.said(d.ex.ecuaciones[1]), "xy1' + x'y2")
    assert d.hazards and any(not f.solo_oscila for f in d.late)


# -- sin el motor ------------------------------------------------------------------------------
class _Bit:
    """0 o 1 con las operaciones de Python: «·» pasa a &, «+» a | y el apóstrofo a ``.n``."""

    def __init__(self, v):
        self.v = int(v)

    @property
    def n(self):
        return _Bit(1 - self.v)

    def __and__(self, o):
        return _Bit(self.v & o.v)

    def __or__(self, o):
        return _Bit(self.v | o.v)


def _value(text):
    """Las ecuaciones escritas, como función: {nombre: "0"} → {nombre: "0"}. Sin el lector del motor."""
    lines = {k.strip(): compile(re.sub(r"\b([01])\b", r"_Bit(\1)", e.replace("·", "&").replace("+", "|").replace("'", ".n").strip()), k, "eval") for k, _eq, e in (x.partition("=") for x in text.splitlines())}

    def at(values):
        env = {k: _Bit(v) for k, v in values.items()}
        return {k: str(eval(c, {"_Bit": _Bit}, env).v) for k, c in lines.items()}  # noqa: S307 - texto del propio programa

    return at


def _ends(step, start):
    """Finales posibles: los estados a los que siempre se puede volver desde cualquier sitio al que lleven."""
    def moves(v):
        want = step(v)
        off = [i for i in range(len(v)) if want[i] != v[i]]
        return {tuple(want[i] if i in pick else v[i] for i in range(len(v))) for n in range(1, len(off) + 1) for pick in combinations(off, n)}

    def reach(v):
        seen, todo = {v}, [v]
        while todo:
            for x in moves(todo.pop()) - seen:
                seen.add(x)
                todo.append(x)
        return seen

    bottoms = {frozenset(reach(v)) for v in reach(start) if all(v in reach(x) for x in reach(v))}
    return {next(iter(b)) for b in bottoms if len(b) == 1}, any(len(b) > 1 for b in bottoms)


def test_races_against_following_every_order():
    r, kinds = random.Random(5), set()
    for _ in range(250):
        ex = L._random(r, r.choice((1, 2, 2)), r.choice((1, 2)))
        if any(isinstance(e, L.Const) for e in ex.ecuaciones):
            continue
        at, names, ins = _value(L.text_of(ex)), ex.variables, ex.entradas
        for t in F.analizar(ex).transiciones:
            put = dict(zip(ins, L.bits(t.nueva, len(ins)), strict=True))
            still, spins = _ends(lambda v, put=put: tuple(at({**put, **dict(zip(names, v, strict=True))})[y] for y in names), tuple(L.bits(t.codigo, len(names))))
            assert {"".join(s) for s in still} == {L.bits(e, len(names)) for e in t.destinos.estables} and spins == bool(t.destinos.ciclos), L.text_of(ex)
            kinds.add(t.destinos.tipo)
    assert kinds == {"estable", "directa", "ciclo", "no_critica", "critica", "oscila"}


@pytest.mark.parametrize("latch", [False, True])
def test_designs_follow_their_table(latch):
    """Cambios de entrada al azar y variables que llegan en un orden al azar: siempre donde dice la tabla."""
    r, built = random.Random(8), 0
    tables = [L.read(t).table() for _n, t in L.TABLES]
    while len(tables) < 60:
        t = L._primitive(L._random(r, 2, 2))
        tables += [t] if t is not None else []
    for t in tables:
        for reduce in (True, False):
            d = L.design(t, reduce, latch=latch)
            if d.ex is None:
                continue
            built += 1
            assert d.works, L.sheet(t).text()
            at = _value(L.text_of(d.ex))
            names, k, n = d.ex.variables, d.given.bits, len(t.entradas)
            here, c = next((e, c) for e in d.used.estados for c in d.used.columnas if d.used.estable(e, c))
            code = list(L.bits(d.given.codigos[here], k))
            for _ in range(40):
                new = c ^ 1 << r.randrange(n)
                end = d.used.asentar(here, new)
                if end is None:
                    continue
                here, c = end, new
                for _step in range(60):
                    got = at({**dict(zip(t.entradas, L.bits(c, n), strict=True)), **dict(zip(names, code, strict=True))})
                    if latch:                               # y nunca con S y R a la vez
                        total = {**dict(zip(t.entradas, map(int, L.bits(c, n)), strict=True)), **dict(zip(names, map(int, code), strict=True))}
                        assert not any(L.evaluate(q.s.expr, total) and L.evaluate(q.r.expr, total) for q in d.latches)
                    off = [i for i, y in enumerate(names) if got[y] != code[i]]
                    if not off:
                        break
                    for i in r.sample(off, r.randint(1, len(off))):
                        code[i] = got[names[i]]
                assert "".join(code) == L.bits(d.given.codigos[here], k)
                want = d.used.salida[(here, c)]
                assert all(w in ("-", got[z]) for w, z in zip(want, t.salidas, strict=True))
    assert built > 80


def test_fewest_rows_by_trying_every_partition():
    """Ninguna forma de repartir las filas en menos grupos cumple (las que no se solapan)."""
    def partitions(items):
        if not items:
            yield []
            return
        for rest in partitions(items[1:]):
            yield [[items[0]], *rest]
            for i in range(len(rest)):
                yield [*rest[:i], [items[0], *rest[i]], *rest[i + 1:]]

    def holds(t, groups):
        for g in groups:
            for c in t.columnas:
                if any(len({t.salida[(e, c)][i] for e in g} - {"-"}) > 1 for i in range(len(t.salidas))):
                    return False
                to = {s for e in g if (s := t.siguiente[(e, c)])}
                if to and not any(to <= set(o) for o in groups):
                    return False
        return True

    r, seen = random.Random(2), 0
    while seen < 25:
        t = L._primitive(L._random(r, 2, 2))
        if t is None or len(t.estados) > 6:
            continue
        seen += 1
        least = min(len(p) for p in partitions(list(t.estados)) if holds(t, p))
        assert len(F.reducir(t).clases) <= least
        assert all(L.judge(" ".join("".join(g) for g in p), L.Task("merge", "", "", " ".join("x" * least), None, t))[0] == (holds(t, p) and len(p) == least) for p in list(partitions(list(t.estados)))[:40])


# -- leer, recorrer y corregir -------------------------------------------------------------------
@pytest.mark.parametrize("text, said", [
    ("", "Escribe las ecuaciones"), ("y = x", "no hay nada que recordar"), ("y1 = x + y1\ny1 = x", "ya tiene su ecuación"), ("foo = x", "no vale como nombre"), ("y = x +", "Línea 1"), ("hola", "escribe una ecuación"),
    ("y = y'", "Falta alguna entrada"), ("y = y·a·b·c·d", "3 entradas"), ("S1 = x·y2\nR1 = x'", "falta su latch"), ("latch: XOR\nS1 = x\nR1 = x'", "NOR o NAND"),
])
def test_what_a_circuit_needs(text, said):
    with pytest.raises(ValidationError, match=said):
        L.circuit(text)


@pytest.mark.parametrize("text, said", [
    ("a | a b | 0", "entradas"), ("entradas: x\na | a", "van 2 casillas"), ("entradas: x\nsalidas: z\na | a c | 0", "no está en la tabla"), ("entradas: x\nsalidas: z\na | a b | 0\na | a b | 0", "ya tiene su fila"),
    ("entradas: x\nsalidas: z\na | a a | 01", "un 0 o un 1"), ("entradas: x\nqué", "no se entiende"), ("entradas: x\nsalidas: z", "Añade un estado"),
])
def test_what_a_table_needs(text, said):
    with pytest.raises(ValidationError, match=said):
        L.read(text).table()


def test_tables_survive_being_written_and_read():
    for _n, text in L.TABLES:
        s = L.read(text)
        assert L.read(s.text()) == s and L.sheet(s.table()).table() == s.table()


def test_forbidden_inputs_of_a_latch():
    assert not L.circuit("latch: NAND\nS1 = D'\nR1 = D").forbidden
    bad = L.circuit("S1 = A\nR1 = B").forbidden
    assert {(p.variable, p.comb) for p in bad} == {("y1", 3)}
    assert [(p.variable, p.comb) for p in L.circuit("latch: NAND\nS1 = A\nR1 = B").forbidden][0] == ("y1", 0)


def test_walking():
    c = L.circuit(L.CIRCUITS[3][1])
    w = L.Walk(c.ex).begin(L.first(F.analizar(c.ex)))
    w.flip(0)
    assert w.choices() == ["01", "10", "11"] and not w.free
    w.flip(0)                                               # mientras se elige, no se cambia nada
    w.choose(1)
    assert w.here == (2, 1) and w.free
    w.back()
    assert w.here == (0, 0) and "Quieto en y1 y2 = 00 con x = 0." == w.text
    w.back()
    assert w.path == [(0, 0)]
    o = L.Walk(L.circuit("y = x·y'").ex).begin((0, 0))
    o.flip(0)
    assert o.spin and not o.free and "Oscila sin parar: 0 → 1" in o.text
    assert [r["runs"] for r in L.waves(o.ex, o.path)["rows"]][1] == [[0, 2, "0"], [2, 3, "1"], [3, 4, "0"], [4, 5, "1"], [5, 6, "0"]]
    assert L.Walk(L.circuit("y = x + y'·x'").ex).begin(None).text.startswith("Con ninguna entrada")


def test_every_walk_moves_one_step_at_a_time():
    r = random.Random(4)
    for _n, text in L.CIRCUITS:
        c = L.circuit(text)
        w = L.Walk(c.ex).begin(L.first(F.analizar(c.ex)))
        for _ in range(60):
            w.flip(r.randrange(len(c.ex.entradas)))
            if w.fork:
                w.choose(r.randrange(len(w.choices())))
            if w.spin:
                w.back()
        for (y, x), (y2, x2) in zip(w.path, w.path[1:]):
            if x != x2:
                assert y == y2 and c.ex.siguiente(y, x) == y and (x ^ x2).bit_count() == 1
            else:
                assert y != y2 and (y ^ y2) & ~(y ^ c.ex.siguiente(y, x)) == 0


def test_from_the_drawing_and_back():
    for name, text in L.CIRCUITS[3:5]:
        c, got = L.circuit(text), L.circuit(L.from_design(from_text(L.drawn(text))))
        assert _cells(L.grid(got.ex, F.analizar(got.ex))) == _cells(L.grid(c.ex, F.analizar(c.ex))), name
    c = L.circuit(L.from_design(from_text(L.CIRCUITS[2][1])))    # basta cortar por un sitio: la otra es una salida
    calm = {(L.bits(x, 2), *(L.bits(y, 1) if c.ex.variables[0] == z else c.ex.salida(y, x) for z in ("y1", "y2"))) for y, x in F.analizar(c.ex).estables}
    assert len(c.ex.variables) == 1 and calm == {("00", "0", "0"), ("01", "0", "1"), ("11", "0", "1"), ("11", "1", "0"), ("10", "1", "0")}
    d = L.circuit(L.from_design(from_text("n = (S + Q)'\nQ = (R + n)'")))
    assert len(d.ex.variables) == 1 and len(F.analizar(d.ex).estables) == 5
    with pytest.raises(ValidationError, match="ningún lazo"):
        L.from_design(from_text("z = a·b"))
    with pytest.raises(ValidationError, match="biestables o latches enteros"):
        L.from_design(from_text("Q = D(a, CLK)"))


def test_own_codes():
    t = L.read(L.TABLES[1][1]).table()
    assert "siempre hay alguna carrera" in L.design(t, codes="00 11 01 10").refused
    assert "4 códigos distintos" in L.design(t, codes="00 01").refused and L.design(t, codes="00 01 11 10").works


def test_too_many_gates_is_not_an_answer():
    """Si no se puede comprobar con cualquier retardo, no se dice que aguanta."""
    d = L.design(L.read(L.TABLES[4][1]).table())
    assert d.late is None and d.works


@pytest.mark.parametrize("kind", [k for k, _n in L.TASKS])
def test_tasks(kind):
    seen = set()
    for i in range(12):
        t = L.task(kind, i)
        seen.add(t.given)
        assert L.judge(t.answer, t)[0] and L.task(kind, i) == t
        with pytest.raises(ValidationError):
            L.judge(" ", t)
    assert len(seen) > 8


def test_marking_says_what_is_wrong():
    s = L.Task("stable", "", "", "00/0 11/1", L.circuit("y1 = x·y2 + x·y1\ny2 = x·y1 + x·y2").ex)
    good = " ".join(f"{a}/{b}" for a, b in sorted(_stable("y1 = x·y2 + x·y1\ny2 = x·y1 + x·y2")))
    s = L.Task("stable", "", "", good, s.ex)
    assert L.judge(good, s) == (True, "Correcto.") and "falta" in L.judge(good.split()[0], s)[1] and "no se queda" in L.judge(good + " 10/0", s)[1]
    race = L.Task("race", "", "", "01 10 11", L.circuit(L.CIRCUITS[3][1]).ex, None, (), (0, 0, 1))
    assert "también en otro sitio" in L.judge("01", race)[1] and L.judge("11 10, 01", race)[0] and "No oscila" in L.judge("oscila", race)[1]
    t = L.read(L.TABLES[0][1]).table()
    m = L.Task("merge", "", "", "acd bef", None, t)
    assert L.judge("cda feb", m)[0] and "Falta" in L.judge("acd be", m)[1] and "se puede con 2" in L.judge("acd be f", m)[1]
    assert "obligan a juntar" in L.judge("ae cd bf", m)[1] or "también tienen que ir juntos" in L.judge("ae cd bf", m)[1]
    d = L.design(L.read(L.TABLES[1][1]).table())
    b = L.Task("build", "", "", L.drawing(d), None, d.used, tuple(d.given.codigos.items()))
    assert L.judge("y1 = x·y1 + x'·y2 + y1·y2\ny2 = x·y1' + x'·y2 + y1'·y2\nz = y2", b)[0]
    assert "la salida tiene que ser" in L.judge("y1 = x·y1 + x'·y2\ny2 = x·y1' + x'·y2\nz = y1", b)[1]
    assert "tiene que acabar en" in L.judge("y1 = x·y1\ny2 = x·y1' + x'·y2\nz = y2", b)[1] or "quedarse quieto" in L.judge("y1 = x·y1\ny2 = x·y1' + x'·y2\nz = y2", b)[1]
    with pytest.raises(ValidationError, match="salida z"):
        L.judge("y1 = x·y1 + x'·y2\ny2 = x·y1' + x'·y2", b)
