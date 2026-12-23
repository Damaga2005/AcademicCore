# SPDX-License-Identifier: MIT
"""UI-11, calculadoras de Lógica digital. Las hojas «en papel» se leen de vuelta y se comprueban columna a columna; los
resultados se contrastan con cuentas hechas aquí (``struct``, fuerza bruta) o con valores publicados."""

from __future__ import annotations

import random
import re
import struct
from fractions import Fraction

import pytest

from academic_core.application import digital_calc
from academic_core.application import logic_calcs as L
from academic_core.application.logic_sheets import SHEETS, xor_division

DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _run(tool: str, **texts) -> L.Result:
    r = L.run(tool, {k: str(v) for k, v in texts.items()})
    assert not r.error, r.error
    return r


def _rows(r: L.Result, at: int = 0) -> list[tuple[str, list[str]]]:
    return [(x["label"], [c["t"] for c in x["cells"]]) for x in r.sheets[at]["rows"]]


def _tile(r: L.Result, name: str) -> str:
    return next(v["value"] for v in r.values if v["name"] == name)


# --------------------------------------------------------------------------- todas

def test_only_the_two_of_the_drawn_circuit_are_missing():
    assert {c.id for c in digital_calc.CALCULADORAS} - set(L.CALCS) == {"costes", "retardo"}
    assert sorted(t for _g, tools in L.GROUPS for t in tools) == sorted(L.CALCS)


@pytest.mark.parametrize("tool", L.CALCS)
def test_the_example_of_each_one(tool):
    r = _run(tool)
    assert r.checked or tool == "niveles"
    assert r.headline or r.tables
    assert bool(r.sheets) == (tool in SHEETS and tool != "crc" or tool == "segmentar")
    said = [r.headline, r.verdict, *r.steps, *r.warnings, *(v["value"] + v["note"] for v in r.values), *(c for t in r.tables for row in t["rows"] for c in row), *(s["note"] for s in r.sheets)]
    for text in said:
        assert "mathlab" not in text and "INVALID" not in text and "None" not in text, text
        assert not re.search(r"\d\.\d|(?<![\w)])-\d", text), text        # coma decimal y signo menos
    for t in r.tables:
        assert all(len(row) == len(t["heads"]) for row in t["rows"])
    for s in r.sheets:
        assert len({len(x["cells"]) for x in s["rows"]}) == 1
    assert L.as_text(tool, {}, r)


@pytest.mark.parametrize("tool", L.CALCS)
def test_nonsense_is_said_and_never_breaks(tool):
    for name, _label, kind, *_ in L.CALCS[tool].campos:
        if kind in ("texto", "entero"):
            for bad in ("", "x", "-1", "0", "1,5", "101", "99999999", "?;/", "0x", "1e3"):
                r = L.run(tool, {name: bad})
                assert r.error or r.headline or r.tables
                assert not re.match(r"[A-Z_]{4,}:", r.error)


def test_finding_one():
    assert [t["id"] for g in L.groups("manchester") for t in g["tools"]] == ["linea"]
    assert "adc" in [t["id"] for g in L.groups("SAR") for t in g["tools"]]
    assert L.groups("zzz") == []


def test_only_the_data_that_count():
    assert [f["name"] for f in L.form("crc", {})] == ["mensaje", "formato", "preset"]
    assert [f["name"] for f in L.form("crc", {"preset": ""})] == ["mensaje", "formato", "preset", "ancho", "poli"]
    assert "k" not in [f["name"] for f in L.form("codificar", {})] and "k" in [f["name"] for f in L.form("codificar", {"rep": "exceso"})]
    free = L.form("ieee_cod", {"formato": "_otro"})
    assert [f["name"] for f in free][:3] == ["valor", "formato", "formato_otro"]
    assert _run("ieee_cod", valor="1,5", formato="_otro", formato_otro="e4m3").headline.startswith("0x3C")


def test_a_bare_number_has_the_unit_of_its_field():
    assert "5,2 ns" in _run("fmax", pd_reg="1,2").headline
    assert _run("fmax", pd_reg="1200ps").headline == _run("fmax", pd_reg="1,2").headline
    assert _run("reloj", valor="250").headline == _run("reloj", valor="250 MHz").headline


# --------------------------------------------------------------------------- las cuentas en papel

def _columns_add_up(marks, a, b, out, base) -> bool:
    """Cada columna, contando desde la derecha: a + b + acarreo que entra = cifra + base · acarreo que sale."""
    val = lambda c: DIGITS.index(c) if c else 0  # noqa: E731
    return all(val(a[-i]) + val(b[-i]) + val(marks[-i]) == val(out[-i]) + base * val(marks[-i - 1]) for i in range(1, len(out)))


def test_two_complement_column_by_column():
    for a in range(-8, 8):
        for b in range(-8, 8):
            for op in "+-":
                r = _run("suma_c2", a=a, b=b, bits=4, op=op)
                rows = dict(_rows(r))
                low = rows["+ b"] if op == "+" else rows["+ b̄"]
                marks, out = rows["acarreo"], rows[""]
                assert _columns_add_up(marks, rows["a"], low, out, 2) and marks[-1] == str(int(op == "-"))
                exact = a + b if op == "+" else a - b
                assert int("".join(out), 2) == exact % 16
                assert (_tile(r, "V") == "1") == (not -8 <= exact < 8) == (marks[0] != marks[1])
                assert ("desborda (V = 1)" in r.sheets[0]["note"]) == (not -8 <= exact < 8)
                assert any("Desbordamiento" in w for w in r.warnings) == (not -8 <= exact < 8)


def test_sums_and_products_in_any_base():
    rnd = random.Random(7)

    def text(v, base):
        out = ""
        while v:
            v, d = divmod(v, base)
            out = DIGITS[d] + out
        return out or "0"

    for _ in range(300):
        base, a, b = rnd.randint(2, 36), rnd.randint(0, 9999), rnd.randint(0, 9999)
        r = _run("aritmetica", a=text(a, base), b=text(b, base), base=base, op="+")
        rows = [cells for _l, cells in _rows(r)]
        assert _columns_add_up(rows[0], rows[1], rows[2], rows[3], base) and int("".join(rows[3]), base) == a + b
        a, b = max(a, b), min(a, b)
        rows = [cells for _l, cells in _rows(_run("aritmetica", a=text(a, base), b=text(b, base), base=base, op="-"))]
        assert int("".join(rows[-1]), base) == a - b
        assert _columns_add_up(["", *rows[0]], ["", *rows[-1]], ["", *rows[2]], ["", *rows[1]], base)     # resta + sustraendo + lo llevado = minuendo
        r = _run("aritmetica", a=text(a, base), b=text(b % 50, base), base=base, op="*")
        rows = [cells for _l, cells in _rows(r)]
        parts = rows[2:-1] or [rows[-1]]
        assert sum(int("".join(p).replace("·", "0"), base) for p in parts) == a * (b % 50) == int("".join(rows[-1]), base)


def test_the_long_division_leaves_the_right_remainder():
    rnd = random.Random(3)
    for _ in range(300):
        w = rnd.randint(1, 8)
        g = "1" + "".join(rnd.choice("01") for _ in range(w - 1)) + "1"
        m = "1" + "".join(rnd.choice("01") for _ in range(rnd.randint(w, 16)))
        left = int(m, 2) << w
        while left.bit_length() > w:
            left ^= int(g, 2) << (left.bit_length() - w - 1)
        sheet = xor_division(m + "0" * w, g, f"{left:0{w}b}", zeros=w)
        assert sheet and "".join(c["t"] for c in sheet[0]["rows"][-1]["cells"]) == f"{left:0{w}b}"
        # el XOR de todas las filas del divisor con el dividendo también deja el resto
        total = int(m, 2) << w
        for row in sheet[0]["rows"]:
            if row["label"] == "⊕":
                total ^= int("".join(c["t"] or "0" for c in row["cells"]), 2)
        assert total == left
        assert xor_division(m + "0" * w, g, f"{left ^ 1:0{w}b}", zeros=w) == []
        r = _run("crc", mensaje=m, formato="bits", preset="", ancho=w, poli=f"0b{g[1:]}")
        assert r.sheets and "resto" in dict(_rows(r))
        step = next(s for s in L.follow("crc", {"mensaje": m, "formato": "bits", "preset": "", "ancho": str(w), "poli": f"0b{g[1:]}"}))
        assert set(_run(step["tool"], **step["values"]).headline.rpartition(" ")[2]) == {"0"}


def test_published_values():
    assert _run("crc", mensaje="123456789", preset="CRC-32").headline.startswith("0xCBF43926")                       # catálogo de CRC
    assert _run("crc", mensaje="123456789", preset="CRC-16/CCITT-FALSE").headline.startswith("0x29B1")
    assert _run("ieee_cod", valor="0,1", formato="double").headline.startswith("0x3FB999999999999A")
    assert _run("checksum").headline == "0xB861"


def test_a_wrong_bit_is_marked_where_it_is():
    for data in range(16):
        word = _run("hamming", bits=f"{data:04b}").headline
        for i in range(8):
            got = word if i == 7 else word[:i] + str(1 - int(word[i])) + word[i + 1:]
            r = _run("hamming", bits=got, accion="decodificar")
            bad = [j for j, c in enumerate(next(x for x in r.sheets[0]["rows"] if x["label"] == "valor")["cells"]) if c["tone"] == "bad"]
            assert bad == ([] if i == 7 else [i])
    r = _run("hamming", bits="10110010", accion="decodificar", secded=True)
    assert "dos errores" in r.sheets[0]["note"] and all(c["tone"] != "bad" for c in r.sheets[0]["rows"][2]["cells"])


def test_the_weights_add_up():
    for rep, low in (("c2", -16), ("c1", -15), ("sin_signo", 0), ("exceso", -16)):
        for v in range(low, low + 31):
            r = _run("codificar", valor=v, bits=5, rep=rep)
            total = sum(int(t.replace("−", "-")) for t in dict(_rows(r))["suma"] if t)
            assert total - (16 if rep == "exceso" else 0) == v
            back = L.follow("codificar", {"valor": str(v), "bits": "5", "rep": rep})[0]
            assert _run(back["tool"], **back["values"]).headline == str(v).replace("-", "−")
    assert _run("codificar", valor=-3, rep="sm").sheets == []


def test_float_fields_against_python():
    for x in (0.1, -2.5, 1e-310, 0.0, 3.0e38, 1 / 3):
        bits = "".join(f"{b:08b}" for b in struct.pack(">d", x))
        r = _run("ieee_cod", valor=repr(x), formato="double")
        cells = [c for row in r.sheets[0]["rows"] for c in row["cells"]]
        assert "".join(c["t"] for c in cells) == bits
        assert [c["tone"] for c in cells] == ["a"] + ["b"] * 11 + ["c"] * 52
    assert "infinito" in _run("ieee_cod", valor="inf").sheets[0]["note"].lower()


def test_bcd_and_gray():
    rnd = random.Random(1)
    for _ in range(100):
        a, b = rnd.randint(0, 9999), rnd.randint(0, 9999)
        rows = _rows(_run("suma_bcd", a=a, b=b))
        assert int("".join(str(int(t, 2)) for t in rows[-1][1] if t)) == a + b
    for v in range(32):
        r = _run("gray", bits=f"{v:05b}")
        assert int("".join(_rows(r)[-1][1]), 2) == v ^ v >> 1
        assert _run("gray", bits=r.headline, dir="a_bin").headline == f"{v:05b}"


# --------------------------------------------------------------------------- las que no estaban en digital_calc

def test_syndromes_find_the_flipped_bit():
    words = L.CALCS["lineal"].fn("1000110 / 0100101 / 0010011 / 0001111").datos["palabras"]
    assert len(set(words)) == 16
    for w in words:
        for i in range(7):
            r = _run("sindrome", word=w[:i] + str(1 - int(w[i])) + w[i + 1:])
            assert r.headline.startswith(f"Error en el bit {i + 1}:") and r.headline.endswith(_tile(r, "Palabra corregida")[-3:]) and _tile(r, "Palabra corregida") == w
        assert _run("sindrome", word=w).headline == "Sin errores detectados"
    assert "más de" in _run("sindrome", h="1100 / 0011", word="1010").headline.lower() or _run("sindrome", h="1100 / 0011", word="1010").steps[-1].startswith("s no es")
    assert _run("sindrome", h="1100 / 0011", word="1000").warnings            # dos columnas iguales: no se sabe cuál


def test_linear_codes_against_brute_force():
    rnd = random.Random(5)
    for _ in range(40):
        k, n = rnd.randint(1, 5), rnd.randint(6, 10)
        rows = [format(1 << (n - 1 - i) | rnd.getrandbits(n - k), f"0{n}b") for i in range(k)]
        words = {0}
        for r in rows:
            words |= {w ^ int(r, 2) for w in words}
        assert _run("lineal", g="/".join(rows)).headline == f"[{n}, {k}, {min(w.bit_count() for w in words if w)}]"


def test_converters_agree():
    rnd = random.Random(2)
    for _ in range(60):
        n, ref = rnd.randint(1, 6), rnd.randint(1, 10)
        v = Fraction(rnd.randint(0, 999), 1000) * ref
        want = int(v * 2 ** n / ref)
        for kind in ("sar", "flash", "pipeline"):
            r = _run("adc", kind=kind, vin=float(v), vref=ref, bits=n)
            assert r.headline.replace(" ", "") == f"{want:0{n}b}"
        ones = [c["t"] for row in _run("adc", kind="flash", vin=float(v), vref=ref, bits=n).sheets[0]["rows"] for c in row["cells"] if c["t"]]
        assert ones == ["1"] * want + ["0"] * (2 ** n - 1 - want)


def test_cache_against_a_clock():
    """Otra caché: cada línea guarda cuándo se usó, y se echa la más vieja."""
    rnd = random.Random(9)
    for _ in range(60):
        ways, line, sets = 2 ** rnd.randint(0, 3), 2 ** rnd.randint(0, 5), 2 ** rnd.randint(0, 3)
        asked = [rnd.randint(0, 40) * line // 2 for _ in range(40)]
        used: dict[tuple[int, int], int] = {}
        want = []
        for t, a in enumerate(asked):
            block = a // line
            key = (block % sets, block)
            want.append(key in used)
            if key not in used and sum(s == key[0] for s, _b in used) == ways:
                del used[min((k for k in used if k[0] == key[0]), key=used.get)]
            used[key] = t
        r = _run("cache", addresses=" ".join(map(str, asked)), size=ways * line * sets, line=line, ways=ways)
        assert [row[-1] == "acierto" for row in r.tables[0]["rows"]] == want


def test_timing_with_skew():
    r = _run("camino")
    assert (_tile(r, "Periodo mínimo"), _tile(r, "Holgura de setup"), _tile(r, "Holgura de hold")) == ("8,3 ns", "1,7 ns", "0,6 ns")
    r = _run("camino", period="5", log_min="0")
    assert r.headline == "Incumple setup y hold" and "no se arregla bajando la frecuencia" in r.warnings[0]


def test_memory_modules_and_serial():
    r = _run("ampliar", words=1024, width=16, chip_words=256, chip_width=4)
    assert (_tile(r, "Chips"), _tile(r, "Bancos"), _tile(r, "Por banco")) == ("16", "4", "4") and r.tables[0]["rows"][-1] == ["3", "300", "3FF"]
    assert _run("modulos", target=8, block=2).headline.startswith("7 ") and _run("modulos", kind="dec", target=4, block=2).headline.startswith("5 ")
    r = _run("uart", byte="U", parity="impar", stops=2)
    assert r.headline.replace(" ", "") == "0" + "10101010" + "1" + "11" and _tile(r, "La trama") == "1250 µs"
    assert _run("segmentar", stages="10; 10", reg=0, count=100).headline.startswith("1,98")


def test_going_on_with_the_result():
    step = L.follow("lineal", {})[0]
    assert step["tool"] == "sindrome" and _run("sindrome", **step["values"]).headline == "Sin errores detectados"
    step = L.follow("hamming", {})[0]
    assert "sin error" in _run("hamming", **step["values"]).headline.lower()
    step = L.follow("ieee_cod", {"valor": "0,5", "formato": "_otro", "formato_otro": "e4m3"})[0]
    assert _run("ieee_dec", **step["values"]).headline == "0,5"
    assert L.follow("suma_c2", {"bits": "x"}) == []
    assert _run("convertir").expression and _run("logica").expression


# --------------------------------------------------------------------------- familias y pull-up

def test_two_families_by_hand():
    from fractions import Fraction

    from academic_core.application import logic_calcs_electrical as E

    r = E.families("TTL_5V", "CMOS_5V", 4, "10")                                    # V_OH = 2,4 V no llega a V_IH = 3,5 V
    assert "no se pueden" in r.valor and r.datos["alto"] == Fraction("-1.1")
    assert E.families("CMOS_5V", "TTL_5V", 1, "0").valor == "se pueden conectar"
    assert any("toleran" in a for a in E.families("CMOS_5V", "LVCMOS_3V3", 1, "0").avisos)
    top = E.families("CMOS_5V", "TTL_5V", 1, "0").datos["fanout"]
    assert E.families("CMOS_5V", "TTL_5V", top, "0").valor == "se pueden conectar" and "demasiadas" in E.families("CMOS_5V", "TTL_5V", top + 1, "0").valor


def test_a_pull_up_by_hand():
    from academic_core.application import logic_calcs_electrical as E

    r = E.pull_up("5", "3,5", "0,4", "4", "20", "50", "300").datos
    assert float(r["minima"]) == pytest.approx(4.6 / 4e-3) and float(r["continua"]) == pytest.approx(1.5 / 20e-6)
    c, volts, t, dt = 50e-12, 0.0, 0.0, 1e-11                                       # la subida del 10 al 90 %, paso a paso
    start = None
    while volts < 4.5:
        volts += (5 - volts) / (float(r["subida"]) * c) * dt
        t += dt
        start = t if start is None and volts >= 0.5 else start
    assert t - start == pytest.approx(300e-9, rel=2e-3)
    assert E.pull_up("5", "3,5", "0,4", "4", "20", "5000", "300").valor == "ninguna vale"
