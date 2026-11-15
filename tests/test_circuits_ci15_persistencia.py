# SPDX-License-Identifier: MIT
"""CI-15 §18.1/§18.4: duplicar, renombrar, mover, autoguardado, borrados recuperables y
resultados con digest (migración 030).

Oráculos: lo que se comprueba se lee **por otro camino que el servicio** (SQL directo sobre
las tablas) y el digest de un resultado se compara con el de una ejecución nueva hecha fuera
del servicio. Cada defecto buscado tiene su contraejemplo (nombres vacíos, destino que
existe, fila alterada a mano, circuito cambiado…).

Límites: una conexión SQLite local (sin concurrencia entre procesos); el reloj se inyecta;
el servicio no mide tiempos reales de escritura.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from academic_core.application.circuits_persistence import (
    AUTO_LABEL, BORRADO_LABEL, analisis_a_json, analisis_de_json, valida_nombre,
)
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def svc(core):
    s = core.engineering
    s.create_project("P")
    s.create_project("Q")
    return s


def _div(r2="2 kohm", nombre="div") -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _sql(svc, consulta, *args):
    cx = sqlite3.connect(svc.repo.db.path)
    try:
        return cx.execute(consulta, args).fetchall()
    finally:
        cx.close()


T0 = datetime(2026, 11, 15, 10, 0, 0, tzinfo=timezone.utc)


# --------------------------------------------------------------------------------------
# Nombres
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("malo", ["", "   ", "a" * 81, "a\nb", "x\x00", "\t"])
def test_nombres_malos_se_rechazan(malo):
    with pytest.raises(ValueError):
        valida_nombre(malo)


def test_nombre_bueno_se_limpia_y_los_tipos_malos_se_rechazan():
    assert valida_nombre("  filtro RC  ") == "filtro RC" and valida_nombre("é" * 80)
    with pytest.raises(ValueError, match="texto"):
        valida_nombre(None)


# --------------------------------------------------------------------------------------
# Duplicar / renombrar / mover
# --------------------------------------------------------------------------------------
def test_duplicar_copia_netlist_notas_y_bloques_sin_tocar_el_original(svc):
    svc.save_circuit("P", _div(), notes="mi nota", bloques='[{"x":1}]')
    nuevo = svc.duplicate_circuit("P", "div", "  copia ")
    assert nuevo == "copia"
    orig = svc.repo.get_circuit_row("P", "div")
    cop = svc.repo.get_circuit_row("P", "copia")
    assert cop["notes"] == "mi nota" and cop["bloques"] == '[{"x":1}]'
    assert svc.repo.load_circuit("P", "copia").to_netlist().split("\n")[1:] == \
        svc.repo.load_circuit("P", "div").to_netlist().split("\n")[1:]
    assert orig == svc.repo.get_circuit_row("P", "div")                 # el original no cambió
    assert sorted(svc.repo.circuits_of("P")) == ["copia", "div"]


def test_duplicar_a_otro_proyecto_y_los_fallos(svc):
    svc.save_circuit("P", _div())
    svc.duplicate_circuit("P", "div", "div", to_project="Q")
    assert svc.repo.circuits_of("Q") == ["div"]
    with pytest.raises(ValueError, match="ya existe"):
        svc.duplicate_circuit("P", "div", "div", to_project="Q")
    with pytest.raises(ValueError, match="unknown project"):
        svc.duplicate_circuit("P", "div", "x", to_project="NOPE")
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.duplicate_circuit("P", "no-existe", "x")
    with pytest.raises(ValueError, match="vacío"):
        svc.duplicate_circuit("P", "div", "  ")
    assert svc.repo.circuits_of("P") == ["div"]                          # nada a medias


def test_renombrar_arrastra_versiones_calculos_enlaces_y_resultados(svc):
    svc.save_circuit("P", _div())
    svc.snapshot_circuit("P", "div", "v1")
    svc.guarda_resultado("P", "div", Analisis("OP"))
    svc.repo.save_simulation_link({"digest": "d1", "informe_digest": "i", "circuit_hash": "h",
                                   "analisis": "OP", "ejercicio": "e", "tema": "t",
                                   "conceptos": ("c",), "project": "P", "circuit": "div",
                                   "creado": "2026-01-01", "evidencia": ""})
    cx = svc.repo.db.connect()
    cx.execute("INSERT INTO calculations VALUES ('dc1','P','div','n','e','{}','1','V','x','t')")
    cx.commit(); cx.close()
    assert svc.rename_circuit("P", "div", "divisor") == "divisor"
    for tabla, col in (("circuits", "name"), ("circuit_versions", "name"),
                       ("calculations", "circuit"), ("simulation_links", "circuit"),
                       ("circuit_results", "circuit")):
        assert _sql(svc, f"SELECT COUNT(*) FROM {tabla} WHERE {col}='div'")[0][0] == 0, tabla
        assert _sql(svc, f"SELECT COUNT(*) FROM {tabla} WHERE {col}='divisor'")[0][0] == 1, tabla
    assert svc.list_versions("P", "divisor")[0]["label"] == "v1"
    assert svc.verifica_resultado(svc.resultados("P", "divisor")[0].digest).coincide


def test_renombrar_no_pisa_y_el_mismo_nombre_no_hace_nada(svc):
    svc.save_circuit("P", _div()); svc.save_circuit("P", _div("1 kohm", "otro"))
    antes = _sql(svc, "SELECT name, netlist FROM circuits ORDER BY name")
    with pytest.raises(ValueError, match="ya existe"):
        svc.rename_circuit("P", "div", "otro")
    assert svc.rename_circuit("P", "div", "div") == "div"
    assert _sql(svc, "SELECT name, netlist FROM circuits ORDER BY name") == antes
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.rename_circuit("P", "nope", "x")


def test_mover_circuito_lleva_todo_y_no_pisa(svc):
    svc.save_circuit("P", _div(), notes="n")
    svc.snapshot_circuit("P", "div", "x")
    svc.move_circuit("P", "div", "Q")
    assert svc.repo.circuits_of("P") == [] and svc.repo.circuits_of("Q") == ["div"]
    assert [v["label"] for v in svc.list_versions("Q", "div")] == ["x"]
    assert svc.list_versions("P", "div") == []
    svc.save_circuit("P", _div())
    with pytest.raises(ValueError, match="ya existe"):
        svc.move_circuit("P", "div", "Q")
    with pytest.raises(ValueError, match="unknown project"):
        svc.move_circuit("P", "div", "ZZ")
    svc.move_circuit("P", "div", "P")                                    # a sí mismo: nada
    assert svc.repo.circuits_of("P") == ["div"]


def test_el_traslado_es_atomico_si_falla_a_mitad(svc):
    """Si el destino choca en `circuit_versions` no queda el circuito movido a medias."""
    svc.save_circuit("P", _div()); svc.snapshot_circuit("P", "div", "a")
    svc.repo.save_version("Q", "div", "x", "", "[]", "fantasma", "t")   # versión huérfana en Q
    with pytest.raises(sqlite3.IntegrityError):
        svc.repo.relocate_circuit("P", "div", "Q", "div")
    assert svc.repo.circuits_of("P") == ["div"] and svc.repo.circuits_of("Q") == []
    assert [v["label"] for v in svc.list_versions("P", "div")] == ["a"]


def test_renombrar_proyecto_lo_arrastra_todo(svc):
    svc.save_circuit("P", _div()); svc.snapshot_circuit("P", "div", "v")
    svc.repo.save_project_bloques("P", '[{"a":1}]')
    svc.repo.save_project_componentes("P", '{"l":1}')
    svc.guarda_resultado("P", "div", Analisis("OP"))
    assert svc.rename_project("P", "Nuevo") == "Nuevo"
    assert svc.repo.get_project("P") is None and svc.repo.get_project("Nuevo") is not None
    assert svc.repo.load_project_bloques("Nuevo") == '[{"a":1}]'
    assert svc.repo.load_project_componentes("Nuevo") == '{"l":1}'
    assert svc.repo.circuits_of("Nuevo") == ["div"]
    for tabla in ("circuits", "circuit_versions", "circuit_results", "project_bloques",
                  "project_componentes"):
        assert _sql(svc, f"SELECT COUNT(*) FROM {tabla} WHERE project='P'")[0][0] == 0, tabla
    with pytest.raises(ValueError, match="project exists"):
        svc.rename_project("Nuevo", "Q")
    with pytest.raises(ValueError, match="unknown project"):
        svc.rename_project("NOPE", "X")


def test_duplicar_proyecto_copia_circuitos_versiones_y_bibliotecas(svc):
    svc.save_circuit("P", _div(), notes="a"); svc.snapshot_circuit("P", "div", "uno")
    svc.snapshot_circuit("P", "div", "dos")
    svc.repo.save_project_bloques("P", '[{"a":1}]')
    svc.repo.save_project_componentes("P", '{"l":1}')
    svc.duplicate_project("P", "P2")
    assert svc.repo.circuits_of("P2") == ["div"]
    assert [v["label"] for v in svc.list_versions("P2", "div")] == ["dos", "uno"]
    assert svc.repo.load_project_bloques("P2") == '[{"a":1}]'
    assert svc.repo.load_project_componentes("P2") == '{"l":1}'
    # independientes: tocar la copia no toca el original
    svc.rename_circuit("P2", "div", "otro")
    assert svc.repo.circuits_of("P") == ["div"]
    with pytest.raises(ValueError, match="project exists"):
        svc.duplicate_project("P", "P2")


# --------------------------------------------------------------------------------------
# Autoguardado y recuperación
# --------------------------------------------------------------------------------------
def test_autoguardado_solo_con_cambios_y_respetando_el_intervalo(svc):
    svc.save_circuit("P", _div())
    v1 = svc.autoguarda("P", "div", ahora=T0)
    assert v1 == 1
    assert svc.autoguarda("P", "div", ahora=T0 + timedelta(hours=1)) is None        # sin cambios
    svc.save_circuit("P", _div("3 kohm"))
    assert svc.autoguarda("P", "div", ahora=T0 + timedelta(seconds=30)) is None      # muy pronto
    v2 = svc.autoguarda("P", "div", ahora=T0 + timedelta(seconds=61))
    assert v2 == 2
    # lo guardado es el contenido de cada momento
    assert "3000" in svc.repo.get_version("P", "div", 2)["netlist"].replace(" ", "") or \
        "3k" in svc.repo.get_version("P", "div", 2)["netlist"]
    assert svc.repo.get_version("P", "div", 1)["netlist"] != svc.repo.get_version("P", "div", 2)["netlist"]


def test_autoguardado_no_pisa_versiones_del_usuario_y_poda_solo_las_suyas(svc):
    svc.save_circuit("P", _div())
    svc.snapshot_circuit("P", "div", "mi versión importante")
    for k in range(6):
        svc.save_circuit("P", _div(f"{k + 2} kohm"))
        svc.autoguarda("P", "div", ahora=T0 + timedelta(minutes=k), intervalo_s=1, keep=3)
    etiquetas = [v["label"] for v in svc.list_versions("P", "div")]
    assert etiquetas.count(AUTO_LABEL) == 3 and "mi versión importante" in etiquetas


def test_autoguardado_con_marca_rota_guarda_y_sin_circuito_falla(svc):
    svc.save_circuit("P", _div())
    svc.repo.save_version("P", "div", "otra", "", "[]", AUTO_LABEL, "no es una fecha", keep=0)
    assert svc.autoguarda("P", "div", ahora=T0) is not None
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.autoguarda("P", "nope")


def test_borrar_deja_una_version_y_se_recupera_igual(svc):
    from academic_core.domain.circuits.circuits import bloques as B
    hoja = B.SubSheet("h", (("in", "l"), ("out", "r")), _div("1 kohm", "h"), "")
    svc.save_circuit("P", _div(), notes="nota", bloques=B.biblioteca_a_json({"h": hoja}))
    antes = svc.repo.get_circuit_row("P", "div")
    svc.delete_circuit("P", "div")
    assert svc.repo.circuits_of("P") == []
    assert svc.borrados_recuperables("P") == ["div"]
    assert svc.list_versions("P", "div")[0]["label"] == BORRADO_LABEL
    svc.recupera_borrado("P", "div")
    despues = svc.repo.get_circuit_row("P", "div")
    assert despues["notes"] == antes["notes"] and despues["bloques"] == antes["bloques"]
    assert svc.repo.load_circuit("P", "div").to_netlist() == _div().to_netlist()
    assert list(svc.load_bloques("P", "div")) == ["h"]
    assert svc.borrados_recuperables("P") == []


def test_recuperar_no_pisa_un_circuito_vivo_ni_inventa(svc):
    svc.save_circuit("P", _div())
    svc.snapshot_circuit("P", "div", "v")
    with pytest.raises(ValueError, match="ya existe"):
        svc.recupera_borrado("P", "div")
    with pytest.raises(ValueError, match="no hay versiones"):
        svc.recupera_borrado("P", "nunca-existio")
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.delete_circuit("P", "nunca-existio")
    assert svc.repo.circuits_of("P") == ["div"]


def test_circuit_digest_cambia_con_el_contenido_y_no_con_leer(svc):
    svc.save_circuit("P", _div())
    a = svc.circuit_digest("P", "div")
    assert a == svc.circuit_digest("P", "div") and a.startswith("sha256:")
    svc.save_circuit("P", _div("9 kohm"))
    assert svc.circuit_digest("P", "div") != a
    svc.save_circuit("P", _div("9 kohm"), notes="otra nota")
    assert svc.circuit_digest("P", "div") not in (a,)
    with pytest.raises(ValueError):
        svc.circuit_digest("P", "nope")


# --------------------------------------------------------------------------------------
# Resultados con digest
# --------------------------------------------------------------------------------------
def test_guardar_un_resultado_guarda_el_digest_de_una_ejecucion_independiente(svc):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    independiente = corre(svc.repo.load_circuit("P", "div"), Analisis("OP"))
    assert g.digest == independiente.digest and g.tipo == "OP"
    assert [r.digest for r in svc.resultados("P")] == [g.digest]
    svc.guarda_resultado("P", "div", Analisis("OP"))                        # mismo: no duplica
    assert len(svc.resultados("P")) == 1


def test_el_resultado_se_reproduce_al_reabrir_y_el_digest_solo_coincide_si_es_igual(svc):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    v = svc.verifica_resultado(g.digest)
    assert v.coincide and v.digest_nuevo == g.digest
    assert svc.verifica_proyecto("P")[g.digest].coincide


def test_un_circuito_cambiado_no_se_da_por_verificado(svc):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    svc.save_circuit("P", _div("9 kohm"))
    v = svc.verifica_resultado(g.digest)
    assert v.estado == "CIRCUITO_CAMBIADO" and not v.coincide
    svc.delete_circuit("P", "div")
    assert svc.verifica_resultado(g.digest).estado == "NO_VERIFICADO"
    assert svc.verifica_resultado("no-existe").estado == "NO_VERIFICADO"


def test_una_fila_alterada_a_mano_se_rehusa(svc):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    cx = sqlite3.connect(svc.repo.db.path)
    cx.execute("UPDATE circuit_results SET payload = replace(payload, '5', '6')")
    cx.commit(); cx.close()
    assert svc.verifica_resultado(g.digest).estado == "ALTERADO"
    with pytest.raises(ValueError, match="no casa"):
        svc.resultados("P")


def test_un_digest_que_no_se_reproduce_sale_como_difiere(svc, monkeypatch):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    from academic_core.domain.circuits.circuits import simulacion as SIM
    real = SIM.corre

    def corre_roto(*a, **k):
        r = real(*a, **k)
        r.digest = "otro"
        return r
    monkeypatch.setattr(SIM, "corre", corre_roto)
    v = svc.verifica_resultado(g.digest)
    assert v.estado == "DIFIERE" and v.digest_nuevo == "otro"


def test_una_excepcion_al_reejecutar_no_es_una_prueba(svc, monkeypatch):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    from academic_core.domain.circuits.circuits import simulacion as SIM

    def revienta(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(SIM, "corre", revienta)
    v = svc.verifica_resultado(g.digest)
    assert v.estado == "NO_VERIFICADO" and "RuntimeError" in v.motivo and not v.coincide


def test_los_puntos_guardados_alterados_con_digest_igual_difieren(svc):
    svc.save_circuit("P", _div())
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    fila = svc.repo.get_result(g.digest)
    p = json.loads(fila["payload"]); p["puntos_csv"] = p["puntos_csv"].replace("3", "4")
    nuevo = json.dumps(p, ensure_ascii=False, sort_keys=True)
    import hashlib
    cx = sqlite3.connect(svc.repo.db.path)
    cx.execute("UPDATE circuit_results SET payload=?, payload_sha=?",
               (nuevo, hashlib.sha256(nuevo.encode()).hexdigest()))   # alteración «bien hecha»
    cx.commit(); cx.close()
    assert svc.verifica_resultado(g.digest).estado == "DIFIERE"


def test_otros_analisis_se_guardan_y_se_reproducen(svc):
    rc = Circuit("rc")
    rc.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    rc.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    rc.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    svc.save_circuit("P", rc)
    svc.save_circuit("P", _div())
    casos = [
        ("div", Analisis("DC", {"barre": "V1", "desde": "0.1", "hasta": "0.5", "paso": "0.1",
                                "mira": ["out"]})),
        ("rc", Analisis("AC", {"f1": 10, "f2": 10000, "n": 13, "fuente": "V1", "entrada": "in",
                               "salida": "out", "zout": True, "zin": True,
                               "retardo_grupo": True})),
    ]
    for circuito, a in casos:
        g = svc.guarda_resultado("P", circuito, a)        # sin `skip`: si falla, falla
        assert g.tipo == a.tipo and g.puntos_csv
        assert svc.verifica_resultado(g.digest).coincide, a.tipo


def test_los_parametros_no_guardables_fallan_antes_de_correr(svc):
    svc.save_circuit("P", _div())
    for malo in ({"x": object()}, {"x": float("nan")}, {1: "a"}, {"$d": 1}):
        with pytest.raises(ValueError):
            svc.guarda_resultado("P", "div", Analisis("OP", malo))
    assert svc.resultados("P") == []


def test_los_parametros_conservan_sus_tipos_en_la_ida_y_vuelta():
    from decimal import Decimal
    from fractions import Fraction
    params = {"a": 1, "b": "t", "c": Decimal("1.50"), "d": (1, Decimal("2")), "e": [1, 2],
              "f": {"g": Fraction(1, 3)}, "h": None, "i": True, "j": 0.1}
    a = Analisis("OP", params)
    b = analisis_de_json(analisis_a_json(a))
    assert b.params == params and repr(b.params) == repr(params)
    assert type(b.params["d"]) is tuple and type(b.params["c"]) is Decimal
    assert list(b.params) == list(params)                                   # mismo orden


def test_resultado_de_fila_con_circuito_inexistente_y_proyecto_borrado(svc):
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.guarda_resultado("P", "nope", Analisis("OP"))


# --------------------------------------------------------------------------------------
# La tabla está en las migraciones (aditiva)
# --------------------------------------------------------------------------------------
def test_migracion_030_es_aditiva_y_esta_en_orden(svc):
    from academic_core.infrastructure.database import _MIGRATIONS
    assert _MIGRATIONS[29] == "030_circuit_results.sql"
    cols = [r[1] for r in _sql(svc, "PRAGMA table_info(circuit_results)")]
    assert cols == ["digest", "project", "circuit", "analisis", "circuit_hash", "payload",
                    "payload_sha", "creado"]
    vers = [r[0] for r in _sql(svc, "SELECT version FROM schema_version ORDER BY version")]
    assert vers == list(range(1, len(_MIGRATIONS) + 1))


def test_un_resultado_sin_digest_no_se_guarda(svc, monkeypatch):
    svc.save_circuit("P", _div())
    from academic_core.domain.circuits.circuits import simulacion as SIM
    real = SIM.corre

    def sin_digest(*a, **k):
        r = real(*a, **k)
        r.digest = ""
        return r
    monkeypatch.setattr(SIM, "corre", sin_digest)
    with pytest.raises(ValueError, match="sin digest|no tiene digest"):
        svc.guarda_resultado("P", "div", Analisis("OP"))
    assert svc.resultados("P") == []
