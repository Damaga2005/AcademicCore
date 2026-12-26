# SPDX-License-Identifier: MIT
"""La carta de Smith y las redes de adaptación, contra matrices ABCD con números complejos de coma flotante."""

from __future__ import annotations

import cmath
import math
import random
from decimal import Decimal

import pytest

from academic_core.application import circuit_tools as T
from academic_core.application import smith_bench as B
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.rf import matching_network as M


def _z(net, load, z0, f0, f):
    """La impedancia de entrada, pieza a pieza desde la carga. No usa nada del motor."""
    ratio, w = f / f0, 2 * math.pi * f
    z = complex(load.real, load.imag * (ratio if load.imag > 0 else 1 / ratio))
    for p in net.pieces:
        value = float(p.value)
        if p.where == "line":
            t, line = 1j * math.tan(2 * math.pi * value * ratio), float(p.z0)
            z = line * (z + line * t) / (line + z * t)
            continue
        if p.part in ("L", "C"):
            own = 1j * w * value if p.part == "L" else 1 / (1j * w * value)
        else:
            t = 1j * math.tan(2 * math.pi * value * ratio)
            own = z0 * t if p.part == "short" else z0 / t
        z = z + own if p.where == "series" else z * own / (z + own)
    return z


LOADS = [complex(r, x) for r in (5, 50, 75, 400) for x in (-300, -20, 0, 35, 250)] + [complex(12, -85), complex(200, -100)]


@pytest.mark.parametrize("family", M.FAMILIES)
@pytest.mark.parametrize("load", [z for z in LOADS if z != 50])
def test_every_network_matches_by_an_independent_calculation(family, load):
    given = DecimalComplex(Decimal(str(load.real)), Decimal(str(load.imag)))
    nets = M.networks(family, given, Decimal(50), Decimal(10) ** 9)
    assert nets
    for net in nets:
        z = _z(net, load, 50, 1e9, 1e9 * (1 + 1e-12))
        assert abs((z - 50) / (z + 50)) < 1e-6
        for ratio in (0.7, 0.93, 1.21):
            z = _z(net, load, 50, 1e9, 1e9 * ratio)
            got = M.reflection(net, M.RfLoad(given), Decimal(50), Decimal(10) ** 9, Decimal(str(ratio)))
            assert abs(complex(float(got.re), float(got.im)) - (z - 50) / (z + 50)) < 1e-9


def test_there_are_four_lc_networks_only_when_the_load_allows_them():
    """Con R < Z₀ hay dos más si |Z|² ≥ R·Z₀: la pieza en paralelo puede ir primero."""
    def count(re, im):
        return len(M.networks("lc", DecimalComplex(Decimal(re), Decimal(im)), Decimal(50), Decimal(10) ** 9))
    assert (count(12, -85), count(12, 20), count(12, 22), count(100, 50), count(100, 0)) == (4, 2, 4, 2, 2)


@pytest.mark.parametrize("load", [12 - 85j, 100 + 50j, 30 + 5j])
def test_the_band_ends_where_the_swr_is_reached(load):
    given = M.RfLoad(DecimalComplex(Decimal(str(load.real)), Decimal(str(load.imag))))
    for family in M.FAMILIES:
        for net in M.networks(family, given.z, Decimal(50), Decimal(10) ** 9):
            ends = M.band(net, given, Decimal(50), Decimal(10) ** 9, Decimal(1) / 3)
            for end in ends:
                if end:
                    z = _z(net, load, 50, 1e9, 1e9 * float(end))
                    assert abs((z - 50) / (z + 50)) == pytest.approx(1 / 3, abs=1e-6)
            lo, hi = float(ends[0] or 0.05), float(ends[1] or 3)
            for k in range(1, 40):                                         # y dentro no se pasa en ningún punto
                z = _z(net, load, 50, 1e9, 1e9 * (lo + (hi - lo) * k / 40))
                assert abs((z - 50) / (z + 50)) < 1 / 3 + 1e-6


@pytest.mark.parametrize(("texts", "want"), [
    (dict(load="200-100j", z0="100", f="500 MHz"), {("C", 0.92e-12, "L", 38.8e-9), ("L", 46.1e-9, "C", 2.61e-12)}),
    (dict(load="60-80j", family="stub_shunt"), {(0.110, 0.095), (0.260, 0.405)}),
    (dict(load="100+80j", family="stub_series"), {(0.120, 0.397), (0.463, 0.103)}),
])
def test_the_textbook_designs_come_out(texts, want):
    """Ejemplos 5.1 a 5.3 de Pozar, «Microwave Engineering» (4.ª ed.). Los resultados se han citado sin el libro delante y
    allí se leen sobre la carta: sirven de contraste, no como validación oficial. Tolerancia: 1 %, o 0,0015 λ."""
    z0 = Decimal(texts.get("z0", "50"))
    load = B.complex_of(texts["load"], "Z")
    nets = M.networks(texts.get("family", "lc"), load, z0, Decimal(500) * 10 ** 6)
    for one in want:
        if len(one) == 4:
            assert any([p.part for p in n.pieces] == [one[0], one[2]] and all(float(p.value) == pytest.approx(v, rel=0.01) for p, v in zip(n.pieces, one[1::2], strict=True)) for n in nets)
        else:
            assert any(all(abs(float(p.value) - v) < 0.0015 for p, v in zip(n.pieces, one, strict=True)) for n in nets)


# --------------------------------------------------------------------------- lo que se escribe

@pytest.mark.parametrize(("text", "want"), [("100+50j", 100 + 50j), ("100 - j50", 100 - 50j), ("j50", 50j), ("-j", -1j), ("1,5k-0,3kj", 1500 - 300j), ("50∠30°", cmath.rect(50, math.pi / 6)), ("0.72 < -116", cmath.rect(0.72, math.radians(-116))),
                                          ("2e2+1e1j", 200 + 10j), ("50 + 50i Ω", 50 + 50j), (".5−.25j", 0.5 - 0.25j)])
def test_a_complex_is_read_as_written(text, want):
    z = B.complex_of(text, "Z")
    assert abs(complex(float(z.re), float(z.im)) - want) < 1e-9


@pytest.mark.parametrize("given", [dict(load="hola"), dict(load="1+2+3"), dict(load="100+"), dict(load="5e99"), dict(load="nan"), dict(load="inf+3j"), dict(load="-50"), dict(z0="0"), dict(z0="-3"), dict(f="0"), dict(er="0"),
                                   dict(length="3 pies"), dict(length="nan"), dict(length="1e9"), dict(loss="-1"), dict(loss="900"), dict(swr="1"), dict(swr="x")])
def test_what_makes_no_sense_is_an_error(given):
    b = B.study(given)
    assert b.error and b.error[0].isupper() and not b.kpi and not b.solutions and not b.plots


def test_the_four_ways_of_giving_a_load_agree():
    z = 100 + 50j
    y, g = 1000 / z, (z - 50) / (z + 50)
    said = [B.study(t).kpi for t in (dict(load="100+50j"), dict(way="norm", load="2+1j"), dict(way="y", load=f"{y.real}{y.imag:+}j"), dict(way="gamma", load=f"{g.real}{g.imag:+}j"))]
    assert all(k == said[0] for k in said)
    assert B.study(dict(load="abierto")).kpi == B.study(dict(way="y", load="0")).kpi == B.study(dict(way="gamma", load="1")).kpi


def _kpi(b, name):
    return next(k["value"] for k in b.kpi if k["name"] == name)


def test_the_line_against_an_independent_calculation():
    rng = random.Random(7)
    for _ in range(25):
        z, turns, loss = complex(rng.uniform(1, 300), rng.uniform(-200, 200)), rng.uniform(0.01, 2), rng.uniform(0, 6)
        b = B.study(dict(load=f"{z.real:.4f}{z.imag:+.4f}j", length=f"{turns:.6f}", loss=f"{loss:.4f}", family="quarter"))
        g = (complex(round(z.real, 4), round(z.imag, 4)) - 50) / (complex(round(z.real, 4), round(z.imag, 4)) + 50)
        end = g * 10 ** (-round(loss, 4) / 10) * cmath.exp(-4j * math.pi * round(turns, 6))
        line = next(t for t in b.plots["smith"] if t.role == "line")
        assert abs(complex(float(line.x[-1]), float(line.y[-1])) - end) < 1e-9
        assert abs(complex(float(line.x[0]), float(line.y[0])) - g) < 1e-9


def test_a_negative_length_undoes_the_line():
    """Lo que se mide a la entrada, visto desde la carga: ida y vuelta dan lo mismo."""
    ahead = B.study(dict(load="75.36+44.27j", length="3000 mm", er="2.25", loss="0.4", f="100 MHz"))
    line = next(t for t in ahead.plots["smith"] if t.role == "line")
    back = B.study(dict(way="gamma", load=f"{line.x[-1]:.12f}{line.y[-1]:+.12f}j", length="-3 m", er="2.25", loss="0.4", f="100 MHz"))
    assert _kpi(back, "Z_L") == _kpi(ahead, "Z_L") == "75,36 + j44,27 Ω"
    assert _kpi(back, "Z a la entrada") == _kpi(ahead, "Z a la entrada")


def test_the_standing_wave_has_its_maximum_where_it_says():
    b = B.study(dict(load="100+50j", length="1"))
    wave = next(t for t in b.plots["wave"] if t.role == "voltage")
    size = abs(50 + 50j) / abs(150 + 50j)
    assert float(max(wave.y)) == pytest.approx(1 + size, abs=2e-3) and float(min(wave.y)) == pytest.approx(1 - size, abs=2e-3)
    top = float(wave.x[wave.y.index(max(wave.y[:61]))])
    assert _kpi(b, "Primer máximo de tensión").startswith("0,0369 λ") and top == pytest.approx(0.0369 * 0.299792458, abs=0.003)


@pytest.mark.parametrize(("texts", "why"), [(dict(load="50"), "ya es"), (dict(load="abierto"), "sin parte resistiva"), (dict(load="30j"), "sin parte resistiva"), (dict(load="-20+10j"), "resistencia negativa")])
def test_when_there_is_nothing_to_match_it_says_why(texts, why):
    b = B.study(texts)
    assert not b.error and why in b.why and not b.solutions and b.netlist == ""


def test_commercial_values_are_not_shown_as_a_perfect_match():
    exact, real = B.study(dict(load="12-85j", length="0")), B.study(dict(load="12-85j", length="0", series="E12"))
    assert {s["swr"] for s in exact.solutions} == {"1"} and "1" not in {s["swr"] for s in real.solutions}
    assert any("deja de ser 1" in n for n in real.notes)


@pytest.mark.parametrize("load", ["12-85j", "100+50j", "0.72<-116"])
def test_the_circuit_for_the_solver_is_matched(load):
    """La netlist, leída de nuevo y resuelta nodo a nodo: adaptada, a la entrada llega la mitad de la tensión y en fase."""
    from academic_core.application import circuit_rig as G
    from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
    given = dict(load=load, length="0", f="433 MHz", way="gamma" if "<" in load else "z")
    for k in range(len(B.study(given).solutions)):
        circuit = G.load(G.rig(B.study(given | {"pick": str(k)}).netlist), []).circuit
        s = DecimalComplex(Decimal(0), Decimal(2 * math.pi * 433e6))
        v = MnaS(circuit).resuelve(s, {"V1": Decimal(1)})["a"]
        assert abs(complex(float(v.re), float(v.im)) - 0.5) < 2e-5           # la netlist lleva seis cifras


@pytest.mark.parametrize("key", [e[0] for e in B.EXAMPLES])
def test_the_examples_have_everything_to_show(key):
    texts = next(e[2] for e in B.EXAMPLES if e[0] == key)
    b = B.study(texts)
    assert not b.error and b.kpi and set(b.plots) >= {"smith", "wave"} and (b.solutions or b.why)
    assert all(abs(x) <= Decimal("1.000001") and abs(y) <= Decimal("1.000001") for t in b.plots["smith"] for x, y in zip(t.x, t.y, strict=True))


def test_the_grid_is_the_smith_chart():
    """Cada punto de la rejilla tiene la r o la x de su rótulo."""
    for t in B.chart_grid()[2:]:
        zs = [(1 + g) / (1 - g) for g in (complex(float(x), float(y)) for x, y in zip(t.x, t.y, strict=True)) if abs(1 - g) > 1e-3]
        r, x = [z.real for z in zs], [z.imag for z in zs]
        value = r if max(r) - min(r) < max(x) - min(x) else x
        assert max(value) - min(value) < 1e-6 and round(abs(value[0]), 6) in (0.2, 0.5, 1, 2, 5)
        assert min(r) > -1e-9


# --------------------------------------------------------------------------- lo corregido en las calculadoras

def test_the_amplifier_networks_present_what_the_transistor_needs():
    """Terminada en Z₀ y vista desde el transistor, cada red da Γ_Ms o Γ_ML. Antes daba el conjugado."""
    def polar(size, angle):
        return cmath.rect(size, math.radians(angle))
    s11, s12, s21, s22 = polar(0.6, -60), polar(0.05, 26), polar(1.9, 81), polar(0.5, -60)
    found = T._engine()[1]["CI-CALC-amplificador-rf"]("0.6∠-60", "0.05∠26", "1.9∠81", "0.5∠-60", "50 ohm", "4 GHz")
    seen = {}
    for port, nets in found.valor["redes"].items():
        assert nets
        for net in nets:
            x, b = 1j * float(net["X_serie"]), 1j * float(net["B_paralelo"])
            z = x + 1 / (1 / 50 + b) if net["topologia"] == "series-then-shunt" else 1 / (b + 1 / (50 + x))
            seen.setdefault(port, []).append((z - 50) / (z + 50))
    for source in seen["entrada"]:
        for out in seen["salida"]:
            gin, gout = s11 + s12 * s21 * out / (1 - s22 * out), s22 + s12 * s21 * source / (1 - s11 * source)
            assert abs(source - gin.conjugate()) < 1e-9 and abs(out - gout.conjugate()) < 1e-9     # adaptación conjugada en los dos puertos


@pytest.mark.parametrize(("load", "value", "final"), [("C", "100 pF", "2 V"), ("C", "40 pF", "2 V"), ("L", "300 nH", "0 V"), ("L", "100 nH", "0 V"), ("L", "5 uH", "0 V")])
def test_a_reactive_end_of_line(load, value, final):
    """Ni R_L ni las mesetas del caso resistivo valen con C o L; el valor final es V_g o 0."""
    r = T.run("rebotes", dict(z0="50", rg="25", vg="2", t_ida="10 ns", carga=load, **{load.lower(): value}))
    assert r.checked and [v["value"] for v in r.values if v["key"] == "VL_inf"] == [final]
    assert not {"Gamma_L", "VL_inf_serie"} & {v["key"] for v in r.values}
    number = float(value.split()[0]) * {"pF": 1e-12, "nH": 1e-9, "uH": 1e-6}[value.split()[1]]
    tau, v1 = (50 * number, 4 / 3) if load == "C" else (number / 50, 4 / 3)
    for t, v in r.tables[0]["points"]:
        decay = math.exp(-(t - 1e-8) / tau)
        assert v == pytest.approx(2 * v1 * (1 - decay if load == "C" else decay), abs=1e-9)
    early = [(t, v) for t, v in r.tables[1]["points"] if 1.05e-8 < t < 2.95e-8]       # la de todos los rebotes, antes del primero
    assert len(early) > 5
    for t, v in early:
        decay = math.exp(-(t - 1e-8) / tau)
        assert v == pytest.approx(2 * v1 * (1 - decay if load == "C" else decay), abs=0.02)


def test_a_wave_along_z_is_tem():
    assert [v["value"] for v in T.run("onda-plana", dict(kz="-2j", campo="E", componentes="x")).values if v["key"] == "tipo"] == ["TEM"]
    assert [v["value"] for v in T.run("onda-plana", dict(kz="-2j", kx="-1j", campo="E", componentes="y")).values if v["key"] == "tipo"] == ["TE"]
