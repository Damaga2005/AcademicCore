# SPDX-License-Identifier: MIT
"""La capa de aplicación de Física: catálogo, nombres, lectura de enunciados y la mesa que resuelve.

Los valores esperados salen de la fórmula cerrada escrita aquí, no del motor. Un caso que acierta vale por ese caso.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_catalog as K
from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.variantes import OPCIONES
from academic_core.errors import UnsupportedError, ValidationError

SHOT = ("calculadora_cinematica_mru_mrua_parabolico", "tiro_parabolico")


def _all():
    return [(op, case) for op in K.TITLES for case in ([v for v, _n in P.casos(op)] or [""])]


def test_the_catalog_has_every_operation_once():
    listed = [op for _b, op in K.search("")]
    assert set(listed) == set(OPERACIONES) == set(K.TITLES)
    assert len(listed) == len(set(listed)) and len(set(K.TITLES.values())) == len(K.TITLES)


@pytest.mark.parametrize("text, op", [("lente", "lents_primes_i_equacio_constructor"), ("carnot", ""), ("ATWOOD", ""), ("xyzzy", None)])
def test_search(text, op):
    found = [o for _b, o in K.search(text)]
    assert bool(found) == (op is not None)
    assert not op or op in found or op not in K.TITLES


@pytest.mark.parametrize("op, case", _all())
def test_every_case_solves_with_readable_fields(op, case):
    entry = P.datos(op, case)
    s = P.solve(op, entry, case)
    assert s.seal["id"] in ("ok", "warn") and s.rows
    fields = P.fields(op, entry, case)
    assert all(f["label"] and "_" not in f["label"] for f in fields)
    assert not [r.name for r in s.rows if "_" in r.name or not r.name]
    texts = {f["path"]: f["value"] for f in fields if f["kind"] in ("num", "list", "text")}
    assert P.same(P.read(op, entry, texts), entry)          # lo que enseña el campo vuelve igual
    assert "Resultados" in P.report(s)


def test_a_projectile_by_its_closed_formulas():
    entry = P.read(SHOT[0], P.datos(*SHOT), {"v0": "72 km/h", "angulo_deg": "30°", "g": "9,8"})
    v = {r.key: r.value for r in P.solve(SHOT[0], entry, SHOT[1]).rows}
    assert v["alcance_maximo_x_max_m"] == pytest.approx(400 * math.sin(math.pi / 3) / 9.8, rel=1e-9)
    assert v["altura_maxima_y_max_m"] == pytest.approx(100 / 19.6, rel=1e-9)


@pytest.mark.parametrize("text", ["", "hola", "5 kg", "nan", "1e999"])
def test_a_bad_speed_is_refused_and_named(text):
    with pytest.raises(ValidationError, match="[Vv]elocidad inicial"):
        P.read(SHOT[0], P.datos(*SHOT), {"v0": text})


def test_seek_finds_both_angles():
    entry = P.datos(*SHOT) | {"v0": 20.0, "g": 9.8}
    g = P.seek(SHOT[0], entry, "angulo_deg", "alcance_maximo_x_max_m", 30.0)
    first = math.degrees(math.asin(30 * 9.8 / 400) / 2)
    assert g.found == pytest.approx((first, 90 - first), abs=1e-6)
    assert not P.seek(SHOT[0], entry, "angulo_deg", "alcance_maximo_x_max_m", 1000.0).found


def test_sweep_follows_the_square_law():
    entry = P.datos(*SHOT)
    s = P.sweep(SHOT[0], entry, "v0", 5.0, 50.0, 10)
    top = s.curves["altura_maxima_y_max_m"]
    angle = math.radians(entry["angulo_deg"])
    assert [x for x in top] == pytest.approx([(v * math.sin(angle)) ** 2 / (2 * entry["g"]) for v in s.xs], rel=1e-9)
    assert "altura_maxima_y_max_m" in P.moving(s)
    with pytest.raises(ValidationError):
        P.sweep(SHOT[0], entry, "v0", 5.0, 5.0)


def test_spread_adds_in_quadrature():
    entry = P.datos(*SHOT) | {"v0": 20.0, "g": 9.8, "angulo_deg": 30.0}
    u = P.spread(SHOT[0], entry, {"v0": 0.4, "angulo_deg": 1.0})["alcance_maximo_x_max_m"]
    r = 400 * math.sin(math.pi / 3) / 9.8
    by_v, by_a = 2 * r * 0.4 / 20, 2 * 400 * math.cos(math.pi / 3) / 9.8 * math.radians(1)
    assert u.total == pytest.approx(math.hypot(by_v, by_a), rel=1e-4)
    assert dict(u.parts)["v0"] == pytest.approx(by_v, rel=1e-4)


# ---------------------------------------------------------------- enunciados

@pytest.mark.parametrize("text, op", [
    (D.EXAMPLES[0], "calculadora_cinematica_mru_mrua_parabolico"),
    (D.EXAMPLES[2], ""), (D.EXAMPLES[3], ""), (D.EXAMPLES[4], ""), (D.EXAMPLES[5], ""), (D.EXAMPLES[1], ""),
])
def test_the_examples_are_read_whole(text, op):
    r = D.detect(text)[0]
    assert not op or r.op == op
    assert r.taken and not r.spare
    assert P.solve(r.op, r.entry, r.case).seal["id"] == "ok"


def test_a_falling_stone():
    r = D.detect("Se deja caer una piedra desde 45 m. ¿Cuánto tarda en llegar al suelo?")[0]
    s = P.solve(r.op, r.entry, r.case)
    assert any(x.value == pytest.approx(math.sqrt(90 / 9.8), rel=2e-3) for x in s.rows if x.value)


def test_what_does_not_fit_is_said_and_nonsense_is_not_guessed():
    r = D.detect("Un proyectil se lanza a 72 km/h con un ángulo de 30°. Pesa 3 kg")[0]
    assert (r.op, r.case) == SHOT and list(r.spare) == ["3 kg"]
    assert {t.path: t.value for t in r.taken} == {"v0": pytest.approx(20), "angulo_deg": pytest.approx(30)}
    assert D.detect("¿Qué hay de comer?") == [] == D.detect("")


# ---------------------------------------------------------------- el motor ya no adivina

@pytest.mark.parametrize("op, path", sorted(OPCIONES))
def test_an_unknown_option_is_refused(op, path):
    """Un valor que no existe no puede resolver en silencio otro problema."""
    entry = P.datos(op, P.casos(op)[0][0] if P.casos(op) else "")
    if path not in entry:
        pytest.skip("la opción es de otro caso")
    if not isinstance(entry[path], str):
        pytest.skip("la opción no es un texto")
    with pytest.raises((ValidationError, UnsupportedError)):
        calcular({"operacion": op, "entrada": entry | {path: "no_existe"}, "nivel_detalle": "resumen"})


def test_a_mixture_from_mass_and_specific_heat():
    r = calcular({"operacion": "equilibrio_termico_contacto", "entrada": P.datos("equilibrio_termico_contacto", "masas"), "nivel_detalle": "resumen"})
    d = P.datos("equilibrio_termico_contacto", "masas")
    ca, cb = (d[f"masa_{x}_kg"] * d[f"calor_especifico_{x}_J_kgK"] for x in "AB")
    ta, tb = (d[k] for k in d if k.startswith("T_"))
    assert any(isinstance(v, float) and v == pytest.approx((ca * ta + cb * tb) / (ca + cb), rel=1e-6) for v in r.valores.values())


def test_missing_and_impossible_data_are_validation_errors():
    d = P.datos(*SHOT)
    with pytest.raises(ValidationError):
        calcular({"operacion": SHOT[0], "entrada": {k: v for k, v in d.items() if k != "v0"}, "nivel_detalle": "resumen"})
    with pytest.raises(ValidationError):
        calcular({"operacion": SHOT[0], "entrada": d | {"g": 0.0}, "nivel_detalle": "resumen"})
