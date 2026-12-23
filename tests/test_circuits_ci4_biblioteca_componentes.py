# SPDX-License-Identifier: MIT
"""CI-4 §7.3 biblioteca `circuit-library/1` y §7.8 «dispositivo fuera de límites tras el OP».

* La familia de serie («Genéricos de aula») es válida, toda **no física** y de
  procedencia «modelo docente»; no hay piezas con nombre comercial.
* La regla de honestidad de datos se aplica al validar (hoja de datos sin
  referencia, docente marcado como físico, parámetro de otra dimensión…).
* El JSON de usuario se valida entero al importar (forma, tamaño, schema).
* Los límites se comprueban contra el punto de trabajo con un oráculo de la
  prueba (`P = V²/R`, `I = V/R`), y lo que no se puede evaluar sale como «no
  comprobado», nunca como cumplido.

Qué **no** cubre: piezas comerciales con nombre (no las hay: §7.3 prohíbe
inventar sus parámetros), el asistente de nuevo componente con banco de
caracterización y la importación de `.lib` de fabricante.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import replace

import pytest

from academic_core.application import schematic as S
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import biblioteca_componentes as L
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def test_serie_aula_valida_no_fisica_y_sin_piezas_comerciales():
    assert L.SERIE_AULA.valida() == []
    for i in L.SERIE_AULA.items:
        assert i.provenance == "modelo docente" and i.no_fisico and not i.datasheet_ref
        # nada de 2N3904, 741, LM358, BC547, 1N4148…: no hay hojas verificadas
        assert not re.search(r"\b(\d?[A-Z]{1,3}\d{3,}|\d{3,})\b", i.name), i.name
    assert {i.kind for i in L.SERIE_AULA.items} >= {"R", "C", "L", "V", "I", "D", "Q", "M", "J", "O", "T"}


def _item(**kw):
    base = dict(id="u.r", kind="R", name="Resistencia 1 %", category="Pasivos",
                provenance="usuario", value_default="1 kohm")
    base.update(kw)
    return L.LibItem(**base)


@pytest.mark.parametrize("kw, motivo", [
    (dict(provenance="hoja de datos"), "sin datasheet_ref"),
    (dict(provenance="modelo docente"), "no físico"),
    (dict(provenance="modelo docente", no_fisico=True, datasheet_ref="x.pdf"), "no cita"),
    (dict(provenance="inventada"), "procedencia"),
    (dict(kind="X"), "no es una pieza"),
    (dict(kind="W"), "no es una pieza"),       # (antes Z; Z es la línea ideal desde CI-6)
    (dict(category="Juguetes"), "categoría"),
    (dict(value_default="mucho"), "ilegible"),
    (dict(kind="Q", value_default="", params_default={"Bf": "100", "Is": "1 V"}), "otra dimensión"),
    # Un parámetro ajeno al motor de BJT debe rechazarse (Rbm, Tf y Xtf ya son del motor)
    (dict(kind="Q", value_default="", params_default={"ParamAjeno": "1"}), "no es del motor"),
    (dict(limits={"Pmax": "0.25 A"}), "positivo en W"),
    (dict(limits={"Pmax": "-1 W"}), "positivo en W"),
    (dict(limits={"Tmax": "150"}), "límite"),
])
def test_regla_de_procedencia_y_forma(kw, motivo):
    fallos = _item(**kw).valida()
    assert any(motivo in f for f in fallos), fallos


def test_hoja_de_datos_con_referencia_se_acepta():
    assert _item(provenance="hoja de datos", datasheet_ref="fabricante, hoja X rev. 3").valida() == []


def test_json_ida_y_vuelta():
    lib = L.ComponentLibrary("mia", [_item(limits={"Pmax": "0.25 W"}, tags=("smd",))])
    vuelta = L.ComponentLibrary.from_json(lib.to_json())
    assert vuelta.items == lib.items
    assert L.ComponentLibrary.from_json(L.SERIE_AULA.to_json()).items == L.SERIE_AULA.items


@pytest.mark.parametrize("cambio, motivo", [
    (lambda d: d.update(format="otra/1"), "no es circuit-library/1"),
    (lambda d: d.update(schema=2), "actualiza el programa"),
    (lambda d: d["items"][0].update(macro="rm -rf"), "campos desconocidos"),
    (lambda d: d["items"][0].pop("kind"), "incompleta"),
    (lambda d: d["items"].append(dict(d["items"][0])), "repetidos"),
    (lambda d: d["items"][0].update(provenance="hoja de datos"), "datasheet_ref"),
])
def test_json_importado_falla_cerrado(cambio, motivo):
    d = json.loads(L.ComponentLibrary("mia", [_item()]).to_json())
    cambio(d)
    with pytest.raises(EntradaInvalida, match=motivo):
        L.ComponentLibrary.from_json(json.dumps(d))


def test_json_demasiado_grande():
    with pytest.raises(EntradaInvalida, match="bytes"):
        L.ComponentLibrary.from_json(" " * (L.MAX_BYTES + 1))


def test_colocar_pieza_y_resolver():
    c = Circuit("t")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("100 kohm"), {"1": "vcc", "2": "b"}))
    c = S.place_item(c, L.SERIE_AULA.item("aula.Q.npn"), 10, 0)
    q1 = next(x for x in c.components if x.type == "Q")
    assert q1.metadata["lib_id"] == "aula.Q.npn" and q1.metadata["no_fisico"]
    c = S.connect(c, (q1.ref, "C"), ("R1", "2"))
    c = S.connect(c, (q1.ref, "B"), ("R2", "2"))
    c = S.ground(c, q1.ref, "E")
    assert solve_nonlinear_dc(c).status.name == "CONVERGED"
    # la pieza viaja con su procedencia y sus límites por el almacenamiento
    vuelta = Circuit.from_storage(c.to_storage(), "t")
    assert next(x for x in vuelta.components if x.type == "Q").metadata["lib_id"] == "aula.Q.npn"


# ------------------------------------------------------------- §7.8 límites ----

def _divisor(pmax=None, imax=None, vmax=None):
    lim = {k: v for k, v in (("Pmax", pmax), ("Imax", imax), ("Vmax", vmax)) if v}
    c = Circuit("d")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"limits": lim}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}))
    return c


def test_limites_superados_contra_oraculo():
    # oráculo aparte: I = 12/3000 = 4 mA; V(R1) = 4 V; P(R1) = 4²/1000 = 16 mW
    c = _divisor(pmax="15 mW", imax="3.9 mA", vmax="3.9 V")
    h = L.fuera_de_limites(c, solve_nonlinear_dc(c))
    assert {x.codigo for x in h} == {"DRC_FUERA_DE_LIMITES"} and len(h) == 3
    assert any("0.016 W" in x.motivo for x in h)


def test_limites_no_superados_no_dicen_nada():
    c = _divisor(pmax="17 mW", imax="4.1 mA", vmax="4.1 V")
    assert L.fuera_de_limites(c, solve_nonlinear_dc(c)) == ()


def test_limite_que_no_se_puede_evaluar_no_se_da_por_cumplido():
    # un resultado que solo trae tensiones (como el de un solver sin corrientes de rama)
    from types import SimpleNamespace
    c = _divisor(pmax="1 W", imax="1 A", vmax="100 V")
    r = solve_nonlinear_dc(c)
    solo_v = SimpleNamespace(node_voltages=r.node_voltages, branch_currents=(), element_powers=())
    h = L.fuera_de_limites(c, solo_v)
    assert sorted((x.codigo, x.motivo.split(" ")[0]) for x in h) == [
        ("DRC_LIMITE_NO_COMPROBADO", "Imax"), ("DRC_LIMITE_NO_COMPROBADO", "Pmax")]
    # la tensión sí se evalúa (4 V < 100 V): no aparece


# ------------------------------------------------------------- servicio y UI ----

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_servicio_importa_exporta_y_rechaza(core):
    eng = core.engineering
    eng.create_project("P")
    mia = L.ComponentLibrary("mia", [_item(limits={"Pmax": "0.25 W"})])
    assert eng.importar_componentes("P", mia.to_json()) == ["u.r"]
    assert eng.importar_componentes("P", mia.to_json()) == []          # idéntica: se ignora
    ids = [p.id for p in eng.piezas_disponibles("P")]
    assert ids[: len(L.SERIE_AULA.items)] == [i.id for i in L.SERIE_AULA.items] and ids[-1] == "u.r"
    otra = L.ComponentLibrary("x", [replace(_item(), name="otra")])
    with pytest.raises(ValueError, match="distinta"):
        eng.importar_componentes("P", otra.to_json())
    choque = L.ComponentLibrary("x", [replace(_item(), id="aula.R")])
    with pytest.raises(ValueError, match="de serie"):
        eng.importar_componentes("P", choque.to_json())
    assert L.ComponentLibrary.from_json(eng.exportar_componentes("P")).items == mia.items


def test_punto_de_trabajo_avisa_del_limite(core):
    eng = core.engineering
    eng.create_project("P")
    eng.repo.save_circuit("P", _divisor(pmax="15 mW"))
    vista = eng.punto_de_trabajo("P", "d")
    assert vista.estado == "SOLVED" and any("DRC_FUERA_DE_LIMITES" in x for x in vista.limites)


def test_ui_coloca_pieza_y_avisa(qtbot, core, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", _divisor())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", lambda *a, **k: {"id": "aula.D"})
    panel._pieza_biblioteca()
    d = [c for c in core.engineering.repo.load_circuit("P", "d").components if c.type == "D"]
    assert len(d) == 1 and d[0].metadata["lib_id"] == "aula.D"
    assert "no físico" in panel.status.text()
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form",
                        lambda *a, **k: {"json": L.ComponentLibrary("m", [_item()]).to_json()})
    monkeypatch.setattr("academic_core.ui.circuits.information", lambda *a, **k: None)
    panel._importar_componentes()
    assert [i.id for i in core.engineering.biblioteca_componentes("P").items] == ["u.r"]
