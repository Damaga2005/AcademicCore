"""F8-N netlist parameter envelopes: opt-in ``engcircuit/8.0`` roundtrip.

Closes the documented gap of GATE-F8E.md §26: a *plain* netlist can now carry
the control parameters of E/G/H/F (and every other model parameter) without
changing the default netlist bytes, the digests or the certified solver math.
The default ``to_netlist()`` stays exactly the golden ``engcircuit/6.0`` /
``engcircuit/7.0`` deck; the envelopes are the very same ``*@`` lines that
``to_storage()`` has always emitted.

These tests validate the new mode only. The legacy limitation remains true
and is asserted separately in ``test_f8e_netlist_limitation.py`` (unmodified).
"""
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, CircuitError, Component
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.problem import build_mna_problem
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.ac import solve_ac
from academic_core.domain.circuits.units import parse_quantity as Q


# --------------------------------------------------------------------------- helpers ---

def _dep():
    """Small circuit: E1 controlled by the voltage on R1; envelope expected."""
    c = Circuit("dep")
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "0"}))
    c.add(Component("E1", "E", Q("2"), {"+": "a", "-": "0"},
                    {"cp": "in", "cn": "0"}))
    return c


def _comp(back, ref):
    return next(x for x in back.components if x.ref == ref)


# --------------------------------------------------------------------------- roundtrip ---

@pytest.mark.parametrize("typ,value,params", [
    ("E", "2", {"cp": "in", "cn": "0"}),
    ("G", "2 mS", {"cp": "in", "cn": "0"}),
    ("H", "2 ohm", {"control_ref": "R1"}),
    ("F", "2", {"control_ref": "V1"}),
])
def test_dependent_parameters_roundtrip_all_four_kinds(typ, value, params):
    c = Circuit("dep")
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "0"}))
    c.add(Component("V1", "V", Q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component(f"{typ}1", typ, Q(value), {"+": "a", "-": "0"},
                    dict(params)))
    nl = c.to_netlist(include_parameters=True)
    assert nl.startswith("* dep [engcircuit/8.0]\n")
    back = Circuit.from_netlist(nl, name="dep")
    assert _comp(back, f"{typ}1").parameters == params
    # second write is stable: parameter decoding/re-encoding cannot drift
    assert back.to_netlist(include_parameters=True) == nl


def test_control_ref_verbatim_including_transformer_leg_and_case():
    for ctrl in ("T1:1", "T1:2", "t1:1", "R7"):
        c = Circuit("x")
        c.add(Component("H1", "H", Q("2 ohm"), {"+": "a", "-": "0"},
                        {"control_ref": ctrl}))
        back = Circuit.from_netlist(c.to_netlist(include_parameters=True),
                                    name="x")
        # no normalisation: exactly the string that was written, even mixed case
        assert _comp(back, "H1").parameters["control_ref"] == ctrl


def test_cp_cn_are_arbitrary_net_names():
    c = Circuit("x")
    c.add(Component("G1", "G", Q("1 mS"), {"+": "a", "-": "0"},
                    {"cp": "sensor.A+", "cn": "return_net"}))
    back = Circuit.from_netlist(c.to_netlist(include_parameters=True),
                                name="x")
    assert _comp(back, "G1").parameters == {"cp": "sensor.A+", "cn": "return_net"}


# --------------------------------------------------------------------------- envelopes ---

def test_envelope_bytes_identical_to_storage():
    c = _dep()
    c.parametros = {"K": "1kohm"}
    nl8 = c.to_netlist(include_parameters=True)
    st = c.to_storage()
    a, b = nl8.splitlines(), st.splitlines()
    # only the header version differs; every envelope line is byte-identical
    assert a[0] == "* dep [engcircuit/8.0]"
    assert b[0] == "* dep [engcircuit/6.0]"
    assert a[1:] == b[1:]
    assert sum(line.startswith("*@ ") for line in a) == 1
    assert sum(line.startswith("*@param ") for line in a) == 1


def test_storage_output_still_byte_compatible():
    c = Circuit("dep")
    c.add(Component("E1", "E", Q("2"), {"+": "a", "-": "0"},
                    {"cp": "in", "cn": "0"}))
    assert c.to_storage() == (
        "* dep [engcircuit/6.0]\n"
        "E1 a 0 2\n"
        '*@ E1 {"m":{},"p":{"cn":"0","cp":"in"}}\n'
        ".end\n"
    )


def test_from_storage_still_works_for_legacy_6_deck():
    c = _dep()
    assert Circuit.from_storage(c.to_storage(), "dep").to_storage() == c.to_storage()
    assert _comp(Circuit.from_storage(c.to_storage(), "dep"), "E1").parameters \
        == {"cp": "in", "cn": "0"}


# --------------------------------------------------------------------------- default bytes ---

def test_default_netlist_byte_identical_and_parameter_free():
    c = _dep()
    assert c.to_netlist() == (
        "* dep [engcircuit/6.0]\n"
        "E1 a 0 2\n"
        "R1 in 0 1kohm\n"
        ".end\n"
    )
    assert "*@" not in c.to_netlist()


def test_default_version_is_still_6_or_7_not_8():
    assert _dep().to_netlist().splitlines()[0] == "* dep [engcircuit/6.0]"
    z = Circuit("ac")
    z.add(Component("Z1", "Z", None,
                    {"1": "a", "2": "0", "3": "b", "4": "0"},
                    {"Z0": Q("50 ohm"), "TD": Q("1 ns")}))
    assert z.to_netlist().splitlines()[0] == "* ac [engcircuit/7.0]"
    assert "*@" not in z.to_netlist()
    # only the opt-in writer changes the header; version_de() is untouched
    assert z.to_netlist(include_parameters=True).splitlines()[0] == \
        "* ac [engcircuit/8.0]"


def test_repeated_write_is_deterministic():
    c = _dep()
    first = c.to_netlist(include_parameters=True)
    assert c.to_netlist(include_parameters=True) == first
    assert c.to_netlist(include_parameters=True) == first
    assert c.to_storage() == c.to_storage()


# --------------------------------------------------------------------------- legacy behaviour ---

def test_legacy_6_deck_still_loses_parameters_and_solver_rejects():
    nl = _dep().to_netlist()          # default: no envelopes
    assert "[engcircuit/6.0]" in nl and "*@" not in nl
    back = Circuit.from_netlist(nl, name="dep")
    assert _comp(back, "E1").parameters == {}
    with pytest.raises(InvalidCircuitError):
        build_mna_problem(back)       # no inference, no silent acceptance


def test_legacy_deck_ignores_stray_envelope_line():
    txt = ('* dep [engcircuit/6.0]\n'
           'E1 a 0 2\n'
           '*@ E1 {"p":{"cp":"in","cn":"0"},"m":{}}\n'
           '.end\n')
    back = Circuit.from_netlist(txt, name="dep")
    assert _comp(back, "E1").parameters == {}


def test_no_tag_is_legacy_6_and_header_name_is_preserved():
    back = Circuit.from_netlist("* dep\nE1 a 0 2\nR1 in 0 1kohm\n.end\n",
                                name="fallback")
    assert back.name == "dep"
    assert _comp(back, "E1").parameters == {}


def test_name_with_brackets_does_not_confuse_version_detection():
    # A circuit name may contain brackets; the version is the LAST bracket.
    txt = "* a[1]]b [engcircuit/6.0]\nR1 in 0 1kohm\nV1 in 0 5V\n.end\n"
    back = Circuit.from_netlist(txt, name="fallback")
    assert back.name == "a[1]]b"


# --------------------------------------------------------------------------- fail-closed ---

def test_missing_envelope_rejected():
    txt = "* dep [engcircuit/8.0]\nE1 a 0 2\n.end\n"
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


@pytest.mark.parametrize("typ,params", [("E", {"cp": "in"}),
                                        ("E", {"cn": "0"}),
                                        ("G", {}),
                                        ("H", {}),
                                        ("F", {"control_ref": ""})])
def test_missing_control_data_rejected(typ, params):
    import json
    c = Circuit("dep")
    c.add(Component(f"{typ}1", typ, Q("2"), {"+": "a", "-": "0"}, params))
    # build a raw 8.0 deck directly so we control the envelope contents
    blob = json.dumps({"p": params, "m": {}}, sort_keys=True,
                      separators=(",", ":"))
    txt = (f"* dep [engcircuit/8.0]\n{typ}1 a 0 2\n"
           f"*@ {typ}1 {blob}\n.end\n")
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_malformed_json_rejected():
    txt = '* dep [engcircuit/8.0]\nE1 a 0 2\n*@ E1 {not json\n.end\n'
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_envelope_payload_not_object_rejected():
    # JSON is valid but its `p` is not an object: fail closed, never coerce.
    txt = ('* dep [engcircuit/8.0]\nR1 a 0 1kohm\n'
           '*@ R1 {"p":"cp=in","m":{}}\n.end\n')
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_duplicate_ref_rejected():
    env = '*@ E1 {"p":{"cp":"in","cn":"0"},"m":{}}\n'
    txt = "* dep [engcircuit/8.0]\nE1 a 0 2\n" + env + env + ".end\n"
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_unknown_ref_rejected():
    txt = ('* dep [engcircuit/8.0]\nR1 a 0 1kohm\n'
           '*@ E9 {"p":{"cp":"in","cn":"0"},"m":{}}\n.end\n')
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_unknown_version_rejected():
    txt = "* dep [engcircuit/9.0]\nR1 a 0 1kohm\n.end\n"
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


def test_malformed_param_envelope_rejected():
    txt = "* dep [engcircuit/8.0]\nR1 a 0 1kohm\n*@param {oops\n.end\n"
    with pytest.raises(CircuitError):
        Circuit.from_netlist(txt, name="dep")


# --------------------------------------------------------------------------- other models ---

def test_diode_and_z_parameters_roundtrip_in_new_mode():
    c = Circuit("models")
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"},
                    {"model": "shockley", "Vz": Q("5 V"), "Vgamma": Q("0.7 V")}))
    c.add(Component("Z1", "Z", None,
                    {"1": "a", "2": "0", "3": "b", "4": "0"},
                    {"Z0": Q("50 ohm"), "TD": Q("1 ns")}))
    nl = c.to_netlist(include_parameters=True)
    back = Circuit.from_netlist(nl, name="models")
    d1, z1 = _comp(back, "D1"), _comp(back, "Z1")
    assert d1.parameters["model"] == "shockley"
    assert d1.parameters["Vz"].compact() == Q("5 V").compact()
    assert d1.parameters["Vgamma"].compact() == Q("0.7 V").compact()
    assert z1.parameters["Z0"].compact() == Q("50 ohm").compact()
    assert z1.parameters["TD"].compact() == Q("1 ns").compact()
    assert back.to_netlist(include_parameters=True) == nl


def test_global_parametros_roundtrip_in_new_mode():
    c = _dep()
    c.parametros = {"K": "1kohm", "GAIN": "2"}
    back = Circuit.from_netlist(c.to_netlist(include_parameters=True),
                                name="dep")
    assert dict(back.parametros) == {"K": "1kohm", "GAIN": "2"}


# --------------------------------------------------------------------------- solver unchanged ---

def _amp():
    c = Circuit("amp")
    c.add(Component("V1", "V", Q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("E1", "E", Q("2"), {"+": "out", "-": "0"},
                    {"cp": "in", "cn": "0"}))
    return c


def test_solver_behaviour_unchanged_for_mna_and_ac():
    original = _amp()
    restored = Circuit.from_netlist(original.to_netlist(include_parameters=True),
                                    name="amp")
    d1, d2 = solve_linear_dc(original), solve_linear_dc(restored)
    assert d1.status == d2.status
    assert ({n.node: n.voltage.to_base() for n in d1.node_voltages}
            == {n.node: n.voltage.to_base() for n in d2.node_voltages})

    a1, a2 = solve_ac(original, "1 kHz"), solve_ac(restored, "1 kHz")
    assert a1.status == a2.status
    def phasors(res):
        return {n.node: (Fraction(n.phasor.re), Fraction(n.phasor.im))
                for n in res.node_voltages}
    assert phasors(a1) == phasors(a2)
