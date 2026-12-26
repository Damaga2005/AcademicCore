# SPDX-License-Identifier: MIT
"""La capa de aplicación de Física: catálogo, nombres, lectura de enunciados y la mesa que resuelve.

Los valores esperados salen de la fórmula cerrada escrita aquí, no del motor. Un caso que acierta vale por ese caso.
"""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import physics_catalog as K
from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.variantes import OPCIONES, casos, datos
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
    (D.EXAMPLES[0], "despeje_de_formulas"),                  # contesta sin tomar del ejemplo el instante que el enunciado no da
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


def test_units_agree_with_the_formulas():
    """Cada dato y cada resultado enseña la unidad con la que entra en su fórmula (las del desarrollo se escriben aparte)."""
    import re

    from academic_core.application.physics_catalog import TITLES
    from academic_core.domain.circuits.physics.desarrollo import leyes
    from academic_core.domain.circuits.physics.unidades import parse_unidad

    def plain(u):
        for a, b in ((r"\cdot ", "·"), (r"\cdot", "·"), (r"\Omega", "Ω"), (r"\mu ", "µ"), (r"\mu", "µ"), (r"\%", "%"), (r"\,", ""), (r"\lambda", "λ")):
            u = u.replace(a, b)
        return re.sub(r"\^\{?(-?\d+)\}?", lambda m: m[1].translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")), u).replace(" ", "")

    def agree(a, b):
        x, y = parse_unidad(a) if a else None, parse_unidad(b) if b else None
        return a == b or x is not None and y is not None and x[0] == y[0] and abs(x[1] / y[1] - 1) < 1e-9

    laws, odd, seen = leyes(), set(), 0
    for op in TITLES:
        for case in [v for v, _n in P.casos(op)] or [""]:
            entry = P.datos(op, case)
            try:
                rows = {r.key: r.unit for r in P.solve(op, entry, case).rows}
            except Exception:  # noqa: BLE001 - lo que no se resuelve con sus datos de muestra tiene su prueba
                continue
            asked = {f["path"]: f["unit"] for f in P.fields(op, entry, case) if f["kind"] in ("num", "list")}
            for law in laws.get(op, ()):
                if not all(entry.get(k) == v for k, v in law.si.items()):
                    continue
                for spec in (law.segun(entry)[0] if law.segun else law.simbolos).values():
                    _name, path, unit = (spec.split("|") + ["", ""])[:3]
                    known = rows.get(path, asked.get(path))
                    if known is None:
                        continue
                    seen += 1
                    if not agree(known, plain(unit)):
                        odd.add((op, path, known))
    assert seen > 900
    assert odd == ODD


#: la fórmula no escribe la unidad entera, a propósito: ángulos de Rayleigh en segundos, valores por kilo o por nucleón,
#: y temperaturas cuya escala la manda la casilla «en kelvin»
ODD = {
    ("radiacion_stefan_boltzmann", "T_H", "°C"), ("radiacion_stefan_boltzmann", "T_C", "°C"), ("conveccion_termica", "T_H", "°C"), ("conveccion_termica", "T_0", "°C"),
    ("conduccion_cilindrica_transitorio", "T_inicial", "°C"), ("conduccion_cilindrica_transitorio", "T_exterior", "°C"), ("atmosfera_barometrica_distribucion", "T", "°C"),
    ("ciclos_termicos_avanzados", "trabajo_neto_J_kg", "J/kg"), ("ciclos_termicos_avanzados", "q_out_J_kg", "J/kg"), ("calculadora_medis_estratificats_slabs", "E_incidente_V", "V/m"),
    ("calculadora_difraccio_fraunhofer_i_xarxes", "angulo_resolucion_rayleigh_arcsec", "″"), ("actividad_optica", "rotacion_especifica_deg_cm3_g_dm", "°·cm³/(g·dm)"),
    ("calculadora_fisica_nuclear_i_particules", "energia_enlace_por_nucleon_MeV", "MeV/nucleón"), ("operadores_momento_angular", "L2_valor_propio", "(J·s)²"),
}


def test_the_boxes_change_the_unit():
    def unit(op, path, **boxes):
        entry = P.datos(op, "") | boxes
        return next(f["unit"] for f in P.fields(op, entry, "") if f["path"] == path)

    assert [unit("ciclo_carnot", "T_H", en_kelvin=v) for v in (True, False)] == ["K", "°C"]
    assert [unit("cruce_rio_relativo", "v_barca", en_kmh=v) for v in (True, False)] == ["km/h", "m/s"]
    entry = P.read("cruce_rio_relativo", P.datos("cruce_rio_relativo", "") | {"en_kmh": False}, {"v_barca": "18 km/h", "v_rio": "3", "ancho": "120 m"})
    assert entry["v_barca"] == pytest.approx(5)
    assert next(r.value for r in P.solve("cruce_rio_relativo", entry).rows if r.key == "cruce_enfrente.tiempo_segundos") == pytest.approx(30)


def test_every_result_can_be_told_apart():
    """Dos resultados de la misma operación no se llaman igual, ni sale dos veces el mismo valor porque el motor lo dé con dos claves."""
    for op, case in ((o, c) for o in K.TITLES for c in ([v for v, _t in P.casos(o)] or [""])):
        seen = [(r.name, r.symbol, r.unit) for r in P.solve(op, P.datos(op, case), case).rows]
        assert len(seen) == len(set(seen)), (op, case, sorted(x for x in seen if seen.count(x) > 1))
        assert not [n for n, _s, _u in seen if n.split()[-1] in ("en", "de", "del", "por", "con", "menos", "re", "im") or "_" in n], op


def _shown_names():
    for op in P.TITLES:
        for case in [c for c, _ in casos(op)] or [""]:
            s = P.solve(op, datos(op, case), case)
            yield op, [(f["label"], f["value"]) for f in P.fields(op, s.entry, case)] + [(r.name, r.text) for r in s.rows], s


def test_names_and_values_are_said_in_spanish():
    """Ni catalán, ni inglés, ni el identificador a medio traducir, en ningún caso de ninguna operación."""
    foreign = re.compile(r"\b(per|costat|camp|corrent|desconnectada|connectada|aillada|paraleles|Anell|Disc|Pla|Linia|Escorca|Bound|energia|fluxo|vareta|mediatriu|saturacio|quants|helix|repulsio|proper|dret|esquerre|modul[oe]?|imag|vs|elocidade|masico|ciclotron|nucleos)\b|_|(?<!:) módulo$")
    bad = {(op, name) for op, names, _s in _shown_names() for name, _v in names if foreign.search(name)}
    bad |= {(op, value) for op, _n, s in _shown_names() for value in (r.text for r in s.rows if r.value is None) if re.search(r"\b(desconnectada|connectada|Anell|Disc|Pla|Linia|Escorca|Bound|aillada|Fision|Eliptica)\b", value)}
    assert not bad


def test_saying_a_name_well_twice_changes_nothing():
    from academic_core.application.physics_wording import WHOLE, well_said
    assert not [n for n in WHOLE.values() if well_said(n) != n]
    assert [well_said(n) for n in ("Velocidad módulo", "Momento cinético módulo", "Aceleración exacto", "Vector de Poynting media", "Rendimiento porcentaje", "Campo magnético centro", "Masa del proyectil")] == \
        ["Módulo de la velocidad", "Módulo del momento cinético", "Aceleración exacta", "Vector de Poynting medio", "Rendimiento", "Campo magnético en el centro", "Masa del proyectil"]


def test_infinite_results_are_named_and_not_blamed():
    case = "conductor_perfecte"
    assert P.solve("calculadora_incidencia_oblicua_i_conductors", datos("calculadora_incidencia_oblicua_i_conductors", case), case).warnings == ("«ROE»: sale infinito. Es un caso límite, o hay un dato que no puede ser",)


def test_the_plates_of_a_capacitor_are_asked_once():
    """La capacidad y el área ya dicen la separación: el formulario no la pide, y si llega y no cuadra se avisa."""
    op = "condensador_amb_dielectric_polaritzacio"
    entry = datos(op, "bateria_connectada")
    assert "d_m" not in entry and not P.solve(op, entry).warnings
    assert not P.solve(op, entry | {"d_m": 0.001}).warnings
    assert "a 1 mm, no a 2 mm" in P.solve(op, entry | {"d_m": 0.002}).warnings[0]


def test_a_plane_wave_says_its_wavelength_and_a_pulse_its_length():
    wave = P._run("calculadora_poynting_i_medis_general", datos("calculadora_poynting_i_medis_general", "onda_electromagnetica_plana") | {"omega": 2 * math.pi * 1e8, "eps_r": 4.0}).valores
    assert (wave["frecuencia_Hz"], wave["longitud_onda_m"], wave["numero_onda_k_rad_m"]) == pytest.approx((1e8, 299792458 / 1e8 / 2, 2 * math.pi / (299792458 / 1e8 / 2)), rel=1e-8)
    pulse = P._run("calculadora_polsos_electromagnetics", datos("calculadora_polsos_electromagnetics") | {"n": 1.5}).valores
    assert pulse["longitud_pulso_m"] == pytest.approx(3e8 / 1.5 * 1e-8)
    assert not {"alcance_maximo_radar_m", "incremento_termico_K"} & set(pulse)       # nadie ha preguntado por el radar ni por el calor
