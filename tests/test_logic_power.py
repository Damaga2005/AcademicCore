# SPDX-License-Identifier: MIT
"""Consumo y reloj parado (UI-11): contra la integral de la corriente, contra el motor, contra muestras muy juntas y un ejemplo publicado."""

from __future__ import annotations

import random
from dataclasses import replace
from fractions import Fraction as F

import pytest

from academic_core.application import logic_gated_clock as G
from academic_core.application import logic_power as P
from academic_core.domain.digital.test_consumo_pipe import estimar_ahorro_clock_gating
from academic_core.errors import ValidationError


def test_against_counting_charges():
    """Ciclo a ciclo: cada subida toma C·V de carga de la fuente, a V."""
    r = random.Random(1)
    for _ in range(100):
        cap, ck, leak, busy, act = r.randint(1, 900), r.randint(0, 90), r.randint(0, 9), r.randint(0, 100), r.randint(0, 100)
        v, f, idle = F(r.randint(5, 20), 10), r.randint(1, 900), r.choice(("run", "clock", "off"))
        c = P.Chip((P.Block("a", f"{cap} pF", f"{act / 100}".replace(".", ","), f"{ck} pF", f"{leak} mA", str(busy), idle),), str(float(v)).replace(".", ","), f"{f} MHz")
        joules = F(0)
        for cycle in range(100):                            # 100 ciclos: trabaja en los primeros
            work = cycle < busy
            if work or idle == "run":
                joules += F(ck, 10**12) * v * v + F(act, 100) * F(cap, 10**12) * v * v
            if work or idle != "off":
                joules += F(leak, 1000) * v / (f * 10**6)
        assert P.bill(c).total == joules / F(100, f * 10**6)


def test_against_the_engine():
    r = random.Random(2)
    for _ in range(100):
        ck, busy, cell = r.randint(1, 500), r.randint(0, 100), r.randint(0, 40)
        c = P.Chip((P.Block("a", "0", "0", f"{ck} pF", "0", str(busy), "clock"),), "1", "1 GHz", f"{cell} pF")
        b = P.bill(c)
        want = estimar_ahorro_clock_gating("1", str((100 - busy) / 100), str(cell / ck)).ahorro_porcentaje
        assert float((b.before - b.total) / b.before * 100) == pytest.approx(float(want), abs=1e-9)


def test_volts_for_a_speed():
    for v0, vt in ((1.0, 0.3), (1.2, 0.0), (0.8, 0.45)):
        speed = lambda v: (v - vt) ** 2 / v  # noqa: B023, E731
        for ratio in (0.05, 0.3, 0.7, 1.0):
            v = P.volts_for(ratio, v0, vt)
            assert vt <= v <= v0 + 1e-12 and speed(v) / speed(v0) == pytest.approx(ratio)


def test_the_task():
    c = P.EXAMPLES[2][1]
    t = P.job(c)
    e = {w.name: w.energy for w in t.ways}
    # a mano: Cef = 0,1·300 + 40 = 70 pF; 0,9 V; 10⁶ ciclos en 1 ms de 4
    assert e["Deprisa, y apagar"] == pytest.approx(70e-12 * 0.81 * 1e6 + 0.08 * 0.9 * 1e-3)
    assert e["Deprisa, y parar el reloj"] == pytest.approx(70e-12 * 0.81 * 1e6 + 0.08 * 0.9 * 4e-3) == e["Despacio, con la misma tensión"]
    assert e["Deprisa, y el reloj sigue"] == pytest.approx(e["Deprisa, y parar el reloj"] + 40e-12 * 0.81 * 3e6)
    assert min(y for _x, y in t.curve) >= t.best.energy * (1 - 1e-12)
    cold = P.job(replace(c, blocks=(replace(c.blocks[0], leak="0"),)))
    assert cold.best.freq == pytest.approx(cold.least)      # sin fugas, cuanto más despacio mejor
    assert t.best.freq > t.least * 1.5                      # con muchas, no


def test_published_harris():
    """D. Harris, *CMOS VLSI Design* 4.ª ed., transparencias 7 (Power), «Dynamic Power Example»: 27 nF, 171 nF y 6,1 W."""
    c = P.Chip((P.Block("logic", "50M × 12 λ", "0.1"), P.Block("memory", "950M × 4 λ", "0.02")), "1.0", "1 GHz", lam="0.025", per="1.8")
    b = P.bill(c)
    assert [x.cap for x in b.blocks] == [F(27, 10**9), F(171, 10**9)] and round(float(b.total), 1) == 6.1


@pytest.mark.parametrize("kw, says", [({"size": "x"}, "Capacidad"), ({"size": "5M × λ"}, "Capacidad|Anchura"), ({"act": "2"}, "de 0 a 1"), ({"clock": "3 V"}, "Reloj"), ({"leak": "-1"}, "Fugas"), ({"busy": "101"}, "de 0 a 100"), ({"name": " "}, "su nombre"), ({"idle": "?"}, "no se puede")])
def test_wrong_blocks(kw, says):
    with pytest.raises(ValidationError, match=says):
        P.bill(P.Chip((replace(P.Block("a"), **kw),)))


@pytest.mark.parametrize("kw, says", [({"volts": "0"}, "Tensión"), ({"freq": "x"}, "Frecuencia"), ({"limit": "1 us"}, "no da tiempo"), ({"vt": "2"}, "umbral"), ({"cycles": "0"}, "Ciclos"), ({"limit": "0"}, "Plazo")])
def test_wrong_tasks(kw, says):
    with pytest.raises(ValidationError, match=says):
        P.job(replace(P.EXAMPLES[0][1], **kw))


# -- el reloj parado ------------------------------------------------------------------------------
def test_against_samples():
    """La salida, muestra a muestra, con el latch llevado paso a paso."""
    r = random.Random(3)
    for _ in range(300):
        kind, t = r.choice(("and", "or", "latch")), r.choice((8, 10, 14))
        times = sorted(r.sample(range(1, 5 * t), r.randint(1, 6)))
        g = G.gated(kind, str(t), "; ".join(map(str, times)))
        held = 0
        for k in range(int(g.end) * 2):                     # muestras en los cuartos, nunca en un cambio
            at = F(2 * k + 1, 4)
            ck, en = int(at % t < F(t, 2)), sum(x <= at for x in times) % 2
            if not ck:
                held = en
            want = {"and": ck & en, "or": ck | (1 - en), "latch": ck & held}[kind]
            assert G._level(g.out, at) == want, (kind, t, times, at)
        if kind == "latch":
            assert not g.cut and g.whole == g.wanted
        safe = all((x % t >= F(t, 2)) if kind == "and" else (0 < x % t <= F(t, 2)) for x in times)
        if kind == "and" and safe and not any(x % t == 0 for x in times):
            assert not g.cut


def test_a_cut_pulse():
    g = G.gated("and", "20", "5; 47")
    assert g.cut == (5, 47) and g.whole == 1
    assert G.gated("latch", "20", "5; 47").cut == () and G.gated("and", "20", "12; 53").cut == ()
    assert G.gated("or", "20", "3; 44").cut == () and G.gated("or", "20", "12; 53").cut


@pytest.mark.parametrize("args, says", [(("?", "10", "3"), "no está"), (("and", "0", "3"), "Periodo"), (("and", "10", ""), "Cambios"), (("and", "10", "5; 3"), "en orden"), (("and", "10", "x"), "Cambios"), (("and", "1", "900"), "40 ciclos")])
def test_wrong_gates(args, says):
    with pytest.raises(ValidationError, match=says):
        G.gated(*args)


# -- practicar ------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["switch", "gate", "scale", "energy"])
def test_exercises(kind):
    """La respuesta se vuelve a sacar de los números del enunciado; y, si se puede abrir arriba, sale lo mismo."""
    import re

    from academic_core.application import logic_power_drill as T
    for seed in range(60):
        t = T.task(kind, seed)
        n = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:,\d+)?", " ".join(t.given))]
        got = float(t.answer.replace(",", "."))
        if kind == "switch":
            assert got == pytest.approx(n[0] * 1e-12 * n[1] * n[2] ** 2 * n[3] * 1e6 * 1e3, abs=1e-3)
            assert float(P.bill(t.chip).total) * 1e3 == pytest.approx(got, abs=1e-3)
        elif kind == "gate":
            ck, logic, rest, busy = n
            after = rest + (ck + logic) * busy / 100
            assert got == pytest.approx(100 * (1 - after / (ck + logic + rest)), abs=1e-3)
        elif kind == "scale":
            f0, f1 = n[2:] or (1, 1)
            assert got == pytest.approx(100 * (1 - n[1] ** 2 * f1 / (n[0] ** 2 * f0)), abs=1e-3)
        else:
            cap, v, leak, m, f = n
            assert got == pytest.approx((cap * 1e-12 * v * v + leak * 1e-3 * v / (f * 1e6)) * m * 1e6 * 1e6, abs=1e-3)
            assert next(w.energy for w in P.job(t.chip).ways if w.name == "Deprisa, y apagar") * 1e6 == pytest.approx(got, abs=1e-3)
        assert T.judge(t.answer, t) == (True, "Correcto.") and T.judge(t.answer + " " + t.unit, t)[0]
        for wrong, said in t.slips:
            good, why = T.judge(wrong, t)
            assert not good and why != "No es eso."
        for bad in ("", "¿?", "nan"):
            with pytest.raises(ValidationError):
                T.judge(bad, t)
