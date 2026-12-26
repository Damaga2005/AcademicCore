# SPDX-License-Identifier: MIT
"""UI-12, «Simular y medir»: los seis análisis contra valores hechos a mano, y los fallos del motor que salieron."""

from __future__ import annotations

import math
import re
from decimal import Decimal

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S

RC = X.example("rc")[0]                                        # 10 V, 1 kΩ, 1 µF
SWITCH = "V1 a 0 10\nS1 a b abierto cerrado\nR1 b c 1k\nC1 c 0 1u IC=2\nR2 c 0 1k"
ISRC = "I1 0 a 2m\nR1 a 0 1k\nR2 a b 1k\nC1 b 0 1u"           # 2 mA hacia «a»: 2 V


def run(text, kind, probes=(), **asked) -> S.Run:
    r = S.simulate(text, kind, list(probes), asked)
    assert r.error == "", r.error
    return r


def curve(r: S.Run, name: str) -> S.Curve:
    return next(c for c in r.curves if c.name == name)


def near(c: S.Curve, x: float) -> float:
    return float(S.at(c, x))


@pytest.mark.parametrize("key", list(X.TITLES))
@pytest.mark.parametrize("kind", ["op", "dc", "ac"])
def test_every_typical_circuit_runs_without_choosing_anything(key, kind):
    r = S.simulate(X.example(key)[0], kind, [], {})
    assert r.error or r.checked and (r.curves or r.data.get("rows"))
    if r.error:                                                # solo lo que de verdad no se puede: alterna sin fuente
        assert kind != "op" and len(r.error) > 20, r.error


# -- punto de trabajo -------------------------------------------------------------------------------
def test_point_gives_volts_currents_and_who_delivers():
    r = run(X.example("puente")[0], "op")
    assert r.data["volts"]["b"] == "7,5 V" and r.data["volts"]["c"] == "7,125 V"
    rows = {x["ref"]: x for x in r.data["rows"]}
    assert rows["V1"]["gives"] and rows["I1"]["gives"] and not rows["R1"]["gives"] and rows["R3"]["i"] == "375 µA"
    assert all(c["ok"] for c in r.data["checks"]) and len(r.data["checks"]) == 2


# -- barrido ------------------------------------------------------------------------------------------
def test_sweep_goes_through_the_divider_and_says_the_slope():
    r = run(X.example("divisor")[0], "dc")
    b = curve(r, "V(b)")
    ratio = b.y[-1] / b.x[-1]
    assert all(float(y) == pytest.approx(float(x) * float(ratio), abs=1e-9) for x, y in zip(b.x, b.y, strict=True))
    assert any(f"pendiente {float(ratio):.4g}".replace(".", ",") in k["note"] for k in r.data["kpi"])


def test_sweep_with_a_capacitor_and_with_a_current_probe():
    """Un C hacía rehusar el barrido exacto (fallo del motor)."""
    r = run(RC, "dc", ["V(out)", "I(R1)"])
    assert [float(y) for y in curve(r, "V(out)").y] == pytest.approx([float(x) for x in curve(r, "V(out)").x])
    assert max(abs(float(y)) for y in curve(r, "I(R1)").y) < 1e-9 and curve(r, "I(R1)").unit == "A"


# -- frecuencia ---------------------------------------------------------------------------------------
def test_bode_of_the_rc_and_its_cut():
    r = run(RC, "ac")
    out, fc = curve(r, "V(out)"), 1 / (2 * math.pi * 1e-3)
    for f, y, p in zip(out.x, out.y, out.phase, strict=True):
        assert float(y) == pytest.approx(-10 * math.log10(1 + (float(f) / fc) ** 2), abs=1e-3)
        assert float(p) == pytest.approx(-math.degrees(math.atan(float(f) / fc)), abs=1e-2)
    assert [float(c[0]) for c in r.data["cuts"]] == pytest.approx([fc], rel=2e-3)


def test_bode_excites_only_the_chosen_source():
    """Con dos fuentes, la otra se apaga: antes el camino exacto las dejaba encendidas."""
    r = run("V1 a 0 AC 5\nV2 b 0 AC 3\nR1 a c 1k\nR2 b c 1k\nC1 c 0 1n", "ac", ["V(c)"], entry="a", to="10")
    assert near(curve(r, "V(c)"), 1) == pytest.approx(20 * math.log10(0.5), abs=1e-3)


# -- transitorio --------------------------------------------------------------------------------------
def test_scope_charges_the_rc_from_rest():
    r = run(RC, "tr", ["V(out)", "I(R1)"], start="rest")
    for t in (0.5e-3, 1e-3, 3e-3):
        assert near(curve(r, "V(out)"), t) == pytest.approx(10 * (1 - math.exp(-t / 1e-3)), abs=0.02)
        assert near(curve(r, "I(R1)"), t) == pytest.approx(0.01 * math.exp(-t / 1e-3), abs=2e-5)


def test_scope_starts_where_the_switch_left_it():
    r = run(SWITCH, "tr", ["V(c)"])                            # de IC=2 V a 10/2 V con τ = 500 Ω·1 µF
    for t in (0.0, 0.5e-3, 2e-3):
        assert near(curve(r, "V(c)"), t) == pytest.approx(5 - 3 * math.exp(-t / 0.5e-3), abs=0.02)


def test_scope_steady_sine_has_the_amplitude_of_the_bode():
    fc = 1 / (2 * math.pi * 1e-3)
    r = run(RC, "tr", ["V(in)", "V(out)"], start="steady", signals={"V1": {"shape": "sine", "amplitude": "1", "offset": "0", "freq": f"{fc:.6f}"}})
    y = [float(v) for v in curve(r, "V(out)").y]
    assert max(y) == pytest.approx(1 / math.sqrt(2), rel=5e-3) and min(y) == pytest.approx(-1 / math.sqrt(2), rel=5e-3)
    assert all(h["thd"] in ("0 %",) or float(h["thd"].split()[0].replace(",", ".")) < 0.5 for h in r.data["harmonics"])


def test_scope_waves_written_as_in_spice():
    r = run("V1 a 0 PULSE(0 5 0 1u 1u 0.5m 1m)\nR1 a b 1k\nC1 b 0 100n", "tr", ["V(a)", "V(b)"])
    assert near(curve(r, "V(a)"), 0.25e-3) == 5 and near(curve(r, "V(a)"), 0.75e-3) == 0
    assert near(curve(r, "V(b)"), 0.2e-3) == pytest.approx(5 * (1 - math.exp(-2)), abs=0.03)
    assert r.data["signals"][0]["shape"] == "written"


def test_distortion_of_square_and_triangle_waves():
    """Hasta el armónico 10: √(1/9+1/25+1/49+1/81) = 42,9 % y √(1/3⁴+1/5⁴+…) = 12 %."""
    for shape, low, high in (("square", 42.3, 43.5), ("triangle", 11.8, 12.2)):
        r = run(RC, "tr", ["V(in)"], start="steady", signals={"V1": {"shape": shape}})
        thd = float(r.data["harmonics"][0]["thd"].split()[0].replace(",", "."))
        assert low < thd < high, (shape, thd)


def test_current_source_keeps_its_sign_everywhere():
    """La fuente de corriente con «+» a masa cambiaba de signo en el transitorio y paraba el Bode."""
    assert run(ISRC, "op").data["volts"]["a"] == "2 V"
    r = run(ISRC, "tr", ["V(a)"], signals={"I1": {"shape": "sine", "amplitude": "1m", "offset": "2m", "freq": "10"}}, start="op")
    assert near(curve(r, "V(a)"), 0) == pytest.approx(2, abs=0.01) and max(float(y) for y in curve(r, "V(a)").y) > 2.9
    assert run(ISRC, "ac", ["V(b)"], entry="a").curves


def test_cursors_read_between_two_instants():
    r = run(RC, "tr", ["V(out)"], start="rest")
    read = S.between(r, "0", "1m")
    assert read["dt"] == "1 ms" and read["f"] == "1 kHz" and read["rows"][0]["b"].startswith("6,3")
    with pytest.raises(ValueError):
        S.between(r, "0", "algo")


# -- tolerancias --------------------------------------------------------------------------------------
def test_spread_repeats_with_its_seed_and_stays_inside_the_worst_case():
    ask = {"target": "fc_high", "tolR": "5", "tolC": "10", "n": "80"}
    a, b = run(RC, "mc", **ask), run(RC, "mc", **ask)
    assert a.data["raw"] == b.data["raw"] and run(RC, "mc", **ask, seed="2").data["raw"] != a.data["raw"]
    fc = 1 / (2 * math.pi * 1e-3)
    bins = a.data["bins"]
    assert sum(b[2] for b in bins) == 80 and fc / (1.05 * 1.1) * 0.999 <= bins[0][0] < bins[-1][1] <= fc / (0.95 * 0.9) * 1.001
    share = {s["name"]: s["part"] for s in a.data["share"]}     # (10/5)² = 4 a 1
    assert share["C1"] == pytest.approx(0.8, abs=0.02) and share["R1"] == pytest.approx(0.2, abs=0.02)


def test_spread_counts_who_fits_the_limits():
    r = run(X.example("divisor")[0], "mc", ["V(b)"], n="100", low="0", high="1000")
    assert any(k["name"] == "Cumplen" and k["value"] == "100 %" for k in r.data["kpi"])
    assert sum(b[2] for b in r.data["bins"]) == 100


# -- paramétrico y «¿qué valor necesito?» --------------------------------------------------------------
def test_family_gives_one_curve_per_value():
    r = run(RC, "par", what="R1", values="500 1k 2k", view="ac")
    assert [c.name for c in r.curves] == ["R1 = 500 Ω", "R1 = 1 kΩ", "R1 = 2 kΩ"]
    assert [row["cells"][-1] for row in r.data["rows"]] == ["318,3 Hz", "159,2 Hz", "79,59 Hz"]


def test_family_with_temperature_moves_the_transistor():
    r = run(X.example("bjt")[0], "par", ["V(c)"], what="TEMP")
    cells = [row["cells"][0] for row in r.data["rows"]]
    assert len(cells) >= 3 and len(set(cells)) == len(cells)


@pytest.mark.parametrize(("text", "probe", "ref", "target", "goal", "value"), [
    (RC, "V(out)", "R1", "fc_high", "1k", "159,2 Ω"),
    ("V1 a 0 12\nR1 a b 1k\nR2 b 0 2k", "V(b)", "R2", "V(b)", "6", "1 kΩ")])
def test_finds_the_value_that_gives_the_result(text, probe, ref, target, goal, value):
    found = S.find_value(text, [probe], ref, target, goal)
    assert found["value"] == value and {n["series"] for n in found["near"]} == {"E24", "E96"}


def test_says_when_no_value_can_give_it():
    found = S.find_value("V1 a 0 12\nR1 a b 1k\nR2 b 0 2k", ["V(b)"], "R2", "V(b)", "20")
    assert found.get("error") and not found.get("value")


# -- lo que no se puede ---------------------------------------------------------------------------------
@pytest.mark.parametrize(("text", "kind", "asked"), [
    ("R1 a", "op", {}), ("V1 a 0 5\nR1 a 0 1k", "dc", {"from": "5", "to": "5"}), (RC, "ac", {"from": "0"}), (RC, "tr", {"end": "-1"}),
    (RC, "mc", {"n": "muchas"}), (RC, "par", {"what": "R1", "values": "mil"}), (RC, "tr", {"signals": {"V1": {"shape": "sine", "freq": "0"}}})])
def test_bad_input_is_explained_and_nothing_is_drawn(text, kind, asked):
    r = S.simulate(text, kind, [], asked)
    assert r.error and not r.curves and not r.checked and "Traceback" not in r.error


# -- ficheros --------------------------------------------------------------------------------------------
def test_csv_goes_out_with_every_curve_and_lab_files_come_in():
    r = run(RC, "ac", ["V(out)"])
    lines = S.to_csv(r).strip().splitlines()
    assert "V(out)" in lines[0] and len(lines) > 50
    for text in ("t;V\n0;0\n0,001;6,3\n", "t,V\n0,0\n0.001,6.3\n", "0\t0\n1e-3\t6.3\n"):
        (c,) = S.read_measurements(text)
        assert [float(x) for x in c.x] == [0, 0.001] and [float(y) for y in c.y] == [0, 6.3]
    with pytest.raises(ValueError):
        S.read_measurements("esto no son datos")


# -- piezas del motor ------------------------------------------------------------------------------------
def test_natural_modes_of_rc_and_rl():
    from academic_core.domain.circuits.circuits.modos_naturales import duracion, modos
    for text, s in ((RC, -1000), (X.example("rl")[0], -10000)):
        c = G.load(G.rig(text), []).circuit
        assert [complex(m) for m in modos(c)] == [pytest.approx(s, rel=1e-6)]
        assert float(duracion(c)[0]) == pytest.approx(-1 / s, rel=1e-6)


def test_exact_spread_with_a_capacitor():
    """«medida_nudo» rehusaba un circuito con C aunque en continua no cuente."""
    r = run("V1 a 0 10\nR1 a b 1k\nR2 b 0 1k\nC1 b 0 1u", "mc", ["V(b)"], target="V(b)", n="30")
    assert float(r.data["nominal"]) == pytest.approx(5)


def test_the_bode_of_a_current_is_an_admittance():
    r = S.simulate("V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u", "ac", ["I(R1)", "V(out)"], {})
    assert not r.error and [c.name for c in r.curves] == ["I(R1)", "V(out)"]
    f, db = r.curves[0].x, r.curves[0].y
    for k in (0, len(f) // 2, len(f) - 1):
        w = 2 * math.pi * float(f[k])
        assert float(db[k]) == pytest.approx(20 * math.log10(abs(1 / (1000 + 1 / (1j * w * 1e-6)))), abs=1e-3)
    assert "dBS" in r.data["kpi"][0]["value"] and "mS" in r.data["kpi"][0]["note"] and any("0 dBS" in n for n in r.notes)


def test_the_bode_of_a_current_with_a_transistor():
    from academic_core.application.circuit_examples import example
    r = S.simulate(example("bjt")[0], "ac", ["I(RC)"], {"from": "1k", "to": "10k"})
    assert not r.error and r.curves


def test_monte_carlo_says_when_the_worst_case_is_not_the_worst():
    text = "V1 a 0 SIN(0 1 1k) AC 1\nR1 a b 10\nL1 b c 1m\nC1 c 0 25.330295910584u"
    plain = S.simulate("V1 a 0 12\nR1 a b 10k\nR2 b 0 5k", "mc", ["V(b)"], {})
    assert not any("peor caso" in n for n in plain.notes) and not S.simulate(text, "ac", ["V(c)"], {}).error


def test_one_m_is_warned_here_too():
    assert any("mili" in n for n in S.simulate("V1 a 0 1\nR1 a 0 1M", "op", ["V(a)"], {}).notes)


def test_temperature_reaches_the_resistors():
    text = "V1 a 0 10\nR1 a b 1k TC=0.0039\nR2 b 0 1k\nR3 b 0 1k TC1=-1m TC2=2u\nD1 c 0 DM\nR4 a c 1k\n.model DM D(Is=1e-14)"
    r = S.simulate(text, "par", ["V(b)"], {"what": "TEMP", "values": "27; 87", "ppm": "100", "view": "op"})
    assert not r.error and any("R1, R2, R3, R4" in n for n in r.notes)
    r1, r2, r3 = 1000 * (1 + 0.0039 * 60), 1000 * (1 + 1e-4 * 60), 1000 * (1 - 1e-3 * 60 + 2e-6 * 3600)
    low = 1 / (1 / r2 + 1 / r3)
    cold, hot = (float(y) for _t, y in r.data["raw"])
    assert cold == pytest.approx(10 * 500 / 1500, rel=1e-6) and hot == pytest.approx(10 * low / (r1 + low), rel=1e-6)
    still = S.simulate(text.replace(" TC=0.0039", "").replace(" TC1=-1m TC2=2u", ""), "par", ["V(b)"], {"what": "TEMP", "values": "27; 87", "view": "op"})
    assert any("se quedan igual" in n for n in still.notes)
    assert S.simulate(text, "par", ["V(b)"], {"what": "TEMP", "ppm": "abc"}).error


def test_the_cloud_follows_the_piece():
    """Divisor con solo R1 y R2: r² reparte la variación igual que las sensibilidades, a un 5 % con 2000 muestras."""
    text = "V1 a 0 10\nR1 a b 1k\nR2 b 0 3k"
    r = run(text, "mc", ["V(b)"], n="2000", tolR="1", low="7.48", high="7.52")
    c = r.data["cloud"]
    assert c["ref"] == r.data["share"][0]["name"] and len(c["dots"]) <= 800 and r.used["versus"] == c["ref"]
    for ref in ("R1", "R2"):
        one = run(text, "mc", ["V(b)"], n="2000", tolR="1", versus=ref).data["cloud"]
        assert one["ref"] == ref and "50 %" in one["text"] or abs(float(re.search(r"explica un ([\d,]+)", one["text"])[1].replace(",", ".")) - 50) < 5
        slope = (one["line"][1][1] - one["line"][0][1]) / (one["line"][1][0] - one["line"][0][0])
        assert slope == pytest.approx({"R1": -10 * 3e3 / 4e3 ** 2, "R2": 10 * 1e3 / 4e3 ** 2}[ref], rel=0.05)      # las derivadas de V·R2/(R1+R2)
    kept = next(k for k in r.data["kpi"] if k["name"] == "Cumplen")
    share = float(kept["value"].split()[0].replace(",", "."))
    lo, hi = (float(v.replace(",", ".")) for v in re.search(r"entre el ([\d,]+) y el ([\d,]+) %", kept["note"]).groups())
    assert lo < share < hi and hi - lo < 5
    assert "cloud" not in run("V1 a 0 10\nR1 a 0 1k", "mc", ["V(a)"], n="30").data


def test_astable_and_ring_oscillator_show_several_periods_without_choosing_the_time():
    """Antes el astable se dibujaba 30 µs (su periodo es de 0,7 ms) o acababa en un mensaje en inglés; el anillo, 70 ps."""
    def rises(text, probe):
        run = S.simulate(text, "tr", [probe], {})
        assert not run.error, run.error
        ys = [float(y) for y in run.curves[0].y]
        half = (max(ys) + min(ys)) / 2
        return sum(a < half <= b for a, b in zip(ys, ys[1:]))
    pair = ("V1 vcc 0 5\nR1 vcc c1 1k\nR2 vcc c2 1k\nR3 vcc b1 47k\nR4 vcc b2 47k\nC1 c1 b2 10n\nC2 c2 b1 11n\nQ1 c1 b1 0 X\nQ2 c2 b2 0 X\n"
            ".model X NPN(IS=1e-14 BF=100)")
    ring = "V1 vcc 0 5\n" + "\n".join(f"M{2 * i + 1} n{(i + 1) % 3} n{i} 0 0 N W=4u L=1u\nM{2 * i + 2} n{(i + 1) % 3} n{i} vcc vcc P W=10u L=1u\n"
                                      f"C{i + 1} n{i} 0 20f" + (" IC=5" if i == 0 else "") for i in range(3)) + \
        "\n.model N NMOS(VTO=.7 KP=1e-4 TOX=20n)\n.model P PMOS(VTO=-.8 KP=4e-5 TOX=20n)"
    assert rises(pair, "V(c1)") >= 4 and rises(ring, "V(n0)") >= 4


def test_short_edges_keep_their_peaks():
    """El pico por la capacidad puerta-drenador dura menos que un paso de la ventana: se perdía y salía 5,0 V de máximo."""
    run = S.simulate("V1 vcc 0 5\nV2 g 0 PULSE(0 5 1n .1n .1n 5n 10n)\nM1 d g 0 0 N W=4u L=1u\nM2 d g vcc vcc P W=10u L=1u\nC1 d 0 50f\n"
                     ".model N NMOS(VTO=.7 KP=1e-4 TOX=20n CGDO=300p)\n.model P PMOS(VTO=-.8 KP=4e-5 TOX=20n CGDO=300p)", "tr", ["V(d)"], {})
    assert max(run.curves[0].y) > Decimal("5.2") and min(run.curves[0].y) < Decimal("-0.1")       # ngspice 42: 5,2507 y −0,1458
