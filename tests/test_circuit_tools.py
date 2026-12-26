# SPDX-License-Identifier: MIT
"""Las calculadoras del motor como herramientas: datos con su unidad, resultados en las de los libros y nada sin rotular."""

from __future__ import annotations

import inspect
import re
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.application import circuit_tools as T

ALL = [(a, t) for a, x in T.AREAS.items() for t in x.examples]


def _texts(area: str, tool: str, /, **changes) -> dict:
    return {f["name"]: f["example"] for f in T.form(area, tool)} | changes


def _value(result, key: str) -> str:
    return next(v["value"] for v in result.values if v["key"] == key)


# -- catálogo -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("area", T.AREAS)
def test_each_tool_is_listed_once_and_exists_in_the_engine(area):
    listed = [t for _g, tools in T.AREAS[area].groups for t in tools]
    assert sorted(listed) == sorted(T.AREAS[area].examples) and len(set(listed)) == len(listed)
    assert all(f"CI-CALC-{t}" in T._engine()[0] and f"CI-CALC-{t}" in T._engine()[1] for t in listed)
    assert set(T.AREAS[area].titles) <= set(listed) and all(len(T.title_of(area, t)) <= 62 for t in listed)


@pytest.mark.parametrize(("area", "tool"), ALL)
def test_every_input_and_output_has_its_symbol(area, tool):
    names = set(inspect.signature(T._function(tool)).parameters)
    assert {f["name"] for f in T.form(area, tool)} == names and set(T.AREAS[area].examples[tool]) <= names
    assert all(T._key(T.FIELDS, tool, n) for n in names)
    given = T.arguments(tool, _texts(area, tool))
    twin = {k for k in T._function(tool)(**given).valor if f"{tool}.{k}" in T.REPEATED or T._TWIN.search(k)}
    assert [k for k in T._function(tool)(**given).valor if k not in twin and not k.startswith("aviso") and not T._key(T.RESULTS, tool, k)] == []


@pytest.mark.parametrize(("area", "tool"), ALL)
def test_every_example_runs_and_the_engine_checks_it(area, tool):
    r = T.run(tool, _texts(area, tool))
    assert r.error == "" and r.unused == [] and r.checked and r.verdict and (r.values or r.tables)
    shown = [v["name"] + v["value"] + v["note"] for v in r.values] + [c for t in r.tables for row in t["rows"] for c in row] + [s[k] for s in r.steps for k in s]
    assert not [x for x in shown if any(bad in x for bad in ("Decimal(", "Fraction(", "None", "{'", "V^½", "nan ",))]


def test_search_looks_at_titles_topics_and_symbols():
    found = {t["id"] for g in T.groups("devices", "zener") for t in g["tools"]}
    assert found and all("zener" in T._haystack(t, "").lower() for t in found)
    assert T.groups("devices", "ZÉNER") == T.groups("devices", "zener")
    assert T.groups("devices", "xyzzy") == [] and sum(len(g["tools"]) for g in T.groups("devices")) == len(T.AREAS["devices"].examples)


# -- unidades -------------------------------------------------------------------------------------------
def test_a_bare_number_takes_the_unit_beside_the_field():
    assert T._with_unit("10", "nm") == "10 nm" and T._with_unit("1,5", "V") == "1.5 V" and T._with_unit("−2", "V") == "-2 V"
    assert T._with_unit("10 um", "nm") == "10 um" and T._with_unit("4.7k", "Ω") == "4.7k" and T._with_unit("3", "=√V") == "3"
    nm, um = (T.run("umbral-mos", _texts("devices", "umbral-mos", tox=x)) for x in ("10", "0.01 um"))
    assert nm.values == um.values and nm.error == ""


def test_results_come_in_the_units_of_the_books():
    assert T.quantity(Decimal("1e22"), "m⁻³") == "1·10¹⁶ cm⁻³" and T.quantity(Decimal("0.135"), "m²/V·s") == "1350 cm²/V·s"
    assert T.quantity(Decimal("0.0047"), "A") == "4,7 mA" and T.quantity(Fraction(1, 2), "V") == "500 mV"
    assert T.quantity(None, "V") == "—" and T.quantity(True, "") == "sí" and T.quantity(Decimal("3e-26"), "A") == "0 A"


def test_silicon_doped_by_hand():
    """n = N_D, p = n_i²/n y σ = q·(n·µ_n + p·µ_p), con los datos dados: cuenta hecha aparte."""
    tool = T.AREAS["devices"].groups[0][1][0]
    r = T.run(tool, _texts("devices", tool, nd="1e16", na="0", ni="1e10"))
    assert _value(r, "n") == "1·10¹⁶ cm⁻³" and _value(r, "p") == "10000 cm⁻³"


def test_axes_carry_the_power_of_ten_in_the_label():
    assert T._axis("Δn", "m⁻³", [Decimal("1e20"), Decimal("5e19")]) == ("Δn (10¹⁴ cm⁻³)", "", [1.0, 0.5])
    assert T._axis("x", "m", [Decimal("2e-5")]) == ("x", "m", [2e-5]) and T._axis("G", "V/V", [Fraction(1, 2)]) == ("G (V/V)", "", [0.5])
    assert T._axis("G", "V/V", [Decimal(0)])[2] == [0.0]


# -- errores y casos sin comprobar ----------------------------------------------------------------------
def test_what_is_missing_or_wrong_is_said_with_its_symbol():
    assert T.run("umbral-mos", _texts("devices", "umbral-mos", tox="")).error == "Falta t_ox"
    for bad in ("hola", "-3", "10 V"):
        r = T.run("umbral-mos", _texts("devices", "umbral-mos", tox=bad))
        assert r.error and not r.values and "Traceback" not in r.error


#: Donde «inf» es un dato con sentido y el motor lo admite: sin carga, sin divisor, β ideal o contacto óhmico.
OPEN = {("barra-iluminada-contactos", "s"), ("bjt-desde-gm", "beta"), ("bjt-configuraciones", "re"), ("bjt-configuraciones", "rl"), ("bjt-configuraciones", "rb"), ("ec-re-parcial", "rl"),
        ("ec-re-parcial", "ra"), ("ec-re-parcial", "rb"), ("potenciometro-emisor", "rl"), ("margen-bjt", "rl"), ("margen-mos", "rl"), ("etapa-mos", "rg"), ("rebotes", "rl")}


@pytest.mark.parametrize(("area", "tool"), ALL)
def test_no_field_lets_nonsense_or_infinity_through(area, tool):
    """Con un dato mal escrito hay error; y si el motor no lo mira con los demás, se dice."""
    for f in T.form(area, tool):
        if f["kind"] == "text" and f["unit"] and not f["wide"]:
            for bad in ("zzz?", "nan", "inf"):
                r = T.run(tool, _texts(area, tool, **{f["name"]: bad}))
                if bad == "inf" and (tool, f["name"]) in OPEN:
                    assert r.error == "" and r.checked
                    continue
                assert (r.error and not r.values) or f["symbol"] in r.unused, (f["name"], bad)


def test_what_the_engine_does_not_check_is_not_shown_as_checked(monkeypatch):
    real = T._function("umbral-mos")

    def doubtful(**given):
        found = real(**given)
        object.__setattr__(found.sello, "veredicto", "no verificado")
        return found
    doubtful.__signature__ = inspect.signature(real)
    monkeypatch.setitem(T._engine()[1], "CI-CALC-umbral-mos", doubtful)
    r = T.run("umbral-mos", _texts("devices", "umbral-mos"))
    assert not r.checked and r.values


def test_the_copied_text_has_the_data_and_the_results():
    texts = _texts("devices", "umbral-mos")
    text = T.as_text("umbral-mos", texts, T.run("umbral-mos", texts))
    assert "t_ox" in text and "V_T = 556,5 mV" in text


# -- opciones de cada calculadora ------------------------------------------------------------------------
OPTIONED = [(a, t, f["name"], o["id"]) for a, t in ALL for f in T.form(a, t) for o in f["options"] if o["id"] != f["example"]]


@pytest.mark.parametrize(("area", "tool", "name", "option"), OPTIONED)
def test_choosing_another_option_still_has_a_worked_example(area, tool, name, option):
    texts = {f["name"]: f["example"] for f in T.form(area, tool, {name: option})} | {name: option}
    r = T.run(tool, texts)
    assert not r.error and r.checked and (r.values or r.tables) and not r.unused, (r.error, r.verdict, r.unused)


@pytest.mark.parametrize("area", T.AREAS)
def test_the_variants_name_real_options(area):
    for tool, found in T.AREAS[area].variants.items():
        names = {f["name"]: {o["id"] for o in f["options"]} for f in T.form(area, tool)}
        for key, changes in found.items():
            name, _eq, option = key.partition("=")
            assert option in names[name] and set(changes) <= set(names), (tool, key)


@pytest.mark.parametrize(("texts", "word"), [({"tipo": "sumador", "v2": ""}, "V_2"), ({"tipo": "restador", "r3": ""}, "R_3"), ({"tipo": "inversor", "rf": ""}, "R_f")])
def test_the_op_amp_says_which_part_is_missing(texts, word):
    given = {f["name"]: f["example"] for f in T.form("analog", "opamp", texts)} | texts
    assert word in T.run("opamp", given).error


def test_a_circuit_written_in_a_field():
    given = T.example("analog", "polos-inferiores")
    assert "salida" in T.run("polos-inferiores", given | {"salida": "nada"}).error
    assert T.run("polos-inferiores", given | {"circuito": "R1 a"}).error
    more = T.run("polos-inferiores", given | {"circuito": given["circuito"].replace("1u", "10u")})
    assert more.values and more.values != T.run("polos-inferiores", given).values


@pytest.mark.parametrize(("area", "tool"), ALL)
def test_no_field_breaks_a_calculator(area, tool):
    """Con cualquier dato raro hay resultado o aviso, nunca una caída; lo que sale tiene nombre, y el aviso no usa los del código."""
    example = _texts(area, tool)
    for f in (f for f in T.form(area, tool) if f["kind"] == "text"):
        for odd in ("hola", "-3", "0", "1e30", "1e-30", "1e400") + (() if example.get(f["name"]) else ("1", "0.001")):
            r = T.run(tool, example | {f["name"]: odd})
            assert not re.search(r"\b(decimal_sqrt|param\d|delta_\w+)\b", r.error), (f["name"], odd, r.error)
            if not r.error:
                bare = [v["key"] for v in r.values if v["name"] == v["key"] and not T._key(T.RESULTS, tool, v["key"])]
                assert not bare, (f["name"], odd, bare)


def test_the_warning_calls_the_datum_as_its_field():
    for tool, name, odd, symbol in (("pll-sintesis", "delta_f_rampa", "1k", "Rampa de f"), ("regiones-fet", "vdd", "hola", "Vdd")):
        area = next(a for a in T.AREAS if tool in T.AREAS[a].examples)
        assert symbol.lower() in T.run(tool, _texts(area, tool, **{name: odd})).error.lower().replace("v_dd", "vdd")
    assert "potencia de diez" in T.run("divisor", T.example("calculators", "divisor") | {"vin": "1e400"}).error


def test_an_fet_asks_for_its_own_data():
    assert T.run("regiones-fet", _texts("devices", "regiones-fet", vth="")).error == "Falta V_th"
    assert T.run("regiones-fet", _texts("devices", "regiones-fet", tipo="JFET")).error == "Falta I_DSS"


def test_the_traceability_chain_is_read_from_its_field():
    texts = _texts("measurement", "trazabilidad-metrologica")
    r = T.run("trazabilidad-metrologica", texts | {"cadena": "Patrón : A : 0.001; Patrón : B : 0.002"})
    shares = [row[0] for t in r.tables for row in t["rows"]]
    assert "Patrón [B]" in shares and "Patrón" in shares                     # dos del mismo nivel no se pisan
    assert next(v["value"] for v in T.run("trazabilidad-metrologica", texts).values if v["key"] == "y") == "10,0027 ± 0,0053 V"
    assert "eslabón" in T.run("trazabilidad-metrologica", texts | {"cadena": "Patrón : A"}).error
    late = T.run("trazabilidad-metrologica", texts | {"fecha_medida": "2027-01-15"})
    assert next(v["value"] for v in late.values if v["key"] == "vigente") == "no" and any(v["key"] == "alertas" for v in late.values)


def test_reciprocity_and_theorems_read_a_circuit():
    r = {v["key"]: v["value"] for v in T.run("reciprocidad", _texts("calculators", "reciprocidad")).values}
    assert r["Z21"] == r["Z12"] == "888,9 Ω"                                  # 2k·4k/(2k + 3k + 4k)
    fed = _texts("calculators", "reciprocidad", circuito="R1 a 0 1k\nG1 b 0 a 0 1m\nR2 b 0 1k\nR3 a b 1k")
    assert next(v["value"] for v in T.run("reciprocidad", fed).values if v["key"] == "reciproca") == "no"
    assert "nodos" in T.run("reciprocidad", _texts("calculators", "reciprocidad", puerto_a="a")).error
    diode = T.run("teoremas", _texts("calculators", "teoremas", circuito="V1 in 0 5\nR1 in a 1k\nD1 a 0 DX\n.model DX D(Is=1e-14)"))
    assert next(v["value"] for v in diode.values if v["key"] == "lineal") == "no"
    assert dict((r[0], r[1]) for r in diode.tables[0]["rows"])["Superposición"] == "no"
