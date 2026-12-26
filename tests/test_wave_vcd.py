# SPDX-License-Identifier: MIT
"""Abrir un VCD: uno escrito a mano con lo que suele traer, la ida y vuelta con el que escribe la app, y los rotos."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.application import logic_waves as W
from academic_core.application import wave_vcd as V
from academic_core.errors import ValidationError

TEXT = """$date hoy $end
$version otro programa $end
$comment con $ dentro $end
$timescale
   10 ns
$end
$scope module top $end
$var wire 1 ! clk $end
$var reg 4 " d [3:0] $end
$var real 64 # v $end
$scope module sub $end
$var wire 1 $ clk $end
$var wire 1 ! copia $end
$upscope $end
$upscope $end
$enddefinitions $end
#5
$dumpvars
0!
bx "
r1.5 #
1$
$end
#7
1!
b101 "
$comment un $dumpoff que no lo es $end
#9
0!
bz1 "
#12
"""


def test_a_mano():
    d = V.read(TEXT)
    assert list(d.runs) == ["top.clk", "d3", "d2", "d1", "d0", "top.sub.clk", "copia"] and d.zero == 50 and d.skipped == ("v",)
    assert d.runs["top.clk"] == ((D(0), D(20), "0"), (D(20), D(40), "1"), (D(40), D(70), "0")) == d.runs["copia"]
    # b101 en cuatro bits se rellena con 0; bz1, con z
    assert ["".join(d.runs[f"d{k}"][i][2] for k in (3, 2, 1)) for i in range(3)] == ["XXX", "010", "XXX"]
    assert d.runs["d0"] == ((D(0), D(20), "X"), (D(20), D(70), "1"))
    assert d.runs["top.sub.clk"] == ((D(0), D(70), "1"),)
    f = W.capture(TEXT)
    assert f.buses == {"d[3:0]": ("d3", "d2", "d1", "d0")} and f.end == 70 and len(f.notes) == 3


@pytest.mark.parametrize("example", W.EXAMPLES, ids=[e[0] for e in W.EXAMPLES])
def test_ida_y_vuelta(example):
    f = W.simulate(example[1], W.usual(W.read(example[1]), 16, example[2]), {k: v[1] for k, v in W.TIMES.items()})
    g = W.capture(W.as_vcd(f))
    assert g.end == f.end and {n: t.runs for n, t in g.tracks.items()} == {n: t.runs for n, t in f.tracks.items()}


def _small(body="#0\n0!\n#5\n1!\n#9\n", head="$timescale 1 ns $end $var wire 1 ! a $end"):
    return f"{head} $enddefinitions $end\n{body}"


def test_rotos():
    assert V.read(_small()).runs == {"a": ((D(0), D(5), "0"), (D(5), D(9), "1"))}
    for text, said in ((_small("#0\n0!\n"), "no avanza"), (_small("#5\n0!\n#3\n1!\n"), "hacia atrás"), (_small("#0\n7!\n#5\n"), "cambio"), (_small("#0\nb12 !\n#5\n"), "cambio"), (_small("#0\nb1\n"), "cambio"),
                       (_small(head="$timescale 3 ns $end $var wire 1 ! a $end"), "escala"), (_small(head="$timescale 1 ns $end"), "ninguna señal"), (_small(head="$var wire x ! a $end"), "señal"), ("$date $end", "enddefinitions"), (" " * (V.MAX_VCD + 1), "grande")):
        with pytest.raises(ValidationError, match=said):
            V.read(text)


def test_mas_de_las_que_caben():
    head = "$timescale 1 ps $end $var wire 40 ! ancho [39:0] $end"
    d = V.read(_small("#0\nb0 !\n#2000\nb1 !\n#5000\n", head))
    assert len(d.runs) == 32 and len(d.extra) == 8 and d.runs["ancho39"] == ((D(0), D(5), "0"),)
    assert any("8 más" in n for n in W.capture(_small("#0\nb0 !\n#2000\nb1 !\n#5000\n", head)).notes)
