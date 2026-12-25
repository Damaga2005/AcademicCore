# SPDX-License-Identifier: MIT
"""«Con un op-amp de verdad»: contra las fórmulas de clase, escritas aparte a mano."""

from __future__ import annotations

import math

import pytest

from academic_core.application import circuit_simulate as S

INV = "V1 in 0 {v}\nR1 in n 1k\nR2 n out 10k\nO1 0 n out"


def run(text, kind="op", **asked):
    r = S.simulate(text, kind, ["V(out)"], {"real": "1", **asked})
    assert r.error == "", r.error
    return r


def spans(real):
    return [[x["name"], x["value"]] for x in real["limits"]]


def test_offset_is_the_class_formula():
    """(1 + R2/R1)·V_os + R2·(I_b + I_os/2) = 11·1 mV + 10 kΩ·(80 + 10) nA = 11,9 mV."""
    row = run(INV.format(v=1)).data["real"]["table"]["rows"][0]
    assert row[0] == "O1" and row[3] == "en su zona" and row[4] == "± 11,9 mV" and row[5] == "V_os"
    assert run(INV.format(v=1), ib="10u").data["real"]["table"]["rows"][0][5] == "I_b"


def test_saturation_and_what_the_source_may_be():
    r = run(INV.format(v=2)).data["real"]
    assert r["table"]["rows"][0][2:4] == ["−13 V", "pegada abajo"] and "ya no amplifica" in r["notes"][0]
    assert spans(r) == [["V1", "de −1,3 V a 1,3 V"]]                       # ±13 V / 10
    one = run(INV.format(v="-0.2"), amp="LM358").data["real"]
    assert spans(one) == [["V1", "de −350 mV a 0 V"]] and one["table"]["rows"][0][3] == "en su zona"   # 5 V y masa: solo sale positivo


def test_a_current_source_keeps_its_sign():
    r = run("I1 0 n 0.5m\nR2 n out 10k\nO1 0 n out", top="10", bottom="-5").data["real"]
    assert spans(r) == [["I1", "de −1 mA a 500 µA"]]                       # v_o = −10 kΩ·i


def test_two_sources_and_two_op_amps():
    dif = "V1 a 0 1\nV2 b 0 1.5\nR1 a n 10k\nR2 n out 100k\nR3 b p 10k\nR4 p 0 100k\nO1 p n out"
    assert spans(run(dif).data["real"]) == [["V1", "de 200 mV a 2,8 V"], ["V2", "de −300 mV a 2,3 V"]]      # |10·(V2 − V1)| ≤ 13
    two = run("V1 in 0 0.1\nO1 in a a\nR1 a n 1k\nR2 n out 47k\nO2 0 n out").data["real"]
    assert [x[0] for x in two["table"]["rows"]] == ["O1", "O2"]


def test_bandwidth_is_gbw_over_noise_gain():
    r = run(INV.format(v=1), "ac")
    real = r.model[0]
    top = max(real.y)
    cut = next(x for x, y in zip(real.x, real.y, strict=True) if y < top - 3)
    assert float(cut) == pytest.approx(1e6 / 11, rel=0.07)                      # GBW/(1 + R2/R1); la rejilla da 40 puntos por década
    follower = run("V1 in 0 1\nO1 in out out", "ac", gbw="3M").data["real"]["kpi"][0]
    assert "hasta 1," in follower["value"] and "MHz" in follower["value"]          # 1 dB en 3 MHz·√(10^0,1 − 1) = 1,53 MHz
    assert 3e6 * math.sqrt(10 ** 0.1 - 1) == pytest.approx(1.53e6, rel=0.01)


def test_swapped_inputs_are_said_and_other_circuits_have_no_switch():
    for kind in ("op", "ac"):
        r = run("V1 in 0 1\nR1 in p 1k\nR2 p out 10k\nO1 p 0 out", kind)
        assert r.data["real"]["table"] is None and "realimentación" in r.data["real"]["notes"][0] and not r.model
    assert not S.simulate("V1 a 0 1\nR1 a 0 1k", "op", [], {"real": "1"}).data["amps"]
    assert not S.simulate("V1 a 0 1\nR1 a n 1k\nD1 n out\nO1 0 n out\nR2 out 0 1k", "op", [], {"real": "1"}).data.get("amps")


def test_an_integrator_ends_against_its_limit():
    row = run("V1 in 0 1\nR1 in n 10k\nC1 n out 1n\nO1 0 n out").data["real"]["table"]["rows"][0]
    assert row[3] == "pegada abajo" and row[4] == "sin límite"


@pytest.mark.parametrize("asked, said", [({"top": "-20"}, "por debajo"), ({"vos": "-1m"}, "sin signo"), ({"ib": "mucho"}, "no es un número")])
def test_wrong_data_is_said(asked, said):
    assert said in S.simulate(INV.format(v=1), "op", [], {"real": "1", **asked}).error


def test_the_virtual_ground_as_entry_is_explained():
    r = S.simulate("I1 0 n 1m\nR2 n out 10k\nO1 0 n out", "ac", ["V(out)"], {})
    assert "masa virtual" in r.error
