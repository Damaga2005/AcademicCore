# SPDX-License-Identifier: MIT
"""Tiempos de memoria (UI-11): casos publicados con solución, contraste con otra cuenta, lo que no vale y los ejercicios.

Fuentes (leídas el 2026-12-23):
- UBC, ELEC 464, tarea 4 de 1996/97, pregunta 3 (8088 y 16550), enunciado y soluciones:
  https://people.ece.ubc.ca/~edc/464/assignments/asg4.pdf (SHA-256 5ae0cd18ad2bf75f5311b04e0281fda8a250c053b708d79ba25d2e7d34772631),
  https://people.ece.ubc.ca/~edc/464/solutions/sol4.pdf (18d841fc2fcd46d597f99b444187dbb80b36c5d4c29f7b32b1dccf6dbc5d386e)
- UMBC, CMPE 310, Memory (8088 y EPROM): https://userpages.umbc.edu/~squire/memory2.pdf (efbdfd333897ddbe173ff8cbeeea1e7ebe218d9789479cc8ea4ea81ef671b510)
- Universidad Mustansiriyah, 8086/8088: https://uomustansiriyah.edu.iq/media/lectures/5/5_2018_01_17!04_57_09_AM.pdf (3ecf0619809c5c38b6699090f7c017458123310f057bc7f0265888139593191a)
- Renesas R01AN0941EJ0100, figuras 6.1 y 6.2: https://www.renesas.com/en/document/apn/sh7239-group-connecting-sram-bus-state-controller (85d4e1c8e114338f1b074a2e13587e113201febc5c3311dde0e7df620d83d384)

Los márgenes son exactos: sin tolerancia."""

from __future__ import annotations

import random
import re
from dataclasses import replace
from fractions import Fraction as F

import pytest

from academic_core.application import logic_memory_timing as M
from academic_core.application import logic_memory_timing_drill as T
from academic_core.domain.digital.memorias_pld import verificar_temporizacion_memoria
from academic_core.errors import ValidationError

_EPROM, _UART, _SRAM = (x for _n, x in M.EXAMPLES)


def _margins(side, p) -> dict[str, F]:
    return {r.key: r.margin(0, p) for r in side.rows}


def test_ubc_8088_and_16550():
    """14 de las 23 filas de las tablas 3 a 6. Los datos, de las hojas del enunciado; los 133 ns y el mínimo de 0, los que supone la solución."""
    r = M.study(_UART)
    got = {**_margins(r.read, F(200)), **_margins(r.write, F(200))}
    official = {"oe": 145, "oh": 0, "rc": 520, "ar": 70, "cr": 55, "ra": 30, "rp": 200, "wc": 520, "as_": 70, "cs": 55, "wa": 70, "wp": 240, "dw": 270, "dh": 73}
    assert got == official
    assert r.read.waits == r.write.waits == 0 and not r.read.stuck and not r.write.stuck


# De la misma pregunta: el motor no lo mira. ADS*: no hay esa señal. RCS y WCS: la solución resta lo que tarda el decodificador en
# soltar el CS. RC y WC de recuperación: tiempo hasta el ADS* siguiente. Y la pregunta 2 (68HC11) da los tiempos respecto a E, no a ciclos.
UBC_UNSUPPORTED = {"table4": ("ADS", "AH", "AS", "CH", "CS"), "table5": ("RCS", "RC"), "table6": ("WCS", "WC"), "question2": 8}


def test_ubc_count():
    assert 14 + sum(len(v) for k, v in UBC_UNSUPPORTED.items() if k != "question2") == 2 + 7 + 6 + 8


def test_mustansiriyah_460_and_660():
    r = M.study(replace(_EPROM, glue={}))
    row = next(x for x in r.read.rows if x.key == "aa")
    assert M.room(row, 0, F(200)) == 460 and M.room(row, 1, F(200)) == 660


def test_umbc_eprom_needs_a_wait():
    r = M.study(_EPROM)
    assert r.read.waits == 1 and _margins(r.read, F(200))["ce"] == -2
    assert M.study(replace(_EPROM, glue={})).read.waits == 0        # es el decodificador el que obliga


def test_renesas_two_waits():
    """Parcial: la nota pone dos esperas y no dice que sean las mínimas; que el dato se lee al acabar T2 es lectura nuestra de la figura."""
    assert M.study(_SRAM).read.waits == 2 and M.study(_SRAM).write.waits <= 2


def test_against_the_short_formula():
    """Sin retardos ni piezas y en un ciclo, tiene que dar lo de ``verificar_temporizacion_memoria``, que es otra cuenta."""
    r = random.Random(3)
    for _ in range(300):
        t, aa, su, wp, w = (r.randint(20, 200) for _ in range(5))
        old = verificar_temporizacion_memoria(str(t), str(aa), str(su), str(wp), str(w))
        got = M.study(M.Link(f"{t} ns", "1", {"addr": ("1", "0"), "rd": ("1", "0"), "look": ("2", ""), "rdEnd": ("2", "0"), "wr": ("1", ""), "wrEnd": ("2", "")}, {"setup": str(su), "wrWide": str(w)}, {"aa": str(aa), "wp": str(wp)}))
        assert got.read.waits == old.estados_espera_lectura
        assert next(x for x in got.read.rows if x.key == "aa").margin(0, F(t)) == F(str(old.margen_lectura))
        assert next(x for x in got.write.rows if x.key == "wp").margin(0, F(t)) == F(str(old.margen_escritura))


def test_fewest_waits_and_fastest_clock():
    """Con una espera menos no llega, y con el reloj un poco más rápido tampoco; el mismo caso, rehecho entero."""
    for x in (_EPROM, _UART, _SRAM):
        r = M.study(x)
        p = r.marks.period
        for name in ("read", "write"):
            side = getattr(r, name)
            if side.waits:
                assert any(q.margin(side.waits - 1, p) < 0 for q in side.rows if q.waits)
            assert all(q.margin(side.waits, p) >= 0 for q in side.rows if q.waits)
            fast = M.fastest(side.rows, side.waits, p)
            if fast:
                at = getattr(M.study(replace(x, clock=f"{float(fast) + 0.0001:.6f} ns")), name)
                over = getattr(M.study(replace(x, clock=f"{float(fast) - 0.001:.6f} ns")), name)
                assert at.waits <= side.waits and not at.stuck
                assert over.waits > side.waits or over.stuck
    assert M.fastest((), 0, F(10)) == 0
    dead = M.study(M.put(_UART, "memory", "dh", "200")).write
    assert [q.key for q in dead.stuck] == ["dh"] and M.fastest(dead.rows, 5, F(200)) is None


def test_each_piece_takes_its_time():
    base = {r.key: r.has for r in M.study(_SRAM).read.rows}
    for glue, keys in (("dec", {"ce"}), ("latch", {"aa", "ce"}), ("buf", {"aa", "ce", "oe"})):
        now = {r.key: r.has for r in M.study(M.put(_SRAM, "glue", glue, "7")).read.rows}
        assert {k for k in base if base[k] - now[k] == 7} == keys and {k for k in base if base[k] != now[k]} == keys


def test_what_is_written():
    assert M.span("10-165", "x") == (10, 165) == M.span("10 a 165", "x") == M.span("10..165 ns", "x") and M.span("7,5", "x") == (0, F(15, 2)) and M.span("", "x") == (0, 0)
    assert M.width("2T-75", "x") == (2, -75) and M.width("T", "x") == (1, 0) and M.width("133−30", "x") == (0, 103) and M.width("0,5t + 3 ns", "x") == (F(1, 2), 3)
    assert M.period("5 MHz") == 200 == M.period("200ns") == M.period("5") and M.period("1 GHz") == 1 and M.period("500 kHz") == 2000
    for bad in (("", "clock", ""), ("", "clock", "0"), ("", "clock", "rápido"), ("", "cycles", "0"), ("", "cycles", "17"), ("", "cycles", "x"), ("memory", "aa", "-5"), ("memory", "aa", "nan"), ("glue", "dec", "1e5"), ("cpu", "rdWide", "2X"), ("cpu", "hold", "10-20")):
        with pytest.raises(ValidationError):
            M.study(M.put(_EPROM, *bad))
    for key, text, col in (("rd", "165-10", 1), ("rd", "9", 0), ("rd", "0", 0), ("rd", "4", 0), ("addr", "", 0), ("wr", "4,5", 0), ("rd", "2,3", 0)):
        with pytest.raises(ValidationError):
            M.study(M.put(_EPROM, "signals", key, text, col))
    with pytest.raises(ValidationError, match="más de 31"):
        M.study(M.put(_EPROM, "memory", "aa", "90000"))


def test_blank_is_not_looked_at():
    r = M.study(M.Link("5 MHz", "4", {"addr": ("1", "")}, {}, {k: "10" for k, _s, _t in M.READ + M.WRITE}, {}))
    assert [q.key for q in r.read.rows] == ["rc"] and [q.key for q in r.write.rows] == ["wc"]


@pytest.mark.parametrize("kind", [k for k, _n in T.TASKS])
def test_drills(kind):
    """La respuesta sale también del caso que se abre arriba, que lo calcula el motor general."""
    seen = set()
    for seed in range(120):
        t = T.task(kind, seed)
        seen.add(t.given)
        assert T.judge(t.answer, t) == (True, "Correcto.") and all(T.judge(s, t) == (False, why) for s, why in t.slips), (seed, t)
        r = M.study(t.link)
        p, v = r.marks.period, float(t.answer.replace(",", "."))
        if kind == "waits":
            assert r.read.waits == v
        elif kind == "clock":
            assert float(1000 / M.fastest(r.read.rows, 0, p)) == pytest.approx(v, abs=0.006)
        else:
            assert float(M.room(r.read.rows[0], 0, p)) == pytest.approx(v, abs=0.006) and v > 0
        assert not re.search(r"\d\.\d", " ".join((*t.given, *t.steps)))
    assert len(seen) > 100
    for bad in ("", "muchas", "nan", "inf"):
        with pytest.raises(ValidationError):
            T.judge(bad, T.task(kind, 0))
