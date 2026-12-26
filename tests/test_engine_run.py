# SPDX-License-Identifier: MIT
"""«Más cálculos»: que no falte nada del código, que lo escrito se lea bien y que salga lo mismo que llamando a la función."""

from __future__ import annotations

import ast
import json
import math
import subprocess
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.application import engine_run as E
from academic_core.application import engine_values as V

ROOT = Path(__file__).resolve().parents[1]
D = "academic_core.domain."


def test_nothing_of_the_engine_is_left_out():
    """El índice se compara con el código: si el motor gana una función y no se rehace, falla."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "engine_index.py"), "--check"], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout[-600:] + done.stderr[-600:]


#: lo que no es de un laboratorio: asignaturas, calendario, notas, biblioteca… Tiene sus propias pantallas.
STUDY = {"academic", "adaptive", "assessment", "authoring", "career", "conflicts", "correction", "course_material", "entities", "error_notebook", "evaluation",
         "grading", "identity", "ingestion", "library", "mastery", "planning", "ports", "practice", "projects", "question_bank", "report_document", "reports",
         "resources", "results", "schedule", "school_calendar", "statement", "status", "sync", "tutor"}


def test_every_public_function_of_the_source_is_in_the_index():
    """Lo mismo por otro camino: leyendo los ficheros, sin importarlos. Una carpeta nueva del motor sin laboratorio hace fallar esto."""
    missing = []
    for path in (ROOT / "src/academic_core/domain").rglob("*.py"):
        parts = path.relative_to(ROOT / "src").with_suffix("").parts
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        if len(parts) > 2 and parts[2] in STUDY:
            assert not E.area_of(module)
            continue
        last = {n.name: n for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
        missing += [f"{module}:{n}" for n in last if E.entry(f"{module}:{n}") is None]
    # solo faltan las que abren o guardan un audio por su ruta: eso se hace desde «Escuchar»
    assert sorted(m.rpartition(":")[2] for m in missing) == ["load_wav_file", "load_wav_file_with_acquisition", "save_wav_file"], missing


def test_everything_can_be_reached_and_has_a_form():
    seen = {t["id"] for a in E.areas() for m in E.modules(a) for g in E.of_module(m["id"]) for t in g["tools"]}
    every = {f"{m}:{i[0]}" for m, x in E._modules().items() for i in x["items"]}
    assert seen == every and len(every) == sum(a["count"] for a in E.areas().values()) > 11000
    for ident in every:
        e = E.entry(ident)
        rows = E.fields(e, {}, {})
        assert e.name and {r["name"] for r in rows} == {p.name for p in e.params if p.kind != "trace"}, ident
        assert all(r["options"] for r in rows if r["kind"] == "choice"), ident


def test_what_a_calculation_asks_for_can_be_made():
    """Quien pide un objeto lo tiene en otra función a la que se puede llegar. Las 13 excepciones son piezas internas, contadas."""
    raw = {f"{m}:{i[0]}": i for m, x in E._modules().items() for i in x["items"]}
    every, have = [E.entry(k) for k in raw], set()

    def fits(e) -> bool:
        return all(p.detail in V.READERS or p.detail in have for p in e.params if p.needed and p.kind == "object")

    while more := {raw[e.id][4] for e in every if raw[e.id][4] and fits(e)} - have:
        have |= more
    lost = [e.id for e in every if not fits(e)]
    assert len(lost) <= 13, lost


def test_each_calculation_is_in_its_own_laboratory():
    """Por carpetas enteras del motor."""
    assert all(a["count"] for a in E.areas().values())
    signals = {"signals", "fourier", "convolution", "multiplex", "dft", "listen", "filter-design", "samples", "comms", "rf"}
    circuits = {"circuits", "analysis", "transform", "lab", "devices", "analog", "control", "measurement", "rf", "power", "calculators"}
    for module in E._modules():
        area, short = E.area_of(module), module.removeprefix(D)
        if short.startswith("circuits.physics"):
            assert area == "learn/physics", module
        elif short.startswith(("circuits.mathlab", "circuits.math.", "circuits.symbolic")):
            assert area == "learn/math", module
        elif short.startswith(("digital", "circuits.digital")):
            assert area == "engineering/digital-logic", module
        elif short.startswith(("circuits.orbital", "circuits.satcom")):
            assert area == "engineering/aerospace", module
        elif short.startswith("signals"):
            assert area.removeprefix("engineering/") in signals, module
        elif short.startswith(("circuits.circuits", "circuits.mna", "circuits.ac", "circuits.lab", "electronics")):
            assert area.removeprefix("engineering/") in circuits, module


def _as_the_screen(ident: str) -> dict[str, str]:
    texts = dict(E.example(ident))
    for f in E.fields(E.entry(ident), texts, {}):
        if f["kind"] in ("switch", "choice") and f["value"]:
            texts.setdefault(f["name"], f["value"])
    return texts


def test_every_example_answers():
    """Con lo que manda la pantalla: también lo elegido en los desplegables sin tocarlos."""
    silent = {}
    for ident in E._file()["examples"]:
        r = E.run(ident, _as_the_screen(ident), {})
        if r.error or not (r.headline or r.values or r.tables or r.text):
            silent[ident] = r.error
    assert silent == {}


def test_every_option_of_every_list_is_understood():
    seen = 0
    for m, x in E._modules().items():
        for i in x["items"]:
            for p in E.entry(f"{m}:{i[0]}").params:
                if p.kind == "choice":
                    for option, _said in p.detail[1]:
                        assert len(V.read(option, "choice", p.detail, {})) == 1, (m, i[0], p.name, option)
                        seen += 1
    assert seen > 100
    with pytest.raises(V.Unreadable, match="opciones"):
        V.read("NADA", "choice", ["", [["1", "1"]]], {})


@pytest.mark.parametrize("ident,texts,value", [
    ("circuits.mathlab.codigos_correccion:crc", {"mensaje": "1; 1; 0; 1", "generador": "1; 0; 1; 1"}, {"Crc": "0; 0; 1"}),      # x⁶+x⁵+x³ entre x³+x+1: resto 1
    ("circuits.comms.pulse:raised_cosine", {"time_s": "0", "symbol_period_s": "1", "rolloff": "0,25"}, "1"),
    ("circuits.control.compensators:lead_compensator", {"phi_m_deg": "30", "omega_m": "10"}, None),
])
def test_known_answers(ident, texts, value):
    r = E.run(D + ident, texts, {})
    assert not r.error
    if isinstance(value, dict):
        assert value.items() <= {v["name"]: v["value"] for v in r.values}.items()
    elif value:
        assert r.headline == value


def test_a_number_is_read_in_every_form_with_the_same_value():
    assert V.number("3,5") == [Decimal("3.5"), Fraction(7, 2), 3.5] and V.number("−2") == [-2, Decimal(-2), Fraction(-2), -2.0]
    assert V.number("2/3", "Fraction") == [Fraction(2, 3)] and V.number("1e-3", "float") == [0.001] and V.number("3+4j", "complex") == V.number("3 + 4i", "complex") == [3 + 4j]
    for text, wanted in (("hola", ""), ("1,2,3", ""), ("2,5", "int"), ("", "float"), ("1/0", "float")):
        with pytest.raises(V.Unreadable):
            V.number(text, wanted)


def test_lists_and_what_is_ambiguous():
    assert V.read("1; 2,5; 3", "list", "float", {})[0] == [1.0, 2.5, 3.0] and V.read("[1, 2.5]", "list", "Decimal", {})[0] == [Decimal(1), Decimal("2.5")]
    assert V.read("1 2; 3 4", "table", "float", {})[0] == [[1.0, 2.0], [3.0, 4.0]] and V.read("a = 1; b = 2,5", "dict", "", {})[0] == {"a": 1, "b": Decimal("2.5")}
    assert V.read("a; b", "list", "str", {})[0] == ["a", "b"]
    with pytest.raises(V.Unreadable, match="sepáralos"):
        V.read("1,5", "list", "float", {})


def test_a_function_is_only_sums_never_code():
    f = V.function("x^2 + sen(x)")
    assert f(2.0) == 4 + math.sin(2) and V.function("y - x")(1, 5) == 4 and V.function("exp(-t)")(0) == 1
    for text in ("__import__('os')", "x.real", "open(x)", "(lambda: 1)()", "[x for x in y]", "x if x else 1", "sin(x, y)", "x +", "'a'*9"):
        with pytest.raises(V.Unreadable):
            V.function(text)
    with pytest.raises(V.Unreadable):
        V.function("9^(9999)")(1)


def test_kept_results_and_their_parts():
    saved = {1: {"a": [10, 20]}, 2: Fraction(1, 2)}
    assert V.read("#1.a[1]", "any", "", saved) == [20] and V.read("#2", "num", "Fraction", saved) == [Fraction(1, 2)] and V.read("#2; 3", "list", "", saved)[0] == [Fraction(1, 2), 3]
    for text in ("#3", "#1.b", "#1.a[7]", "#2.__class__"):
        with pytest.raises(V.Unreadable):
            V.read(text, "num", "", saved)


def test_what_is_missing_or_refused_is_said():
    r = E.run(D + "circuits.comms.pulse:raised_cosine", {"time_s": "0"}, {})
    assert r.error == "Faltan: Symbol period s, Rolloff." and r.found is None
    typed = next(f"{m}:{i[0]}" for m, x in E._modules().items() for i in x["items"] if i[1] == "f" and len(i[3]) == 1 and i[3][0][1:3] == ["num", "float"])
    assert "no es un número" in E.run(typed, {E.entry(typed).params[0].name: "hola"}, {}).error
    refused = E.run(D + "circuits.comms.pulse:raised_cosine", {"time_s": "0", "symbol_period_s": "1", "rolloff": "7"}, {}).error
    assert refused and "Traceback" not in refused
    assert E.run("nada:nada", {}, {}).error


def test_from_one_function_to_the_next():
    made = E.run(D + "circuits.control.tf:TransferFunctionTF", {"num": "1", "den": "1; 1"}, {})
    if made.error:                                         # se crea con su propia función
        maker = E.makers(D + "circuits.control.tf:TransferFunctionTF")
        assert len(maker) > 1
    assert E.uses(E.run(D + "digital.boolean.parse:parse_expr", {"text": "A + B"}, {}).found)


def test_units_only_when_the_name_says_so():
    assert [E.unit_of(n) for n in ("park_radius_m", "freq_hz", "phi_m_deg", "g_m", "v_s", "largo", "ganancia_db_per_m")] == ["m", "Hz", "°", "", "", "", ""]


def test_search():
    groups, n = E.search("LYAPUNOV")
    assert n >= 5 and "lyapunov" in groups[0]["tools"][0]["id"] and E.search("filtros")[1] > 0
    inside, k = E.search("lyapunov", "engineering/control")
    assert 0 < k <= n and all(E.area_of(t["id"].partition(":")[0]) == "engineering/control" for g in inside for t in g["tools"])
    assert E.search("zzzzz") == ([], 0) and sum(len(g["tools"]) for g in E.search("matriz")[0]) <= E.SHOWN


@pytest.mark.parametrize("value,text", [(True, "sí"), (Fraction(2, 3), "2/3 ≈ 0,66666667"), (1.5e-7, "1,5·10⁻⁷"), (-0.25, "−0,25"), (3 - 4j, "3 − 4j"), (float("nan"), "sin valor"), (float("inf"), "∞"), ([1, 2], "1; 2"), (None, "—"), (Decimal("100"), "100"), (1000000.0, "1000000")])
def test_how_values_are_written(value, text):
    assert V.said(value) == text


@pytest.mark.parametrize("sentence,name", [
    ("Todo lo de un convertidor sin aislamiento a partir de D (o de V_o objetivo).", "Todo lo de un convertidor sin aislamiento a partir de D"),
    ("CI-9 (olas 13 y 16–20): las topologías de los filtros activos (§10.11).", "Las topologías de los filtros activos"),
    ("Corrige una expresión (una salida).", "Corrige una expresión"), ("χ en √km (el motor trabaja en √m).", ""), ("E = kQ/d√(d²+(L/2)²).", ""), ("El dato de.", ""), ("", ""),
])
def test_a_name_comes_from_what_it_says_of_itself(sentence, name):
    assert E._said(sentence) == name


def test_no_two_names_alike_in_a_part():
    """Si dos piezas dicen lo mismo de sí, se quedan con su nombre de dentro."""
    for m, x in E._modules().items():
        names = [E.name_of(f"{m}:{i[0]}") for i in x["items"]]
        told = [n for n, i in zip(names, x["items"], strict=True) if n != E.title(i[0])]
        assert all(names) and len(set(told)) == len(told), m
    assert all(E.part(m) for m in E._modules())


def test_a_file_is_never_asked_for():
    assert not any(p[0] == "file_path" for m in E._modules().values() for i in m["items"] for p in i[3])
    assert json.loads(E._INDEX.read_text(encoding="utf-8"))["examples"].keys() <= {f"{m}:{i[0]}" for m, x in E._modules().items() for i in x["items"]}
